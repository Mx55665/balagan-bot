import os
import re
import json
import aiohttp
import aiosqlite
import discord
from discord import app_commands
from discord.ext import tasks

from data import HERO_BUILDS, RELIC_RECIPES, COURIER_HEROES, DIFFICULTIES

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "ВСТАВЬ_СЮДА_ТОКЕН_БОТА")
DB_PATH = "balagan_bot.db"


def steam64_to_32(steam_id64: int) -> int:
    return steam_id64 - 76561197960265728


# --- МОДАЛЬНОЕ ОКНО ПРИВЯЗКИ STEAM ---
class LinkSteamModal(discord.ui.Modal, title="Привязка аккаунта Steam"):
    steam_input = discord.ui.TextInput(
        label="Вставь SteamID64 или ссылку на профиль",
        placeholder="Например: 76561198012345678 или https://steamcommunity.com/profiles/76561198...",
        required=True,
        max_length=120,
    )

    async def on_submit(self, interaction: discord.Interaction):
        raw = self.steam_input.value.strip()
        match = re.search(r"(7656119\d{10})", raw)
        if not match:
            await interaction.response.send_message(
                "❌ Не нашёл 17-значный **SteamID64**. Скопируй цифры из ссылки `steamcommunity.com/profiles/7656119...`.",
                ephemeral=True,
            )
            return

        steam64 = int(match.group(1))
        steam32 = steam64_to_32(steam64)

        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                """
                INSERT INTO users (discord_id, discord_name, steam64, steam32)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(discord_id) DO UPDATE SET
                    discord_name = excluded.discord_name,
                    steam64 = excluded.steam64,
                    steam32 = excluded.steam32
                """,
                (interaction.user.id, interaction.user.display_name, steam64, steam32),
            )
            await db.commit()

        await interaction.response.send_message(
            f"✅ Аккаунт привязан!\n**SteamID64:** `{steam64}`\nТеперь твои забеги будут автоматически попадать в отчёты и топ друзей.",
            ephemeral=True,
        )


# --- ИНТЕРФЕЙС: МЕТА И БИЛДЫ ---
class HeroSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label=f"{h['name']} ({h['tier']} • {h['winrate']})",
                value=key,
                description=h["role"],
            )
            for key, h in HERO_BUILDS.items()
        ]
        super().__init__(placeholder="Выбери героя из меты...", options=options)

    async def callback(self, interaction: discord.Interaction):
        view: BuildsView = self.view
        view.hero_key = self.values[0]
        await interaction.response.edit_message(embed=view.build_embed(), view=view)


class BuildsView(discord.ui.View):
    def __init__(self, hero_key: str = "largo", mode: str = "meta_build"):
        super().__init__(timeout=300)
        self.hero_key = hero_key
        self.mode = mode
        self.add_item(HeroSelect())

    def build_embed(self) -> discord.Embed:
        hero = HERO_BUILDS[self.hero_key]
        build = hero[self.mode]

        embed = discord.Embed(
            title=f"📊 {hero['name']} — {hero['tier']} (Винрейт: {hero['winrate']})",
            description=f"**Роль:** {hero['role']}\n**Активная сборка:** {build['title']}",
            color=discord.Color.from_rgb(245, 158, 11),
        )
        embed.set_thumbnail(url=hero["icon"])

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


# --- ИНТЕРФЕЙС: КРАФТ РЕЛИКВИЙ ---
class RelicSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(label=r["name"], value=key, description=r["tier"][:90])
            for key, r in RELIC_RECIPES.items()
        ]
        super().__init__(placeholder="Выбери реликвию для просмотра рецепта...", options=options)

    async def callback(self, interaction: discord.Interaction):
        relic = RELIC_RECIPES[self.values[0]]
        embed = discord.Embed(
            title=f"⚒️ {relic['name']}",
            description=f"**Класс:** {relic['tier']}",
            color=discord.Color.purple(),
        )
        embed.add_field(name="🧩 Из чего собирается", value=f"```{relic['recipe']}```", inline=False)
        embed.add_field(name="💡 Совет", value=relic["tip"], inline=False)
        await interaction.response.edit_message(embed=embed, view=self.view)


class CraftView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=300)
        self.add_item(RelicSelect())


# --- ИНТЕРФЕЙС: МОЙ ПРОГРЕСС И ЧЕК-ЛИСТ КУРЬЕРА ---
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
        )

    async def callback(self, interaction: discord.Interaction):
        selected = self.values
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "UPDATE users SET courier_heroes = ? WHERE discord_id = ?",
                (json.dumps(selected, ensure_ascii=False), interaction.user.id),
            )
            await db.commit()

        view = ProgressView(interaction.user.display_name, selected)
        await interaction.response.edit_message(embed=view.build_embed(), view=view)


class ProgressView(discord.ui.View):
    def __init__(self, username: str, completed: list[str]):
        super().__init__(timeout=300)
        self.username = username
        self.completed = completed
        self.add_item(CourierHeroSelect(completed))

    def build_embed(self) -> discord.Embed:
        total = len(COURIER_HEROES)
        done = len(self.completed)
        filled = int((done / total) * 10)
        bar = "🟩" * filled + "⬛" * (10 - filled)

        embed = discord.Embed(
            title=f"🎫 Прогресс игрока {self.username}",
            color=discord.Color.green(),
        )
        embed.add_field(
            name=f"Прогресс до курьера («Арлекин»): {done}/{total}",
            value=f"{bar} **{int((done / total) * 100)}%**\nЗакрыто: {', '.join(self.completed) if self.completed else 'пока никого'}",
            inline=False,
        )
        return embed


# --- ИНТЕРФЕЙС: ТОП ДРУЗЕЙ ---
class LeaderboardView(discord.ui.View):
    def __init__(self, rows: list, sort_by: str = "diff"):
        super().__init__(timeout=300)
        self.rows = rows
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
        for idx, (name, _, max_diff, wins, matches, deaths) in enumerate(sorted_rows, 1):
            wr = int((wins / matches) * 100) if matches > 0 else 0
            diff_name = DIFFICULTIES.get(max_diff, "Новичок")
            medal = {1: "🥇", 2: "🥈", 3: "🥉"}.get(idx, f"**{idx}.**")
            lines.append(
                f"{medal} **{name}** — Сложность: `{diff_name}` • WR: **{wr}%** ({wins}/{matches}) • Смертей: **{deaths}**"
            )

        return discord.Embed(
            title=title,
            description="\n".join(lines) if lines else "Пока никто не привязал Steam.",
            color=discord.Color.gold(),
        )

    @discord.ui.button(label="🏆 По сложности", style=discord.ButtonStyle.primary)
    async def sort_diff(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.sort_by = "diff"
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="📈 По винрейту", style=discord.ButtonStyle.secondary)
    async def sort_wr(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.sort_by = "winrate"
        await interaction.response.edit_message(embed=self.build_embed(), view=self)

    @discord.ui.button(label="💀 Антитоп по смертям", style=discord.ButtonStyle.danger)
    async def sort_deaths(self, interaction: discord.Interaction, button: discord.ui.Button):
        self.sort_by = "deaths"
        await interaction.response.edit_message(embed=self.build_embed(), view=self)


# --- ГЛАВНЫЙ ПУЛЬТ (ЗАКРЕПЛЯЕТСЯ В КАНАЛЕ) ---
class MainHubView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Топ друзей", emoji="🏆", style=discord.ButtonStyle.primary, custom_id="hub_top")
    async def btn_top(self, interaction: discord.Interaction, button: discord.ui.Button):
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "SELECT discord_name, steam32, max_diff, wins, matches, deaths FROM users"
            )
            rows = await cur.fetchall()
        view = LeaderboardView(rows)
        await interaction.response.send_message(embed=view.build_embed(), view=view, ephemeral=True)

    @discord.ui.button(label="Мета и билды", emoji="📊", style=discord.ButtonStyle.secondary, custom_id="hub_builds")
    async def btn_builds(self, interaction: discord.Interaction, button: discord.ui.Button):
        view = BuildsView()
        await interaction.response.send_message(embed=view.build_embed(), view=view, ephemeral=True)

    @discord.ui.button(label="Крафт реликвий", emoji="⚒️", style=discord.ButtonStyle.secondary, custom_id="hub_craft")
    async def btn_craft(self, interaction: discord.Interaction, button: discord.ui.Button):
        first = RELIC_RECIPES["jester_doll"]
        embed = discord.Embed(
            title=f"⚒️ {first['name']}",
            description=f"**Класс:** {first['tier']}",
            color=discord.Color.purple(),
        )
        embed.add_field(name="🧩 Из чего собирается", value=f"```{first['recipe']}```", inline=False)
        embed.add_field(name="💡 Совет", value=first["tip"], inline=False)
        await interaction.response.send_message(embed=embed, view=CraftView(), ephemeral=True)

    @discord.ui.button(label="Мой прогресс", emoji="🎫", style=discord.ButtonStyle.success, custom_id="hub_progress")
    async def btn_progress(self, interaction: discord.Interaction, button: discord.ui.Button):
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute(
                "SELECT courier_heroes FROM users WHERE discord_id = ?", (interaction.user.id,)
            )
            row = await cur.fetchone()
        if not row:
            await interaction.response.send_message(
                "Сначала нажми **«Привязать Steam»**, чтобы открыть свой профиль.", ephemeral=True
            )
            return
        completed = json.loads(row[0]) if row[0] else []
        view = ProgressView(interaction.user.display_name, completed)
        await interaction.response.send_message(embed=view.build_embed(), view=view, ephemeral=True)

    @discord.ui.button(label="Привязать Steam", emoji="🔗", style=discord.ButtonStyle.secondary, custom_id="hub_link")
    async def btn_link(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(LinkSteamModal())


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
        """Проверяет новые матчи привязанных друзей через OpenDota API."""
        async with aiosqlite.connect(DB_PATH) as db:
            cur = await db.execute("SELECT discord_id, discord_name, steam32, last_match_id FROM users")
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

                if not matches:
                    continue

                latest = matches[0]
                match_id = latest.get("match_id", 0)
                if match_id <= last_match_id:
                    continue

                # Проверяем, что это кастомка/ивентовый режим (game_mode 15 или 19)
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

                embed = discord.Embed(
                    title=f"🤡 Забег завершён — {'Победа! 🎉' if won else 'Поражение 💀'}",
                    description=f"Игрок: **{name}** (<@{discord_id}>)\n⏱ Время: **{mins}:{secs:02d}** • Смертей: **{deaths}**",
                    color=discord.Color.green() if won else discord.Color.red(),
                )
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
    await interaction.channel.send(embed=embed, view=MainHubView())
    await interaction.response.send_message("✅ Пульт установлен! Закрепи это сообщение в канале.", ephemeral=True)


bot.run(DISCORD_TOKEN)
