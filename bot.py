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
    COURIER_HEROES,
    HIDDEN_HEROES,
    DIFFICULTIES,
    HUB_BANNER,
)
from card_renderer import (
    ensure_cyrillic_fonts,
    render_build_card,
    render_roster_card,
    render_relic_card,
    render_progress_card,
    render_compare_card,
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
    2) Через публичную HTML-страницу друзей Steam Community (работает без ключа при открытом списке друзей)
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

        # Публичная HTML-страница друзей Steam Community (без ?xml=1, так как Steam отдает там HTML)
        friends_url = f"https://steamcommunity.com/profiles/{steam64}/friends/"
        try:
            async with session.get(friends_url, allow_redirects=True) as resp:
                if resp.status != 200:
                    return [], f"Steam вернул статус {resp.status} при чтении списка друзей."
                page_html = await resp.text()
        except Exception as e:
            return [], f"Не удалось подключиться к Steam: {e}"

    # Извлекаем SteamID64 из карточек друзей data-steamid="7656119..."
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
) -> dict:
    """Тянет имя игрока и историю матчей ивент/кастомного режима (game_mode 15/19) из OpenDota API."""
    result = {
        "persona_name": None,
        "found_matches": 0,
        "wins": 0,
        "deaths": 0,
        "latest_match_id": 0,
        "public_visible": False,
    }

    own_session = session is None
    if own_session:
        session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10))

    try:
        seen_matches: dict[int, dict] = {}

        try:
            async with session.get(f"https://api.opendota.com/api/players/{steam32}/recentMatches") as m_resp:
                if m_resp.status == 200:
                    matches = await m_resp.json()
                    if isinstance(matches, list) and len(matches) > 0:
                        result["public_visible"] = True
                        result["latest_match_id"] = max(
                            result["latest_match_id"], matches[0].get("match_id", 0)
                        )
                        for m in matches:
                            mid = m.get("match_id")
                            if mid:
                                seen_matches[mid] = m
        except Exception:
            pass

        try:
            async with session.get(
                f"https://api.opendota.com/api/players/{steam32}/matches?significant=0&limit=40"
            ) as s_resp:
                if s_resp.status == 200:
                    s_matches = await s_resp.json()
                    if isinstance(s_matches, list) and len(s_matches) > 0:
                        result["public_visible"] = True
                        result["latest_match_id"] = max(
                            result["latest_match_id"], s_matches[0].get("match_id", 0)
                        )
                        for m in s_matches:
                            mid = m.get("match_id")
                            if mid and mid not in seen_matches:
                                seen_matches[mid] = m
        except Exception:
            pass

        for m in seen_matches.values():
            if m.get("game_mode") in (15, 19):
                result["found_matches"] += 1
                won = (m.get("player_slot", 0) < 128) == bool(m.get("radiant_win"))
                if won:
                    result["wins"] += 1
                result["deaths"] += m.get("deaths", 0)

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


async def sync_steam_friends_who_played(owner_steam64: int) -> tuple[list[str], str | None]:
    """
    Берёт список друзей из Steam и добавляет ТОЛЬКО тех друзей, у которых есть игры в этом режиме.
    Также удаляет старых автоматически добавленных не-друзей (например, случайных тиммейтов из пати).
    """
    friend_steam64_list, err = await fetch_steam_friends(owner_steam64)
    if err:
        return [], err

    targets = friend_steam64_list[:100]
    sem = asyncio.Semaphore(8)
    timeout = aiohttp.ClientTimeout(total=12)

    async def check_one_friend(session: aiohttp.ClientSession, f64: int):
        f32 = steam64_to_32(f64)
        async with sem:
            info = await fetch_opendota_profile_and_matches(f32, session=session, fetch_profile=False)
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
                "SELECT discord_id, is_manual FROM users WHERE steam32 = ?", (f32,)
            )
            existing = await cur_chk.fetchone()

            if existing:
                d_id, is_manual = existing
                await db.execute(
                    """
                    UPDATE users SET
                        discord_name = CASE WHEN ? = 0 AND ? IS NOT NULL THEN ? ELSE discord_name END,
                        wins = MAX(wins, ?),
                        matches = MAX(matches, ?),
                        deaths = MAX(deaths, ?),
                        last_match_id = MAX(last_match_id, ?)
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
                        f32,
                    ),
                )
            else:
                await db.execute(
                    """
                    INSERT INTO users (
                        discord_id, discord_name, steam64, steam32, max_diff,
                        wins, matches, deaths, last_match_id, courier_heroes, is_manual
                    )
                    VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, '[]', 0)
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
                    ),
                )
            added_or_updated.append(f"**{name}** ({info['found_matches']} игр)")

        cur_auto = await db.execute(
            "SELECT discord_id, steam32 FROM users WHERE discord_id < 0 AND COALESCE(is_manual, 0) = 0"
        )
        auto_rows = await cur_auto.fetchall()
        for d_id, s32 in auto_rows:
            if s32 not in valid_friends_32:
                await db.execute("DELETE FROM users WHERE discord_id = ?", (d_id,))

        await db.commit()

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
        resolved = await resolve_steam_ids(self.steam_input.value)
        if not resolved:
            await interaction.followup.send(
                "❌ Не удалось распознать ID. Вставь **Friend ID** из профиля Dota 2 (например `145829301`), "
                "17-значный **SteamID64** или ссылку `steamcommunity.com/profiles/...`.",
                ephemeral=True,
            )
            return

        steam64, steam32 = resolved
        sync_data = await fetch_opendota_profile_and_matches(steam32, fetch_profile=True)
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
                max_diff, old_wins, old_matches, old_deaths, courier_heroes = 1, 0, 0, 0, "[]"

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
                    is_manual = 1
                """,
                (interaction.user.id, display_name, steam64, steam32, max_diff, wins, matches, deaths, latest_id, courier_heroes),
            )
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
            f"Найдено твоих матчей режима: **{sync_data['found_matches']}**."
            if sync_data["found_matches"] > 0
            else "⚠️ В OpenDota пока не видно твоих матчей этого режима (проверь галочку «Общедоступная история матчей» в Dota 2 или записывай забеги вручную в **«🎫 Мой прогресс»**)."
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
        resolved = await resolve_steam_ids(self.friend_steam.value)
        if not resolved:
            await interaction.followup.send(
                "❌ Не удалось распознать ID друга. Вставь его **Friend ID** из Dota 2 (цифры из профиля), **SteamID64** или ссылку.",
                ephemeral=True,
            )
            return

        steam64, steam32 = resolved
        sync_data = await fetch_opendota_profile_and_matches(steam32, fetch_profile=True)
        name = self.friend_name.value.strip() or sync_data["persona_name"] or f"Игрок #{steam32}"

        async with aiosqlite.connect(DB_PATH) as db:
            cur_exist = await db.execute("SELECT discord_id FROM users WHERE steam32 = ?", (steam32,))
            exist = await cur_exist.fetchone()
            if exist:
                await db.execute(
                    """
                    UPDATE users SET
                        discord_name = ?,
                        wins = MAX(wins, ?),
                        matches = MAX(matches, ?),
                        deaths = MAX(deaths, ?),
                        last_match_id = MAX(last_match_id, ?),
                        is_manual = 1
                    WHERE steam32 = ?
                    """,
                    (name, sync_data["wins"], sync_data["found_matches"], sync_data["deaths"], sync_data["latest_match_id"], steam32),
                )
            else:
                await db.execute(
                    """
                    INSERT INTO users (discord_id, discord_name, steam64, steam32, max_diff, wins, matches, deaths, last_match_id, courier_heroes, is_manual)
                    VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, '[]', 1)
                    """,
                    (-steam32, name, steam64, steam32, sync_data["wins"], sync_data["found_matches"], sync_data["deaths"], sync_data["latest_match_id"]),
                )
            await db.commit()

        await interaction.followup.send(
            f"✅ Друг **{name}** (`ID: {steam32}`) добавлен вручную в **Топ друзей** и список сравнения!\n"
            f"Найдено матчей режима в истории: **{sync_data['found_matches']}**.",
            ephemeral=True,
        )


# --- МОДАЛЬНОЕ ОКНО ЗАПИСИ ЗАБЕГА ВРУЧНУЮ ---
class LogRunModal(discord.ui.Modal, title="Записать результат забега"):
    outcome_input = discord.ui.TextInput(
        label="Результат: напиши 1 (Победа) или 0 (Поражение)",
        placeholder="1",
        default="1",
        required=True,
        max_length=10,
    )
    diff_input = discord.ui.TextInput(
        label="Сложность (1-Клоун, 2-Шут, 3-Арлекин, 4-Скоморох, 5-Король)",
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
        max_length=3,
    )

    async def on_submit(self, interaction: discord.Interaction):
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

        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute("SELECT max_diff FROM users WHERE discord_id = ?", (interaction.user.id,))
            row = await cur.fetchone()
            if not row:
                await db.execute(
                    """
                    INSERT INTO users (discord_id, discord_name, steam64, steam32, max_diff, wins, matches, deaths, courier_heroes, is_manual)
                    VALUES (?, ?, 0, 0, ?, ?, 1, ?, '[]', 1)
                    """,
                    (interaction.user.id, interaction.user.display_name, diff if won else 1, won, deaths),
                )
            else:
                new_max_diff = max(row[0], diff) if won else row[0]
                await db.execute(
                    """
                    UPDATE users SET
                        discord_name = ?,
                        max_diff = ?,
                        wins = wins + ?,
                        matches = matches + 1,
                        deaths = deaths + ?
                    WHERE discord_id = ?
                    """,
                    (interaction.user.display_name, new_max_diff, won, deaths, interaction.user.id),
                )
            await db.commit()

        diff_label = DIFFICULTIES.get(diff, "Клоун")
        status_text = "Победа! 🎉" if won else "Поражение 💀"
        await interaction.response.send_message(
            f"✅ Забег записан: **{status_text}** • Сложность: `{diff_label}` • Смертей: **{deaths}**",
            ephemeral=True,
        )


# --- ИНТЕРФЕЙС: ВИЗУАЛЬНАЯ МЕТА И БИЛДЫ ---
class HeroSelect(discord.ui.Select):
    def __init__(self, current_key: str):
        options = []
        for key, h in HERO_BUILDS.items():
            is_avail = h.get("available", True)
            if is_avail:
                label = f"{h['name']} ({h['tier']} • {h['winrate']})"
                emoji = "✅" if h["tier"] == "S-Tier" else None
            else:
                label = f"🔒 [Ещё не доступен] {h['name']}"
                emoji = "🔒"
            options.append(
                discord.SelectOption(
                    label=label[:100],
                    value=key,
                    description=h["role"][:95],
                    default=(key == current_key),
                    emoji=emoji,
                )
            )
        super().__init__(placeholder="Выбери героя (19 открыто + 6 скрытых)...", options=options, row=0)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        view: BuildsView = self.view
        view.hero_key = self.values[0]
        view.show_roster = False
        for opt in self.options:
            opt.default = (opt.value == view.hero_key)
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


class BuildsView(discord.ui.View):
    def __init__(self, hero_key: str = "largo", mode: str = "meta_build", show_roster: bool = False):
        super().__init__(timeout=300)
        self.hero_key = hero_key
        self.mode = mode
        self.show_roster = show_roster
        self.add_item(HeroSelect(hero_key))

    async def render_payload(self) -> tuple[discord.Embed, discord.File]:
        if self.show_roster:
            png_bytes = await render_roster_card()
            file = discord.File(io.BytesIO(png_bytes), filename="roster.png")
            embed = discord.Embed(
                title="🎪 Все персонажи режима (19 открыто • 6 скрыто)",
                color=discord.Color.from_rgb(245, 158, 11),
            )
            embed.set_image(url="attachment://roster.png")
            return embed, file

        hero = HERO_BUILDS[self.hero_key]
        is_avail = hero.get("available", True)
        png_bytes = await render_build_card(self.hero_key, self.mode)
        filename = f"build_{self.hero_key}_{self.mode}.png"
        file = discord.File(io.BytesIO(png_bytes), filename=filename)

        title = (
            f"📊 {hero['name']} • {hero['tier']}"
            if is_avail
            else f"🔒 ~~{hero['name']}~~ • Ещё не доступен"
        )
        embed = discord.Embed(
            title=title,
            color=discord.Color.from_rgb(245, 158, 11) if is_avail else discord.Color.dark_grey(),
        )
        embed.set_image(url=f"attachment://{filename}")
        return embed, file

    @discord.ui.button(label="⚔️ Мета-билд", style=discord.ButtonStyle.primary, row=1)
    async def meta_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        self.mode = "meta_build"
        self.show_roster = False
        embed, file = await self.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=self)

    @discord.ui.button(label="🛡️ Сейв-билд", style=discord.ButtonStyle.secondary, row=1)
    async def save_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        self.mode = "save_build"
        self.show_roster = False
        embed, file = await self.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=self)

    @discord.ui.button(label="🖼️ Сетка всех героев", style=discord.ButtonStyle.success, row=1)
    async def roster_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer()
        self.show_roster = True
        embed, file = await self.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=self)


# --- ИНТЕРФЕЙС: ВИЗУАЛЬНЫЙ КРАФТ РЕЛИКВИЙ ---
class RelicSelect(discord.ui.Select):
    def __init__(self, current_key: str = "jester_doll"):
        options = [
            discord.SelectOption(
                label=r["name"],
                value=key,
                description=f"{r['rarity']} • {r['bonus']}"[:95],
                default=(key == current_key),
            )
            for key, r in RELIC_RECIPES.items()
        ]
        super().__init__(placeholder="Выбери реликвию для просмотра рецепта...", options=options)

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.defer()
        key = self.values[0]
        for opt in self.options:
            opt.default = (opt.value == key)
        embed, file = await build_relic_payload(key)
        await interaction.edit_original_response(embed=embed, attachments=[file], view=self.view)


async def build_relic_payload(relic_key: str) -> tuple[discord.Embed, discord.File]:
    relic = RELIC_RECIPES[relic_key]
    png_bytes = await render_relic_card(relic_key)
    filename = f"relic_{relic_key}.png"
    file = discord.File(io.BytesIO(png_bytes), filename=filename)
    embed = discord.Embed(
        title=f"⚒️ {relic['name']}",
        color=discord.Color.purple(),
    )
    embed.set_image(url=f"attachment://{filename}")
    return embed, file


class CraftView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=300)
        self.add_item(RelicSelect())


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
            placeholder="Отметь героев, на которых закрыт «Арлекин»...",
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
    def __init__(self, user: discord.abc.User, completed: list[str], max_diff: int, wins: int, matches: int, deaths: int):
        super().__init__(timeout=300)
        self.user = user
        self.completed = completed
        self.max_diff = max_diff
        self.wins = wins
        self.matches = matches
        self.deaths = deaths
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

    @discord.ui.button(label="🔄 Синхронизировать Dota", style=discord.ButtonStyle.secondary, row=2)
    async def sync_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute("SELECT steam64, steam32 FROM users WHERE discord_id = ?", (interaction.user.id,))
            row = await cur.fetchone()
            if not row or not row[1]:
                await interaction.followup.send("Сначала привяжи Steam через **«🔗 Привязать Steam»**.", ephemeral=True)
                return
            steam64, steam32 = row[0], row[1]
            sync_data = await fetch_opendota_profile_and_matches(steam32, fetch_profile=True)
            await db.execute(
                """
                UPDATE users SET
                    wins = MAX(wins, ?),
                    matches = MAX(matches, ?),
                    deaths = MAX(deaths, ?),
                    last_match_id = MAX(last_match_id, ?)
                WHERE discord_id = ?
                """,
                (sync_data["wins"], sync_data["found_matches"], sync_data["deaths"], sync_data["latest_match_id"], interaction.user.id),
            )
            await db.commit()

        friends_found, friends_err = await sync_steam_friends_who_played(steam64)
        if friends_err:
            friends_txt = f"\n👥 Друзья Steam: ⚠️ {friends_err}"
        elif friends_found:
            friends_txt = f"\n👥 Друзей из Steam, игравших в режим: **{len(friends_found)}**."
        else:
            friends_txt = ""

        await interaction.followup.send(
            f"🔄 Синхронизация завершена! Твоих матчей режима: **{sync_data['found_matches']}**.{friends_txt}",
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
        for opt in self.options:
            opt.default = (int(opt.value) == view.selected_id)
        embed, file = await view.render_payload()
        await interaction.edit_original_response(embed=embed, attachments=[file], view=view)


class FriendProgressView(discord.ui.View):
    def __init__(self, friends: list, selected_id: int, viewer_id: int, avatar_url: str):
        super().__init__(timeout=300)
        self.friends = friends
        self.selected_id = selected_id
        self.viewer_id = viewer_id
        self.avatar_url = avatar_url
        self.add_item(FriendProgressSelect(friends, selected_id))

    def _get_selected(self):
        for f in self.friends:
            if f[0] == self.selected_id:
                return f
        return self.friends[0]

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

    @discord.ui.button(label="⚔️ Сравнить со мной", style=discord.ButtonStyle.primary, row=1)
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
        embed.set_footer(text="Берутся только друзья из Steam, игравшие в этот режим • Можно добавить и вручную")
        return embed

    @discord.ui.button(label="🏆 По сложности", style=discord.ButtonStyle.primary, row=0)
    async def sort_diff(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._reload_rows()
        self.sort_by = "diff"
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="📈 По винрейту", style=discord.ButtonStyle.secondary, row=0)
    async def sort_wr(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._reload_rows()
        self.sort_by = "winrate"
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="💀 По смертям", style=discord.ButtonStyle.danger, row=0)
    async def sort_deaths(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._reload_rows()
        self.sort_by = "deaths"
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="➕ Добавить друга", style=discord.ButtonStyle.success, row=1)
    async def add_friend_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AddFriendModal())

    @discord.ui.button(label="🔄 Обновить из друзей Steam", style=discord.ButtonStyle.secondary, row=1)
    async def refresh_friends_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute("SELECT steam64 FROM users WHERE discord_id = ?", (interaction.user.id,))
            row = await cur.fetchone()
        if not row or not row[0]:
            await interaction.followup.send("Сначала привяжи свой Steam через **«🔗 Привязать Steam»**!", ephemeral=True)
            return

        added, err = await sync_steam_friends_who_played(row[0])
        if err:
            await interaction.followup.send(f"⚠️ {err}", ephemeral=True)
            return

        msg = (
            f"✅ Обновлено друзей из Steam, игравших в режим: {', '.join(added)}!"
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
        embed, file = await build_relic_payload("jester_doll")
        await interaction.followup.send(embed=embed, file=file, view=CraftView(), ephemeral=True)

    @discord.ui.button(label="Мой прогресс", emoji="🎫", style=discord.ButtonStyle.success, custom_id="hub_progress", row=1)
    async def btn_progress(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "SELECT courier_heroes, max_diff, wins, matches, deaths FROM users WHERE discord_id = ?",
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
                completed, max_diff, wins, matches, deaths = [], 1, 0, 0, 0
            else:
                completed = json.loads(row[0]) if row[0] else []
                max_diff, wins, matches, deaths = row[1], row[2], row[3], row[4]

        view = ProgressView(interaction.user, completed, max_diff, wins, matches, deaths)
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


# --- КЛАСС БОТА И АВТООТСЛЕЖИВАНИЕ МАТЧЕЙ + СИНХРОНИЗАЦИЯ ДРУЗЕЙ STEAM ---
class BalaganBot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)
        self._tick_counter = 0

    async def setup_hook(self):
        await ensure_cyrillic_fonts()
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
            await db.commit()

        self.add_view(MainHubView())
        await self.tree.sync()
        self.poll_dota_matches.start()

    @tasks.loop(minutes=3)
    async def poll_dota_matches(self):
        """Проверяет новые матчи игроков и периодически обновляет друзей из списка друзей Steam."""
        self._tick_counter += 1
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "SELECT discord_id, discord_name, steam64, steam32, last_match_id FROM users WHERE steam32 > 0"
            )
            users = await cur.fetchall()
            cur_ch = await db.execute("SELECT report_channel_id FROM config")
            ch_rows = await cur_ch.fetchall()

        if not users:
            return

        if self._tick_counter == 1 or self._tick_counter % 5 == 0:
            for discord_id, _, steam64, _, _ in users:
                if discord_id > 0 and steam64 and steam64 > STEAM_OFFSET:
                    await sync_steam_friends_who_played(steam64)

        channels = [self.get_channel(r[0]) for r in ch_rows if self.get_channel(r[0])]
        if not channels:
            return

        timeout = aiohttp.ClientTimeout(total=10)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for discord_id, name, _, steam32, last_match_id in users:
                url = f"https://api.opendota.com/api/players/{steam32}/recentMatches"
                try:
                    async with session.get(url) as resp:
                        if resp.status != 200:
                            continue
                        matches = await resp.json()
                except Exception:
                    continue

                if not matches or not isinstance(matches, list):
                    continue

                latest = matches[0]
                match_id = latest.get("match_id", 0)

                if last_match_id == 0 and match_id > 0:
                    async with aiosqlite.connect(DB_PATH) as db:
                        await db.execute(
                            "UPDATE users SET last_match_id = ? WHERE discord_id = ?",
                            (match_id, discord_id),
                        )
                        await db.commit()
                    continue

                if match_id <= last_match_id:
                    continue

                if latest.get("game_mode") not in (15, 19):
                    async with aiosqlite.connect(DB_PATH) as db:
                        await db.execute(
                            "UPDATE users SET last_match_id = ? WHERE discord_id = ?",
                            (match_id, discord_id),
                        )
                        await db.commit()
                    continue

                won = (latest.get("player_slot", 0) < 128) == bool(latest.get("radiant_win"))
                deaths = latest.get("deaths", 0)
                duration_sec = latest.get("duration", 0)
                mins, secs = divmod(duration_sec, 60)

                async with aiosqlite.connect(DB_PATH) as db:
                    await db.execute(
                        """
                        UPDATE users SET
                            last_match_id = ?,
                            matches = matches + 1,
                            wins = wins + ?,
                            deaths = deaths + ?
                        WHERE discord_id = ?
                        """,
                        (match_id, 1 if won else 0, deaths, discord_id),
                    )
                    await db.commit()

                mention = f" (<@{discord_id}>)" if discord_id > 0 else ""
                embed = discord.Embed(
                    title=f"🤡 Забег завершён — {'Победа! 🎉' if won else 'Поражение 💀'}",
                    description=f"Игрок: **{name}**{mention}\n⏱ Время: **{mins}:{secs:02d}** • Смертей: **{deaths}**",
                    color=discord.Color.green() if won else discord.Color.red(),
                )
                embed.set_thumbnail(url=HUB_BANNER)
                embed.set_footer(text=f"Match ID: {match_id}")
                for ch in channels:
                    try:
                        await ch.send(embed=embed)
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
            "Визуальные билды по картинкам, рецепты реликвий, прогресс и сравнение с друзьями из Steam."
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
