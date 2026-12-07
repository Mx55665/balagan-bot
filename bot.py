import os
import re
import json
import aiohttp
import aiosqlite
import discord
from discord import app_commands
from discord.ext import tasks

from data import HERO_BUILDS, RELIC_RECIPES, COURIER_HEROES, DIFFICULTIES, HUB_BANNER

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "ВСТАВЬ_СЮДА_ТОКЕН_БОТА")
DB_PATH = "balagan_bot.db"
STEAM_OFFSET = 76561197960265728


def steam64_to_32(steam_id64: int) -> int:
    return steam_id64 - STEAM_OFFSET


def steam32_to_64(steam_id32: int) -> int:
    return steam_id32 + STEAM_OFFSET


async def resolve_steam_ids(raw_input: str) -> tuple[int, int] | None:
    """Распознаёт SteamID64, короткий Dota Friend ID (Steam32), ссылки на Steam/OpenDota/Dotabuff или ник."""
    raw = raw_input.strip()

    # 1. Ищем 17-значный SteamID64
    m64 = re.search(r"(7656119\d{10})", raw)
    if m64:
        s64 = int(m64.group(1))
        return s64, steam64_to_32(s64)

    # 2. Ищем ссылку OpenDota / Dotabuff или короткий цифровой Friend ID (5-11 цифр)
    m_url32 = re.search(r"(?:players|profiles)/(\d{5,11})", raw)
    if m_url32:
        s32 = int(m_url32.group(1))
        return steam32_to_64(s32), s32

    if raw.isdigit() and 5 <= len(raw) <= 11:
        s32 = int(raw)
        return steam32_to_64(s32), s32

    # 3. Если вставили ссылку вида steamcommunity.com/id/nickname — ищем через OpenDota Search
    m_vanity = re.search(r"steamcommunity\.com/id/([^/\s?#]+)", raw)
    query = m_vanity.group(1) if m_vanity else raw
    if query:
        timeout = aiohttp.ClientTimeout(total=8)
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(f"https://api.opendota.com/api/search?q={query}") as resp:
                    if resp.status == 200:
                        results = await resp.json()
                        if results and isinstance(results, list):
                            s32 = int(results[0]["account_id"])
                            return steam32_to_64(s32), s32
        except Exception:
            pass

    return None


async def fetch_opendota_profile_and_matches(steam32: int) -> dict:
    """Тянет имя игрока и историю матчей из OpenDota API."""
    result = {
        "persona_name": None,
        "found_matches": 0,
        "wins": 0,
        "deaths": 0,
        "latest_match_id": 0,
        "public_visible": False,
    }
    timeout = aiohttp.ClientTimeout(total=10)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(f"https://api.opendota.com/api/players/{steam32}") as p_resp:
                if p_resp.status == 200:
                    pdata = await p_resp.json()
                    profile = pdata.get("profile") or {}
                    result["persona_name"] = profile.get("personaname")

            async with session.get(f"https://api.opendota.com/api/players/{steam32}/recentMatches") as m_resp:
                if m_resp.status == 200:
                    matches = await m_resp.json()
                    if isinstance(matches, list) and len(matches) > 0:
                        result["public_visible"] = True
                        result["latest_match_id"] = matches[0].get("match_id", 0)
                        for m in matches:
                            if m.get("game_mode") in (15, 19) or m.get("lobby_type") == 1:
                                result["found_matches"] += 1
                                won = (m.get("player_slot", 0) < 128) == bool(m.get("radiant_win"))
                                if won:
                                    result["wins"] += 1
                                result["deaths"] += m.get("deaths", 0)
    except Exception:
        pass
    return result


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
        sync_data = await fetch_opendota_profile_and_matches(steam32)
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
                INSERT INTO users (discord_id, discord_name, steam64, steam32, max_diff, wins, matches, deaths, last_match_id, courier_heroes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(discord_id) DO UPDATE SET
                    discord_name = excluded.discord_name,
                    steam64 = excluded.steam64,
                    steam32 = excluded.steam32,
                    wins = MAX(users.wins, excluded.wins),
                    matches = MAX(users.matches, excluded.matches),
                    deaths = MAX(users.deaths, excluded.deaths),
                    last_match_id = MAX(users.last_match_id, excluded.last_match_id)
                """,
                (interaction.user.id, display_name, steam64, steam32, max_diff, wins, matches, deaths, latest_id, courier_heroes),
            )
            await db.commit()

        dota_nick = f" ({sync_data['persona_name']})" if sync_data["persona_name"] else ""
        note = (
            f"Найдено ивент-матчей в OpenDota: **{sync_data['found_matches']}**."
            if sync_data["found_matches"] > 0
            else "⚠️ Valve скрывает PvE-кастомки из публичного API или в Dota 2 выключена «Общедоступная история матчей». "
                 "Отметь свою сложность и победы вручную в разделе **«🎫 Мой прогресс»**!"
        )

        await interaction.followup.send(
            f"✅ Аккаунт привязан{dota_nick}!\n"
            f"**Friend ID:** `{steam32}` • **SteamID64:** `{steam64}`\n{note}",
            ephemeral=True,
        )


# --- МОДАЛЬНОЕ ОКНО ДОБАВЛЕНИЯ ДРУГА ---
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
        sync_data = await fetch_opendota_profile_and_matches(steam32)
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
                        last_match_id = MAX(last_match_id, ?)
                    WHERE steam32 = ?
                    """,
                    (name, sync_data["wins"], sync_data["found_matches"], sync_data["deaths"], sync_data["latest_match_id"], steam32),
                )
            else:
                await db.execute(
                    """
                    INSERT INTO users (discord_id, discord_name, steam64, steam32, max_diff, wins, matches, deaths, last_match_id, courier_heroes)
                    VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, '[]')
                    """,
                    (-steam32, name, steam64, steam32, sync_data["wins"], sync_data["found_matches"], sync_data["deaths"], sync_data["latest_match_id"]),
                )
            await db.commit()

        await interaction.followup.send(
            f"✅ Друг **{name}** (`ID: {steam32}`) добавлен в **Топ друзей**!\n"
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
                    INSERT INTO users (discord_id, discord_name, steam64, steam32, max_diff, wins, matches, deaths, courier_heroes)
                    VALUES (?, ?, 0, 0, ?, ?, 1, ?, '[]')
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
            f"✅ Забег записан: **{status_text}** • Сложность: `{diff_label}` • Смертей: **{deaths}**\n"
            f"Статистика и твоё место в **Топе друзей** обновлены!",
            ephemeral=True,
        )


# --- ИНТЕРФЕЙС: МЕТА И БИЛДЫ (16 ГЕРОЕВ + КАРТИНКИ) ---
class HeroSelect(discord.ui.Select):
    def __init__(self, current_key: str):
        options = [
            discord.SelectOption(
                label=f"{h['name']} ({h['tier']} • {h['winrate']})",
                value=key,
                description=h["role"][:95],
                default=(key == current_key),
            )
            for key, h in HERO_BUILDS.items()
        ]
        super().__init__(placeholder="Выбери героя из меты (16 героев)...", options=options, row=0)

    async def callback(self, interaction: discord.Interaction):
        view: BuildsView = self.view
        view.hero_key = self.values[0]
        for opt in self.options:
            opt.default = (opt.value == view.hero_key)
        await interaction.response.edit_message(embed=view.build_embed(), view=view)


class BuildsView(discord.ui.View):
    def __init__(self, hero_key: str = "largo", mode: str = "meta_build"):
        super().__init__(timeout=300)
        self.hero_key = hero_key
        self.mode = mode
        self.add_item(HeroSelect(hero_key))

    def build_embed(self) -> discord.Embed:
        hero = HERO_BUILDS[self.hero_key]
        build = hero[self.mode]

        embed = discord.Embed(
            title=f"📊 {hero['name']} — {hero['tier']} (Винрейт: {hero['winrate']})",
            description=f"**Роль:** {hero['role']}\n**Активная сборка:** {build['title']}",
            color=discord.Color.from_rgb(245, 158, 11),
        )
        embed.set_thumbnail(url=hero["icon"])
        embed.set_author(
            name=f"Ключевой слот: {hero['priority'][0][0]}",
            icon_url=hero["core_item_icon"],
        )

        prio_lines = [f"• **{name}** `[{tag}]` — {desc}" for name, tag, desc in hero["priority"]]
        embed.add_field(
            name="🔥 Приоритетные айтемы (брать в первую очередь)",
            value="\n".join(prio_lines),
            inline=False,
        )
        embed.add_field(
            name="📦 Порядок сборки по раундам",
            value="\n".join(build["steps"]),
            inline=False,
        )
        embed.add_field(name="⚙️ Примочки и сувениры", value=build["gadgets"], inline=False)
        return embed

    @discord.ui.button(label="⚔️ Основной мета-билд", style=discord.ButtonStyle.primary, row=1)
    async def meta_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.mode = "meta_build"
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="🛡️ Сейв / Выживаемость", style=discord.ButtonStyle.secondary, row=1)
    async def save_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.mode = "save_build"
        await interaction.response.edit_message(embed=self.build_embed(), view=self)


# --- ИНТЕРФЕЙС: КРАФТ РЕЛИКВИЙ (8 РЕЦЕПТОВ + КАРТИНКИ) ---
class RelicSelect(discord.ui.Select):
    def __init__(self, current_key: str = "jester_doll"):
        options = [
            discord.SelectOption(
                label=r["name"],
                value=key,
                description=r["tier"][:95],
                default=(key == current_key),
            )
            for key, r in RELIC_RECIPES.items()
        ]
        super().__init__(placeholder="Выбери реликвию для просмотра рецепта...", options=options)

    async def callback(self, interaction: discord.Interaction):
        key = self.values[0]
        for opt in self.options:
            opt.default = (opt.value == key)
        embed = build_relic_embed(key)
        await interaction.response.edit_message(embed=embed, view=self.view)


def build_relic_embed(relic_key: str) -> discord.Embed:
    relic = RELIC_RECIPES[relic_key]
    embed = discord.Embed(
        title=f"⚒️ {relic['name']}",
        description=f"**Класс:** {relic['tier']}",
        color=discord.Color.purple(),
    )
    embed.set_thumbnail(url=relic["icon"])
    embed.add_field(name="🧩 Из чего собирается", value=f"```{relic['recipe']}```", inline=False)
    embed.add_field(name="💡 Совет", value=relic["tip"], inline=False)
    return embed


class CraftView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=300)
        self.add_item(RelicSelect())


# --- ИНТЕРФЕЙС: МОЙ ПРОГРЕСС (СЛОЖНОСТЬ + 16 ГЕРОЕВ + ЗАПИСЬ ЗАБЕГОВ) ---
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
        selected = self.values
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE users SET courier_heroes = ? WHERE discord_id = ?",
                (json.dumps(selected, ensure_ascii=False), interaction.user.id),
            )
            await db.commit()

        view: ProgressView = self.view
        view.completed = selected
        for opt in self.options:
            opt.default = (opt.value in selected)
            opt.emoji = "✅" if opt.value in selected else "⬜"
        await interaction.response.edit_message(embed=view.build_embed(), view=view)


class DifficultySelect(discord.ui.Select):
    def __init__(self, current_diff: int):
        options = [
            discord.SelectOption(
                label=f"{lvl}. {name}",
                value=str(lvl),
                description=f"Установить максимальную сложность: {name}",
                default=(lvl == current_diff),
            )
            for lvl, name in DIFFICULTIES.items()
        ]
        super().__init__(placeholder="Выбери твою максимальную сложность...", options=options, row=1)

    async def callback(self, interaction: discord.Interaction):
        new_diff = int(self.values[0])
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE users SET max_diff = ? WHERE discord_id = ?",
                (new_diff, interaction.user.id),
            )
            await db.commit()

        view: ProgressView = self.view
        view.max_diff = new_diff
        for opt in self.options:
            opt.default = (int(opt.value) == new_diff)
        await interaction.response.edit_message(embed=view.build_embed(), view=view)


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

    def build_embed(self) -> discord.Embed:
        total = len(COURIER_HEROES)
        done = len(self.completed)
        filled = int((done / total) * 10)
        bar = "🟩" * filled + "⬛" * (10 - filled)
        wr = int((self.wins / self.matches) * 100) if self.matches > 0 else 0
        diff_name = DIFFICULTIES.get(self.max_diff, "Клоун")

        embed = discord.Embed(
            title=f"🎫 Прогресс игрока {self.user.display_name}",
            description=(
                f"🏆 **Макс. сложность:** `{diff_name}`\n"
                f"📊 **Статистика:** WR **{wr}%** ({self.wins}/{self.matches}) • 💀 Смертей: **{self.deaths}**"
            ),
            color=discord.Color.green(),
        )
        embed.set_thumbnail(url=self.user.display_avatar.url)
        embed.add_field(
            name=f"Прогресс до курьера («Арлекин»): {done}/{total}",
            value=f"{bar} **{int((done / total) * 100)}%**\nЗакрыто: {', '.join(self.completed) if self.completed else 'пока никого'}",
            inline=False,
        )
        return embed

    @discord.ui.button(label="📝 Записать забег", style=discord.ButtonStyle.primary, row=2)
    async def log_run_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(LogRunModal())

    @discord.ui.button(label="🔄 Синхронизировать Dota", style=discord.ButtonStyle.secondary, row=2)
    async def sync_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute("SELECT steam32 FROM users WHERE discord_id = ?", (interaction.user.id,))
            row = await cur.fetchone()
            if not row or not row[0]:
                await interaction.followup.send("Сначала привяжи Steam через кнопку **«🔗 Привязать Steam»**.", ephemeral=True)
                return
            steam32 = row[0]
            sync_data = await fetch_opendota_profile_and_matches(steam32)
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

        await interaction.followup.send(
            f"🔄 Синхронизация завершена! В OpenDota найдено матчей режима: **{sync_data['found_matches']}**.\n"
            f"Если Valve не отдаёт кастомку в API, записывай забеги кнопкой **«📝 Записать забег»**.",
            ephemeral=True,
        )


# --- ИНТЕРФЕЙС: ТОП ДРУЗЕЙ (ПОИСК ТИММЕЙТОВ + ДОБАВЛЕНИЕ ДРУЗЕЙ) ---
class LeaderboardView(discord.ui.View):
    def __init__(self, rows: list, avatar_url: str, sort_by: str = "diff"):
        super().__init__(timeout=300)
        self.rows = rows
        self.avatar_url = avatar_url
        self.sort_by = sort_by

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
                f"{medal} **{name}** — Сложность: `{diff_name}` • WR: **{wr}%** ({wins}/{matches}) • Смертей: **{deaths}**"
            )

        embed = discord.Embed(
            title=title,
            description="\n".join(lines) if lines else "Пока никого нет. Нажми **«➕ Добавить друга»** или **«🔍 Найти друзей из пати»**!",
            color=discord.Color.gold(),
        )
        embed.set_thumbnail(url=self.avatar_url)
        embed.set_footer(text="Добавляй друзей кнопками ниже или попроси их нажать «Привязать Steam»")
        return embed

    @discord.ui.button(label="🏆 По сложности", style=discord.ButtonStyle.primary, row=0)
    async def sort_diff(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.sort_by = "diff"
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="📈 По винрейту", style=discord.ButtonStyle.secondary, row=0)
    async def sort_wr(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.sort_by = "winrate"
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="💀 По смертям", style=discord.ButtonStyle.danger, row=0)
    async def sort_deaths(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.sort_by = "deaths"
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="➕ Добавить друга", style=discord.ButtonStyle.success, row=1)
    async def add_friend_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AddFriendModal())

    @discord.ui.button(label="🔍 Найти друзей из пати", style=discord.ButtonStyle.secondary, row=1)
    async def find_peers_btn(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.defer(ephemeral=True)
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute("SELECT steam32 FROM users WHERE discord_id = ?", (interaction.user.id,))
            row = await cur.fetchone()
            if not row or not row[0]:
                await interaction.followup.send("Сначала привяжи свой Steam, чтобы я нашёл твоих тиммейтов!", ephemeral=True)
                return

            my_steam32 = row[0]
            timeout = aiohttp.ClientTimeout(total=10)
            peers = []
            try:
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    async with session.get(f"https://api.opendota.com/api/players/{my_steam32}/peers") as resp:
                        if resp.status == 200:
                            peers = await resp.json()
            except Exception:
                pass

            if not peers or not isinstance(peers, list):
                await interaction.followup.send(
                    "❌ OpenDota не отдал список тиммейтов (возможно, в Dota 2 закрыта «Общедоступная история матчей»). "
                    "Добавь друзей вручную кнопкой **«➕ Добавить друга»**!",
                    ephemeral=True,
                )
                return

            added_names = []
            for p in peers[:5]:
                p_id = p.get("account_id")
                p_name = p.get("personaname") or f"Игрок #{p_id}"
                if not p_id:
                    continue
                cur_chk = await db.execute("SELECT 1 FROM users WHERE steam32 = ?", (p_id,))
                if await cur_chk.fetchone():
                    continue
                sync_p = await fetch_opendota_profile_and_matches(p_id)
                await db.execute(
                    """
                    INSERT INTO users (discord_id, discord_name, steam64, steam32, max_diff, wins, matches, deaths, last_match_id, courier_heroes)
                    VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, '[]')
                    """,
                    (-p_id, p_name, steam32_to_64(p_id), p_id, sync_p["wins"], sync_p["found_matches"], sync_p["deaths"], sync_p["latest_match_id"]),
                )
                added_names.append(f"**{p_name}** (`{p_id}`)")

            await db.commit()

            cur_all = await db.execute("SELECT discord_name, steam32, max_diff, wins, matches, deaths FROM users")
            self.rows = await cur_all.fetchall()

        msg = (
            f"✅ Добавлены тиммейты из твоих пати: {', '.join(added_names)}!"
            if added_names
            else "ℹ️ Все последние тиммейты из пати уже есть в таблице (или профиль закрыт). Можно добавить любого друга вручную через **«➕ Добавить друга»**."
        )
        await interaction.followup.send(msg, ephemeral=True)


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
        view = BuildsView()
        await interaction.response.send_message(embed=view.build_embed(), view=view, ephemeral=True)

    @discord.ui.button(label="Крафт реликвий", emoji="⚒️", style=discord.ButtonStyle.secondary, custom_id="hub_craft", row=0)
    async def btn_craft(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = build_relic_embed("jester_doll")
        await interaction.response.send_message(embed=embed, view=CraftView(), ephemeral=True)

    @discord.ui.button(label="Мой прогресс", emoji="🎫", style=discord.ButtonStyle.success, custom_id="hub_progress", row=1)
    async def btn_progress(self, interaction: discord.Interaction, button: discord.ui.Button):
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "SELECT courier_heroes, max_diff, wins, matches, deaths FROM users WHERE discord_id = ?",
                (interaction.user.id,),
            )
            row = await cur.fetchone()
            if not row:
                await db.execute(
                    """
                    INSERT INTO users (discord_id, discord_name, steam64, steam32, max_diff, wins, matches, deaths, courier_heroes)
                    VALUES (?, ?, 0, 0, 1, 0, 0, 0, '[]')
                    """,
                    (interaction.user.id, interaction.user.display_name),
                )
                await db.commit()
                completed, max_diff, wins, matches, deaths = [], 1, 0, 0, 0
            else:
                completed = json.loads(row[0]) if row[0] else []
                max_diff, wins, matches, deaths = row[1], row[2], row[3], row[4]

        view = ProgressView(interaction.user, completed, max_diff, wins, matches, deaths)
        await interaction.response.send_message(embed=view.build_embed(), view=view, ephemeral=True)

    @discord.ui.button(label="Привязать Steam", emoji="🔗", style=discord.ButtonStyle.secondary, custom_id="hub_link", row=1)
    async def btn_link(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(LinkSteamModal())

    @discord.ui.button(label="Добавить друга", emoji="➕", style=discord.ButtonStyle.secondary, custom_id="hub_add_friend", row=1)
    async def btn_add_friend(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(AddFriendModal())


# --- КЛАСС БОТА И АВТООТСЛЕЖИВАНИЕ МАТЧЕЙ ---
class BalaganBot(discord.Client):
    def __init__(self):
        super().__init__(intents=discord.Intents.default())
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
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
                    courier_heroes TEXT DEFAULT '[]'
                )
                """
            )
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
        """Проверяет новые матчи всех игроков (и привязанных, и добавленных друзей) через OpenDota API."""
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute("SELECT discord_id, discord_name, steam32, last_match_id FROM users WHERE steam32 > 0")
            users = await cur.fetchall()
            cur_ch = await db.execute("SELECT report_channel_id FROM config LIMIT 1")
            ch_row = await cur_ch.fetchone()

        if not users or not ch_row:
            return

        channel = self.get_channel(ch_row[0])
        if not channel:
            return

        timeout = aiohttp.ClientTimeout(total=10)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for discord_id, name, steam32, last_match_id in users:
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
                if match_id <= last_match_id:
                    continue

                if latest.get("game_mode") not in (15, 19) and latest.get("lobby_type") != 1:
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
                await channel.send(embed=embed)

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
            "Выбери нужный раздел кнопками ниже. Подборки билдов, рецепты крафта и твой прогресс "
            "откроются в личном окне, чтобы не засорять чат.\n\n"
            "• **Автоотчёты** после матчей падают прямо в этот канал."
        ),
        color=discord.Color.from_rgb(245, 158, 11),
    )
    embed.set_thumbnail(url=HUB_BANNER)
    await interaction.channel.send(embed=embed, view=MainHubView())
    await interaction.response.send_message("✅ Пульт установлен! Закрепи это сообщение в канале.", ephemeral=True)


bot.run(DISCORD_TOKEN)
