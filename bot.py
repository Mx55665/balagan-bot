import os
import re
import io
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
    render_roster_card,
    render_all_relics_card,
    render_relic_card,
    render_progress_card,
    render_compare_card,
    render_match_report_card,
)

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "ВСТАВЬ_СЮДА_ТОКЕН_БОТА")
STEAM_API_KEY = os.getenv("STEAM_API_KEY", "").strip()
DB_PATH = "balagan_bot.db"
STEAM_OFFSET = 76561197960265728


def steam64_to_32(steam_id64: int) -> int:
    return steam_id64 - STEAM_OFFSET


def steam32_to_64(steam_id32: int) -> int:
    return steam_id32 + STEAM_OFFSET


async def resolve_steam_ids(raw_input: str) -> tuple[int, int] | None:
    """Распознаёт SteamID64, короткий Dota Friend ID (Steam32), ссылки на Steam/OpenDota/Dotabuff или ник."""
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
                async with session.get(f"https://api.opendota.com/api/search?q={encoded_q}") as resp:
                    if resp.status == 200:
                        results = await resp.json()
                        if results and isinstance(results, list):
                            s32 = int(results[0]["account_id"])
                            return steam32_to_64(s32), s32
        except Exception:
            pass

    return None


async def fetch_steam_friends(steam64: int) -> tuple[list[int], str | None]:
    """
    Получает список SteamID64 друзей из профиля Steam:
    1) Через официальный ISteamUser/GetFriendList (если задан STEAM_API_KEY)
    2) Через публичную HTML-страницу друзей Steam Community (без ключа при открытом списке друзей)
    """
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
    """Резервное получение ника из HTML-профиля Steam, если OpenDota его не отдал."""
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
) -> dict:
    """
    Глубоко сканирует историю матчей игрока в режиме (game_mode 15/19) из OpenDota API:
    recentMatches + matches?significant=0&limit=100.
    Возвращает сводную статистику, список всех матчей режима и список героев, на которых были победы.
    """
    result = {
        "persona_name": None,
        "found_matches": 0,
        "wins": 0,
        "deaths": 0,
        "latest_match_id": 0,
        "public_visible": False,
        "event_matches": [],     # список словарей матчей режима
        "won_hero_names": set(), # имена доступных героев с победами
    }

    own_session = session is None
    if own_session:
        session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=12))

    try:
        seen_matches: dict[int, dict] = {}

        try:
            async with session.get(f"https://api.opendota.com/api/players/{steam32}/recentMatches") as m_resp:
                if m_resp.status == 200:
                    matches = await m_resp.json()
                    if isinstance(matches, list) and len(matches) > 0:
                        result["public_visible"] = True
                        for m in matches:
                            mid = m.get("match_id")
                            if mid:
                                seen_matches[int(mid)] = m
        except Exception:
            pass

        try:
            async with session.get(
                f"https://api.opendota.com/api/players/{steam32}/matches?significant=0&limit={limit}"
            ) as s_resp:
                if s_resp.status == 200:
                    s_matches = await s_resp.json()
                    if isinstance(s_matches, list) and len(s_matches) > 0:
                        result["public_visible"] = True
                        for m in s_matches:
                            mid = m.get("match_id")
                            if mid and int(mid) not in seen_matches:
                                seen_matches[int(mid)] = m
        except Exception:
            pass

        avail_names_set = set(COURIER_HEROES)
        event_list = []

        for mid, m in sorted(seen_matches.items(), key=lambda kv: kv[0], reverse=True):
            if m.get("game_mode") not in (15, 19):
                continue
            won = (m.get("player_slot", 0) < 128) == bool(m.get("radiant_win"))
            hid = int(m.get("hero_id") or 0)
            deaths = int(m.get("deaths") or 0)
            kills = int(m.get("kills") or 0)
            assists = int(m.get("assists") or 0)
            duration = int(m.get("duration") or 0)
            start_time = int(m.get("start_time") or 0)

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
                "start_time": start_time,
            })

        result["event_matches"] = event_list

        if fetch_profile or result["found_matches"] > 0:
            try:
                async with session.get(f"https://api.opendota.com/api/players/{steam32}") as p_resp:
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
    """
    Загружает полные детали матча из OpenDota /api/matches/{match_id}, сохраняет ВСЕХ участников
    матча в event_match_players (для онлайн-меты предметов и детальных карточек отчёта) и
    возвращает словарь {account_id: player_stats_dict}.
    """
    await ensure_constants()
    if not match_id or match_id <= 0:
        return {}

    # Сначала проверим локальный кэш в SQLite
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
        rows = await cur.fetchall()
        for r in rows:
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
        async with session.get(f"https://api.opendota.com/api/matches/{match_id}") as resp:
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
                    match_id,
                    acc_id,
                    hid,
                    1 if won else 0,
                    kills,
                    deaths,
                    assists,
                    last_hits,
                    hero_dmg,
                    hero_heal,
                    gpm,
                    xpm,
                    net_worth,
                    level,
                    duration,
                    json.dumps([x for x in item_ids if x > 0]),
                    neutral_id,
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


def _build_match_card_payload(
    player_name: str,
    difficulty: int,
    p_stats: dict,
) -> dict:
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


async def _save_event_matches_to_db(db: aiosqlite.Connection, matches_list: list[dict], mark_announced: bool = False) -> None:
    for m in matches_list:
        await db.execute(
            """
            INSERT OR REPLACE INTO event_matches
            (match_id, steam32, hero_id, won, kills, deaths, assists, duration, start_time)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                m["match_id"],
                m["steam32"],
                m["hero_id"],
                m["won"],
                m["kills"],
                m["deaths"],
                m["assists"],
                m["duration"],
                m["start_time"],
            ),
        )
        if mark_announced:
            await db.execute(
                "INSERT OR IGNORE INTO announced_matches (match_id, steam32) VALUES (?, ?)",
                (m["match_id"], m["steam32"]),
            )


async def propagate_shared_match_difficulties() -> int:
    """
    Синхронизирует максимальную пройденную сложность между всеми игроками, которые выигрывали
    совместные ивент-матчи (один и тот же match_id в event_matches с won = 1).
    Устраняет баг, когда друзья застревали на 1-й сложности («Клоун») при совместном прохождении!
    """
    updated_count = 0
    async with aiosqlite.connect(DB_PATH) as db:
        cur_u = await db.execute("SELECT steam32, max_diff FROM users WHERE steam32 > 0")
        diff_map = {int(s32): int(md or 1) for s32, md in await cur_u.fetchall()}

        cur_m = await db.execute(
            "SELECT match_id, steam32 FROM event_matches WHERE won = 1"
        )
        by_match: dict[int, list[int]] = {}
        for mid, s32 in await cur_m.fetchall():
            by_match.setdefault(int(mid), []).append(int(s32))

        # Итеративно распространяем max_diff по общим победным матчам
        changed = True
        while changed:
            changed = False
            for mid, players in by_match.items():
                if len(players) < 2:
                    continue
                valid_p = [p for p in players if p in diff_map]
                if len(valid_p) < 2:
                    continue
                top_diff = max(diff_map[p] for p in valid_p)
                for p in valid_p:
                    if diff_map[p] < top_diff:
                        diff_map[p] = top_diff
                        changed = True

        # Записываем обновлённые сложности обратно в users
        cur_u2 = await db.execute("SELECT steam32, max_diff FROM users WHERE steam32 > 0")
        for s32, old_d in await cur_u2.fetchall():
            new_d = diff_map.get(int(s32), int(old_d or 1))
            if new_d > int(old_d or 1):
                await db.execute("UPDATE users SET max_diff = ? WHERE steam32 = ?", (new_d, int(s32)))
                updated_count += 1
        await db.commit()

    return updated_count


async def parse_recent_event_matches_sample(max_matches: int = 12) -> int:
    """
    Догружает детали до N последних нераспарсенных ивент-матчей из event_matches,
    чтобы наполнять базу онлайн-статистики предметов (Pick% и WR%) реальными матчами режима.
    """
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


def _merge_heroes_json(old_json: str | None, won_heroes: set[str]) -> str:
    try:
        existing = set(json.loads(old_json) if old_json else [])
    except Exception:
        existing = set()
    avail = set(COURIER_HEROES)
    merged = sorted((existing | won_heroes) & avail)
    return json.dumps(merged, ensure_ascii=False)


async def sync_steam_friends_who_played(owner_steam64: int) -> tuple[list[str], str | None]:
    """
    Берёт список друзей из Steam, подробно сканирует матчи каждого друга (как и твои — до 100 игр),
    добавляет ТОЛЬКО друзей, игравших в этот режим, заполняет их закрытых героев и
    синхронизирует сложность по совместным победным матчам!
    """
    await ensure_constants()
    friend_steam64_list, err = await fetch_steam_friends(owner_steam64)
    if err:
        return [], err

    targets = friend_steam64_list[:100]
    sem = asyncio.Semaphore(6)
    timeout = aiohttp.ClientTimeout(total=14)

    async def check_one_friend(session: aiohttp.ClientSession, f64: int):
        f32 = steam64_to_32(f64)
        async with sem:
            info = await fetch_opendota_profile_and_matches(f32, session=session, fetch_profile=False, limit=100)
            return f64, f32, info

    async with aiohttp.ClientSession(timeout=timeout) as session:
        results = await asyncio.gather(*(check_one_friend(session, f64) for f64 in targets))

    valid_friends_32: set[int] = set()
    added_or_updated: list[str] = []

    async with aiosqlite.connect(DB_PATH) as db:
        for f64, f32, info in results:
            if info["found_matches"] <= 0:
                continue

            valid_friends_32.add(f32)
            name = info["persona_name"] or f"Друг #{f32}"

            cur_chk = await db.execute(
                "SELECT discord_id, is_manual, courier_heroes, last_match_id FROM users WHERE steam32 = ?",
                (f32,),
            )
            existing = await cur_chk.fetchone()

            if existing:
                d_id, is_manual, old_heroes_json, old_last = existing
                merged_heroes = _merge_heroes_json(old_heroes_json, info["won_hero_names"])
                await db.execute(
                    """
                    UPDATE users SET
                        discord_name = CASE WHEN ? = 0 AND ? IS NOT NULL THEN ? ELSE discord_name END,
                        wins = MAX(wins, ?),
                        matches = MAX(matches, ?),
                        deaths = MAX(deaths, ?),
                        last_match_id = MAX(last_match_id, ?),
                        courier_heroes = ?
                    WHERE steam32 = ?
                    """,
                    (
                        is_manual,
                        info["persona_name"],
                        name,
                        info["wins"],
                        info["found_matches"],
                        info["deaths"],
                        info["latest_match_id"],
                        merged_heroes,
                        f32,
                    ),
                )
                await _save_event_matches_to_db(db, info["event_matches"], mark_announced=(old_last == 0))
            else:
                merged_heroes = _merge_heroes_json("[]", info["won_hero_names"])
                await db.execute(
                    """
                    INSERT INTO users (
                        discord_id, discord_name, steam64, steam32, max_diff,
                        wins, matches, deaths, last_match_id, courier_heroes, is_manual
                    )
                    VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, 0)
                    """,
                    (
                        -f32,
                        name,
                        f64,
                        f32,
                        info["wins"],
                        info["found_matches"],
                        info["deaths"],
                        info["latest_match_id"],
                        merged_heroes,
                    ),
                )
                await _save_event_matches_to_db(db, info["event_matches"], mark_announced=True)

            added_or_updated.append(f"**{name}** ({info['found_matches']} игр)")

        cur_auto = await db.execute(
            "SELECT discord_id, steam32 FROM users WHERE discord_id < 0 AND COALESCE(is_manual, 0) = 0"
        )
        auto_rows = await cur_auto.fetchall()
        for d_id, s32 in auto_rows:
            if s32 not in valid_friends_32:
                await db.execute("DELETE FROM users WHERE discord_id = ?", (d_id,))

        await db.commit()

    # Синхронизируем сложности по совместным победным матчам и догружаем выборку матчей для онлайн-меты
    await propagate_shared_match_difficulties()
    asyncio.create_task(parse_recent_event_matches_sample(max_matches=10))

    return added_or_updated, None


# --- МОДАЛЬНОЕ ОКНО ПРИВЯЗКИ СВОЕГО STEAM ---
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
        display_name = interaction.user.display_name

        async with aiosqlite.connect(DB_PATH) as db:
            cur_old = await db.execute(
                "SELECT max_diff, wins, matches, deaths, courier_heroes FROM users WHERE steam32 = ? AND discord_id != ?",
                (steam32, interaction.user.id),
            )
            old_row = await cur_old.fetchone()

            if old_row:
                max_diff, old_wins, old_matches, old_deaths, courier_heroes = old_row
                await db.execute("DELETE FROM users WHERE steam32 = ? AND discord_id != ?", (steam32, interaction.user.id))
            else:
                cur_me = await db.execute(
                    "SELECT max_diff, wins, matches, deaths, courier_heroes FROM users WHERE discord_id = ?",
                    (interaction.user.id,),
                )
                me_row = await cur_me.fetchone()
                if me_row:
                    max_diff, old_wins, old_matches, old_deaths, courier_heroes = me_row
                else:
                    max_diff, old_wins, old_matches, old_deaths, courier_heroes = 1, 0, 0, 0, "[]"

            merged_heroes = _merge_heroes_json(courier_heroes, sync_data["won_hero_names"])
            wins = max(old_wins, sync_data["wins"])
            matches = max(old_matches, sync_data["found_matches"])
            deaths = max(old_deaths, sync_data["deaths"])
            latest_id = sync_data["latest_match_id"]

            await db.execute(
                """
                INSERT INTO users (discord_id, discord_name, steam64, steam32, max_diff, wins, matches, deaths, last_match_id, courier_heroes, is_manual)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                ON CONFLICT(discord_id) DO UPDATE SET
                    discord_name = excluded.discord_name,
                    steam64 = excluded.steam64,
                    steam32 = excluded.steam32,
                    wins = MAX(users.wins, excluded.wins),
                    matches = MAX(users.matches, excluded.matches),
                    deaths = MAX(users.deaths, excluded.deaths),
                    last_match_id = MAX(users.last_match_id, excluded.last_match_id),
                    courier_heroes = excluded.courier_heroes,
                    is_manual = 1
                """,
                (interaction.user.id, display_name, steam64, steam32, max_diff, wins, matches, deaths, latest_id, merged_heroes),
            )
            await _save_event_matches_to_db(db, sync_data["event_matches"], mark_announced=True)
            await db.commit()

        friends_found, friends_err = await sync_steam_friends_who_played(steam64)

        dota_nick = f" ({sync_data['persona_name']})" if sync_data["persona_name"] else ""
        if friends_err:
            friends_note = f"\n👥 Друзья Steam: ⚠️ {friends_err}"
        elif friends_found:
            friends_note = (
                f"\n👥 Найдено друзей из Steam, игравших в режим: **{len(friends_found)}** "
                f"({', '.join(friends_found[:5])}{'...' if len(friends_found) > 5 else ''})"
            )
        else:
            friends_note = (
                "\n👥 Среди открытых друзей в Steam пока не найдено публичных матчей этого режима "
                "(можно добавить друга вручную кнопкой **«➕ Добавить друга»**)."
            )

        note = (
            f"Найдено твоих матчей режима: **{sync_data['found_matches']}** (побед на героях: **{len(sync_data['won_hero_names'])}**)."
            if sync_data["found_matches"] > 0
            else "⚠️ В OpenDota пока не видно твоих матчей этого режима (проверь галочку «Общедоступная история матчей» в Dota 2 или записывай забеги вручную)."
        )

        await interaction.followup.send(
            f"✅ Аккаунт привязан{dota_nick}!\n"
            f"**Friend ID:** `{steam32}` • **SteamID64:** `{steam64}`\n{note}{friends_note}",
            ephemeral=True,
        )


# --- МОДАЛЬНОЕ ОКНО РУЧНОГО ДОБАВЛЕНИЯ ДРУГА ---
class AddFriendModal(discord.ui.Modal, title="Добавить друга в Топ сервера"):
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
        resolved = await resolve_steam_ids(self.friend_steam.value)
        if not resolved:
            await interaction.followup.send(
                "❌ Не удалось распознать ID друга. Вставь его **Friend ID** из Dota 2 (цифры из профиля), **SteamID64** или ссылку.",
                ephemeral=True,
            )
            return

        steam64, steam32 = resolved
        sync_data = await fetch_opendota_profile_and_matches(steam32, fetch_profile=True, limit=100)
        name = self.friend_name.value.strip() or sync_data["persona_name"] or f"Игрок #{steam32}"

        async with aiosqlite.connect(DB_PATH) as db:
            cur_exist = await db.execute(
                "SELECT discord_id, courier_heroes FROM users WHERE steam32 = ?", (steam32,)
            )
            exist = await cur_exist.fetchone()
            if exist:
                merged_heroes = _merge_heroes_json(exist[1], sync_data["won_hero_names"])
                await db.execute(
                    """
                    UPDATE users SET
                        discord_name = ?,
                        wins = MAX(wins, ?),
                        matches = MAX(matches, ?),
                        deaths = MAX(deaths, ?),
                        last_match_id = MAX(last_match_id, ?),
                        courier_heroes = ?,
                        is_manual = 1
                    WHERE steam32 = ?
                    """,
                    (
                        name,
                        sync_data["wins"],
                        sync_data["found_matches"],
                        sync_data["deaths"],
                        sync_data["latest_match_id"],
                        merged_heroes,
                        steam32,
                    ),
                )
            else:
                merged_heroes = _merge_heroes_json("[]", sync_data["won_hero_names"])
                await db.execute(
                    """
                    INSERT INTO users (discord_id, discord_name, steam64, steam32, max_diff, wins, matches, deaths, last_match_id, courier_heroes, is_manual)
                    VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, ?, 1)
                    """,
                    (
                        -steam32,
                        name,
                        steam64,
                        steam32,
                        sync_data["wins"],
                        sync_data["found_matches"],
                        sync_data["deaths"],
                        sync_data["latest_match_id"],
                        merged_heroes,
                    ),
                )
            await _save_event_matches_to_db(db, sync_data["event_matches"], mark_announced=True)
            await db.commit()

        await propagate_shared_match_difficulties()

        await interaction.followup.send(
            f"✅ Друг **{name}** (`ID: {steam32}`) добавлен в **Топ друзей** и список сравнения!\n"
            f"Найдено матчей режима: **{sync_data['found_matches']}** (героев с победами: **{len(sync_data['won_hero_names'])}**).",
            ephemeral=True,
        )


# --- МОДАЛЬНОЕ ОКНО ЗАПИСИ ЗАБЕГА ВРУЧНУЮ (С ПОДДЕРЖКОЙ ГЕРОЯ И УРОНА ДЛЯ КАРТОЧКИ) ---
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
                "SELECT max_diff, courier_heroes FROM users WHERE discord_id = ?", (interaction.user.id,)
            )
            row = await cur.fetchone()
            if not row:
                init_heroes = [matched_hero_name] if (won and raw_hero and matched_hero_name in COURIER_HEROES) else []
                await db.execute(
                    """
                    INSERT INTO users (discord_id, discord_name, steam64, steam32, max_diff, wins, matches, deaths, courier_heroes, is_manual)
                    VALUES (?, ?, 0, 0, ?, ?, 1, ?, ?, 1)
                    """,
                    (
                        interaction.user.id,
                        interaction.user.display_name,
                        diff if won else 1,
                        won,
                        deaths,
                        json.dumps(init_heroes, ensure_ascii=False),
                    ),
                )
            else:
                new_max_diff = max(row[0], diff) if won else row[0]
                merged_h = (
                    _merge_heroes_json(row[1], {matched_hero_name})
                    if (won and raw_hero and matched_hero_name in COURIER_HEROES)
                    else (row[1] or "[]")
                )
                await db.execute(
                    """
                    UPDATE users SET
                        discord_name = ?,
                        max_diff = ?,
                        wins = wins + ?,
                        matches = matches + 1,
                        deaths = deaths + ?,
                        courier_heroes = ?
                    WHERE discord_id = ?
                    """,
                    (interaction.user.display_name, new_max_diff, won, deaths, merged_h, interaction.user.id),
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
# ИНТЕРФЕЙС: ВИЗУАЛЬНАЯ МЕТА И БИЛДЫ (20 ДОСТУПНЫХ + 9 ГЛАВА 2 + АКТИВНЫЕ КНОПКИ)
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
    def __init__(self, hero_key: str = "largo", mode: str = "meta_build", show_roster: bool = False):
        super().__init__(timeout=300)
        self.hero_key = hero_key
        self.mode = mode
        self.show_roster = show_roster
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

        # Визуальное выделение именно нажатой/активной кнопки синим цветом!
        self.meta_btn.style = (
            discord.ButtonStyle.primary
            if (not self.show_roster and self.mode == "meta_build")
            else discord.ButtonStyle.secondary
        )
        self.save_btn.style = (
            discord.ButtonStyle.primary
            if (not self.show_roster and self.mode == "save_build")
            else discord.ButtonStyle.secondary
        )
        self.roster_btn.style = (
            discord.ButtonStyle.primary
            if self.show_roster
            else discord.ButtonStyle.secondary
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
        self._sync_selects_and_buttons()
        embed, file = await self.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=self)

    @discord.ui.button(label="🛡️ Сейв-билд", style=discord.ButtonStyle.secondary, row=2)
    async def save_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        self.mode = "save_build"
        self.show_roster = False
        self._sync_selects_and_buttons()
        embed, file = await self.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=self)

    @discord.ui.button(label="🖼️ Все 29 героев", style=discord.ButtonStyle.secondary, row=2)
    async def roster_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        self.show_roster = True
        self._sync_selects_and_buttons()
        embed, file = await self.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=self)

    @discord.ui.button(label="🔄 Онлайн-мета", style=discord.ButtonStyle.secondary, row=2)
    async def refresh_meta_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        await ensure_constants(force=True)
        await parse_recent_event_matches_sample(max_matches=6)
        clear_card_cache()
        self.show_roster = False
        self._sync_selects_and_buttons()
        embed, file = await self.render_payload(force_meta=True)
        await interaction.edit_original_response(embed=embed, attachments=[file], view=self)


# ==============================================================================
# ИНТЕРФЕЙС: ВИЗУАЛЬНЫЙ КРАФТ РЕЛИКВИЙ (СРАЗУ ОБЩИЙ СПИСОК 21 РЕЛИКВИЙ + ВЫБОР)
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
        self.all_btn.style = (
            discord.ButtonStyle.primary if self.show_all else discord.ButtonStyle.secondary
        )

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


# --- ВСПОМОГАТЕЛЬНАЯ ФУНКЦИЯ: ОТЧЁТ ПО ПОСЛЕДНЕМУ ИВЕНТ-МАТЧУ ИГРОКА ---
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
        # Пробуем подтянуть напрямую из OpenDota
        info = await fetch_opendota_profile_and_matches(steam32, fetch_profile=False, limit=40)
        if not info["event_matches"]:
            await interaction.followup.send(
                f"У **{player_name}** пока не найдено публичных матчей режима в OpenDota.",
                ephemeral=True,
            )
            return
        async with aiosqlite.connect(DB_PATH) as db:
            await _save_event_matches_to_db(db, info["event_matches"], mark_announced=True)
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


# --- ИНТЕРФЕЙС: МОЙ ПРОГРЕСС ---
class CourierHeroSelect(discord.ui.Select):
    def __init__(self, completed: list[str]):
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
            placeholder="Отметь героев, на которых закрыт «Арлекин» (20 героев)...",
            min_values=0,
            max_values=len(COURIER_HEROES),
            options=options,
            row=0,
        )

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        selected = self.values
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE users SET courier_heroes = ? WHERE discord_id = ?",
                (json.dumps(selected, ensure_ascii=False), interaction.user.id),
            )
            await db.commit()
            cur = await db.execute(
                "SELECT max_diff, wins, matches, deaths FROM users WHERE discord_id = ?",
                (interaction.user.id,),
            )
            row = await cur.fetchone()

        view: ProgressView = self.view
        view.completed = selected
        if row:
            view.max_diff, view.wins, view.matches, view.deaths = row
        for opt in self.options:
            opt.default = (opt.value in selected)
            opt.emoji = "✅" if opt.value in selected else "⬜"
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


class DifficultySelect(discord.ui.Select):
    def __init__(self, current_diff: int):
        options = [
            discord.SelectOption(
                label=f"{lvl}. {name}",
                value=str(lvl),
                description=f"Максимальная сложность: {name}",
                default=(lvl == current_diff),
            )
            for lvl, name in DIFFICULTIES.items()
        ]
        super().__init__(placeholder="Выбери максимальную сложность...", options=options, row=1)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        new_diff = int(self.values[0])
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE users SET max_diff = ? WHERE discord_id = ?",
                (new_diff, interaction.user.id),
            )
            await db.commit()
            cur = await db.execute(
                "SELECT courier_heroes, wins, matches, deaths FROM users WHERE discord_id = ?",
                (interaction.user.id,),
            )
            row = await cur.fetchone()

        # Автоматически подтягиваем сложность друзьям, которые выигрывали общие матчи с тобой!
        await propagate_shared_match_difficulties()

        view: ProgressView = self.view
        view.max_diff = new_diff
        if row:
            view.completed = json.loads(row[0]) if row[0] else []
            view.wins, view.matches, view.deaths = row[1], row[2], row[3]
        for opt in self.options:
            opt.default = (int(opt.value) == new_diff)
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


class ProgressView(discord.ui.View):
    def __init__(self, user: discord.abc.User, completed: list[str], max_diff: int, wins: int, matches: int, deaths: int, steam32: int = 0):
        super().__init__(timeout=300)
        self.user = user
        self.completed = completed
        self.max_diff = max_diff
        self.wins = wins
        self.matches = matches
        self.deaths = deaths
        self.steam32 = steam32
        self.add_item(CourierHeroSelect(completed))
        self.add_item(DifficultySelect(max_diff))

    async def render_payload(self) -> tuple[discord.Embed, discord.File]:
        png_bytes = await render_progress_card(
            self.user.display_name,
            self.completed,
            self.max_diff,
            self.wins,
            self.matches,
            self.deaths,
        )
        file = discord.File(io.BytesIO(png_bytes), filename="progress.png")
        embed = discord.Embed(
            title=f"🎫 Прогресс: {self.user.display_name}",
            color=discord.Color.green(),
        )
        embed.set_image(url="attachment://progress.png")
        return embed, file

    @discord.ui.button(label="📝 Записать забег", style=discord.ButtonStyle.primary, row=2)
    async def log_run_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(LogRunModal())

    @discord.ui.button(label="📋 Последний матч", style=discord.ButtonStyle.secondary, row=2)
    async def last_match_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await send_latest_match_card(interaction, self.steam32, self.user.display_name, self.max_diff)

    @discord.ui.button(label="🔄 Синхронизировать Dota", style=discord.ButtonStyle.secondary, row=2)
    async def sync_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        await ensure_constants()
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "SELECT steam64, steam32, courier_heroes FROM users WHERE discord_id = ?",
                (interaction.user.id,),
            )
            row = await cur.fetchone()
            if not row or not row[1]:
                await interaction.followup.send("Сначала привяжи Steam через **«🔗 Привязать Steam»**.", ephemeral=True)
                return
            steam64, steam32, old_heroes = row[0], row[1], row[2]
            sync_data = await fetch_opendota_profile_and_matches(steam32, fetch_profile=True, limit=100)
            merged_heroes = _merge_heroes_json(old_heroes, sync_data["won_hero_names"])
            await db.execute(
                """
                UPDATE users SET
                    wins = MAX(wins, ?),
                    matches = MAX(matches, ?),
                    deaths = MAX(deaths, ?),
                    last_match_id = MAX(last_match_id, ?),
                    courier_heroes = ?
                WHERE discord_id = ?
                """,
                (
                    sync_data["wins"],
                    sync_data["found_matches"],
                    sync_data["deaths"],
                    sync_data["latest_match_id"],
                    merged_heroes,
                    interaction.user.id,
                ),
            )
            await _save_event_matches_to_db(db, sync_data["event_matches"], mark_announced=True)
            await db.commit()

        friends_found, friends_err = await sync_steam_friends_who_played(steam64)
        synced_diffs = await propagate_shared_match_difficulties()
        if friends_err:
            friends_txt = f"\n👥 Друзья Steam: ⚠️ {friends_err}"
        elif friends_found:
            friends_txt = f"\n👥 Друзей из Steam, игравших в режим: **{len(friends_found)}** (синхронизировано сложностей по общим играм: **{synced_diffs}**)."
        else:
            friends_txt = ""

        await interaction.followup.send(
            f"🔄 Синхронизация завершена! Твоих матчей режима: **{sync_data['found_matches']}** "
            f"(закрытых героев: **{len(json.loads(merged_heroes))}**).{friends_txt}",
            ephemeral=True,
        )


# --- ИНТЕРФЕЙС: ПРОГРЕСС ДРУЗЕЙ ---
class FriendProgressSelect(discord.ui.Select):
    def __init__(self, friends: list, selected_id: int):
        options = []
        for f_id, name, steam32, max_diff, wins, matches, deaths, courier_json in friends[:25]:
            done = len(json.loads(courier_json)) if courier_json else 0
            diff_name = DIFFICULTIES.get(max_diff, "Клоун")
            options.append(
                discord.SelectOption(
                    label=f"{name} • {diff_name} ({done}/{len(COURIER_HEROES)})"[:100],
                    value=str(f_id),
                    description=f"WR: {int((wins / matches) * 100) if matches > 0 else 0}% ({wins}/{matches}) • Смертей: {deaths}",
                    default=(f_id == selected_id),
                )
            )
        super().__init__(placeholder="Выбери друга для просмотра его прогресса...", options=options, row=0)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        view: FriendProgressView = self.view
        view.selected_id = int(self.values[0])
        view._sync_selects()
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


class FriendDifficultySelect(discord.ui.Select):
    def __init__(self, current_diff: int):
        options = [
            discord.SelectOption(
                label=f"Сложность друга: {lvl}. {name}",
                value=str(lvl),
                description=f"Установить другу сложность: {name}",
                default=(lvl == current_diff),
            )
            for lvl, name in DIFFICULTIES.items()
        ]
        super().__init__(placeholder="Изменить сложность выбранного друга...", options=options, row=1)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        new_diff = int(self.values[0])
        view: FriendProgressView = self.view
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE users SET max_diff = ? WHERE discord_id = ?",
                (new_diff, view.selected_id),
            )
            await db.commit()
            cur = await db.execute(
                "SELECT discord_id, discord_name, steam32, max_diff, wins, matches, deaths, courier_heroes FROM users WHERE discord_id != ?",
                (interaction.user.id,),
            )
            view.friends = await cur.fetchall()
        await propagate_shared_match_difficulties()
        view._sync_selects()
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


class FriendProgressView(discord.ui.View):
    def __init__(self, friends: list, selected_id: int, viewer_id: int, avatar_url: str):
        super().__init__(timeout=300)
        self.friends = friends
        self.selected_id = selected_id
        self.viewer_id = viewer_id
        self.avatar_url = avatar_url
        self.friend_select = FriendProgressSelect(friends, selected_id)
        self.diff_select = FriendDifficultySelect(self._get_selected()[3])
        self.add_item(self.friend_select)
        self.add_item(self.diff_select)

    def _get_selected(self):
        for f in self.friends:
            if f[0] == self.selected_id:
                return f
        return self.friends[0]

    def _sync_selects(self):
        sel = self._get_selected()
        for opt in self.friend_select.options:
            opt.default = (int(opt.value) == self.selected_id)
        for opt in self.diff_select.options:
            opt.default = (int(opt.value) == sel[3])

    async def render_payload(self) -> tuple[discord.Embed, discord.File]:
        f_id, name, steam32, max_diff, wins, matches, deaths, courier_json = self._get_selected()
        completed = json.loads(courier_json) if courier_json else []
        png_bytes = await render_progress_card(name, completed, max_diff, wins, matches, deaths)
        file = discord.File(io.BytesIO(png_bytes), filename="friend_progress.png")
        id_label = f" • ID: {steam32}" if steam32 and steam32 > 0 else ""
        embed = discord.Embed(
            title=f"👥 Прогресс друга: {name}{id_label}",
            color=discord.Color.blurple(),
        )
        embed.set_image(url="attachment://friend_progress.png")
        return embed, file

    @discord.ui.button(label="⚔️ Сравнить со мной", style=discord.ButtonStyle.primary, row=2)
    async def compare_me_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "SELECT discord_id, discord_name, steam32, max_diff, wins, matches, deaths, courier_heroes FROM users WHERE discord_id = ?",
                (interaction.user.id,),
            )
            me = await cur.fetchone()
        if not me:
            me = (interaction.user.id, interaction.user.display_name, 0, 1, 0, 0, 0, "[]")
        friend = self._get_selected()
        view = CompareView(me, self.friends, friend[0], interaction.user.display_avatar.url)
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)

    @discord.ui.button(label="📋 Последний матч друга", style=discord.ButtonStyle.secondary, row=2)
    async def friend_last_match_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        _, name, steam32, max_diff, _, _, _, _ = self._get_selected()
        await send_latest_match_card(interaction, steam32, name, max_diff)


# --- ИНТЕРФЕЙС: ВИЗУАЛЬНОЕ СРАВНЕНИЕ С ДРУГОМ ---
class CompareFriendSelect(discord.ui.Select):
    def __init__(self, friends: list, selected_id: int):
        options = []
        for f_id, name, steam32, max_diff, wins, matches, deaths, courier_json in friends[:25]:
            diff_name = DIFFICULTIES.get(max_diff, "Клоун")
            done = len(json.loads(courier_json)) if courier_json else 0
            options.append(
                discord.SelectOption(
                    label=f"Сравнить с: {name}"[:100],
                    value=str(f_id),
                    description=f"Сложность: {diff_name} • Курьер: {done}/{len(COURIER_HEROES)}",
                    default=(f_id == selected_id),
                )
            )
        super().__init__(placeholder="Выбери друга для сравнения...", options=options, row=0)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        view: CompareView = self.view
        view.selected_id = int(self.values[0])
        for opt in self.options:
            opt.default = (int(opt.value) == view.selected_id)
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


class CompareView(discord.ui.View):
    def __init__(self, me_row: tuple, friends: list, selected_id: int, avatar_url: str):
        super().__init__(timeout=300)
        self.me_row = me_row
        self.friends = friends
        self.selected_id = selected_id
        self.avatar_url = avatar_url
        self.add_item(CompareFriendSelect(friends, selected_id))

    def _get_friend(self):
        for f in self.friends:
            if f[0] == self.selected_id:
                return f
        return self.friends[0]

    async def render_payload(self) -> tuple[discord.Embed, discord.File]:
        _, my_name, _, my_diff, my_wins, my_matches, my_deaths, my_heroes_json = self.me_row
        _, fr_name, _, fr_diff, fr_wins, fr_matches, fr_deaths, fr_heroes_json = self._get_friend()

        my_heroes = json.loads(my_heroes_json) if my_heroes_json else []
        fr_heroes = json.loads(fr_heroes_json) if fr_heroes_json else []

        png_bytes = await render_compare_card(
            my_name, my_diff, my_wins, my_matches, my_deaths, my_heroes,
            fr_name, fr_diff, fr_wins, fr_matches, fr_deaths, fr_heroes,
        )
        file = discord.File(io.BytesIO(png_bytes), filename="compare.png")
        embed = discord.Embed(
            title=f"⚔️ {my_name} vs {fr_name}",
            color=discord.Color.orange(),
        )
        embed.set_image(url="attachment://compare.png")
        return embed, file


# --- ИНТЕРФЕЙС: УДАЛЕНИЕ ДРУГА ---
class RemoveFriendSelect(discord.ui.Select):
    def __init__(self, removable: list):
        options = [
            discord.SelectOption(
                label=f"{name} (ID: {steam32})"[:100],
                value=str(d_id),
                description="Удалить из таблицы друзей",
            )
            for d_id, name, steam32 in removable[:25]
        ]
        super().__init__(placeholder="Выбери друга для удаления...", options=options)

    async def callback(self, interaction: discord.Interaction):
        target_id = int(self.values[0])
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("DELETE FROM users WHERE discord_id = ?", (target_id,))
            await db.commit()
        await interaction.response.edit_message(content="🗑️ Игрок удалён из списка друзей.", embed=None, view=None)


class RemoveFriendView(discord.ui.View):
    def __init__(self, removable: list):
        super().__init__(timeout=120)
        self.add_item(RemoveFriendSelect(removable))


# --- ИНТЕРФЕЙС: ТОП ДРУЗЕЙ ---
class LeaderboardView(discord.ui.View):
    def __init__(self, rows: list, avatar_url: str, sort_by: str = "diff"):
        super().__init__(timeout=300)
        self.rows = rows
        self.avatar_url = avatar_url
        self.sort_by = sort_by
        self._sync_sort_buttons()

    def _sync_sort_buttons(self):
        self.sort_diff.style = discord.ButtonStyle.primary if self.sort_by == "diff" else discord.ButtonStyle.secondary
        self.sort_wr.style = discord.ButtonStyle.primary if self.sort_by == "winrate" else discord.ButtonStyle.secondary
        self.sort_deaths.style = discord.ButtonStyle.primary if self.sort_by == "deaths" else discord.ButtonStyle.danger

    async def _reload_rows(self):
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "SELECT discord_name, steam32, max_diff, wins, matches, deaths FROM users"
            )
            self.rows = await cur.fetchall()

    def build_embed(self) -> discord.Embed:
        if self.sort_by == "diff":
            title = "🏆 Топ друзей — Максимальная сложность"
            sorted_rows = sorted(self.rows, key=lambda r: (r[2], r[3]), reverse=True)
        elif self.sort_by == "winrate":
            title = "📈 Топ друзей — Винрейт в режиме"
            sorted_rows = sorted(
                self.rows, key=lambda r: (r[3] / r[4] if r[4] > 0 else 0), reverse=True
            )
        else:
            title = "💀 Антитоп друзей — Смерти в забегах"
            sorted_rows = sorted(self.rows, key=lambda r: r[5], reverse=True)

        lines = []
        for idx, (name, steam32, max_diff, wins, matches, deaths) in enumerate(sorted_rows, 1):
            wr = int((wins / matches) * 100) if matches > 0 else 0
            diff_name = DIFFICULTIES.get(max_diff, "Клоун")
            medal = {1: "🥇", 2: "🥈", 3: "🥉"}.get(idx, f"**{idx}.**")
            lines.append(
                f"{medal} **{name}** — `{diff_name}` • WR: **{wr}%** ({wins}/{matches}) • 💀 **{deaths}**"
            )

        embed = discord.Embed(
            title=title,
            description="\n".join(lines) if lines else "Пока никого нет. Привяжи Steam — друзья, игравшие в режим, подтянутся автоматически!",
            color=discord.Color.gold(),
        )
        embed.set_thumbnail(url=self.avatar_url)
        embed.set_footer(text="Друзья из Steam, игравшие в режим • Сложность синхронизируется по совместным победам")
        return embed

    @discord.ui.button(label="🏆 По сложности", style=discord.ButtonStyle.primary, row=0)
    async def sort_diff(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._reload_rows()
        self.sort_by = "diff"
        self._sync_sort_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="📈 По винрейту", style=discord.ButtonStyle.secondary, row=0)
    async def sort_wr(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._reload_rows()
        self.sort_by = "winrate"
        self._sync_sort_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="💀 По смертям", style=discord.ButtonStyle.danger, row=0)
    async def sort_deaths(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._reload_rows()
        self.sort_by = "deaths"
        self._sync_sort_buttons()
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="➕ Добавить друга", style=discord.ButtonStyle.success, row=1)
    async def add_friend_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AddFriendModal())

    @discord.ui.button(label="🔄 Обновить из друзей Steam", style=discord.ButtonStyle.secondary, row=1)
    async def refresh_friends_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute("SELECT steam64, steam32, courier_heroes FROM users WHERE discord_id = ?", (interaction.user.id,))
            row = await cur.fetchone()
        if not row or not row[0]:
            await interaction.followup.send("Сначала привяжи свой Steam через **«🔗 Привязать Steam»**!", ephemeral=True)
            return

        # Сначала подробно обновим и твои матчи, чтобы все совместные match_id были в базе
        my_sync = await fetch_opendota_profile_and_matches(row[1], fetch_profile=False, limit=100)
        async with aiosqlite.connect(DB_PATH) as db:
            merged_h = _merge_heroes_json(row[2], my_sync["won_hero_names"])
            await db.execute(
                """
                UPDATE users SET
                    wins = MAX(wins, ?),
                    matches = MAX(matches, ?),
                    deaths = MAX(deaths, ?),
                    last_match_id = MAX(last_match_id, ?),
                    courier_heroes = ?
                WHERE discord_id = ?
                """,
                (my_sync["wins"], my_sync["found_matches"], my_sync["deaths"], my_sync["latest_match_id"], merged_h, interaction.user.id),
            )
            await _save_event_matches_to_db(db, my_sync["event_matches"], mark_announced=True)
            await db.commit()

        added, err = await sync_steam_friends_who_played(row[0])
        if err:
            await interaction.followup.send(f"⚠️ {err}", ephemeral=True)
            return

        synced_d = await propagate_shared_match_difficulties()
        msg = (
            f"✅ Обновлено друзей из Steam, игравших в режим: {', '.join(added)}!\n"
            f"Синхронизировано сложностей по совместным победам: **{synced_d}**."
            if added
            else "ℹ️ Среди открытых друзей в Steam пока не найдено публичных матчей этого режима."
        )
        await interaction.followup.send(msg, ephemeral=True)

    @discord.ui.button(label="🗑️ Удалить друга", style=discord.ButtonStyle.secondary, row=1)
    async def remove_friend_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "SELECT discord_id, discord_name, steam32 FROM users WHERE discord_id != ?",
                (interaction.user.id,),
            )
            removable = await cur.fetchall()
        if not removable:
            await interaction.response.send_message("В списке пока нет других игроков для удаления.", ephemeral=True)
            return
        await interaction.response.send_message(view=RemoveFriendView(removable), ephemeral=True)


# --- ГЛАВНЫЙ ПУЛЬТ (ЗАКРЕПЛЯЕТСЯ В КАНАЛЕ) ---
class MainHubView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Топ друзей", emoji="🏆", style=discord.ButtonStyle.primary, custom_id="hub_top", row=0)
    async def btn_top(self, interaction: discord.Interaction, button: discord.ui.Button):
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "SELECT discord_name, steam32, max_diff, wins, matches, deaths FROM users"
            )
            rows = await cur.fetchall()
        view = LeaderboardView(rows, interaction.user.display_avatar.url)
        await interaction.response.send_message(embed=view.build_embed(), view=view, ephemeral=True)

    @discord.ui.button(label="Мета и билды", emoji="📊", style=discord.ButtonStyle.secondary, custom_id="hub_builds", row=0)
    async def btn_builds(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        view = BuildsView()
        embed, file = await view.render_payload()
        await interaction.followup.send(embed=embed, file=file, view=view, ephemeral=True)

    @discord.ui.button(label="Крафт реликвий", emoji="⚒️", style=discord.ButtonStyle.secondary, custom_id="hub_craft", row=0)
    async def btn_craft(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        # Сразу открываем общую визуальную таблицу всех 21 реликвий!
        view = CraftView(selected_key=None, show_all=True)
        embed, file = await view.render_payload()
        await interaction.followup.send(embed=embed, file=file, view=view, ephemeral=True)

    @discord.ui.button(label="Мой прогресс", emoji="🎫", style=discord.ButtonStyle.success, custom_id="hub_progress", row=1)
    async def btn_progress(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "SELECT courier_heroes, max_diff, wins, matches, deaths, steam32 FROM users WHERE discord_id = ?",
                (interaction.user.id,),
            )
            row = await cur.fetchone()
            if not row:
                await db.execute(
                    """
                    INSERT INTO users (discord_id, discord_name, steam64, steam32, max_diff, wins, matches, deaths, courier_heroes, is_manual)
                    VALUES (?, ?, 0, 0, 1, 0, 0, 0, '[]', 1)
                    """,
                    (interaction.user.id, interaction.user.display_name),
                )
                await db.commit()
                completed, max_diff, wins, matches, deaths, steam32 = [], 1, 0, 0, 0, 0
            else:
                completed = json.loads(row[0]) if row[0] else []
                max_diff, wins, matches, deaths, steam32 = row[1], row[2], row[3], row[4], row[5] or 0

        view = ProgressView(interaction.user, completed, max_diff, wins, matches, deaths, steam32=steam32)
        embed, file = await view.render_payload()
        await interaction.followup.send(embed=embed, file=file, view=view, ephemeral=True)

    @discord.ui.button(label="Прогресс друзей", emoji="👥", style=discord.ButtonStyle.secondary, custom_id="hub_friends_progress", row=1)
    async def btn_friends_progress(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "SELECT discord_id, discord_name, steam32, max_diff, wins, matches, deaths, courier_heroes FROM users WHERE discord_id != ?",
                (interaction.user.id,),
            )
            friends = await cur.fetchall()

        if not friends:
            await interaction.followup.send(
                "Пока в списке нет друзей. Привяжи Steam (друзья, игравшие в режим, подтянутся автоматически) или нажми **«➕ Добавить друга»**!",
                ephemeral=True,
            )
            return

        view = FriendProgressView(friends, friends[0][0], interaction.user.id, interaction.user.display_avatar.url)
        embed, file = await view.render_payload()
        await interaction.followup.send(embed=embed, file=file, view=view, ephemeral=True)

    @discord.ui.button(label="Сравнить с другом", emoji="⚔️", style=discord.ButtonStyle.secondary, custom_id="hub_compare", row=1)
    async def btn_compare(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            cur_me = await db.execute(
                "SELECT discord_id, discord_name, steam32, max_diff, wins, matches, deaths, courier_heroes FROM users WHERE discord_id = ?",
                (interaction.user.id,),
            )
            me = await cur_me.fetchone()
            if not me:
                await db.execute(
                    """
                    INSERT INTO users (discord_id, discord_name, steam64, steam32, max_diff, wins, matches, deaths, courier_heroes, is_manual)
                    VALUES (?, ?, 0, 0, 1, 0, 0, 0, '[]', 1)
                    """,
                    (interaction.user.id, interaction.user.display_name),
                )
                await db.commit()
                me = (interaction.user.id, interaction.user.display_name, 0, 1, 0, 0, 0, "[]")

            cur_fr = await db.execute(
                "SELECT discord_id, discord_name, steam32, max_diff, wins, matches, deaths, courier_heroes FROM users WHERE discord_id != ?",
                (interaction.user.id,),
            )
            friends = await cur_fr.fetchall()

        if not friends:
            await interaction.followup.send(
                "Пока не с кем сравнивать — привяжи Steam или нажми **«➕ Добавить друга»**.",
                ephemeral=True,
            )
            return

        view = CompareView(me, friends, friends[0][0], interaction.user.display_avatar.url)
        embed, file = await view.render_payload()
        await interaction.followup.send(embed=embed, file=file, view=view, ephemeral=True)

    @discord.ui.button(label="Привязать Steam", emoji="🔗", style=discord.ButtonStyle.secondary, custom_id="hub_link", row=2)
    async def btn_link(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(LinkSteamModal())

    @discord.ui.button(label="Добавить друга", emoji="➕", style=discord.ButtonStyle.secondary, custom_id="hub_add_friend", row=2)
    async def btn_add_friend(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AddFriendModal())


# ==============================================================================
# КЛАСС БОТА, ФОНОВЫЕ ОТЧЁТЫ МАТЧЕЙ (С ВИЗУАЛЬНОЙ КАРТОЧКОЙ И РЕДКИМ УРОНОМ)
# ==============================================================================
class BalaganBot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)
        self._tick_counter = 0

    async def setup_hook(self):
        await ensure_cyrillic_fonts()
        await ensure_constants()
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    discord_id INTEGER PRIMARY KEY,
                    discord_name TEXT,
                    steam64 INTEGER,
                    steam32 INTEGER,
                    max_diff INTEGER DEFAULT 1,
                    wins INTEGER DEFAULT 0,
                    matches INTEGER DEFAULT 0,
                    deaths INTEGER DEFAULT 0,
                    last_match_id INTEGER DEFAULT 0,
                    courier_heroes TEXT DEFAULT '[]',
                    is_manual INTEGER DEFAULT 0
                )
                """
            )
            try:
                await db.execute("ALTER TABLE users ADD COLUMN is_manual INTEGER DEFAULT 0")
            except Exception:
                pass

            await db.execute(
                """
                CREATE TABLE IF NOT EXISTS config (
                    guild_id INTEGER PRIMARY KEY,
                    report_channel_id INTEGER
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
                CREATE TABLE IF NOT EXISTS announced_matches (
                    match_id INTEGER,
                    steam32 INTEGER,
                    PRIMARY KEY (match_id, steam32)
                )
                """
            )
            await db.commit()

        self.add_view(MainHubView())
        await self.tree.sync()
        self.poll_dota_matches.start()

    @tasks.loop(minutes=3)
    async def poll_dota_matches(self):
        """
        Проверяет ВСЕ новые матчи режима (как твои, так и друзей), не пропускает их даже если
        следом был сыгран обычный матч Dota 2, отправляет внутриигровую карточку отчёта с
        выделением редкого/аномального урона и периодически обновляет друзей из Steam и онлайн-мету.
        """
        self._tick_counter += 1
        await ensure_constants()

        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "SELECT discord_id, discord_name, steam64, steam32, max_diff, last_match_id, courier_heroes FROM users WHERE steam32 > 0"
            )
            users = await cur.fetchall()
            cur_ch = await db.execute("SELECT report_channel_id FROM config")
            ch_rows = await cur_ch.fetchall()

        if not users:
            return

        # Раз в 15 минут (или при первом тике) обновляем список друзей Steam и сложности по общим матчам
        if self._tick_counter == 1 or self._tick_counter % 5 == 0:
            for discord_id, _, steam64, _, _, _, _ in users:
                if discord_id > 0 and steam64 and steam64 > STEAM_OFFSET:
                    await sync_steam_friends_who_played(steam64)
            await propagate_shared_match_difficulties()

        # Раз в 6 часов (120 тиков по 3 мин) фоново обновляем онлайн-мету
        if self._tick_counter % 120 == 0:
            await refresh_all_online_meta(db_path=DB_PATH)
            clear_card_cache()

        channels = [self.get_channel(r[0]) for r in ch_rows if self.get_channel(r[0])]
        if not channels:
            return

        timeout = aiohttp.ClientTimeout(total=12)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for discord_id, name, _, steam32, max_diff, last_match_id, old_heroes_json in users:
                info = await fetch_opendota_profile_and_matches(steam32, session=session, fetch_profile=False, limit=15)
                ev_matches = info["event_matches"]
                if not ev_matches:
                    continue

                # Если это первый проход (last_match_id == 0) — просто фиксируем историю без спама
                if last_match_id == 0:
                    max_mid = ev_matches[0]["match_id"]
                    async with aiosqlite.connect(DB_PATH) as db:
                        await _save_event_matches_to_db(db, ev_matches, mark_announced=True)
                        await db.execute(
                            "UPDATE users SET last_match_id = ? WHERE discord_id = ?",
                            (max_mid, discord_id),
                        )
                        await db.commit()
                    continue

                # Находим ВСЕ новые неразосланные матчи режима (даже если после них был обычный матч!)
                async with aiosqlite.connect(DB_PATH) as db:
                    cur_ann = await db.execute(
                        "SELECT match_id FROM announced_matches WHERE steam32 = ?", (steam32,)
                    )
                    announced_set = {int(r[0]) for r in await cur_ann.fetchall()}

                new_matches = [
                    m for m in sorted(ev_matches, key=lambda x: x["match_id"])
                    if m["match_id"] > last_match_id and m["match_id"] not in announced_set
                ]

                if not new_matches:
                    continue

                newest_mid = max(m["match_id"] for m in new_matches)
                for m in new_matches:
                    mid = m["match_id"]
                    won = bool(m["won"])
                    deaths = m["deaths"]
                    hid = m["hero_id"]
                    hinfo = get_hero_info_by_id(hid)

                    # Тянем полную статистику матча (урон, крипы, GPM/XPM, предметы)
                    players_map = await fetch_and_store_full_match_details(mid, session=session)
                    p_stats = players_map.get(steam32) or m

                    async with aiosqlite.connect(DB_PATH) as db:
                        await _save_event_matches_to_db(db, [m], mark_announced=True)
                        won_set = {hinfo["name"]} if (won and hinfo["name"] in COURIER_HEROES) else set()
                        merged_h = _merge_heroes_json(old_heroes_json, won_set)
                        old_heroes_json = merged_h
                        await db.execute(
                            """
                            UPDATE users SET
                                last_match_id = MAX(last_match_id, ?),
                                matches = matches + 1,
                                wins = wins + ?,
                                deaths = deaths + ?,
                                courier_heroes = ?
                            WHERE discord_id = ?
                            """,
                            (newest_mid, 1 if won else 0, deaths, merged_h, discord_id),
                        )
                        await db.commit()

                    await propagate_shared_match_difficulties()

                    # Актуальная сложность игрока после синхронизации
                    async with aiosqlite.connect(DB_PATH) as db:
                        cur_d = await db.execute("SELECT max_diff FROM users WHERE discord_id = ?", (discord_id,))
                        d_row = await cur_d.fetchone()
                        eff_diff = int(d_row[0]) if d_row else int(max_diff or 1)

                    card_payload = _build_match_card_payload(name, eff_diff, p_stats)
                    rarity = get_damage_rarity(card_payload["hero_damage"])
                    png_bytes = await render_match_report_card(card_payload)

                    mention = f" (<@{discord_id}>)" if discord_id > 0 else ""
                    if rarity["stars"] >= 4:
                        header_prefix = "👑 УНИКАЛЬНЫЙ РЕКОРД УРОНА! "
                    elif rarity["stars"] == 3:
                        header_prefix = "🔥 ЭПИЧЕСКИЙ УРОН! "
                    elif rarity["stars"] == 2:
                        header_prefix = "✨ РЕДКИЙ УРОН! "
                    else:
                        header_prefix = "🤡 "

                    embed_col = (
                        discord.Color.from_rgb(*rarity["accent"])
                        if rarity["stars"] >= 2
                        else (discord.Color.green() if won else discord.Color.red())
                    )
                    embed = discord.Embed(
                        title=f"{header_prefix}Забег завершён — {'Победа! 🎉' if won else 'Поражение 💀'}",
                        description=f"Игрок: **{name}**{mention} • Герой: **{card_payload['hero_name']}** • Сложность: `{DIFFICULTIES.get(eff_diff, 'Клоун')}`",
                        color=embed_col,
                    )
                    fname = f"report_{mid}_{steam32}.png"
                    embed.set_image(url=f"attachment://{fname}")
                    embed.set_footer(text=f"Match ID: {mid} • {rarity['title']}")

                    for ch in channels:
                        try:
                            file = discord.File(io.BytesIO(png_bytes), filename=fname)
                            await ch.send(embed=embed, file=file)
                        except Exception:
                            pass

    @poll_dota_matches.before_loop
    async def before_poll(self):
        await self.wait_until_ready()


bot = BalaganBot()


@bot.tree.command(name="setup", description="Установить главный пульт «Балаган Безумия» в этот канал")
@app_commands.checks.has_permissions(manage_channels=True)
async def setup_hub(interaction: discord.Interaction):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            INSERT INTO config (guild_id, report_channel_id)
            VALUES (?, ?)
            ON CONFLICT(guild_id) DO UPDATE SET report_channel_id = excluded.report_channel_id
            """,
            (interaction.guild_id, interaction.channel_id),
        )
        await db.commit()

    embed = discord.Embed(
        title="🎪 Балаган Безумия — Центр управления",
        description=(
            "Визуальные билды с онлайн-статистикой предметов, все 21 рецепт реликвий, "
            "29 героев (20 доступно + 9 Глава 2), прогресс друзей и внутриигровые отчёты матчей."
        ),
        color=discord.Color.from_rgb(245, 158, 11),
    )
    embed.set_thumbnail(url=HUB_BANNER)
    await interaction.channel.send(embed=embed, view=MainHubView())
    await interaction.response.send_message("✅ Пульт установлен! Закрепи это сообщение в канале.", ephemeral=True)


@setup_hub.error
async def setup_hub_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    if isinstance(error, app_commands.MissingPermissions):
        await interaction.response.send_message(
            "❌ Для установки пульта нужны права **«Управлять каналами»**.",
            ephemeral=True,
        )
    else:
        await interaction.response.send_message(f"❌ Ошибка команды: {error}", ephemeral=True)


bot.run(DISCORD_TOKEN)
