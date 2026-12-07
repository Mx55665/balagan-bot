import os
import re
import io
import time
import html as html_lib
import json
import asyncio
from urllib.parse import quote
import aiohttp
import aiosqlite
import discord
from discord import app_commands
from discord.ext import tasks

from data import (
    HERO_BUILDS,
    RELIC_RECIPES,
    AVAILABLE_HERO_KEYS,
    HIDDEN_HERO_KEYS,
    COURIER_HEROES,
    HIDDEN_HEROES,
    DIFFICULTIES,
    HUB_BANNER,
    get_damage_rarity,
)
from online_meta import (
    ensure_constants,
    get_hero_live_meta,
    refresh_all_online_meta,
    get_hero_info_by_id,
    get_item_info_by_id,
)
from card_renderer import (
    ensure_cyrillic_fonts,
    clear_card_cache,
    render_build_card,
    render_souvenirs_card,
    render_roster_card,
    render_all_relics_card,
    render_relic_card,
    render_progress_card,
    render_compare_card,
    render_match_report_card,
    render_party_report_card,
)

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "ВСТАВЬ_СЮДА_ТОКЕН_БОТА")
STEAM_API_KEY = os.getenv("STEAM_API_KEY", "").strip()
OPENDOTA_API_KEY = os.getenv("OPENDOTA_API_KEY", "").strip()
DB_PATH = "balagan_bot.db"
STEAM_OFFSET = 76561197960265728

PUBLIC_SCOPE_LABELS = {
    "members": "Только участники сервера (для пабликов)",
    "members_and_admin_friends": "Участники сервера + друзья админа",
    "off": "Отключить автоотчёты в общем чате",
}

PUBLIC_FILTER_LABELS = {
    "all": "Все матчи режима",
    "wins": "Только победы",
    "high_diff": "Только сложности 4–5 (Скоморох / Король)",
    "rare_dmg": "Только редкий урон (400 000+)",
    "epic_dmg": "Только эпический и уникальный урон (800 000+)",
}


def steam64_to_32(steam_id64: int) -> int:
    return steam_id64 - STEAM_OFFSET


def steam32_to_64(steam_id32: int) -> int:
    return steam_id32 + STEAM_OFFSET


def od_url(path: str) -> str:
    """Формирует URL OpenDota API с автоматической подстановкой OPENDOTA_API_KEY, если задан."""
    base = f"https://api.opendota.com/api/{path.lstrip('/')}"
    if OPENDOTA_API_KEY:
        sep = "&" if "?" in base else "?"
        return f"{base}{sep}api_key={quote(OPENDOTA_API_KEY, safe='')}"
    return base


# ==============================================================================
# УТИЛИТЫ ХРАНЕНИЯ ПРОГРЕССА ГЕРОЕВ ПО КАЖДОЙ СЛОЖНОСТИ (1–5)
# ==============================================================================
def parse_progress_by_diff(raw_json: str | None) -> dict[str, list[str]]:
    """Возвращает словарь {'1': [...], '2': [...], ..., '5': [...]} закрытых героев по сложностям."""
    avail_set = set(COURIER_HEROES)
    out: dict[str, list[str]] = {str(d): [] for d in range(1, 6)}
    if not raw_json:
        return out
    try:
        parsed = json.loads(raw_json)
    except Exception:
        return out

    if isinstance(parsed, dict):
        for k, vals in parsed.items():
            sk = str(k)
            if sk in out and isinstance(vals, list):
                out[sk] = sorted({str(v) for v in vals if str(v) in avail_set})
    elif isinstance(parsed, list):
        out["1"] = sorted({str(v) for v in parsed if str(v) in avail_set})
    return out


def dump_progress_by_diff(pmap: dict[str, list[str]]) -> str:
    clean = {str(d): sorted(set(pmap.get(str(d), []))) for d in range(1, 6)}
    return json.dumps(clean, ensure_ascii=False)


def get_heroes_for_diff(raw_json: str | None, diff: int) -> list[str]:
    pmap = parse_progress_by_diff(raw_json)
    return pmap.get(str(max(1, min(5, int(diff or 1)))), [])


def set_heroes_for_diff(raw_json: str | None, diff: int, heroes: list[str]) -> str:
    pmap = parse_progress_by_diff(raw_json)
    avail_set = set(COURIER_HEROES)
    pmap[str(max(1, min(5, int(diff or 1))))] = sorted({h for h in heroes if h in avail_set})
    return dump_progress_by_diff(pmap)


def merge_heroes_for_diff(raw_json: str | None, diff: int, new_heroes: set[str]) -> str:
    if not new_heroes:
        return dump_progress_by_diff(parse_progress_by_diff(raw_json))
    pmap = parse_progress_by_diff(raw_json)
    avail_set = set(COURIER_HEROES)
    key = str(max(1, min(5, int(diff or 1))))
    pmap[key] = sorted((set(pmap.get(key, [])) | new_heroes) & avail_set)
    return dump_progress_by_diff(pmap)


def merge_progress_maps(json_a: str | None, json_b: str | None) -> str:
    a = parse_progress_by_diff(json_a)
    b = parse_progress_by_diff(json_b)
    avail_set = set(COURIER_HEROES)
    merged = {
        str(d): sorted((set(a.get(str(d), [])) | set(b.get(str(d), []))) & avail_set)
        for d in range(1, 6)
    }
    return dump_progress_by_diff(merged)


# ==============================================================================
# ИНИЦИАЛИЗАЦИЯ БАЗЫ ДАННЫХ И АВТОМИГРАЦИЯ СТАРОЙ СХЕМЫ
# ==============================================================================
async def init_and_migrate_db(db_path: str = DB_PATH) -> None:
    async with aiosqlite.connect(db_path) as db:
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS players (
                steam32 INTEGER PRIMARY KEY,
                steam64 INTEGER DEFAULT 0,
                persona_name TEXT DEFAULT '',
                max_diff INTEGER DEFAULT 1,
                wins INTEGER DEFAULT 0,
                matches INTEGER DEFAULT 0,
                deaths INTEGER DEFAULT 0,
                last_match_id INTEGER DEFAULT 0,
                last_active_ts INTEGER DEFAULT 0,
                last_polled_ts INTEGER DEFAULT 0,
                progress_by_diff TEXT DEFAULT '{}'
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS discord_accounts (
                discord_id INTEGER PRIMARY KEY,
                discord_name TEXT DEFAULT '',
                steam32 INTEGER DEFAULT 0,
                dm_friends_notify INTEGER DEFAULT 0,
                hide_in_public INTEGER DEFAULT 0
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS user_friends (
                owner_discord_id INTEGER,
                friend_steam32 INTEGER,
                custom_name TEXT DEFAULT '',
                is_manual INTEGER DEFAULT 0,
                PRIMARY KEY (owner_discord_id, friend_steam32)
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS guild_members (
                guild_id INTEGER,
                discord_id INTEGER,
                PRIMARY KEY (guild_id, discord_id)
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS guild_settings (
                guild_id INTEGER PRIMARY KEY,
                report_channel_id INTEGER DEFAULT 0,
                public_scope TEXT DEFAULT 'members',
                public_filter TEXT DEFAULT 'all',
                group_party INTEGER DEFAULT 1,
                admin_discord_id INTEGER DEFAULT 0
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS event_matches (
                match_id INTEGER,
                steam32 INTEGER,
                hero_id INTEGER,
                won INTEGER,
                kills INTEGER,
                deaths INTEGER,
                assists INTEGER,
                duration INTEGER,
                start_time INTEGER,
                PRIMARY KEY (match_id, steam32)
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS event_match_players (
                match_id INTEGER,
                account_id INTEGER,
                hero_id INTEGER,
                won INTEGER,
                kills INTEGER,
                deaths INTEGER,
                assists INTEGER,
                last_hits INTEGER,
                hero_damage INTEGER,
                hero_healing INTEGER,
                gpm INTEGER,
                xpm INTEGER,
                net_worth INTEGER,
                level INTEGER,
                duration INTEGER,
                items_json TEXT,
                neutral_item INTEGER,
                PRIMARY KEY (match_id, account_id, hero_id)
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS announced_targets (
                match_id INTEGER,
                target_key TEXT,
                PRIMARY KEY (match_id, target_key)
            )
            """
        )
        await db.execute(
            """
            CREATE TABLE IF NOT EXISTS meta_state (
                key TEXT PRIMARY KEY,
                val TEXT
            )
            """
        )
        await db.commit()

        cur_m = await db.execute("SELECT val FROM meta_state WHERE key = 'migrated_v2'")
        if await cur_m.fetchone():
            return

        cur_old_tbl = await db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='users'"
        )
        has_legacy_users = bool(await cur_old_tbl.fetchone())

        linked_discord_owners: list[int] = []
        if has_legacy_users:
            cur_cols = await db.execute("PRAGMA table_info(users)")
            col_names = {r[1] for r in await cur_cols.fetchall()}
            has_manual = "is_manual" in col_names
            sel_manual = "COALESCE(is_manual, 0)" if has_manual else "0"

            cur_u = await db.execute(
                f"SELECT discord_id, discord_name, steam64, steam32, max_diff, wins, matches, deaths, last_match_id, courier_heroes, {sel_manual} FROM users"
            )
            legacy_rows = await cur_u.fetchall()

            legacy_friends: list[tuple[int, str, int]] = []
            now_ts = int(time.time())

            for row in legacy_rows:
                d_id, d_name, s64, s32, m_diff, wins, matches, deaths, last_mid, c_heroes, is_man = row
                d_id = int(d_id)
                s32 = int(s32 or 0)
                s64 = int(s64 or 0)
                m_diff = max(1, min(5, int(m_diff or 1)))
                d_name = d_name or f"Игрок #{s32 or abs(d_id)}"

                try:
                    old_h_list = json.loads(c_heroes) if c_heroes else []
                except Exception:
                    old_h_list = []
                p_json = set_heroes_for_diff("{}", m_diff, old_h_list if isinstance(old_h_list, list) else [])

                player_key = s32 if s32 > 0 else (-d_id if d_id > 0 else d_id)
                await db.execute(
                    """
                    INSERT INTO players (
                        steam32, steam64, persona_name, max_diff, wins, matches, deaths,
                        last_match_id, last_active_ts, last_polled_ts, progress_by_diff
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                    ON CONFLICT(steam32) DO UPDATE SET
                        steam64 = MAX(players.steam64, excluded.steam64),
                        max_diff = MAX(players.max_diff, excluded.max_diff),
                        wins = MAX(players.wins, excluded.wins),
                        matches = MAX(players.matches, excluded.matches),
                        deaths = MAX(players.deaths, excluded.deaths),
                        last_match_id = MAX(players.last_match_id, excluded.last_match_id)
                    """,
                    (player_key, s64, d_name, m_diff, wins or 0, matches or 0, deaths or 0, last_mid or 0, now_ts, p_json),
                )

                if d_id > 0:
                    linked_discord_owners.append(d_id)
                    await db.execute(
                        """
                        INSERT INTO discord_accounts (discord_id, discord_name, steam32, dm_friends_notify, hide_in_public)
                        VALUES (?, ?, ?, 0, 0)
                        ON CONFLICT(discord_id) DO UPDATE SET
                            discord_name = excluded.discord_name,
                            steam32 = excluded.steam32
                        """,
                        (d_id, d_name, player_key),
                    )
                elif s32 > 0:
                    legacy_friends.append((s32, d_name, int(is_man or 0)))

            for owner_id in linked_discord_owners:
                for f_s32, f_name, f_man in legacy_friends:
                    await db.execute(
                        """
                        INSERT OR IGNORE INTO user_friends (owner_discord_id, friend_steam32, custom_name, is_manual)
                        VALUES (?, ?, ?, ?)
                        """,
                        (owner_id, f_s32, f_name if f_man else "", f_man),
                    )

        cur_cfg_tbl = await db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='config'"
        )
        if await cur_cfg_tbl.fetchone():
            cur_c = await db.execute("SELECT guild_id, report_channel_id FROM config")
            default_admin = linked_discord_owners[0] if linked_discord_owners else 0
            for gid, ch_id in await cur_c.fetchall():
                await db.execute(
                    """
                    INSERT OR IGNORE INTO guild_settings
                    (guild_id, report_channel_id, public_scope, public_filter, group_party, admin_discord_id)
                    VALUES (?, ?, 'members', 'all', 1, ?)
                    """,
                    (int(gid), int(ch_id or 0), default_admin),
                )
                for owner_id in linked_discord_owners:
                    await db.execute(
                        "INSERT OR IGNORE INTO guild_members (guild_id, discord_id) VALUES (?, ?)",
                        (int(gid), owner_id),
                    )

        await db.execute("INSERT OR REPLACE INTO meta_state (key, val) VALUES ('migrated_v2', '1')")
        await db.commit()


async def ensure_discord_account(
    user: discord.abc.User,
    guild_id: int | None = None,
) -> tuple[int, str, int, int, int]:
    """
    Гарантирует наличие записей в discord_accounts, players и guild_members.
    Возвращает (steam32_key, discord_name, dm_friends_notify, hide_in_public, is_steam_linked).
    """
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT steam32, dm_friends_notify, hide_in_public FROM discord_accounts WHERE discord_id = ?",
            (user.id,),
        )
        row = await cur.fetchone()
        if not row:
            synth_key = -user.id
            await db.execute(
                """
                INSERT OR IGNORE INTO players (steam32, steam64, persona_name, max_diff, wins, matches, deaths, progress_by_diff)
                VALUES (?, 0, ?, 1, 0, 0, 0, '{}')
                """,
                (synth_key, user.display_name),
            )
            await db.execute(
                """
                INSERT INTO discord_accounts (discord_id, discord_name, steam32, dm_friends_notify, hide_in_public)
                VALUES (?, ?, ?, 0, 0)
                """,
                (user.id, user.display_name, synth_key),
            )
            s32_key, dm_opt, hide_opt = synth_key, 0, 0
        else:
            s32_key, dm_opt, hide_opt = int(row[0] or -user.id), int(row[1] or 0), int(row[2] or 0)
            await db.execute(
                "UPDATE discord_accounts SET discord_name = ? WHERE discord_id = ?",
                (user.display_name, user.id),
            )
            await db.execute(
                """
                INSERT OR IGNORE INTO players (steam32, steam64, persona_name, max_diff, wins, matches, deaths, progress_by_diff)
                VALUES (?, 0, ?, 1, 0, 0, 0, '{}')
                """,
                (s32_key, user.display_name),
            )

        if guild_id:
            await db.execute(
                "INSERT OR IGNORE INTO guild_members (guild_id, discord_id) VALUES (?, ?)",
                (guild_id, user.id),
            )
        await db.commit()

    return s32_key, user.display_name, dm_opt, hide_opt, 1 if s32_key > 0 else 0


async def get_player_record(steam32_key: int) -> tuple[int, str, int, int, int, int, str]:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT steam32, persona_name, max_diff, wins, matches, deaths, progress_by_diff FROM players WHERE steam32 = ?",
            (steam32_key,),
        )
        row = await cur.fetchone()
    if not row:
        return (steam32_key, "Игрок", 1, 0, 0, 0, "{}")
    return (
        int(row[0]),
        row[1] or f"Игрок #{row[0]}",
        max(1, min(5, int(row[2] or 1))),
        int(row[3] or 0),
        int(row[4] or 0),
        int(row[5] or 0),
        row[6] or "{}",
    )


async def get_user_friends_records(owner_discord_id: int) -> list[tuple[int, str, int, int, int, int, str]]:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            """
            SELECT p.steam32,
                   CASE WHEN uf.custom_name != '' THEN uf.custom_name
                        WHEN da.discord_name IS NOT NULL AND da.discord_name != '' THEN da.discord_name
                        WHEN p.persona_name != '' THEN p.persona_name
                        ELSE 'Игрок #' || p.steam32 END AS disp_name,
                   p.max_diff, p.wins, p.matches, p.deaths, p.progress_by_diff
            FROM user_friends uf
            JOIN players p ON p.steam32 = uf.friend_steam32
            LEFT JOIN discord_accounts da ON da.steam32 = p.steam32
            WHERE uf.owner_discord_id = ?
            ORDER BY p.max_diff DESC, p.wins DESC
            """,
            (owner_discord_id,),
        )
        rows = await cur.fetchall()
    return [
        (int(r[0]), r[1], max(1, min(5, int(r[2] or 1))), int(r[3] or 0), int(r[4] or 0), int(r[5] or 0), r[6] or "{}")
        for r in rows
    ]


async def get_guild_leaderboard_rows(guild_id: int) -> list[tuple[int, str, int, int, int, int, str]]:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            """
            SELECT p.steam32,
                   CASE WHEN da.discord_name != '' THEN da.discord_name ELSE p.persona_name END AS disp_name,
                   p.max_diff, p.wins, p.matches, p.deaths, p.progress_by_diff
            FROM guild_members gm
            JOIN discord_accounts da ON da.discord_id = gm.discord_id
            JOIN players p ON p.steam32 = da.steam32
            WHERE gm.guild_id = ?
            """,
            (guild_id,),
        )
        rows = await cur.fetchall()
    return [
        (int(r[0]), r[1] or "Игрок", max(1, min(5, int(r[2] or 1))), int(r[3] or 0), int(r[4] or 0), int(r[5] or 0), r[6] or "{}")
        for r in rows
    ]


# ==============================================================================
# STEAM & OPENDOTA API
# ==============================================================================
async def resolve_steam_ids(raw_input: str) -> tuple[int, int] | None:
    raw = raw_input.strip()

    m64 = re.search(r"(7656119\d{10})", raw)
    if m64:
        s64 = int(m64.group(1))
        return s64, steam64_to_32(s64)

    m_url32 = re.search(r"(?:players|profiles)/(\d{5,11})", raw)
    if m_url32:
        s32 = int(m_url32.group(1))
        return steam32_to_64(s32), s32

    if raw.isdigit() and 5 <= len(raw) <= 11:
        s32 = int(raw)
        return steam32_to_64(s32), s32

    m_vanity = re.search(r"steamcommunity\.com/id/([^/\s?#]+)", raw)
    query = m_vanity.group(1) if m_vanity else raw
    if query:
        encoded_q = quote(query, safe="")
        timeout = aiohttp.ClientTimeout(total=8)
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(od_url(f"search?q={encoded_q}")) as resp:
                    if resp.status == 200:
                        results = await resp.json()
                        if results and isinstance(results, list):
                            s32 = int(results[0]["account_id"])
                            return steam32_to_64(s32), s32
        except Exception:
            pass

    return None


async def fetch_steam_friends(steam64: int) -> tuple[list[int], str | None]:
    if not steam64 or steam64 <= STEAM_OFFSET:
        return [], "Не указан корректный SteamID64."

    timeout = aiohttp.ClientTimeout(total=12)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
    }

    async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
        if STEAM_API_KEY:
            api_url = (
                f"https://api.steampowered.com/ISteamUser/GetFriendList/v0001/"
                f"?key={STEAM_API_KEY}&steamid={steam64}&relationship=friend"
            )
            try:
                async with session.get(api_url) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        friends = (data.get("friendslist") or {}).get("friends") or []
                        ids = [int(f["steamid"]) for f in friends if str(f.get("steamid", "")).isdigit()]
                        return ids, None
                    elif resp.status == 401:
                        return [], "Список друзей в Steam скрыт настройками приватности."
            except Exception:
                pass

        friends_url = f"https://steamcommunity.com/profiles/{steam64}/friends/"
        try:
            async with session.get(friends_url, allow_redirects=True) as resp:
                if resp.status != 200:
                    return [], f"Steam вернул статус {resp.status} при чтении списка друзей."
                page_html = await resp.text()
        except Exception as e:
            return [], f"Не удалось подключиться к Steam: {e}"

    raw_ids = re.findall(r'data-steamid="(7656119\d{10})"', page_html)
    seen: set[int] = set()
    friends_ids: list[int] = []
    for sid_str in raw_ids:
        sid = int(sid_str)
        if sid != steam64 and sid not in seen:
            seen.add(sid)
            friends_ids.append(sid)

    if not friends_ids:
        lower_html = page_html.lower()
        if (
            "profile_private_info" in lower_html
            or "friend list is private" in lower_html
            or "список друзей этого пользователя скрыт" in lower_html
            or "этот профиль скрыт" in lower_html
        ):
            return [], "Список друзей в Steam скрыт. Открой его в настройках приватности Steam («Мои друзья» -> «Открытый»)."
        return [], "В Steam не найдено открытых друзей (проверь, что «Мои друзья» открыты в приватности Steam)."

    return friends_ids, None


async def fetch_steam_persona_fallback(session: aiohttp.ClientSession, steam64: int) -> str | None:
    try:
        async with session.get(f"https://steamcommunity.com/profiles/{steam64}/") as resp:
            if resp.status == 200:
                text = await resp.text()
                m = re.search(r'<span class="actual_persona_name">([^<]+)</span>', text)
                if m:
                    return html_lib.unescape(m.group(1)).strip()
    except Exception:
        pass
    return None


async def fetch_opendota_profile_and_matches(
    steam32: int,
    session: aiohttp.ClientSession | None = None,
    fetch_profile: bool = True,
    limit: int = 100,
    lightweight: bool = False,
) -> dict:
    result = {
        "persona_name": None,
        "found_matches": 0,
        "wins": 0,
        "deaths": 0,
        "latest_match_id": 0,
        "latest_start_time": 0,
        "public_visible": False,
        "rate_limited": False,
        "had_error": False,
        "event_matches": [],
        "won_hero_names": set(),
    }

    own_session = session is None
    if own_session:
        session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12))

    try:
        seen_matches: dict[int, dict] = {}

        # Основной запрос matches?significant=0 уже включает недавние ивент-матчи (1 запрос вместо 2!)
        try:
            async with session.get(od_url(f"players/{steam32}/matches?significant=0&limit={limit}")) as s_resp:
                if s_resp.status == 429:
                    result["rate_limited"] = True
                    return result
                if s_resp.status == 200:
                    s_matches = await s_resp.json()
                    if isinstance(s_matches, list) and len(s_matches) > 0:
                        result["public_visible"] = True
                        for m in s_matches:
                            mid = m.get("match_id")
                            if mid:
                                seen_matches[int(mid)] = m
                else:
                    result["had_error"] = True
        except Exception:
            result["had_error"] = True

        # Дополнительный recentMatches делаем только при глубокой проверке (не в массовом скане друзей)
        if not lightweight:
            try:
                async with session.get(od_url(f"players/{steam32}/recentMatches")) as m_resp:
                    if m_resp.status == 429:
                        result["rate_limited"] = True
                        return result
                    if m_resp.status == 200:
                        matches = await m_resp.json()
                        if isinstance(matches, list) and len(matches) > 0:
                            result["public_visible"] = True
                            for m in matches:
                                mid = m.get("match_id")
                                if mid and int(mid) not in seen_matches:
                                    seen_matches[int(mid)] = m
            except Exception:
                pass

        avail_names_set = set(COURIER_HEROES)
        event_list = []

        for mid, m in sorted(seen_matches.items(), key=lambda kv: kv[0], reverse=True):
            st_ts = int(m.get("start_time") or 0)
            if st_ts > result["latest_start_time"]:
                result["latest_start_time"] = st_ts

            if m.get("game_mode") not in (15, 19):
                continue
            won = (m.get("player_slot", 0) < 128) == bool(m.get("radiant_win"))
            hid = int(m.get("hero_id") or 0)
            deaths = int(m.get("deaths") or 0)
            kills = int(m.get("kills") or 0)
            assists = int(m.get("assists") or 0)
            duration = int(m.get("duration") or 0)

            result["found_matches"] += 1
            if won:
                result["wins"] += 1
                hinfo = get_hero_info_by_id(hid)
                if hinfo["name"] in avail_names_set:
                    result["won_hero_names"].add(hinfo["name"])
            result["deaths"] += deaths
            if mid > result["latest_match_id"]:
                result["latest_match_id"] = mid

            event_list.append({
                "match_id": mid,
                "steam32": steam32,
                "hero_id": hid,
                "won": 1 if won else 0,
                "kills": kills,
                "deaths": deaths,
                "assists": assists,
                "duration": duration,
                "start_time": st_ts,
            })

        result["event_matches"] = event_list

        if fetch_profile or result["found_matches"] > 0:
            try:
                async with session.get(od_url(f"players/{steam32}")) as p_resp:
                    if p_resp.status == 200:
                        pdata = await p_resp.json()
                        profile = pdata.get("profile") or {}
                        result["persona_name"] = profile.get("personaname")
            except Exception:
                pass

            if not result["persona_name"]:
                result["persona_name"] = await fetch_steam_persona_fallback(
                    session, steam32_to_64(steam32)
                )
    finally:
        if own_session:
            await session.close()

    return result


async def fetch_and_store_full_match_details(
    match_id: int,
    session: aiohttp.ClientSession | None = None,
) -> dict[int, dict]:
    await ensure_constants()
    if not match_id or match_id <= 0:
        return {}

    cached_players: dict[int, dict] = {}
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            """
            SELECT account_id, hero_id, won, kills, deaths, assists, last_hits,
                   hero_damage, hero_healing, gpm, xpm, net_worth, level,
                   duration, items_json, neutral_item
            FROM event_match_players WHERE match_id = ?
            """,
            (match_id,),
        )
        for r in await cur.fetchall():
            acc_id = int(r[0])
            cached_players[acc_id] = {
                "match_id": match_id,
                "account_id": acc_id,
                "hero_id": r[1],
                "won": bool(r[2]),
                "kills": r[3],
                "deaths": r[4],
                "assists": r[5],
                "last_hits": r[6],
                "hero_damage": r[7],
                "hero_healing": r[8],
                "gpm": r[9],
                "xpm": r[10],
                "net_worth": r[11],
                "level": r[12],
                "duration": r[13],
                "item_ids": json.loads(r[14]) if r[14] else [],
                "neutral_item": r[15] or 0,
            }
    if cached_players:
        return cached_players

    own_session = session is None
    if own_session:
        session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12))

    data = None
    try:
        async with session.get(od_url(f"matches/{match_id}")) as resp:
            if resp.status == 200:
                data = await resp.json()
    except Exception:
        data = None
    finally:
        if own_session:
            await session.close()

    if not isinstance(data, dict) or not data.get("players"):
        return {}

    duration = int(data.get("duration") or 0)
    radiant_win = bool(data.get("radiant_win"))
    parsed_map: dict[int, dict] = {}

    async with aiosqlite.connect(DB_PATH) as db:
        for p in data.get("players", []):
            if not isinstance(p, dict):
                continue
            hid = int(p.get("hero_id") or 0)
            if hid <= 0:
                continue
            acc_id = int(p.get("account_id") or 0)
            won = (int(p.get("player_slot") or 0) < 128) == radiant_win
            kills = int(p.get("kills") or 0)
            deaths = int(p.get("deaths") or 0)
            assists = int(p.get("assists") or 0)
            last_hits = int(p.get("last_hits") or 0)
            hero_dmg = int(p.get("hero_damage") or 0)
            if hero_dmg <= 0 and isinstance(p.get("damage"), dict):
                hero_dmg = sum(int(v) for v in p["damage"].values() if isinstance(v, (int, float)))
            hero_heal = int(p.get("hero_healing") or 0)
            gpm = int(p.get("gold_per_min") or 0)
            xpm = int(p.get("xp_per_min") or 0)
            net_worth = int(p.get("net_worth") or p.get("total_gold") or 0)
            level = int(p.get("level") or 0)

            item_ids = [int(p.get(f"item_{i}") or 0) for i in range(6)]
            neutral_id = int(p.get("item_neutral") or 0)

            await db.execute(
                """
                INSERT OR REPLACE INTO event_match_players (
                    match_id, account_id, hero_id, won, kills, deaths, assists,
                    last_hits, hero_damage, hero_healing, gpm, xpm, net_worth,
                    level, duration, items_json, neutral_item
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    match_id, acc_id, hid, 1 if won else 0, kills, deaths, assists,
                    last_hits, hero_dmg, hero_heal, gpm, xpm, net_worth,
                    level, duration, json.dumps([x for x in item_ids if x > 0]), neutral_id,
                ),
            )
            if acc_id > 0:
                parsed_map[acc_id] = {
                    "match_id": match_id,
                    "account_id": acc_id,
                    "hero_id": hid,
                    "won": won,
                    "kills": kills,
                    "deaths": deaths,
                    "assists": assists,
                    "last_hits": last_hits,
                    "hero_damage": hero_dmg,
                    "hero_healing": hero_heal,
                    "gpm": gpm,
                    "xpm": xpm,
                    "net_worth": net_worth,
                    "level": level,
                    "duration": duration,
                    "item_ids": item_ids,
                    "neutral_item": neutral_id,
                }
        await db.commit()

    return parsed_map


def _build_match_card_payload(player_name: str, difficulty: int, p_stats: dict) -> dict:
    hid = int(p_stats.get("hero_id") or 0)
    hinfo = get_hero_info_by_id(hid)

    item_slugs: list[str | None] = []
    for iid in (p_stats.get("item_ids") or [])[:6]:
        if iid and iid > 0:
            iinfo = get_item_info_by_id(iid)
            item_slugs.append(iinfo["slug"] if iinfo else None)
        else:
            item_slugs.append(None)

    n_id = int(p_stats.get("neutral_item") or 0)
    n_info = get_item_info_by_id(n_id) if n_id > 0 else None

    return {
        "player_name": player_name,
        "hero_name": hinfo["name"],
        "hero_slug": hinfo["slug"],
        "won": bool(p_stats.get("won")),
        "difficulty": difficulty,
        "level": int(p_stats.get("level") or 0),
        "kills": int(p_stats.get("kills") or 0),
        "deaths": int(p_stats.get("deaths") or 0),
        "assists": int(p_stats.get("assists") or 0),
        "last_hits": int(p_stats.get("last_hits") or 0),
        "hero_damage": int(p_stats.get("hero_damage") or 0),
        "hero_healing": int(p_stats.get("hero_healing") or 0),
        "gpm": int(p_stats.get("gpm") or 0),
        "xpm": int(p_stats.get("xpm") or 0),
        "net_worth": int(p_stats.get("net_worth") or 0),
        "duration": int(p_stats.get("duration") or 0),
        "match_id": int(p_stats.get("match_id") or 0),
        "item_slugs": item_slugs,
        "neutral_slug": n_info["slug"] if n_info else None,
    }


def matches_public_filter(public_filter: str, won: bool, difficulty: int, hero_damage: int) -> bool:
    if public_filter == "all":
        return True
    if public_filter == "wins":
        return bool(won)
    if public_filter == "high_diff":
        return int(difficulty or 1) >= 4
    if public_filter == "rare_dmg":
        return int(hero_damage or 0) >= 400_001
    if public_filter == "epic_dmg":
        return int(hero_damage or 0) >= 800_001
    return True


async def _save_event_matches_to_db(db: aiosqlite.Connection, matches_list: list[dict]) -> None:
    for m in matches_list:
        await db.execute(
            """
            INSERT OR REPLACE INTO event_matches
            (match_id, steam32, hero_id, won, kills, deaths, assists, duration, start_time)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                m["match_id"], m["steam32"], m["hero_id"], m["won"],
                m["kills"], m["deaths"], m["assists"], m["duration"], m["start_time"],
            ),
        )


async def propagate_shared_match_difficulties(db_path: str | None = None) -> int:
    db_path = db_path or DB_PATH
    """Синхронизирует max_diff между всеми игроками, выигравшими общие ивент-матчи."""
    updated_count = 0
    async with aiosqlite.connect(db_path) as db:
        cur_u = await db.execute("SELECT steam32, max_diff FROM players WHERE steam32 > 0")
        diff_map = {int(s32): int(md or 1) for s32, md in await cur_u.fetchall()}

        cur_m = await db.execute("SELECT match_id, steam32 FROM event_matches WHERE won = 1")
        by_match: dict[int, list[int]] = {}
        for mid, s32 in await cur_m.fetchall():
            by_match.setdefault(int(mid), []).append(int(s32))

        changed = True
        while changed:
            changed = False
            for mid, players in by_match.items():
                valid_p = [p for p in players if p in diff_map]
                if len(valid_p) < 2:
                    continue
                top_diff = max(diff_map[p] for p in valid_p)
                for p in valid_p:
                    if diff_map[p] < top_diff:
                        diff_map[p] = top_diff
                        changed = True

        cur_u2 = await db.execute("SELECT steam32, max_diff FROM players WHERE steam32 > 0")
        for s32, old_d in await cur_u2.fetchall():
            new_d = diff_map.get(int(s32), int(old_d or 1))
            if new_d > int(old_d or 1):
                await db.execute("UPDATE players SET max_diff = ? WHERE steam32 = ?", (new_d, int(s32)))
                updated_count += 1
        await db.commit()

    return updated_count


async def parse_recent_event_matches_sample(max_matches: int = 10) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            """
            SELECT DISTINCT em.match_id
            FROM event_matches em
            LEFT JOIN event_match_players emp ON emp.match_id = em.match_id
            WHERE emp.match_id IS NULL
            ORDER BY em.match_id DESC
            LIMIT ?
            """,
            (max_matches,),
        )
        mids = [int(r[0]) for r in await cur.fetchall()]

    if not mids:
        return 0

    parsed = 0
    timeout = aiohttp.ClientTimeout(total=12)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for mid in mids:
            res = await fetch_and_store_full_match_details(mid, session=session)
            if res:
                parsed += 1
            await asyncio.sleep(0.35)
    return parsed


async def upsert_steam_player(
    db: aiosqlite.Connection,
    steam32: int,
    steam64: int,
    sync_data: dict,
    fallback_name: str = "",
) -> int:
    cur = await db.execute(
        "SELECT max_diff, progress_by_diff, persona_name FROM players WHERE steam32 = ?",
        (steam32,),
    )
    row = await cur.fetchone()
    now_ts = int(time.time())
    active_ts = max(int(sync_data.get("latest_start_time") or 0), now_ts if sync_data["found_matches"] > 0 else 0)
    pname = sync_data["persona_name"] or fallback_name or (row[2] if row else "") or f"Игрок #{steam32}"

    if row:
        curr_diff = max(1, min(5, int(row[0] or 1)))
        merged_prog = merge_heroes_for_diff(row[1], curr_diff, sync_data["won_hero_names"])
        await db.execute(
            """
            UPDATE players SET
                steam64 = MAX(steam64, ?),
                persona_name = CASE WHEN ? != '' THEN ? ELSE persona_name END,
                wins = MAX(wins, ?),
                matches = MAX(matches, ?),
                deaths = MAX(deaths, ?),
                last_match_id = MAX(last_match_id, ?),
                last_active_ts = MAX(last_active_ts, ?),
                last_polled_ts = ?,
                progress_by_diff = ?
            WHERE steam32 = ?
            """,
            (
                steam64, pname, pname, sync_data["wins"], sync_data["found_matches"],
                sync_data["deaths"], sync_data["latest_match_id"], active_ts, now_ts, merged_prog, steam32,
            ),
        )
        return curr_diff
    else:
        init_prog = merge_heroes_for_diff("{}", 1, sync_data["won_hero_names"])
        await db.execute(
            """
            INSERT INTO players (
                steam32, steam64, persona_name, max_diff, wins, matches, deaths,
                last_match_id, last_active_ts, last_polled_ts, progress_by_diff
            ) VALUES (?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                steam32, steam64, pname, sync_data["wins"], sync_data["found_matches"],
                sync_data["deaths"], sync_data["latest_match_id"], active_ts, now_ts, init_prog,
            ),
        )
        return 1


async def sync_steam_friends_for_owner(
    owner_discord_id: int,
    owner_steam64: int,
    is_background: bool = False,
) -> tuple[list[str], str | None]:
    """
    Безопасно синхронизирует друзей из Steam:
    1) Проверяет уже известных друзей в первую очередь, а остальных — плавно с паузой (без удара в 429).
    2) Использует 1 лёгкий запрос на друга вместо 2.
    3) НИКОГДА не удаляет друзей из-за 429, таймаутов или временно скрытой истории OpenDota!
       Удаляет авто-связь (is_manual = 0) только если человек реально исчез из списка друзей Steam.
    """
    await ensure_constants()
    friend_steam64_list, err = await fetch_steam_friends(owner_steam64)
    if err:
        return [], err

    all_steam_friends_32 = {steam64_to_32(f64) for f64 in friend_steam64_list}

    # Загружаем уже известных друзей этого пользователя, чтобы проверять их в первую очередь
    async with aiosqlite.connect(DB_PATH) as db:
        cur_known = await db.execute(
            "SELECT friend_steam32 FROM user_friends WHERE owner_discord_id = ?",
            (owner_discord_id,),
        )
        known_friends_32 = {int(r[0]) for r in await cur_known.fetchall()}

    # Приоритетная сортировка: сначала уже известные друзья из режима, затем остальные друзья Steam
    known_targets = [f64 for f64 in friend_steam64_list if steam64_to_32(f64) in known_friends_32]
    unknown_targets = [f64 for f64 in friend_steam64_list if steam64_to_32(f64) not in known_friends_32]

    # В фоне не сжигаем весь бесплатный лимит OpenDota (60 req/min)
    if is_background:
        unknown_cap = 10 if not OPENDOTA_API_KEY else 40
    else:
        unknown_cap = 35 if not OPENDOTA_API_KEY else 100

    targets = known_targets + unknown_targets[:unknown_cap]
    pace_sec = 0.25 if OPENDOTA_API_KEY else 1.05

    results = []
    hit_rate_limit = False
    timeout = aiohttp.ClientTimeout(total=14)

    async with aiohttp.ClientSession(timeout=timeout) as session:
        for idx, f64 in enumerate(targets):
            f32 = steam64_to_32(f64)
            info = await fetch_opendota_profile_and_matches(
                f32, session=session, fetch_profile=False, limit=100, lightweight=True
            )
            if info.get("rate_limited"):
                hit_rate_limit = True
                break
            results.append((f64, f32, info))
            if idx < len(targets) - 1:
                await asyncio.sleep(pace_sec)

    added_or_updated: list[str] = []

    async with aiosqlite.connect(DB_PATH) as db:
        for f64, f32, info in results:
            if info.get("rate_limited") or info.get("had_error") or info["found_matches"] <= 0:
                continue

            name = info["persona_name"] or f"Друг #{f32}"
            await upsert_steam_player(db, f32, f64, info, fallback_name=name)
            await _save_event_matches_to_db(db, info["event_matches"])

            await db.execute(
                """
                INSERT INTO user_friends (owner_discord_id, friend_steam32, custom_name, is_manual)
                VALUES (?, ?, '', 0)
                ON CONFLICT(owner_discord_id, friend_steam32) DO NOTHING
                """,
                (owner_discord_id, f32),
            )
            added_or_updated.append(f"**{name}** ({info['found_matches']} игр)")

        # Удаляем авто-друга ТОЛЬКО если он реально исчез из списка друзей Steam (и список Steam не пустой)!
        # Ошибки OpenDota, 429 и нулевые ответы НИКОГДА не стирают сохранённых друзей.
        if all_steam_friends_32:
            cur_auto = await db.execute(
                "SELECT friend_steam32 FROM user_friends WHERE owner_discord_id = ? AND is_manual = 0",
                (owner_discord_id,),
            )
            for (f_s32,) in await cur_auto.fetchall():
                if int(f_s32) not in all_steam_friends_32:
                    await db.execute(
                        "DELETE FROM user_friends WHERE owner_discord_id = ? AND friend_steam32 = ? AND is_manual = 0",
                        (owner_discord_id, int(f_s32)),
                    )

        await db.commit()

    await propagate_shared_match_difficulties()
    if not hit_rate_limit:
        asyncio.create_task(parse_recent_event_matches_sample(max_matches=6))

    if hit_rate_limit and not added_or_updated:
        return [], (
            "OpenDota временно ограничил число запросов (`429 Too Many Requests`). "
            "Твой текущий список друзей сохранён без изменений — попробуй нажать обновление через 1–2 минуты."
        )

    return added_or_updated, None


# ==============================================================================
# МОДАЛЬНЫЕ ОКНА: ПРИВЯЗКА STEAM, ДОБАВЛЕНИЕ ДРУГА, ЗАПИСЬ ЗАБЕГА
# ==============================================================================
class LinkSteamModal(discord.ui.Modal, title="Привязка твоего аккаунта Steam"):
    steam_input = discord.ui.TextInput(
        label="Вставь Friend ID из Dota 2, SteamID64 или ссылку",
        placeholder="Например: 123456789 или 76561198012345678 или ссылка на профиль",
        required=True,
        max_length=120,
    )

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        await ensure_constants()
        old_key, _, _, _, _ = await ensure_discord_account(interaction.user, interaction.guild_id)

        resolved = await resolve_steam_ids(self.steam_input.value)
        if not resolved:
            await interaction.followup.send(
                "❌ Не удалось распознать ID. Вставь **Friend ID** из профиля Dota 2 (например `145829301`), "
                "17-значный **SteamID64** или ссылку `steamcommunity.com/profiles/...`.",
                ephemeral=True,
            )
            return

        steam64, steam32 = resolved
        sync_data = await fetch_opendota_profile_and_matches(steam32, fetch_profile=True, limit=100)

        async with aiosqlite.connect(DB_PATH) as db:
            old_synth_row = None
            if old_key < 0:
                cur_s = await db.execute(
                    "SELECT max_diff, wins, matches, deaths, progress_by_diff FROM players WHERE steam32 = ?",
                    (old_key,),
                )
                old_synth_row = await cur_s.fetchone()

            await upsert_steam_player(db, steam32, steam64, sync_data, fallback_name=interaction.user.display_name)
            if old_synth_row:
                cur_new = await db.execute(
                    "SELECT max_diff, wins, matches, deaths, progress_by_diff FROM players WHERE steam32 = ?",
                    (steam32,),
                )
                nr = await cur_new.fetchone()
                merged_diff = max(int(old_synth_row[0] or 1), int(nr[0] or 1))
                merged_prog = merge_progress_maps(old_synth_row[4], nr[4])
                await db.execute(
                    """
                    UPDATE players SET
                        max_diff = ?,
                        wins = MAX(wins, ?),
                        matches = MAX(matches, ?),
                        deaths = MAX(deaths, ?),
                        progress_by_diff = ?
                    WHERE steam32 = ?
                    """,
                    (merged_diff, old_synth_row[1], old_synth_row[2], old_synth_row[3], merged_prog, steam32),
                )
                await db.execute("DELETE FROM players WHERE steam32 = ?", (old_key,))

            await db.execute(
                "UPDATE discord_accounts SET steam32 = ?, discord_name = ? WHERE discord_id = ?",
                (steam32, interaction.user.display_name, interaction.user.id),
            )
            await db.execute(
                "DELETE FROM user_friends WHERE owner_discord_id = ? AND friend_steam32 = ?",
                (interaction.user.id, steam32),
            )
            await _save_event_matches_to_db(db, sync_data["event_matches"])
            await db.commit()

        friends_found, friends_err = await sync_steam_friends_for_owner(interaction.user.id, steam64)
        dota_nick = f" ({sync_data['persona_name']})" if sync_data["persona_name"] else ""

        if friends_err:
            friends_note = f"\n👥 Друзья Steam: ⚠️ {friends_err}"
        elif friends_found:
            friends_note = (
                f"\n👥 Подтянуто твоих друзей из Steam, игравших в режим: **{len(friends_found)}** "
                f"({', '.join(friends_found[:5])}{'...' if len(friends_found) > 5 else ''})"
            )
        else:
            friends_note = (
                "\n👥 Среди открытых друзей в Steam пока не найдено публичных матчей режима "
                "(можно добавить друга вручную кнопкой **«➕ Добавить друга»**)."
            )

        note = (
            f"Найдено твоих матчей режима: **{sync_data['found_matches']}**."
            if sync_data["found_matches"] > 0
            else "⚠️ В OpenDota пока не видно твоих матчей режима (проверь «Общедоступную историю матчей» в Dota 2 или записывай забеги вручную)."
        )

        await interaction.followup.send(
            f"✅ Аккаунт привязан{dota_nick}!\n"
            f"**Friend ID:** `{steam32}` • **SteamID64:** `{steam64}`\n{note}{friends_note}",
            ephemeral=True,
        )


class AddFriendModal(discord.ui.Modal, title="Добавить друга в свой список"):
    friend_name = discord.ui.TextInput(
        label="Ник друга (необязательно — подтянем из Steam)",
        placeholder="Например: Дима / Nagibator2000",
        required=False,
        max_length=40,
    )
    friend_steam = discord.ui.TextInput(
        label="Friend ID из Dota 2, SteamID64 или ссылка",
        placeholder="Например: 123456789 или https://steamcommunity.com/profiles/76561198...",
        required=True,
        max_length=120,
    )

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        await ensure_constants()
        my_s32, _, _, _, _ = await ensure_discord_account(interaction.user, interaction.guild_id)

        resolved = await resolve_steam_ids(self.friend_steam.value)
        if not resolved:
            await interaction.followup.send(
                "❌ Не удалось распознать ID друга. Вставь его **Friend ID** из Dota 2, **SteamID64** или ссылку.",
                ephemeral=True,
            )
            return

        steam64, steam32 = resolved
        if steam32 == my_s32:
            await interaction.followup.send("ℹ️ Это твой собственный аккаунт — его не нужно добавлять в друзья.", ephemeral=True)
            return

        sync_data = await fetch_opendota_profile_and_matches(steam32, fetch_profile=True, limit=100)
        custom_nm = self.friend_name.value.strip()
        disp_name = custom_nm or sync_data["persona_name"] or f"Игрок #{steam32}"

        async with aiosqlite.connect(DB_PATH) as db:
            await upsert_steam_player(db, steam32, steam64, sync_data, fallback_name=disp_name)
            await _save_event_matches_to_db(db, sync_data["event_matches"])
            await db.execute(
                """
                INSERT INTO user_friends (owner_discord_id, friend_steam32, custom_name, is_manual)
                VALUES (?, ?, ?, 1)
                ON CONFLICT(owner_discord_id, friend_steam32) DO UPDATE SET
                    custom_name = CASE WHEN excluded.custom_name != '' THEN excluded.custom_name ELSE user_friends.custom_name END,
                    is_manual = 1
                """,
                (interaction.user.id, steam32, custom_nm),
            )
            await db.commit()

        await propagate_shared_match_difficulties()

        await interaction.followup.send(
            f"✅ Друг **{disp_name}** (`ID: {steam32}`) добавлен в **твой личный список друзей**!\n"
            f"Найдено матчей режима: **{sync_data['found_matches']}**.",
            ephemeral=True,
        )


class LogRunModal(discord.ui.Modal, title="Записать результат забега"):
    outcome_input = discord.ui.TextInput(
        label="Результат: 1 (Победа) или 0 (Поражение)",
        placeholder="1",
        default="1",
        required=True,
        max_length=10,
    )
    diff_input = discord.ui.TextInput(
        label="Сложность (1-Клоун..3-Арлекин..5-Король)",
        placeholder="3",
        default="3",
        required=True,
        max_length=2,
    )
    deaths_input = discord.ui.TextInput(
        label="Сколько раз умер за забег?",
        placeholder="2",
        default="0",
        required=True,
        max_length=4,
    )
    hero_input = discord.ui.TextInput(
        label="Герой (необязательно, например Largo / Axe)",
        placeholder="Largo",
        required=False,
        max_length=32,
    )
    damage_input = discord.ui.TextInput(
        label="Нанесённый урон (необязательно, напр. 1250000)",
        placeholder="1250000",
        required=False,
        max_length=15,
    )

    async def on_submit(self, interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True)
        player_key, _, _, _, _ = await ensure_discord_account(interaction.user, interaction.guild_id)

        raw_out = self.outcome_input.value.strip().lower()
        won = 1 if raw_out in ("1", "да", "победа", "win", "w", "+") else 0

        try:
            diff = max(1, min(5, int(self.diff_input.value.strip())))
        except ValueError:
            diff = 1

        try:
            deaths = max(0, int(self.deaths_input.value.strip()))
        except ValueError:
            deaths = 0

        raw_dmg = re.sub(r"[^\d]", "", self.damage_input.value or "")
        damage = int(raw_dmg) if raw_dmg else 0

        raw_hero = (self.hero_input.value or "").strip().lower()
        matched_hero_name = "Largo"
        matched_hero_slug = "largo"
        for k, h in HERO_BUILDS.items():
            if raw_hero and (raw_hero == k or raw_hero == h["name"].lower() or raw_hero in h["name"].lower()):
                matched_hero_name = h["name"]
                matched_hero_slug = h.get("dota_slug", k)
                break

        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "SELECT max_diff, progress_by_diff FROM players WHERE steam32 = ?", (player_key,)
            )
            row = await cur.fetchone()
            old_diff = int(row[0] or 1) if row else 1
            old_prog = row[1] if row else "{}"

            new_max_diff = max(old_diff, diff) if won else old_diff
            new_prog = (
                merge_heroes_for_diff(old_prog, diff, {matched_hero_name})
                if (won and raw_hero and matched_hero_name in COURIER_HEROES)
                else old_prog
            )
            await db.execute(
                """
                UPDATE players SET
                    max_diff = ?,
                    wins = wins + ?,
                    matches = matches + 1,
                    deaths = deaths + ?,
                    last_active_ts = ?,
                    progress_by_diff = ?
                WHERE steam32 = ?
                """,
                (new_max_diff, won, deaths, int(time.time()), new_prog, player_key),
            )
            await db.commit()

        await propagate_shared_match_difficulties()

        if damage > 0 or raw_hero:
            rarity = get_damage_rarity(damage)
            png_bytes = await render_match_report_card({
                "player_name": interaction.user.display_name,
                "hero_name": matched_hero_name,
                "hero_slug": matched_hero_slug,
                "won": bool(won),
                "difficulty": diff,
                "deaths": deaths,
                "hero_damage": damage,
            })
            file = discord.File(io.BytesIO(png_bytes), filename="manual_match.png")
            title_prefix = f"🔥 {rarity['title']}! " if rarity["stars"] >= 3 else ""
            embed = discord.Embed(
                title=f"{title_prefix}Забег записан — {'Победа! 🎉' if won else 'Поражение 💀'}",
                color=discord.Color.from_rgb(*rarity["accent"]) if rarity["stars"] >= 2 else (discord.Color.green() if won else discord.Color.red()),
            )
            embed.set_image(url="attachment://manual_match.png")
            await interaction.followup.send(embed=embed, file=file, ephemeral=True)
        else:
            diff_label = DIFFICULTIES.get(diff, "Клоун")
            status_text = "Победа! 🎉" if won else "Поражение 💀"
            await interaction.followup.send(
                f"✅ Забег записан: **{status_text}** • Сложность: `{diff_label}` • Смертей: **{deaths}**",
                ephemeral=True,
            )


# ==============================================================================
# ИНТЕРФЕЙС: ВИЗУАЛЬНАЯ МЕТА, БИЛДЫ И ПЕРСОНАЛЬНЫЙ ТИР-ЛИСТ СУВЕНИРОВ
# ==============================================================================
class AvailableHeroSelect(discord.ui.Select):
    def __init__(self, current_key: str):
        options = []
        for key in AVAILABLE_HERO_KEYS:
            h = HERO_BUILDS[key]
            u_tag = "FREE" if h.get("unlock") == "free" else "100 Cogs"
            label = f"{h['name']} ({h['tier']} • {u_tag})"
            emoji = "🆓" if h.get("unlock") == "free" else ("⭐" if "S" in h["tier"] else None)
            options.append(
                discord.SelectOption(
                    label=label[:100],
                    value=key,
                    description=h["role"][:95],
                    default=(key == current_key),
                    emoji=emoji,
                )
            )
        super().__init__(placeholder="Выбери доступного героя (20 героев)...", options=options, row=0)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        view: BuildsView = self.view
        view.hero_key = self.values[0]
        view.show_roster = False
        view._sync_selects_and_buttons()
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


class HiddenHeroSelect(discord.ui.Select):
    def __init__(self, current_key: str):
        options = []
        for key in HIDDEN_HERO_KEYS:
            h = HERO_BUILDS[key]
            options.append(
                discord.SelectOption(
                    label=f"🔒 [Глава 2] {h['name']}"[:100],
                    value=key,
                    description=h["role"][:95],
                    default=(key == current_key),
                    emoji="🔒",
                )
            )
        super().__init__(placeholder="🔒 Герои 2-й главы — ещё не доступны (9)...", options=options, row=1)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        view: BuildsView = self.view
        view.hero_key = self.values[0]
        view.show_roster = False
        view._sync_selects_and_buttons()
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


class BuildsView(discord.ui.View):
    def __init__(
        self,
        hero_key: str = "largo",
        mode: str = "meta_build",
        show_roster: bool = False,
        show_souvenirs: bool = False,
    ):
        super().__init__(timeout=300)
        self.hero_key = hero_key
        self.mode = mode
        self.show_roster = show_roster
        self.show_souvenirs = show_souvenirs
        self.avail_select = AvailableHeroSelect(hero_key)
        self.hidden_select = HiddenHeroSelect(hero_key)
        self.add_item(self.avail_select)
        self.add_item(self.hidden_select)
        self._sync_selects_and_buttons()

    def _sync_selects_and_buttons(self):
        for opt in self.avail_select.options:
            opt.default = (not self.show_roster and opt.value == self.hero_key)
        for opt in self.hidden_select.options:
            opt.default = (not self.show_roster and opt.value == self.hero_key)

        on_build = (not self.show_roster and not self.show_souvenirs)
        self.meta_btn.style = (
            discord.ButtonStyle.primary
            if (on_build and self.mode == "meta_build")
            else discord.ButtonStyle.secondary
        )
        self.save_btn.style = (
            discord.ButtonStyle.primary
            if (on_build and self.mode == "save_build")
            else discord.ButtonStyle.secondary
        )
        self.souvenirs_btn.style = (
            discord.ButtonStyle.primary
            if (self.show_souvenirs and not self.show_roster)
            else discord.ButtonStyle.secondary
        )
        self.roster_btn.style = (
            discord.ButtonStyle.primary if self.show_roster else discord.ButtonStyle.secondary
        )

    async def render_payload(self, force_meta: bool = False) -> tuple[discord.Embed, discord.File]:
        if self.show_roster:
            png_bytes = await render_roster_card()
            file = discord.File(io.BytesIO(png_bytes), filename="roster.png")
            embed = discord.Embed(
                title="🎪 Все 29 персонажей режима (8 Free • 12 за Cogs • 9 Глава 2)",
                color=discord.Color.from_rgb(245, 158, 11),
            )
            embed.set_image(url="attachment://roster.png")
            return embed, file

        hero = HERO_BUILDS[self.hero_key]
        is_avail = hero.get("available", True)

        if self.show_souvenirs:
            png_bytes = await render_souvenirs_card(self.hero_key)
            filename = f"souvenirs_{self.hero_key}.png"
            file = discord.File(io.BytesIO(png_bytes), filename=filename)
            title = (
                f"🎁 Сувениры: {hero['name']} • Тир-лист S / A / B"
                if is_avail
                else f"🔒 ~~{hero['name']}~~ • Сувениры (Глава 2)"
            )
            embed = discord.Embed(
                title=title,
                color=discord.Color.from_rgb(245, 158, 11) if is_avail else discord.Color.dark_grey(),
            )
            embed.set_image(url=f"attachment://{filename}")
            embed.set_footer(text="Статистика сувениров: BattlePass.ru (41 945+ матчей на «Шут») • Выбери другого героя выше")
            return embed, file

        live_meta = await get_hero_live_meta(self.hero_key, db_path=DB_PATH, force=force_meta)
        png_bytes = await render_build_card(self.hero_key, self.mode, live_meta=live_meta)
        filename = f"build_{self.hero_key}_{self.mode}.png"
        file = discord.File(io.BytesIO(png_bytes), filename=filename)

        mode_tag = "Мета-билд" if self.mode == "meta_build" else "Сейв-билд"
        title = (
            f"📊 {hero['name']} • {hero['tier']} • {mode_tag}"
            if is_avail
            else f"🔒 ~~{hero['name']}~~ • Глава 2 (Ещё не доступен)"
        )
        embed = discord.Embed(
            title=title,
            color=discord.Color.from_rgb(245, 158, 11) if is_avail else discord.Color.dark_grey(),
        )
        embed.set_image(url=f"attachment://{filename}")
        return embed, file

    @discord.ui.button(label="⚔️ Мета-билд", style=discord.ButtonStyle.primary, row=2)
    async def meta_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        self.mode = "meta_build"
        self.show_roster = False
        self.show_souvenirs = False
        self._sync_selects_and_buttons()
        embed, file = await self.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=self)

    @discord.ui.button(label="🛡️ Сейв-билд", style=discord.ButtonStyle.secondary, row=2)
    async def save_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        self.mode = "save_build"
        self.show_roster = False
        self.show_souvenirs = False
        self._sync_selects_and_buttons()
        embed, file = await self.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=self)

    @discord.ui.button(label="🎁 Сувениры", style=discord.ButtonStyle.secondary, row=2)
    async def souvenirs_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        self.show_souvenirs = True
        self.show_roster = False
        self._sync_selects_and_buttons()
        embed, file = await self.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=self)

    @discord.ui.button(label="🖼️ Все 29", style=discord.ButtonStyle.secondary, row=2)
    async def roster_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        self.show_roster = True
        self.show_souvenirs = False
        self._sync_selects_and_buttons()
        embed, file = await self.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=self)

    @discord.ui.button(label="🔄 Мета", style=discord.ButtonStyle.secondary, row=2)
    async def refresh_meta_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        await ensure_constants(force=True)
        await parse_recent_event_matches_sample(max_matches=6)
        clear_card_cache()
        self.show_roster = False
        self.show_souvenirs = False
        self._sync_selects_and_buttons()
        embed, file = await self.render_payload(force_meta=True)
        await interaction.edit_original_response(embed=embed, attachments=[file], view=self)


# ==============================================================================
# ИНТЕРФЕЙС: ВИЗУАЛЬНЫЙ КРАФТ РЕЛИКВИЙ (ОБЩИЙ СПИСОК 21 РЕЛИКВИЙ + ВЫБОР)
# ==============================================================================
class RelicSelect(discord.ui.Select):
    def __init__(self, current_key: str | None = None):
        options = []
        for key, r in RELIC_RECIPES.items():
            cost_str = f" • {r['recipe_cost']}g" if r.get("recipe_cost", 0) > 0 else " • Без свитка"
            options.append(
                discord.SelectOption(
                    label=f"{r['num']:02d}. {r['name']}"[:100],
                    value=key,
                    description=f"{r['rarity']}{cost_str} • {r['bonus']}"[:95],
                    default=(key == current_key),
                )
            )
        super().__init__(placeholder="Выбери реликвию из 21 рецепта для детального просмотра...", options=options, row=0)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        view: CraftView = self.view
        view.selected_key = self.values[0]
        view.show_all = False
        view._sync_ui()
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


class CraftView(discord.ui.View):
    def __init__(self, selected_key: str | None = None, show_all: bool = True):
        super().__init__(timeout=300)
        self.selected_key = selected_key
        self.show_all = show_all
        self.relic_select = RelicSelect(selected_key)
        self.add_item(self.relic_select)
        self._sync_ui()

    def _sync_ui(self):
        for opt in self.relic_select.options:
            opt.default = (not self.show_all and opt.value == self.selected_key)
        self.all_btn.style = discord.ButtonStyle.primary if self.show_all else discord.ButtonStyle.secondary

    async def render_payload(self) -> tuple[discord.Embed, discord.File]:
        if self.show_all or not self.selected_key:
            png_bytes = await render_all_relics_card()
            file = discord.File(io.BytesIO(png_bytes), filename="all_relics_21.png")
            embed = discord.Embed(
                title="⚒️ Все 21 рецепт реликвий «Балаган Безумия»",
                color=discord.Color.purple(),
            )
            embed.set_image(url="attachment://all_relics_21.png")
            return embed, file

        relic = RELIC_RECIPES[self.selected_key]
        png_bytes = await render_relic_card(self.selected_key)
        filename = f"relic_{self.selected_key}.png"
        file = discord.File(io.BytesIO(png_bytes), filename=filename)
        embed = discord.Embed(
            title=f"⚒️ #{relic['num']} {relic['name']}",
            color=discord.Color.purple(),
        )
        embed.set_image(url=f"attachment://{filename}")
        return embed, file

    @discord.ui.button(label="🖼️ Общий список (все 21 реликвия)", style=discord.ButtonStyle.primary, row=1)
    async def all_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        self.show_all = True
        self._sync_ui()
        embed, file = await self.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=self)


# --- ПОСЛЕДНИЙ МАТЧ ИГРОКА ---
async def send_latest_match_card(interaction: discord.Interaction, steam32: int, player_name: str, difficulty: int) -> None:
    if not steam32 or steam32 <= 0:
        await interaction.followup.send(
            "У этого игрока не привязан Steam ID — невозможно загрузить статистику матча из OpenDota.",
            ephemeral=True,
        )
        return

    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT match_id, hero_id, won, kills, deaths, assists, duration FROM event_matches WHERE steam32 = ? ORDER BY match_id DESC LIMIT 1",
            (steam32,),
        )
        row = await cur.fetchone()

    if not row:
        info = await fetch_opendota_profile_and_matches(steam32, fetch_profile=False, limit=40)
        if not info["event_matches"]:
            await interaction.followup.send(
                f"У **{player_name}** пока не найдено публичных матчей режима в OpenDota.",
                ephemeral=True,
            )
            return
        async with aiosqlite.connect(DB_PATH) as db:
            await _save_event_matches_to_db(db, info["event_matches"])
            await db.commit()
        latest = info["event_matches"][0]
        match_id = latest["match_id"]
        fallback_stats = latest
    else:
        match_id = int(row[0])
        fallback_stats = {
            "match_id": match_id,
            "hero_id": row[1],
            "won": bool(row[2]),
            "kills": row[3],
            "deaths": row[4],
            "assists": row[5],
            "duration": row[6],
        }

    players_map = await fetch_and_store_full_match_details(match_id)
    p_stats = players_map.get(steam32) or fallback_stats

    card_payload = _build_match_card_payload(player_name, difficulty, p_stats)
    rarity = get_damage_rarity(card_payload["hero_damage"])
    png_bytes = await render_match_report_card(card_payload)
    file = discord.File(io.BytesIO(png_bytes), filename=f"match_{match_id}.png")

    prefix = f"🔥 {rarity['title']}! " if rarity["stars"] >= 3 else ""
    embed = discord.Embed(
        title=f"{prefix}📋 Последний матч: {player_name} ({card_payload['hero_name']})",
        color=discord.Color.from_rgb(*rarity["accent"]) if rarity["stars"] >= 2 else (discord.Color.green() if card_payload["won"] else discord.Color.red()),
    )
    embed.set_image(url=f"attachment://match_{match_id}.png")
    await interaction.followup.send(embed=embed, file=file, ephemeral=True)


# ==============================================================================
# ИНТЕРФЕЙС: МОЙ ПРОГРЕСС (РАЗДЕЛЬНЫЕ СПИСКИ ПО СЛОЖНОСТЯМ + ЛС + ПРИВАТНОСТЬ)
# ==============================================================================
class CourierHeroSelect(discord.ui.Select):
    def __init__(self, completed: list[str], view_diff: int):
        diff_name = DIFFICULTIES.get(view_diff, "Клоун")
        options = [
            discord.SelectOption(
                label=hero,
                value=hero,
                default=(hero in completed),
                emoji="✅" if hero in completed else "⬜",
            )
            for hero in COURIER_HEROES
        ]
        super().__init__(
            placeholder=f"Отметь закрытых героев на «{diff_name}» ({len(completed)}/20)...",
            min_values=0,
            max_values=len(COURIER_HEROES),
            options=options,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        view: ProgressView = self.view
        selected = self.values

        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "SELECT max_diff, wins, matches, deaths, progress_by_diff FROM players WHERE steam32 = ?",
                (view.player_key,),
            )
            row = await cur.fetchone()
            old_max = int(row[0] or 1) if row else view.max_diff
            old_prog = row[4] if row else "{}"

            new_prog = set_heroes_for_diff(old_prog, view.view_diff, selected)
            new_max = max(old_max, view.view_diff) if len(selected) > 0 else old_max
            await db.execute(
                "UPDATE players SET progress_by_diff = ?, max_diff = ? WHERE steam32 = ?",
                (new_prog, new_max, view.player_key),
            )
            await db.commit()
            if row:
                view.wins, view.matches, view.deaths = int(row[1] or 0), int(row[2] or 0), int(row[3] or 0)
            view.max_diff = new_max
            view.progress_json = new_prog

        if len(selected) > 0:
            await propagate_shared_match_difficulties()

        view._rebuild_hero_select()
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


class ProgressDifficultySelect(discord.ui.Select):
    def __init__(self, view_diff: int, progress_json: str):
        pmap = parse_progress_by_diff(progress_json)
        options = [
            discord.SelectOption(
                label=f"{lvl}. {name} ({len(pmap.get(str(lvl), []))}/{len(COURIER_HEROES)})",
                value=str(lvl),
                description=f"Показать и отметить героев для сложности «{name}»",
                default=(lvl == view_diff),
            )
            for lvl, name in DIFFICULTIES.items()
        ]
        super().__init__(placeholder="Выбери сложность для просмотра героев...", options=options, row=1)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        view: ProgressView = self.view
        view.view_diff = int(self.values[0])
        _, _, view.max_diff, view.wins, view.matches, view.deaths, view.progress_json = await get_player_record(view.player_key)
        view._rebuild_hero_select()
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


class ProgressView(discord.ui.View):
    def __init__(
        self,
        user: discord.abc.User,
        player_key: int,
        progress_json: str,
        max_diff: int,
        wins: int,
        matches: int,
        deaths: int,
        dm_notify: int = 0,
        hide_public: int = 0,
        view_diff: int | None = None,
    ):
        super().__init__(timeout=300)
        self.user = user
        self.player_key = player_key
        self.progress_json = progress_json
        self.max_diff = max(1, min(5, int(max_diff or 1)))
        self.view_diff = max(1, min(5, int(view_diff if view_diff is not None else self.max_diff)))
        self.wins = wins
        self.matches = matches
        self.deaths = deaths
        self.dm_notify = int(dm_notify or 0)
        self.hide_public = int(hide_public or 0)

        self.hero_select: CourierHeroSelect | None = None
        self.diff_select: ProgressDifficultySelect | None = None
        self._rebuild_hero_select()
        self._sync_toggle_buttons()

    def _rebuild_hero_select(self):
        if self.hero_select is not None:
            self.remove_item(self.hero_select)
        if self.diff_select is not None:
            self.remove_item(self.diff_select)
        completed = get_heroes_for_diff(self.progress_json, self.view_diff)
        self.hero_select = CourierHeroSelect(completed, self.view_diff)
        self.diff_select = ProgressDifficultySelect(self.view_diff, self.progress_json)
        self.add_item(self.hero_select)
        self.add_item(self.diff_select)

    def _sync_toggle_buttons(self):
        self.dm_btn.label = "📩 ЛС по друзьям: ВКЛ" if self.dm_notify else "📩 ЛС по друзьям: ВЫКЛ"
        self.dm_btn.style = discord.ButtonStyle.success if self.dm_notify else discord.ButtonStyle.secondary
        self.privacy_btn.label = "🙈 Скрыт в общем чате" if self.hide_public else "👁️ Виден в общем чате"
        self.privacy_btn.style = discord.ButtonStyle.danger if self.hide_public else discord.ButtonStyle.secondary

    async def render_payload(self) -> tuple[discord.Embed, discord.File]:
        completed = get_heroes_for_diff(self.progress_json, self.view_diff)
        png_bytes = await render_progress_card(
            self.user.display_name,
            completed,
            self.max_diff,
            self.wins,
            self.matches,
            self.deaths,
            view_diff=self.view_diff,
        )
        file = discord.File(io.BytesIO(png_bytes), filename=f"progress_d{self.view_diff}.png")
        diff_name = DIFFICULTIES.get(self.view_diff, "Клоун")
        embed = discord.Embed(
            title=f"🎫 Прогресс: {self.user.display_name} • {self.view_diff}. {diff_name}",
            color=discord.Color.green(),
        )
        embed.set_image(url=f"attachment://progress_d{self.view_diff}.png")
        return embed, file

    @discord.ui.button(label="📝 Записать забег", style=discord.ButtonStyle.primary, row=2)
    async def log_run_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(LogRunModal())

    @discord.ui.button(label="📋 Последний матч", style=discord.ButtonStyle.secondary, row=2)
    async def last_match_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await send_latest_match_card(interaction, self.player_key, self.user.display_name, self.max_diff)

    @discord.ui.button(label="🏆 Задать как макс.", style=discord.ButtonStyle.secondary, row=2)
    async def set_max_diff_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        self.max_diff = self.view_diff
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE players SET max_diff = ? WHERE steam32 = ?",
                (self.max_diff, self.player_key),
            )
            await db.commit()
        await propagate_shared_match_difficulties()
        embed, file = await self.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=self)

    @discord.ui.button(label="🔄 Синхронизировать", style=discord.ButtonStyle.secondary, row=2)
    async def sync_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await ensure_constants()
        if self.player_key <= 0:
            await interaction.followup.send("Сначала привяжи Steam через **«🔗 Привязать Steam»**.", ephemeral=True)
            return

        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute("SELECT steam64 FROM players WHERE steam32 = ?", (self.player_key,))
            row = await cur.fetchone()
            steam64 = int(row[0] or steam32_to_64(self.player_key)) if row else steam32_to_64(self.player_key)

            sync_data = await fetch_opendota_profile_and_matches(self.player_key, fetch_profile=True, limit=100)
            await upsert_steam_player(db, self.player_key, steam64, sync_data, fallback_name=interaction.user.display_name)
            await _save_event_matches_to_db(db, sync_data["event_matches"])
            await db.commit()

        friends_found, friends_err = await sync_steam_friends_for_owner(interaction.user.id, steam64)
        synced_diffs = await propagate_shared_match_difficulties()
        if friends_err:
            friends_txt = f"\n👥 Друзья Steam: ⚠️ {friends_err}"
        elif friends_found:
            friends_txt = f"\n👥 Твоих друзей из Steam, игравших в режим: **{len(friends_found)}** (синхронизировано сложностей: **{synced_diffs}**)."
        else:
            friends_txt = ""

        await interaction.followup.send(
            f"🔄 Синхронизация завершена! Твоих матчей режима: **{sync_data['found_matches']}**.{friends_txt}",
            ephemeral=True,
        )

    @discord.ui.button(label="📩 ЛС по друзьям: ВЫКЛ", style=discord.ButtonStyle.secondary, row=3)
    async def dm_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        new_val = 0 if self.dm_notify else 1

        if new_val == 1:
            try:
                await interaction.user.send(
                    "✅ **Личные уведомления Balagan-bot включены!**\n"
                    "Сюда будут приходить карточки завершённых матчей **строго твоих друзей** из Steam и вручную добавленных игроков. "
                    "Отключить можно в любой момент в разделе **«🎫 Мой прогресс»**."
                )
            except discord.Forbidden:
                await interaction.followup.send(
                    "❌ Не удалось отправить сообщение в ЛС. Открой **«Личные сообщения от участников сервера»** в настройках приватности Discord и попробуй снова.",
                    ephemeral=True,
                )
                return
            except Exception:
                pass

        self.dm_notify = new_val
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE discord_accounts SET dm_friends_notify = ? WHERE discord_id = ?",
                (self.dm_notify, interaction.user.id),
            )
            await db.commit()
        self._sync_toggle_buttons()
        await interaction.edit_original_response(view=self)

    @discord.ui.button(label="👁️ Виден в общем чате", style=discord.ButtonStyle.secondary, row=3)
    async def privacy_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        self.hide_public = 0 if self.hide_public else 1
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE discord_accounts SET hide_in_public = ? WHERE discord_id = ?",
                (self.hide_public, interaction.user.id),
            )
            await db.commit()
        self._sync_toggle_buttons()
        await interaction.edit_original_response(view=self)


# ==============================================================================
# ИНТЕРФЕЙС: ПРОГРЕСС ДРУЗЕЙ (СТРОГО ЛИЧНЫЕ ДРУЗЬЯ + ПЕРЕКЛЮЧЕНИЕ СЛОЖНОСТЕЙ)
# ==============================================================================
class FriendProgressSelect(discord.ui.Select):
    def __init__(self, friends: list, selected_s32: int):
        options = []
        for s32, name, max_diff, wins, matches, deaths, prog_json in friends[:25]:
            done = len(get_heroes_for_diff(prog_json, max_diff))
            diff_name = DIFFICULTIES.get(max_diff, "Клоун")
            options.append(
                discord.SelectOption(
                    label=f"{name} • {diff_name} ({done}/{len(COURIER_HEROES)})"[:100],
                    value=str(s32),
                    description=f"WR: {int((wins / matches) * 100) if matches > 0 else 0}% ({wins}/{matches}) • Смертей: {deaths}",
                    default=(s32 == selected_s32),
                )
            )
        super().__init__(placeholder="Выбери своего друга для просмотра прогресса...", options=options, row=0)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        view: FriendProgressView = self.view
        view.selected_s32 = int(self.values[0])
        sel = view._get_selected()
        view.view_diff = sel[2]
        view._rebuild_selects()
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


class FriendDifficultySelect(discord.ui.Select):
    def __init__(self, view_diff: int, progress_json: str):
        pmap = parse_progress_by_diff(progress_json)
        options = [
            discord.SelectOption(
                label=f"{lvl}. {name} ({len(pmap.get(str(lvl), []))}/{len(COURIER_HEROES)})",
                value=str(lvl),
                description=f"Показать закрытых героев друга на сложности «{name}»",
                default=(lvl == view_diff),
            )
            for lvl, name in DIFFICULTIES.items()
        ]
        super().__init__(placeholder="Выбери сложность для просмотра героев друга...", options=options, row=1)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        view: FriendProgressView = self.view
        view.view_diff = int(self.values[0])
        view.friends = await get_user_friends_records(interaction.user.id)
        view._rebuild_selects()
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


class FriendProgressView(discord.ui.View):
    def __init__(self, friends: list, selected_s32: int, viewer_id: int, avatar_url: str):
        super().__init__(timeout=300)
        self.friends = friends
        self.selected_s32 = selected_s32
        self.viewer_id = viewer_id
        self.avatar_url = avatar_url
        self.view_diff = self._get_selected()[2]
        self.friend_select: FriendProgressSelect | None = None
        self.diff_select: FriendDifficultySelect | None = None
        self._rebuild_selects()

    def _get_selected(self):
        for f in self.friends:
            if f[0] == self.selected_s32:
                return f
        return self.friends[0]

    def _rebuild_selects(self):
        if self.friend_select is not None:
            self.remove_item(self.friend_select)
        if self.diff_select is not None:
            self.remove_item(self.diff_select)
        sel = self._get_selected()
        self.friend_select = FriendProgressSelect(self.friends, self.selected_s32)
        self.diff_select = FriendDifficultySelect(self.view_diff, sel[6])
        self.add_item(self.friend_select)
        self.add_item(self.diff_select)

    async def render_payload(self) -> tuple[discord.Embed, discord.File]:
        s32, name, max_diff, wins, matches, deaths, prog_json = self._get_selected()
        completed = get_heroes_for_diff(prog_json, self.view_diff)
        png_bytes = await render_progress_card(
            name, completed, max_diff, wins, matches, deaths, view_diff=self.view_diff
        )
        file = discord.File(io.BytesIO(png_bytes), filename=f"friend_prog_d{self.view_diff}.png")
        diff_name = DIFFICULTIES.get(self.view_diff, "Клоун")
        embed = discord.Embed(
            title=f"👥 Прогресс друга: {name} • {self.view_diff}. {diff_name}",
            color=discord.Color.blurple(),
        )
        embed.set_image(url=f"attachment://friend_prog_d{self.view_diff}.png")
        return embed, file

    @discord.ui.button(label="⚔️ Сравнить со мной", style=discord.ButtonStyle.primary, row=2)
    async def compare_me_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        my_key, my_name, _, _, _ = await ensure_discord_account(interaction.user, interaction.guild_id)
        me_rec = await get_player_record(my_key)
        me_tuple = (me_rec[0], my_name, me_rec[2], me_rec[3], me_rec[4], me_rec[5], me_rec[6])
        friend = self._get_selected()
        view = CompareView(me_tuple, self.friends, friend[0], view_diff=self.view_diff)
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)

    @discord.ui.button(label="📋 Последний матч друга", style=discord.ButtonStyle.secondary, row=2)
    async def friend_last_match_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        s32, name, max_diff, _, _, _, _ = self._get_selected()
        await send_latest_match_card(interaction, s32, name, max_diff)

    @discord.ui.button(label="🏆 Задать другу макс.", style=discord.ButtonStyle.secondary, row=2)
    async def set_friend_max_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        s32 = self._get_selected()[0]
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE players SET max_diff = ? WHERE steam32 = ?", (self.view_diff, s32))
            await db.commit()
        await propagate_shared_match_difficulties()
        self.friends = await get_user_friends_records(interaction.user.id)
        self._rebuild_selects()
        embed, file = await self.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


# ==============================================================================
# ИНТЕРФЕЙС: ВИЗУАЛЬНОЕ СРАВНЕНИЕ С ДРУГОМ (С ВЫБОРОМ СЛОЖНОСТИ)
# ==============================================================================
class CompareFriendSelect(discord.ui.Select):
    def __init__(self, friends: list, selected_s32: int, view_diff: int):
        options = []
        for s32, name, max_diff, wins, matches, deaths, prog_json in friends[:25]:
            diff_name = DIFFICULTIES.get(max_diff, "Клоун")
            done = len(get_heroes_for_diff(prog_json, view_diff))
            options.append(
                discord.SelectOption(
                    label=f"Сравнить с: {name}"[:100],
                    value=str(s32),
                    description=f"Макс: {diff_name} • Герои на выбр. сл.: {done}/{len(COURIER_HEROES)}",
                    default=(s32 == selected_s32),
                )
            )
        super().__init__(placeholder="Выбери друга для сравнения...", options=options, row=0)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        view: CompareView = self.view
        view.selected_s32 = int(self.values[0])
        view._rebuild_selects()
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


class CompareDifficultySelect(discord.ui.Select):
    def __init__(self, view_diff: int):
        options = [
            discord.SelectOption(
                label=f"Сравнить героев на: {lvl}. {name}",
                value=str(lvl),
                default=(lvl == view_diff),
            )
            for lvl, name in DIFFICULTIES.items()
        ]
        super().__init__(placeholder="Сложность для сравнения героев...", options=options, row=1)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        view: CompareView = self.view
        view.view_diff = int(self.values[0])
        view._rebuild_selects()
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


class CompareView(discord.ui.View):
    def __init__(self, me_tuple: tuple, friends: list, selected_s32: int, view_diff: int = 3):
        super().__init__(timeout=300)
        self.me_tuple = me_tuple
        self.friends = friends
        self.selected_s32 = selected_s32
        self.view_diff = max(1, min(5, int(view_diff or 3)))
        self.fr_select: CompareFriendSelect | None = None
        self.diff_select: CompareDifficultySelect | None = None
        self._rebuild_selects()

    def _rebuild_selects(self):
        if self.fr_select is not None:
            self.remove_item(self.fr_select)
        if self.diff_select is not None:
            self.remove_item(self.diff_select)
        self.fr_select = CompareFriendSelect(self.friends, self.selected_s32, self.view_diff)
        self.diff_select = CompareDifficultySelect(self.view_diff)
        self.add_item(self.fr_select)
        self.add_item(self.diff_select)

    def _get_friend(self):
        for f in self.friends:
            if f[0] == self.selected_s32:
                return f
        return self.friends[0]

    async def render_payload(self) -> tuple[discord.Embed, discord.File]:
        _, my_name, my_diff, my_wins, my_matches, my_deaths, my_prog_json = self.me_tuple
        _, fr_name, fr_diff, fr_wins, fr_matches, fr_deaths, fr_prog_json = self._get_friend()

        my_heroes = get_heroes_for_diff(my_prog_json, self.view_diff)
        fr_heroes = get_heroes_for_diff(fr_prog_json, self.view_diff)

        png_bytes = await render_compare_card(
            my_name, my_diff, my_wins, my_matches, my_deaths, my_heroes,
            fr_name, fr_diff, fr_wins, fr_matches, fr_deaths, fr_heroes,
            view_diff=self.view_diff,
        )
        file = discord.File(io.BytesIO(png_bytes), filename=f"compare_d{self.view_diff}.png")
        diff_name = DIFFICULTIES.get(self.view_diff, "Арлекин")
        embed = discord.Embed(
            title=f"⚔️ {my_name} vs {fr_name} • {diff_name}",
            color=discord.Color.orange(),
        )
        embed.set_image(url=f"attachment://compare_d{self.view_diff}.png")
        return embed, file


# ==============================================================================
# ИНТЕРФЕЙС: УДАЛЕНИЕ ДРУГА (ТОЛЬКО ИЗ ЛИЧНОГО СПИСКА)
# ==============================================================================
class RemoveFriendSelect(discord.ui.Select):
    def __init__(self, removable: list):
        options = [
            discord.SelectOption(
                label=f"{name} (ID: {s32})"[:100],
                value=str(s32),
                description="Удалить из твоего списка друзей",
            )
            for s32, name, *_ in removable[:25]
        ]
        super().__init__(placeholder="Выбери друга для удаления из твоего списка...", options=options)

    async def callback(self, interaction: discord.Interaction):
        target_s32 = int(self.values[0])
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "DELETE FROM user_friends WHERE owner_discord_id = ? AND friend_steam32 = ?",
                (interaction.user.id, target_s32),
            )
            await db.commit()
        await interaction.response.edit_message(content="🗑️ Друг удалён из твоего личного списка.", embed=None, view=None)


class RemoveFriendView(discord.ui.View):
    def __init__(self, removable: list):
        super().__init__(timeout=120)
        self.add_item(RemoveFriendSelect(removable))


# ==============================================================================
# ИНТЕРФЕЙС: ТОП ДРУЗЕЙ / ТОП СЕРВЕРА С ПАГИНАЦИЕЙ (10 НА СТРАНИЦУ)
# ==============================================================================
class LeaderboardView(discord.ui.View):
    PAGE_SIZE = 10

    def __init__(
        self,
        owner_id: int,
        my_player_key: int,
        my_name: str,
        guild_id: int | None,
        avatar_url: str,
        rows: list,
        scope: str = "friends",
        sort_by: str = "diff",
        page: int = 0,
    ):
        super().__init__(timeout=300)
        self.owner_id = owner_id
        self.my_player_key = my_player_key
        self.my_name = my_name
        self.guild_id = guild_id
        self.avatar_url = avatar_url
        self.rows = rows
        self.scope = scope
        self.sort_by = sort_by
        self.page = page
        self._sync_buttons()

    def _sorted_rows(self) -> list:
        if self.sort_by == "diff":
            return sorted(self.rows, key=lambda r: (r[2], r[3], r[4]), reverse=True)
        elif self.sort_by == "winrate":
            return sorted(
                self.rows, key=lambda r: (r[3] / r[4] if r[4] > 0 else 0, r[3]), reverse=True
            )
        else:
            return sorted(self.rows, key=lambda r: r[5], reverse=True)

    def _total_pages(self) -> int:
        return max(1, (len(self.rows) + self.PAGE_SIZE - 1) // self.PAGE_SIZE)

    def _sync_buttons(self):
        self.scope_friends_btn.style = discord.ButtonStyle.primary if self.scope == "friends" else discord.ButtonStyle.secondary
        self.scope_server_btn.style = discord.ButtonStyle.primary if self.scope == "server" else discord.ButtonStyle.secondary
        self.scope_server_btn.disabled = (self.guild_id is None)

        self.sort_diff.style = discord.ButtonStyle.primary if self.sort_by == "diff" else discord.ButtonStyle.secondary
        self.sort_wr.style = discord.ButtonStyle.primary if self.sort_by == "winrate" else discord.ButtonStyle.secondary
        self.sort_deaths.style = discord.ButtonStyle.primary if self.sort_by == "deaths" else discord.ButtonStyle.danger

        total_p = self._total_pages()
        self.page = max(0, min(self.page, total_p - 1))
        self.prev_page_btn.disabled = (self.page <= 0)
        self.next_page_btn.disabled = (self.page >= total_p - 1)

    async def _reload_rows(self):
        if self.scope == "server" and self.guild_id:
            self.rows = await get_guild_leaderboard_rows(self.guild_id)
        else:
            me_rec = await get_player_record(self.my_player_key)
            me_tuple = (me_rec[0], self.my_name, me_rec[2], me_rec[3], me_rec[4], me_rec[5], me_rec[6])
            fr_list = await get_user_friends_records(self.owner_id)
            seen = {me_tuple[0]}
            merged = [me_tuple]
            for f in fr_list:
                if f[0] not in seen:
                    seen.add(f[0])
                    merged.append(f)
            self.rows = merged

    def build_embed(self) -> discord.Embed:
        sorted_all = self._sorted_rows()
        total_p = self._total_pages()
        self.page = max(0, min(self.page, total_p - 1))

        start = self.page * self.PAGE_SIZE
        chunk = sorted_all[start : start + self.PAGE_SIZE]

        my_rank = None
        for idx, r in enumerate(sorted_all, 1):
            if r[0] == self.my_player_key:
                my_rank = idx
                break

        scope_title = "Мои друзья" if self.scope == "friends" else "Топ сервера"
        sort_title = {
            "diff": "Максимальная сложность",
            "winrate": "Винрейт в режиме",
            "deaths": "Антитоп по смертям",
        }[self.sort_by]

        lines = []
        for offset, (s32, name, max_diff, wins, matches, deaths, _) in enumerate(chunk):
            rank = start + offset + 1
            wr = int((wins / matches) * 100) if matches > 0 else 0
            diff_name = DIFFICULTIES.get(max_diff, "Клоун")
            medal = {1: "🥇", 2: "🥈", 3: "🥉"}.get(rank, f"**{rank}.**")
            me_mark = " *(ты)*" if s32 == self.my_player_key else ""
            lines.append(
                f"{medal} **{name}**{me_mark} — `{diff_name}` • WR: **{wr}%** ({wins}/{matches}) • 💀 **{deaths}**"
            )

        embed = discord.Embed(
            title=f"🏆 {scope_title} — {sort_title}",
            description="\n".join(lines) if lines else "Пока никого нет. Привяжи Steam — твои друзья из Steam подтянутся автоматически!",
            color=discord.Color.gold() if self.scope == "friends" else discord.Color.blurple(),
        )
        embed.set_thumbnail(url=self.avatar_url)
        rank_note = f" • Твоё место: #{my_rank}/{len(sorted_all)}" if my_rank else ""
        embed.set_footer(text=f"Страница {self.page + 1}/{total_p}{rank_note}")
        return embed

    @discord.ui.button(label="👥 Мои друзья", style=discord.ButtonStyle.primary, row=0)
    async def scope_friends_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.scope = "friends"
        self.page = 0
        await self._reload_rows()
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="🌐 Топ сервера", style=discord.ButtonStyle.secondary, row=0)
    async def scope_server_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.scope = "server"
        self.page = 0
        await self._reload_rows()
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="🏆 Сложность", style=discord.ButtonStyle.primary, row=0)
    async def sort_diff(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.sort_by = "diff"
        await self._reload_rows()
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="📈 Винрейт", style=discord.ButtonStyle.secondary, row=0)
    async def sort_wr(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.sort_by = "winrate"
        await self._reload_rows()
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="💀 Смерти", style=discord.ButtonStyle.danger, row=0)
    async def sort_deaths(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.sort_by = "deaths"
        await self._reload_rows()
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="◀️", style=discord.ButtonStyle.secondary, row=1)
    async def prev_page_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page = max(0, self.page - 1)
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="▶️", style=discord.ButtonStyle.secondary, row=1)
    async def next_page_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.page = min(self._total_pages() - 1, self.page + 1)
        self._sync_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="➕ Друг", style=discord.ButtonStyle.success, row=1)
    async def add_friend_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AddFriendModal())

    @discord.ui.button(label="🔄 Из Steam", style=discord.ButtonStyle.secondary, row=1)
    async def refresh_friends_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        my_key, _, _, _, is_linked = await ensure_discord_account(interaction.user, interaction.guild_id)
        if not is_linked:
            await interaction.followup.send("Сначала привяжи свой Steam через **«🔗 Привязать Steam»**!", ephemeral=True)
            return

        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute("SELECT steam64 FROM players WHERE steam32 = ?", (my_key,))
            row = await cur.fetchone()
            steam64 = int(row[0] or steam32_to_64(my_key)) if row else steam32_to_64(my_key)
            my_sync = await fetch_opendota_profile_and_matches(my_key, fetch_profile=False, limit=100)
            await upsert_steam_player(db, my_key, steam64, my_sync, fallback_name=interaction.user.display_name)
            await _save_event_matches_to_db(db, my_sync["event_matches"])
            await db.commit()

        added, err = await sync_steam_friends_for_owner(interaction.user.id, steam64)
        if err:
            await interaction.followup.send(f"⚠️ {err}", ephemeral=True)
            return

        synced_d = await propagate_shared_match_difficulties()
        msg = (
            f"✅ Обновлено твоих друзей из Steam, игравших в режим: {', '.join(added)}!\n"
            f"Синхронизировано сложностей по совместным победам: **{synced_d}**."
            if added
            else "ℹ️ Среди открытых друзей в Steam пока не найдено публичных матчей этого режима."
        )
        await interaction.followup.send(msg, ephemeral=True)

    @discord.ui.button(label="🗑️ Удалить", style=discord.ButtonStyle.secondary, row=1)
    async def remove_friend_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        removable = await get_user_friends_records(interaction.user.id)
        if not removable:
            await interaction.response.send_message("В твоём списке пока нет друзей для удаления.", ephemeral=True)
            return
        await interaction.response.send_message(view=RemoveFriendView(removable), ephemeral=True)


# ==============================================================================
# АДМИН-ПАНЕЛЬ НАСТРОЕК СЕРВЕРА (/settings — ТОЛЬКО ДЛЯ АДМИНИСТРАЦИИ)
# ==============================================================================
class PublicScopeSelect(discord.ui.Select):
    def __init__(self, current_scope: str):
        options = [
            discord.SelectOption(
                label=label[:100],
                value=val,
                default=(val == current_scope),
            )
            for val, label in PUBLIC_SCOPE_LABELS.items()
        ]
        super().__init__(placeholder="Кого публиковать в общем чате сервера...", options=options, row=0)

    async def callback(self, interaction: discord.Interaction):
        view: GuildSettingsView = self.view
        view.public_scope = self.values[0]
        await view.save_and_refresh(interaction)


class PublicFilterSelect(discord.ui.Select):
    def __init__(self, current_filter: str):
        options = [
            discord.SelectOption(
                label=label[:100],
                value=val,
                default=(val == current_filter),
            )
            for val, label in PUBLIC_FILTER_LABELS.items()
        ]
        super().__init__(placeholder="Антиспам-фильтр матчей для общего чата...", options=options, row=1)

    async def callback(self, interaction: discord.Interaction):
        view: GuildSettingsView = self.view
        view.public_filter = self.values[0]
        await view.save_and_refresh(interaction)


class GuildSettingsView(discord.ui.View):
    def __init__(
        self,
        guild_id: int,
        report_channel_id: int,
        public_scope: str,
        public_filter: str,
        group_party: int,
        admin_discord_id: int,
    ):
        super().__init__(timeout=300)
        self.guild_id = guild_id
        self.report_channel_id = report_channel_id
        self.public_scope = public_scope
        self.public_filter = public_filter
        self.group_party = int(group_party)
        self.admin_discord_id = admin_discord_id
        self.scope_select = PublicScopeSelect(public_scope)
        self.filter_select = PublicFilterSelect(public_filter)
        self.add_item(self.scope_select)
        self.add_item(self.filter_select)
        self._sync_ui()

    def _sync_ui(self):
        for opt in self.scope_select.options:
            opt.default = (opt.value == self.public_scope)
        for opt in self.filter_select.options:
            opt.default = (opt.value == self.public_filter)
        self.party_btn.label = "🧩 Склейка пати-матчей: ВКЛ" if self.group_party else "🧩 Склейка пати-матчей: ВЫКЛ"
        self.party_btn.style = discord.ButtonStyle.success if self.group_party else discord.ButtonStyle.secondary

    def build_embed(self) -> discord.Embed:
        ch_mention = f"<#{self.report_channel_id}>" if self.report_channel_id else "не назначен"
        admin_mention = f"<@{self.admin_discord_id}>" if self.admin_discord_id else "не задан"
        embed = discord.Embed(
            title="⚙️ Настройки автоотчётов сервера (Админ-панель)",
            description=(
                "Настройки применяются **только к общему каналу этого сервера**. "
                "Личные списки друзей и ЛС-уведомления каждого участника работают изолированно."
            ),
            color=discord.Color.blurple(),
        )
        embed.add_field(name="📍 Канал автоотчётов", value=ch_mention, inline=True)
        embed.add_field(name="👑 Админ-источник друзей", value=admin_mention, inline=True)
        embed.add_field(
            name="👥 Кого показывать в общем чате",
            value=f"`{PUBLIC_SCOPE_LABELS.get(self.public_scope, self.public_scope)}`",
            inline=False,
        )
        embed.add_field(
            name="🛡️ Антиспам-фильтр",
            value=f"`{PUBLIC_FILTER_LABELS.get(self.public_filter, self.public_filter)}`",
            inline=False,
        )
        embed.add_field(
            name="🧩 Склейка совместных забегов",
            value="Включена (один общий пост на команду)" if self.group_party else "Выключена (отдельный пост на каждого)",
            inline=False,
        )
        return embed

    async def save_and_refresh(self, interaction: discord.Interaction):
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                """
                INSERT INTO guild_settings (guild_id, report_channel_id, public_scope, public_filter, group_party, admin_discord_id)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(guild_id) DO UPDATE SET
                    report_channel_id = excluded.report_channel_id,
                    public_scope = excluded.public_scope,
                    public_filter = excluded.public_filter,
                    group_party = excluded.group_party,
                    admin_discord_id = excluded.admin_discord_id
                """,
                (self.guild_id, self.report_channel_id, self.public_scope, self.public_filter, self.group_party, self.admin_discord_id),
            )
            await db.commit()
        self._sync_ui()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="🧩 Склейка пати-матчей: ВКЛ", style=discord.ButtonStyle.success, row=2)
    async def party_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.group_party = 0 if self.group_party else 1
        await self.save_and_refresh(interaction)

    @discord.ui.button(label="📍 Назначить этот канал для отчётов", style=discord.ButtonStyle.primary, row=2)
    async def set_channel_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.report_channel_id = interaction.channel_id
        self.admin_discord_id = interaction.user.id
        await self.save_and_refresh(interaction)


# ==============================================================================
# ГЛАВНЫЙ ПУЛЬТ (ЗАКРЕПЛЯЕТСЯ В КАНАЛЕ)
# ==============================================================================
class MainHubView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Топ друзей", emoji="🏆", style=discord.ButtonStyle.primary, custom_id="hub_top", row=0)
    async def btn_top(self, interaction: discord.Interaction, button: discord.ui.Button):
        my_key, my_name, _, _, _ = await ensure_discord_account(interaction.user, interaction.guild_id)
        view = LeaderboardView(
            owner_id=interaction.user.id,
            my_player_key=my_key,
            my_name=my_name,
            guild_id=interaction.guild_id,
            avatar_url=interaction.user.display_avatar.url,
            rows=[],
            scope="friends",
        )
        await view._reload_rows()
        view._sync_buttons()
        await interaction.response.send_message(embed=view.build_embed(), view=view, ephemeral=True)

    @discord.ui.button(label="Мета и билды", emoji="📊", style=discord.ButtonStyle.secondary, custom_id="hub_builds", row=0)
    async def btn_builds(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await ensure_discord_account(interaction.user, interaction.guild_id)
        view = BuildsView()
        embed, file = await view.render_payload()
        await interaction.followup.send(embed=embed, file=file, view=view, ephemeral=True)

    @discord.ui.button(label="Крафт реликвий", emoji="⚒️", style=discord.ButtonStyle.secondary, custom_id="hub_craft", row=0)
    async def btn_craft(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await ensure_discord_account(interaction.user, interaction.guild_id)
        view = CraftView(selected_key=None, show_all=True)
        embed, file = await view.render_payload()
        await interaction.followup.send(embed=embed, file=file, view=view, ephemeral=True)

    @discord.ui.button(label="Мой прогресс", emoji="🎫", style=discord.ButtonStyle.success, custom_id="hub_progress", row=1)
    async def btn_progress(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        player_key, _, dm_opt, hide_opt, _ = await ensure_discord_account(interaction.user, interaction.guild_id)
        _, _, max_diff, wins, matches, deaths, prog_json = await get_player_record(player_key)

        view = ProgressView(
            interaction.user,
            player_key=player_key,
            progress_json=prog_json,
            max_diff=max_diff,
            wins=wins,
            matches=matches,
            deaths=deaths,
            dm_notify=dm_opt,
            hide_public=hide_opt,
        )
        embed, file = await view.render_payload()
        await interaction.followup.send(embed=embed, file=file, view=view, ephemeral=True)

    @discord.ui.button(label="Прогресс друзей", emoji="👥", style=discord.ButtonStyle.secondary, custom_id="hub_friends_progress", row=1)
    async def btn_friends_progress(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await ensure_discord_account(interaction.user, interaction.guild_id)
        friends = await get_user_friends_records(interaction.user.id)

        if not friends:
            await interaction.followup.send(
                "В твоём личном списке пока нет друзей. Привяжи Steam (твои друзья, игравшие в режим, подтянутся автоматически) или нажми **«➕ Добавить друга»**!",
                ephemeral=True,
            )
            return

        view = FriendProgressView(friends, friends[0][0], interaction.user.id, interaction.user.display_avatar.url)
        embed, file = await view.render_payload()
        await interaction.followup.send(embed=embed, file=file, view=view, ephemeral=True)

    @discord.ui.button(label="Сравнить с другом", emoji="⚔️", style=discord.ButtonStyle.secondary, custom_id="hub_compare", row=1)
    async def btn_compare(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        my_key, my_name, _, _, _ = await ensure_discord_account(interaction.user, interaction.guild_id)
        me_rec = await get_player_record(my_key)
        me_tuple = (me_rec[0], my_name, me_rec[2], me_rec[3], me_rec[4], me_rec[5], me_rec[6])
        friends = await get_user_friends_records(interaction.user.id)

        if not friends:
            await interaction.followup.send(
                "Пока не с кем сравнивать — привяжи Steam или добавь друга через **«➕ Добавить друга»**.",
                ephemeral=True,
            )
            return

        view = CompareView(me_tuple, friends, friends[0][0], view_diff=me_rec[2])
        embed, file = await view.render_payload()
        await interaction.followup.send(embed=embed, file=file, view=view, ephemeral=True)

    @discord.ui.button(label="Привязать Steam", emoji="🔗", style=discord.ButtonStyle.secondary, custom_id="hub_link", row=2)
    async def btn_link(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(LinkSteamModal())

    @discord.ui.button(label="Добавить друга", emoji="➕", style=discord.ButtonStyle.secondary, custom_id="hub_add_friend", row=2)
    async def btn_add_friend(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AddFriendModal())


# ==============================================================================
# КЛАСС БОТА, УМНАЯ ОЧЕРЕДЬ OPENDOTA И АДРЕСНАЯ ДОСТАВКА (ЧАТ СЕРВЕРА + ЛС)
# ==============================================================================
class BalaganBot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)
        self._tick_counter = 0

    async def setup_hook(self):
        await ensure_cyrillic_fonts()
        await ensure_constants()
        await init_and_migrate_db(DB_PATH)
        self.add_view(MainHubView())
        await self.tree.sync()
        self.poll_dota_matches.start()

    @tasks.loop(minutes=3)
    async def poll_dota_matches(self):
        self._tick_counter += 1
        await ensure_constants()
        now_ts = int(time.time())

        # Фоновая досинхронизация друзей Steam раз в 2 часа (40 тиков × 3 мин) в щадящем режиме
        if self._tick_counter % 40 == 0:
            async with aiosqlite.connect(DB_PATH) as db:
                cur_acc = await db.execute(
                    """
                    SELECT da.discord_id, p.steam64
                    FROM discord_accounts da
                    JOIN players p ON p.steam32 = da.steam32
                    WHERE da.steam32 > 0 AND p.steam64 > ?
                    """,
                    (STEAM_OFFSET,),
                )
                linked_accs = await cur_acc.fetchall()
            for d_id, s64 in linked_accs:
                await sync_steam_friends_for_owner(int(d_id), int(s64), is_background=True)
                await asyncio.sleep(1.0)

        if self._tick_counter % 120 == 0:
            await refresh_all_online_meta(db_path=DB_PATH)
            clear_card_cache()

        async with aiosqlite.connect(DB_PATH) as db:
            cur_p = await db.execute(
                """
                SELECT steam32, persona_name, max_diff, last_match_id, last_active_ts, last_polled_ts, progress_by_diff
                FROM players
                WHERE steam32 > 0
                ORDER BY last_active_ts DESC, last_polled_ts ASC
                """
            )
            all_players = await cur_p.fetchall()

        if not all_players:
            return

        to_poll = []
        for row in all_players:
            s32, pname, m_diff, last_mid, last_act, last_polled, prog_json = row
            is_active = (last_act == 0) or (now_ts - int(last_act) < 24 * 3600)
            if is_active or (now_ts - int(last_polled or 0) >= 1800):
                to_poll.append(row)

        if not to_poll:
            return

        batch_cap = 18 if not OPENDOTA_API_KEY else 60
        poll_batch = to_poll[:batch_cap]

        new_by_match: dict[int, list[tuple[int, dict]]] = {}

        timeout = aiohttp.ClientTimeout(total=12)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for s32, pname, m_diff, last_mid, last_act, _, prog_json in poll_batch:
                s32 = int(s32)
                last_mid = int(last_mid or 0)
                info = await fetch_opendota_profile_and_matches(s32, session=session, fetch_profile=False, limit=15, lightweight=True)
                if info.get("rate_limited"):
                    break

                ev_matches = info["event_matches"]
                act_ts = max(int(last_act or 0), int(info.get("latest_start_time") or 0))

                async with aiosqlite.connect(DB_PATH) as db:
                    await db.execute(
                        "UPDATE players SET last_polled_ts = ?, last_active_ts = MAX(last_active_ts, ?) WHERE steam32 = ?",
                        (now_ts, act_ts, s32),
                    )
                    if not ev_matches:
                        await db.commit()
                        continue

                    if last_mid == 0:
                        max_mid = ev_matches[0]["match_id"]
                        await _save_event_matches_to_db(db, ev_matches)
                        await db.execute(
                            "UPDATE players SET last_match_id = ? WHERE steam32 = ?",
                            (max_mid, s32),
                        )
                        await db.commit()
                        continue

                    fresh = [m for m in sorted(ev_matches, key=lambda x: x["match_id"]) if m["match_id"] > last_mid]
                    if not fresh:
                        await db.commit()
                        continue

                    newest_mid = max(m["match_id"] for m in fresh)
                    curr_prog = prog_json
                    wins_add = 0
                    deaths_add = 0
                    for m in fresh:
                        won = bool(m["won"])
                        wins_add += 1 if won else 0
                        deaths_add += int(m["deaths"] or 0)
                        if won:
                            hinfo = get_hero_info_by_id(m["hero_id"])
                            if hinfo["name"] in COURIER_HEROES:
                                curr_prog = merge_heroes_for_diff(curr_prog, int(m_diff or 1), {hinfo["name"]})
                        new_by_match.setdefault(int(m["match_id"]), []).append((s32, m))

                    await _save_event_matches_to_db(db, fresh)
                    await db.execute(
                        """
                        UPDATE players SET
                            last_match_id = MAX(last_match_id, ?),
                            matches = matches + ?,
                            wins = wins + ?,
                            deaths = deaths + ?,
                            progress_by_diff = ?
                        WHERE steam32 = ?
                        """,
                        (newest_mid, len(fresh), wins_add, deaths_add, curr_prog, s32),
                    )
                    await db.commit()

                await asyncio.sleep(0.25 if OPENDOTA_API_KEY else 0.6)

            if not new_by_match:
                return

            await propagate_shared_match_difficulties()

            match_details_cache: dict[int, dict[int, dict]] = {}
            for mid in sorted(new_by_match.keys()):
                match_details_cache[mid] = await fetch_and_store_full_match_details(mid, session=session)
                await asyncio.sleep(0.3)

        async with aiosqlite.connect(DB_PATH) as db:
            cur_pl = await db.execute("SELECT steam32, persona_name, max_diff FROM players WHERE steam32 > 0")
            player_meta = {int(r[0]): (r[1] or f"Игрок #{r[0]}", int(r[2] or 1)) for r in await cur_pl.fetchall()}

            cur_da = await db.execute(
                "SELECT discord_id, discord_name, steam32, dm_friends_notify, hide_in_public FROM discord_accounts"
            )
            da_rows = await cur_da.fetchall()

            cur_gs = await db.execute(
                "SELECT guild_id, report_channel_id, public_scope, public_filter, group_party, admin_discord_id FROM guild_settings"
            )
            guild_cfgs = await cur_gs.fetchall()

            cur_gm = await db.execute("SELECT guild_id, discord_id FROM guild_members")
            guild_members_map: dict[int, set[int]] = {}
            for gid, uid in await cur_gm.fetchall():
                guild_members_map.setdefault(int(gid), set()).add(int(uid))

            cur_uf = await db.execute("SELECT owner_discord_id, friend_steam32, custom_name FROM user_friends")
            owner_friends_map: dict[int, dict[int, str]] = {}
            for oid, fs32, cname in await cur_uf.fetchall():
                owner_friends_map.setdefault(int(oid), {})[int(fs32)] = cname or ""

            cur_ann = await db.execute("SELECT match_id, target_key FROM announced_targets")
            announced_set = {(int(r[0]), str(r[1])) for r in await cur_ann.fetchall()}

        steam32_to_discord: dict[int, tuple[int, str, int]] = {}
        dm_subscribers: list[int] = []
        for uid, dname, s32, dm_opt, hide_opt in da_rows:
            uid, s32 = int(uid), int(s32 or 0)
            if s32 > 0:
                steam32_to_discord[s32] = (uid, dname or f"User {uid}", int(hide_opt or 0))
            if int(dm_opt or 0) == 1:
                dm_subscribers.append(uid)

        # --- 1. ДОСТАВКА В ОБЩИЕ КАНАЛЫ СЕРВЕРОВ (СТРОГО ПО /settings) ---
        for gid, ch_id, scope, p_filter, group_party, admin_uid in guild_cfgs:
            gid, ch_id = int(gid), int(ch_id or 0)
            if ch_id <= 0 or scope == "off":
                continue
            channel = self.get_channel(ch_id)
            if not channel:
                continue

            g_uids = guild_members_map.get(gid, set())
            allowed_s32: set[int] = set()
            for s32, (uid, _, hide_pub) in steam32_to_discord.items():
                if uid in g_uids and hide_pub == 0:
                    allowed_s32.add(s32)

            if scope == "members_and_admin_friends" and int(admin_uid or 0) > 0:
                for fs32 in owner_friends_map.get(int(admin_uid), {}).keys():
                    d_info = steam32_to_discord.get(fs32)
                    if d_info and d_info[2] == 1:
                        continue
                    allowed_s32.add(fs32)

            if not allowed_s32:
                continue

            for mid, player_entries in sorted(new_by_match.items()):
                details_map = match_details_cache.get(mid, {})
                eligible_cards: list[tuple[int, int | None, dict]] = []

                for s32, base_m in player_entries:
                    if s32 not in allowed_s32:
                        continue
                    if (mid, f"guild:{gid}:{s32}") in announced_set:
                        continue

                    p_stats = details_map.get(s32) or base_m
                    d_info = steam32_to_discord.get(s32)
                    p_name = d_info[1] if d_info else player_meta.get(s32, (f"Игрок #{s32}", 1))[0]
                    mention_uid = d_info[0] if (d_info and d_info[0] in g_uids) else None
                    eff_diff = player_meta.get(s32, ("", 1))[1]

                    card = _build_match_card_payload(p_name, eff_diff, p_stats)
                    if not matches_public_filter(p_filter, card["won"], eff_diff, card["hero_damage"]):
                        continue
                    eligible_cards.append((s32, mention_uid, card))

                if not eligible_cards:
                    continue

                if int(group_party) == 1 and len(eligible_cards) >= 2 and (mid, f"guild_party:{gid}") not in announced_set:
                    cards_only = [c for _, _, c in eligible_cards]
                    won_flag = any(c["won"] for c in cards_only)
                    max_d = max(c["difficulty"] for c in cards_only)
                    dur = max(c["duration"] for c in cards_only)
                    top_dmg = max(c["hero_damage"] for c in cards_only)
                    top_rar = get_damage_rarity(top_dmg)

                    png_bytes = await render_party_report_card(cards_only, mid, dur, won_flag, max_d)
                    mentions = [f"<@{u}>" for _, u, _ in eligible_cards if u]
                    m_txt = f"Участники: {', '.join(mentions)} • " if mentions else ""
                    prefix = f"🔥 {top_rar['title']}! " if top_rar["stars"] >= 3 else "🎪 "
                    embed = discord.Embed(
                        title=f"{prefix}Совместный забег ({len(cards_only)} игр.) — {'Победа! 🎉' if won_flag else 'Поражение 💀'}",
                        description=f"{m_txt}Сложность: `{DIFFICULTIES.get(max_d, 'Клоун')}`",
                        color=discord.Color.from_rgb(*top_rar["accent"]) if top_rar["stars"] >= 2 else (discord.Color.green() if won_flag else discord.Color.red()),
                    )
                    fname = f"party_{mid}_{gid}.png"
                    embed.set_image(url=f"attachment://{fname}")
                    embed.set_footer(text=f"Match ID: {mid} • Склеено в 1 пост")
                    try:
                        await channel.send(embed=embed, file=discord.File(io.BytesIO(png_bytes), filename=fname))
                        async with aiosqlite.connect(DB_PATH) as db:
                            await db.execute(
                                "INSERT OR IGNORE INTO announced_targets (match_id, target_key) VALUES (?, ?)",
                                (mid, f"guild_party:{gid}"),
                            )
                            announced_set.add((mid, f"guild_party:{gid}"))
                            for s32, _, _ in eligible_cards:
                                await db.execute(
                                    "INSERT OR IGNORE INTO announced_targets (match_id, target_key) VALUES (?, ?)",
                                    (mid, f"guild:{gid}:{s32}"),
                                )
                                announced_set.add((mid, f"guild:{gid}:{s32}"))
                            await db.commit()
                    except Exception:
                        pass
                else:
                    for s32, mention_uid, card in eligible_cards:
                        rarity = get_damage_rarity(card["hero_damage"])
                        png_bytes = await render_match_report_card(card)
                        mention = f" (<@{mention_uid}>)" if mention_uid else ""
                        if rarity["stars"] >= 4:
                            header_prefix = "👑 УНИКАЛЬНЫЙ РЕКОРД УРОНА! "
                        elif rarity["stars"] == 3:
                            header_prefix = "🔥 ЭПИЧЕСКИЙ УРОН! "
                        elif rarity["stars"] == 2:
                            header_prefix = "✨ РЕДКИЙ УРОН! "
                        else:
                            header_prefix = "🤡 "
                        embed = discord.Embed(
                            title=f"{header_prefix}Забег завершён — {'Победа! 🎉' if card['won'] else 'Поражение 💀'}",
                            description=f"Игрок: **{card['player_name']}**{mention} • Герой: **{card['hero_name']}** • Сложность: `{DIFFICULTIES.get(card['difficulty'], 'Клоун')}`",
                            color=discord.Color.from_rgb(*rarity["accent"]) if rarity["stars"] >= 2 else (discord.Color.green() if card["won"] else discord.Color.red()),
                        )
                        fname = f"report_{mid}_{s32}.png"
                        embed.set_image(url=f"attachment://{fname}")
                        embed.set_footer(text=f"Match ID: {mid} • {rarity['title']}")
                        try:
                            await channel.send(embed=embed, file=discord.File(io.BytesIO(png_bytes), filename=fname))
                            async with aiosqlite.connect(DB_PATH) as db:
                                await db.execute(
                                    "INSERT OR IGNORE INTO announced_targets (match_id, target_key) VALUES (?, ?)",
                                    (mid, f"guild:{gid}:{s32}"),
                                )
                                await db.commit()
                            announced_set.add((mid, f"guild:{gid}:{s32}"))
                        except Exception:
                            pass

        # --- 2. ЛИЧНЫЕ УВЕДОМЛЕНИЯ В ЛС (СТРОГО ПО ЛИЧНЫМ ДРУЗЬЯМ ПОДПИСЧИКА) ---
        for owner_uid in dm_subscribers:
            my_friends = owner_friends_map.get(owner_uid, {})
            if not my_friends:
                continue

            dm_user = self.get_user(owner_uid)
            if dm_user is None:
                try:
                    dm_user = await self.fetch_user(owner_uid)
                except Exception:
                    continue

            for mid, player_entries in sorted(new_by_match.items()):
                details_map = match_details_cache.get(mid, {})
                for s32, base_m in player_entries:
                    if s32 not in my_friends:
                        continue
                    tkey = f"dm:{owner_uid}:{s32}"
                    if (mid, tkey) in announced_set:
                        continue

                    p_stats = details_map.get(s32) or base_m
                    custom_nm = my_friends[s32]
                    base_nm, eff_diff = player_meta.get(s32, (f"Друг #{s32}", 1))
                    disp_nm = custom_nm or base_nm

                    card = _build_match_card_payload(disp_nm, eff_diff, p_stats)
                    rarity = get_damage_rarity(card["hero_damage"])
                    png_bytes = await render_match_report_card(card)

                    prefix = f"🔥 {rarity['title']}! " if rarity["stars"] >= 3 else "📩 "
                    embed = discord.Embed(
                        title=f"{prefix}Твой друг завершил забег — {'Победа! 🎉' if card['won'] else 'Поражение 💀'}",
                        description=f"Друг: **{disp_nm}** • Герой: **{card['hero_name']}** • Сложность: `{DIFFICULTIES.get(eff_diff, 'Клоун')}`",
                        color=discord.Color.from_rgb(*rarity["accent"]) if rarity["stars"] >= 2 else (discord.Color.green() if card["won"] else discord.Color.red()),
                    )
                    fname = f"dm_{mid}_{s32}.png"
                    embed.set_image(url=f"attachment://{fname}")
                    embed.set_footer(text=f"Match ID: {mid} • Личное уведомление по твоему списку друзей")

                    try:
                        await dm_user.send(embed=embed, file=discord.File(io.BytesIO(png_bytes), filename=fname))
                        async with aiosqlite.connect(DB_PATH) as db:
                            await db.execute(
                                "INSERT OR IGNORE INTO announced_targets (match_id, target_key) VALUES (?, ?)",
                                (mid, tkey),
                            )
                            await db.commit()
                        announced_set.add((mid, tkey))
                    except discord.Forbidden:
                        break
                    except Exception:
                        pass

    @poll_dota_matches.before_loop
    async def before_poll(self):
        await self.wait_until_ready()


bot = BalaganBot()


@bot.tree.command(name="setup", description="Установить главный пульт «Балаган Безумия» в этот канал")
@app_commands.checks.has_permissions(manage_channels=True)
async def setup_hub(interaction: discord.Interaction):
    await ensure_discord_account(interaction.user, interaction.guild_id)
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO guild_settings (guild_id, report_channel_id, public_scope, public_filter, group_party, admin_discord_id)
            VALUES (?, ?, 'members', 'all', 1, ?)
            ON CONFLICT(guild_id) DO UPDATE SET
                report_channel_id = excluded.report_channel_id,
                admin_discord_id = CASE WHEN guild_settings.admin_discord_id = 0 THEN excluded.admin_discord_id ELSE guild_settings.admin_discord_id END
            """,
            (interaction.guild_id, interaction.channel_id, interaction.user.id),
        )
        await db.commit()

    embed = discord.Embed(
        title="🎪 Балаган Безумия — Центр управления",
        description=(
            "Визуальные билды с онлайн-статистикой предметов, **персональный тир-лист сувениров (S/A/B)** для каждого героя, "
            "все 21 рецепт реликвий, 29 героев (20 доступно + 9 Глава 2), прогресс по каждой сложности и отчёты матчей.\n\n"
            "• Админы могут настроить общий чат и антиспам-фильтры командой **`/settings`**."
        ),
        color=discord.Color.from_rgb(245, 158, 11),
    )
    embed.set_thumbnail(url=HUB_BANNER)
    await interaction.channel.send(embed=embed, view=MainHubView())
    await interaction.response.send_message(
        "✅ Пульт установлен! Закрепи сообщение в канале. Настроить автоотчёты сервера можно через **`/settings`**.",
        ephemeral=True,
    )


@bot.tree.command(name="settings", description="Настроить автоотчёты и антиспам общего канала (только для админов)")
@app_commands.checks.has_permissions(manage_channels=True)
async def guild_settings_cmd(interaction: discord.Interaction):
    if not interaction.guild_id:
        await interaction.response.send_message("Эта команда работает только на сервере.", ephemeral=True)
        return

    await ensure_discord_account(interaction.user, interaction.guild_id)
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT report_channel_id, public_scope, public_filter, group_party, admin_discord_id FROM guild_settings WHERE guild_id = ?",
            (interaction.guild_id,),
        )
        row = await cur.fetchone()
        if not row:
            ch_id, scope, p_filter, g_party, adm_id = interaction.channel_id, "members", "all", 1, interaction.user.id
            await db.execute(
                """
                INSERT INTO guild_settings (guild_id, report_channel_id, public_scope, public_filter, group_party, admin_discord_id)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (interaction.guild_id, ch_id, scope, p_filter, g_party, adm_id),
            )
            await db.commit()
        else:
            ch_id, scope, p_filter, g_party, adm_id = row

    view = GuildSettingsView(interaction.guild_id, int(ch_id or 0), scope, p_filter, int(g_party), int(adm_id or interaction.user.id))
    await interaction.response.send_message(embed=view.build_embed(), view=view, ephemeral=True)


@setup_hub.error
@guild_settings_cmd.error
async def admin_cmd_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.MissingPermissions):
        await interaction.response.send_message(
            "❌ Эта команда доступна только администрации (нужны права **«Управлять каналами»**).",
            ephemeral=True,
        )
    else:
        await interaction.response.send_message(f"❌ Ошибка команды: {error}", ephemeral=True)


bot.run(DISCORD_TOKEN)
