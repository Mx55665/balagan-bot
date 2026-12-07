# Базовый CDN Dota 2 (резервные зеркала и OpenDota constants подключены в card_renderer.py / online_meta.py)
CDN_BASE = "https://cdn.akamai.steamstatic.com/apps/dota2/images/dota_react"


def item_url(key: str) -> str:
    return f"{CDN_BASE}/items/{key}.png"


def hero_url(key: str) -> str:
    return f"{CDN_BASE}/heroes/{key}.png"


HUB_BANNER = hero_url("ringmaster")

DIFFICULTIES = {
    1: "Клоун",
    2: "Шут",
    3: "Арлекин",
    4: "Скоморох",
    5: "Король-кукловод",
}

# Шкала редкости и уникальности урона в отчёте матча (подпункт 6.1)
# (min_dmg, max_dmg, code, title, subtitle, accent_rgb, bg_rgb, stars, glow_radius)
DAMAGE_RARITY_TIERS = [
    (
        0,
        150_000,
        "common",
        "ОБЫЧНЫЙ УРОН",
        "Базовый темп",
        (148, 163, 184),
        (27, 33, 49),
        0,
        0,
    ),
    (
        150_001,
        400_000,
        "uncommon",
        "НЕОБЫЧНЫЙ УРОН",
        "Уверенный забег",
        (56, 189, 248),
        (12, 52, 78),
        1,
        4,
    ),
    (
        400_001,
        800_000,
        "rare",
        "РЕДКИЙ РЕЗУЛЬТАТ",
        "Сильный скейлинг • Топ-15%",
        (192, 132, 252),
        (59, 21, 92),
        2,
        8,
    ),
    (
        800_001,
        1_500_000,
        "epic",
        "ЭПИЧЕСКИЙ УРОН",
        "Редкий пик силы • Топ-5%",
        (245, 158, 11),
        (92, 42, 8),
        3,
        12,
    ),
    (
        1_500_001,
        10**12,
        "mythic",
        "УНИКАЛЬНЫЙ РЕКОРД",
        "Аномальный урон • Топ-1%",
        (251, 113, 133),
        (98, 16, 40),
        4,
        16,
    ),
]


def get_damage_rarity(damage: int) -> dict:
    dmg = max(0, int(damage or 0))
    for lo, hi, code, title, subtitle, accent, bg, stars, glow in DAMAGE_RARITY_TIERS:
        if lo <= dmg <= hi:
            return {
                "code": code,
                "title": title,
                "subtitle": subtitle,
                "accent": accent,
                "bg": bg,
                "stars": stars,
                "glow": glow,
            }
    lo, hi, code, title, subtitle, accent, bg, stars, glow = DAMAGE_RARITY_TIERS[-1]
    return {
        "code": code,
        "title": title,
        "subtitle": subtitle,
        "accent": accent,
        "bg": bg,
        "stars": stars,
        "glow": glow,
    }


# Альтернативные CDN-слаги для кастомных/нейтральных предметов и новых героев
ICON_SLUG_ALIASES = {
    "hero:timbersaw": ["shredder"],
    "hero:windranger": ["windrunner"],
    "hero:largo": ["largo"],
    "hero:kez": ["kez"],
    "item:telescope": ["spy_gadget", "telescope"],
    "item:book_of_the_dead": ["demonicon", "book_of_the_dead", "necronomicon_3"],
    "item:devils_will": ["devils_will", "dagon_5"],
    "item:slippers_of_the_abyss": ["slippers_of_the_abyss", "spider_legs", "phase_boots"],
    "item:treads_of_ermacor": ["treads_of_ermacor", "power_treads"],
    "item:watchers_gaze": ["watchers_gaze", "helm_of_the_overlord", "desolator"],
    "item:pelt_of_the_old_wolf": ["pelt_of_the_old_wolf", "boots_of_elves", "cloak"],
    "item:chasm_stone": ["chasm_stone", "point_booster"],
    "item:vampire_fangs": ["vampire_fangs", "lifesteal"],
    "item:broom_handle": ["broom_handle", "claymore"],
    "item:quickening_charm": ["quickening_charm", "void_stone"],
    "item:fairys_trinket": ["fairys_trinket", "kaya"],
    "item:keen_optic": ["keen_optic", "aether_lens"],
    "item:enchanted_quiver": ["enchanted_quiver", "dragon_lance"],
    "item:wand_of_the_brine": ["wand_of_the_brine", "witch_blade", "kaya"],
    "item:greater_crit": ["greater_crit"],
    "item:lesser_crit": ["lesser_crit"],
}


# ==============================================================================
# ПОЛНАЯ БАЗА ИЗ 29 ГЕРОЕВ «БАЛАГАН БЕЗУМИЯ» (Midway of Madness, Act II)
# - 8 бесплатных стартовых героев (unlock="free")
# - 12 открываемых за 100 шестерёнок (unlock="cogs")
# - 9 заблокированных героев 2-й главы (available=False, unlock="chapter2")
# Базовые билды используются вместе с онлайн-статистикой Pick% / WR% из online_meta.py
# ==============================================================================
HERO_BUILDS = {
    # --- 8 БЕСПЛАТНЫХ СТАРТОВЫХ ГЕРОЕВ ---
    "crystal_maiden": {
        "name": "Crystal Maiden",
        "dota_slug": "crystal_maiden",
        "hero_id": 5,
        "available": True,
        "unlock": "free",
        "tier": "A-Tier",
        "winrate": "57.8%",
        "role": "Мана-аура / АоЕ-контроль",
        "icon": hero_url("crystal_maiden"),
        "priority": [
            ("black_king_bar", "BKB", "MUST HAVE"),
            ("ultimate_scepter", "Aghanim's", "ТЕМП"),
            ("shivas_guard", "Shiva's Guard", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Freezing Field)",
            "stages": [
                ("1–4 раунд", [("tranquil_boots", "Tranquils"), ("glimmer_cape", "Glimmer")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("ultimate_scepter", "Aghanim's")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("octarine_core", "Octarine"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Реликвии: Spell Prism • Timeless Relic • Trickster Cloak",
        },
        "save_build": {
            "title": "Сейв / Поддержка пати",
            "stages": [
                ("1–4 раунд", [("tranquil_boots", "Tranquils"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("glimmer_cape", "Glimmer"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("lotus_orb", "Lotus Orb"), ("wind_waker", "Wind Waker"), ("guardian_greaves", "Greaves")]),
            ],
            "gadgets": "Реликвии: Force Boots • Telescope • Trickster Cloak",
        },
    },
    "dark_seer": {
        "name": "Dark Seer",
        "dota_slug": "dark_seer",
        "hero_id": 55,
        "available": True,
        "unlock": "free",
        "tier": "A-Tier",
        "winrate": "58.2%",
        "role": "Стяжка волн / Ауры и щиты",
        "icon": hero_url("dark_seer"),
        "priority": [
            ("guardian_greaves", "Greaves", "ТЕМП"),
            ("shivas_guard", "Shiva's Guard", "MUST HAVE"),
            ("octarine_core", "Octarine Core", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Ion Shell + Стяжка)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("mekansm", "Mekansm")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("shivas_guard", "Shiva's")]),
                ("10–14 раунд", [("octarine_core", "Octarine"), ("ultimate_scepter", "Aghanim's"), ("refresher", "Refresher")]),
            ],
            "gadgets": "Реликвии: Spell Prism • Giant's Ring • Trickster Cloak",
        },
        "save_build": {
            "title": "Сейв / Фулл-ауры",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("crimson_guard", "Crimson"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("lotus_orb", "Lotus Orb"), ("heart", "Heart"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Реликвии: Minotaur Horn • Force Boots • Giant's Ring",
        },
    },
    "gyrocopter": {
        "name": "Gyrocopter",
        "dota_slug": "gyrocopter",
        "hero_id": 72,
        "available": True,
        "unlock": "free",
        "tier": "S-Tier",
        "winrate": "61.4%",
        "role": "АоЕ физ-керри / Зачистка волн",
        "icon": hero_url("gyrocopter"),
        "priority": [
            ("greater_crit", "Daedalus", "MUST HAVE"),
            ("black_king_bar", "BKB", "ТЕМП"),
            ("satanic", "Satanic", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Flak Cannon)",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("satanic", "Satanic"), ("butterfly", "Butterfly")]),
            ],
            "gadgets": "Реликвии: Ballista • Paladin Sword • Penta-Edged Sword",
        },
        "save_build": {
            "title": "Сейв / Живучий стрелок",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("dragon_lance", "Dragon Lance")]),
                ("5–9 раунд", [("hurricane_pike", "Pike"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("skadi", "Skadi"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Реликвии: Minotaur Horn • Force Boots • Elven Tunic",
        },
    },
    "hoodwink": {
        "name": "Hoodwink",
        "dota_slug": "hoodwink",
        "hero_id": 123,
        "available": True,
        "unlock": "free",
        "tier": "A-Tier",
        "winrate": "58.6%",
        "role": "Бёрст по волнам / Стан",
        "icon": hero_url("hoodwink"),
        "priority": [
            ("mjollnir", "Mjollnir", "ТЕМП"),
            ("greater_crit", "Daedalus", "MUST HAVE"),
            ("octarine_core", "Octarine Core", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Acorn Shot + Криты)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("mjollnir", "Mjollnir"), ("greater_crit", "Daedalus")]),
                ("10–14 раунд", [("octarine_core", "Octarine"), ("desolator", "Desolator"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Реликвии: Ballista • Khanda • Prince's Knife",
        },
        "save_build": {
            "title": "Сейв / Кайт-саппорт",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("glimmer_cape", "Glimmer"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("wind_waker", "Wind Waker"), ("lotus_orb", "Lotus Orb"), ("shivas_guard", "Shiva's")]),
            ],
            "gadgets": "Реликвии: Trickster Cloak • Spell Prism • Telescope",
        },
    },
    "kunkka": {
        "name": "Kunkka",
        "dota_slug": "kunkka",
        "hero_id": 23,
        "available": True,
        "unlock": "free",
        "tier": "A-Tier",
        "winrate": "57.9%",
        "role": "Фронтлейн / Сплэш и Ром",
        "icon": hero_url("kunkka"),
        "priority": [
            ("ultimate_scepter", "Aghanim's", "MUST HAVE"),
            ("shivas_guard", "Shiva's Guard", "ТЕМП"),
            ("black_king_bar", "BKB", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Торрент-шторм)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("blade_mail", "Blade Mail")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("shivas_guard", "Shiva's")]),
                ("10–14 раунд", [("octarine_core", "Octarine"), ("black_king_bar", "BKB"), ("refresher", "Refresher")]),
            ],
            "gadgets": "Реликвии: Spell Prism • Havoc Hammer • Giant's Ring",
        },
        "save_build": {
            "title": "Сейв / Физ-танк",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("crimson_guard", "Crimson"), ("heart", "Heart")]),
                ("10–14 раунд", [("assault", "Assault"), ("greater_crit", "Daedalus"), ("satanic", "Satanic")]),
            ],
            "gadgets": "Реликвии: Minotaur Horn • Paladin Sword • Penta-Edged Sword",
        },
    },
    "legion_commander": {
        "name": "Legion Commander",
        "dota_slug": "legion_commander",
        "hero_id": 104,
        "available": True,
        "unlock": "free",
        "tier": "S-Tier",
        "winrate": "61.5%",
        "role": "Фронтлейн / Соло-цель",
        "icon": hero_url("legion_commander"),
        "priority": [
            ("mjollnir", "Mjollnir", "ТЕМП"),
            ("black_king_bar", "BKB", "MUST HAVE"),
            ("satanic", "Satanic", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Керри-танк)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("mjollnir", "Mjollnir"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("assault", "Assault"), ("satanic", "Satanic"), ("greater_crit", "Daedalus")]),
            ],
            "gadgets": "Реликвии: Paladin Sword • Penta-Edged Sword • Watcher's Gaze",
        },
        "save_build": {
            "title": "Сейв / Танк-инициатор",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("blade_mail", "Blade Mail")]),
                ("5–9 раунд", [("crimson_guard", "Crimson"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("heart", "Heart"), ("assault", "Assault"), ("lotus_orb", "Lotus Orb")]),
            ],
            "gadgets": "Реликвии: Minotaur Horn • Giant's Ring • Treads of Ermacor",
        },
    },
    "lina": {
        "name": "Lina",
        "dota_slug": "lina",
        "hero_id": 25,
        "available": True,
        "unlock": "free",
        "tier": "A-Tier",
        "winrate": "57.6%",
        "role": "Взрывной маг-урон / АоЕ",
        "icon": hero_url("lina"),
        "priority": [
            ("octarine_core", "Octarine Core", "ТЕМП"),
            ("ethereal_blade", "Ethereal Blade", "MUST HAVE"),
            ("ultimate_scepter", "Aghanim's", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Маг-нюкер)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("ethereal_blade", "E-Blade"), ("shivas_guard", "Shiva's"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Реликвии: Timeless Relic • Devil's Will • Spell Prism",
        },
        "save_build": {
            "title": "Сейв / Кайт с дистанции",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("wind_waker", "Wind Waker"), ("bloodstone", "Bloodstone"), ("shivas_guard", "Shiva's")]),
            ],
            "gadgets": "Реликвии: Force Boots • Trickster Cloak • Wand of the Brine",
        },
    },
    "timbersaw": {
        "name": "Timbersaw",
        "dota_slug": "shredder",
        "hero_id": 98,
        "available": True,
        "unlock": "free",
        "tier": "S-Tier",
        "winrate": "60.7%",
        "role": "Чистый АоЕ-урон / Танк",
        "icon": hero_url("shredder"),
        "priority": [
            ("bloodstone", "Bloodstone", "MUST HAVE"),
            ("shivas_guard", "Shiva's Guard", "ТЕМП"),
            ("kaya_and_sange", "Kaya & Sange", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Чакрамы + Вампиризм)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("bloodstone", "Bloodstone"), ("shivas_guard", "Shiva's")]),
                ("10–14 раунд", [("kaya_and_sange", "Kaya & Sange"), ("octarine_core", "Octarine"), ("ultimate_scepter", "Aghanim's")]),
            ],
            "gadgets": "Реликвии: Spell Prism • Timeless Relic • Giant's Ring",
        },
        "save_build": {
            "title": "Сейв / Неубиваемый танк",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("pipe", "Pipe"), ("lotus_orb", "Lotus Orb")]),
                ("10–14 раунд", [("heart", "Heart"), ("shivas_guard", "Shiva's"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Реликвии: Minotaur Horn • Giant's Ring • Havoc Hammer",
        },
    },

    # --- 12 ОТКРЫВАЕМЫХ ГЕРОЕВ ЗА 100 ШЕСТЕРЁНОК (COGS) ---
    "largo": {
        "name": "Largo",
        "dota_slug": "largo",
        "hero_id": 155,
        "available": True,
        "unlock": "cogs",
        "tier": "S-Tier",
        "winrate": "64.2%",
        "role": "Контроль / АоЕ-прокаст",
        "icon": hero_url("largo"),
        "priority": [
            ("octarine_core", "Octarine Core", "MUST HAVE"),
            ("shivas_guard", "Shiva's Guard", "ТЕМП"),
            ("wind_waker", "Wind Waker", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Урон + Контроль)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("octarine_core", "Octarine"), ("shivas_guard", "Shiva's")]),
                ("10–14 раунд", [("kaya_and_sange", "Kaya & Sange"), ("wind_waker", "Wind Waker"), ("ultimate_scepter", "Aghanim's")]),
            ],
            "gadgets": "Реликвии: Spell Prism • Timeless Relic • Wand of the Brine",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("tranquil_boots", "Tranquils"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("lotus_orb", "Lotus Orb"), ("wind_waker", "Wind Waker"), ("heart", "Heart")]),
            ],
            "gadgets": "Реликвии: Force Boots • Trickster Cloak • Telescope",
        },
    },
    "axe": {
        "name": "Axe",
        "dota_slug": "axe",
        "hero_id": 2,
        "available": True,
        "unlock": "cogs",
        "tier": "S-Tier",
        "winrate": "62.8%",
        "role": "Танк / Агр волн и ответка",
        "icon": hero_url("axe"),
        "priority": [
            ("blade_mail", "Blade Mail", "MUST HAVE"),
            ("heart", "Heart", "ТЕМП"),
            ("shivas_guard", "Shiva's Guard", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Шипы + Крутилка)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("blade_mail", "Blade Mail")]),
                ("5–9 раунд", [("blink", "Blink"), ("heart", "Heart")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("ultimate_scepter", "Aghanim's"), ("octarine_core", "Octarine")]),
            ],
            "gadgets": "Реликвии: Giant's Ring • Havoc Hammer • Minotaur Horn",
        },
        "save_build": {
            "title": "Сейв / Непробиваемый щит",
            "stages": [
                ("1–4 раунд", [("tranquil_boots", "Tranquils"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("crimson_guard", "Crimson"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("heart", "Heart"), ("lotus_orb", "Lotus Orb"), ("assault", "Assault")]),
            ],
            "gadgets": "Реликвии: Giant's Ring • Minotaur Horn • Vambrace",
        },
    },
    "kez": {
        "name": "Kez",
        "dota_slug": "kez",
        "hero_id": 145,
        "available": True,
        "unlock": "cogs",
        "tier": "S-Tier",
        "winrate": "61.1%",
        "role": "Две стойки / Соло-бёрст боссов",
        "icon": hero_url("kez"),
        "priority": [
            ("greater_crit", "Daedalus", "MUST HAVE"),
            ("black_king_bar", "BKB", "ТЕМП"),
            ("satanic", "Satanic", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Катана + Криты)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("mjollnir", "Mjollnir"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("satanic", "Satanic"), ("butterfly", "Butterfly")]),
            ],
            "gadgets": "Реликвии: Paladin Sword • Penta-Edged Sword • Slippers of the Abyss",
        },
        "save_build": {
            "title": "Сейв / Живучий дуэлянт",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("skadi", "Skadi")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("satanic", "Satanic")]),
                ("10–14 раунд", [("assault", "Assault"), ("wind_waker", "Wind Waker"), ("heart", "Heart")]),
            ],
            "gadgets": "Реликвии: Minotaur Horn • Elven Tunic • Treads of Ermacor",
        },
    },
    "venomancer": {
        "name": "Venomancer",
        "dota_slug": "venomancer",
        "hero_id": 40,
        "available": True,
        "unlock": "cogs",
        "tier": "A-Tier",
        "winrate": "59.1%",
        "role": "Периодический урон / Варды",
        "icon": hero_url("venomancer"),
        "priority": [
            ("ultimate_scepter", "Aghanim's", "MUST HAVE"),
            ("octarine_core", "Octarine Core", "ТЕМП"),
            ("shivas_guard", "Shiva's Guard", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Яд + Варды)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("veil_of_discord", "Veil")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("kaya_and_sange", "Kaya & Sange"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Реликвии: Timeless Relic • Spell Prism • Book of the Dead",
        },
        "save_build": {
            "title": "Сейв / Ауры для пати",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("mekansm", "Mekansm")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("ultimate_scepter", "Aghanim's"), ("force_staff", "Force Staff"), ("lotus_orb", "Lotus Orb")]),
            ],
            "gadgets": "Реликвии: Telescope • Force Boots • Trickster Cloak",
        },
    },
    "muerta": {
        "name": "Muerta",
        "dota_slug": "muerta",
        "hero_id": 138,
        "available": True,
        "unlock": "cogs",
        "tier": "A-Tier",
        "winrate": "58.4%",
        "role": "Маг-керри / Бёрст боссов",
        "icon": hero_url("muerta"),
        "priority": [
            ("mjollnir", "Mjollnir", "ТЕМП"),
            ("revenants_brooch", "Brooch", "MUST HAVE"),
            ("black_king_bar", "BKB", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Ульт + Пробитие)",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("mjollnir", "Mjollnir"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("revenants_brooch", "Brooch"), ("satanic", "Satanic")]),
            ],
            "gadgets": "Реликвии: Ballista • Timeless Relic • Prince's Knife",
        },
        "save_build": {
            "title": "Сейв / Кайт",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("dragon_lance", "Dragon Lance")]),
                ("5–9 раунд", [("hurricane_pike", "Pike"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("wind_waker", "Wind Waker"), ("mjollnir", "Mjollnir")]),
            ],
            "gadgets": "Реликвии: Force Boots • Trickster Cloak • Elven Tunic",
        },
    },
    "troll_warlord": {
        "name": "Troll Warlord",
        "dota_slug": "troll_warlord",
        "hero_id": 95,
        "available": True,
        "unlock": "cogs",
        "tier": "A-Tier",
        "winrate": "58.0%",
        "role": "Физ-керри / Бессмертие в ульте",
        "icon": hero_url("troll_warlord"),
        "priority": [
            ("mjollnir", "Mjollnir", "ТЕМП"),
            ("black_king_bar", "BKB", "MUST HAVE"),
            ("satanic", "Satanic", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Скорость атаки + Криты)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("mjollnir", "Mjollnir"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("satanic", "Satanic"), ("butterfly", "Butterfly")]),
            ],
            "gadgets": "Реликвии: Paladin Sword • Slippers of the Abyss • Watcher's Gaze",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("skadi", "Skadi")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("assault", "Assault"), ("heart", "Heart")]),
            ],
            "gadgets": "Реликвии: Minotaur Horn • Treads of Ermacor • Elven Tunic",
        },
    },
    "void_spirit": {
        "name": "Void Spirit",
        "dota_slug": "void_spirit",
        "hero_id": 126,
        "available": True,
        "unlock": "cogs",
        "tier": "A-Tier",
        "winrate": "57.2%",
        "role": "Мобильный маг-боец / Щит",
        "icon": hero_url("void_spirit"),
        "priority": [
            ("kaya_and_sange", "Kaya & Sange", "ТЕМП"),
            ("octarine_core", "Octarine Core", "MUST HAVE"),
            ("ultimate_scepter", "Aghanim's", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Маг-прокаст)",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("kaya_and_sange", "Kaya & Sange"), ("ultimate_scepter", "Aghanim's")]),
                ("10–14 раунд", [("octarine_core", "Octarine"), ("shivas_guard", "Shiva's"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Реликвии: Spell Prism • Timeless Relic • Devil's Will",
        },
        "save_build": {
            "title": "Сейв / Щит и мобильность",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("black_king_bar", "BKB")]),
                ("5–9 раунд", [("wind_waker", "Wind Waker"), ("shivas_guard", "Shiva's")]),
                ("10–14 раунд", [("heart", "Heart"), ("lotus_orb", "Lotus Orb"), ("octarine_core", "Octarine")]),
            ],
            "gadgets": "Реликвии: Trickster Cloak • Minotaur Horn • Force Boots",
        },
    },
    "mirana": {
        "name": "Mirana",
        "dota_slug": "mirana",
        "hero_id": 9,
        "available": True,
        "unlock": "cogs",
        "tier": "B-Tier",
        "winrate": "56.1%",
        "role": "АоЕ Starstorm / Мобильность",
        "icon": hero_url("mirana"),
        "priority": [
            ("mjollnir", "Mjollnir", "ТЕМП"),
            ("ultimate_scepter", "Aghanim's", "MUST HAVE"),
            ("greater_crit", "Daedalus", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Starstorm + ДПС)",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("mjollnir", "Mjollnir")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("black_king_bar", "BKB"), ("satanic", "Satanic")]),
            ],
            "gadgets": "Реликвии: Ballista • Prince's Knife • Elven Tunic",
        },
        "save_build": {
            "title": "Сейв / Поддержка пати",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("mekansm", "Mekansm")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("solar_crest", "Solar Crest")]),
                ("10–14 раунд", [("lotus_orb", "Lotus Orb"), ("wind_waker", "Wind Waker"), ("pipe", "Pipe")]),
            ],
            "gadgets": "Реликвии: Trickster Cloak • Force Boots • Telescope",
        },
    },
    "sniper": {
        "name": "Sniper",
        "dota_slug": "sniper",
        "hero_id": 35,
        "available": True,
        "unlock": "cogs",
        "tier": "B-Tier",
        "winrate": "55.4%",
        "role": "Дальний ДПС / Турель",
        "icon": hero_url("sniper"),
        "priority": [
            ("mjollnir", "Mjollnir", "ТЕМП"),
            ("greater_crit", "Daedalus", "MUST HAVE"),
            ("hurricane_pike", "Hurricane Pike", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Турель)",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("dragon_lance", "Dragon Lance")]),
                ("5–9 раунд", [("mjollnir", "Mjollnir"), ("hurricane_pike", "Pike")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("monkey_king_bar", "MKB"), ("satanic", "Satanic")]),
            ],
            "gadgets": "Реликвии: Ballista • Khanda • Watcher's Gaze",
        },
        "save_build": {
            "title": "Сейв / Мобильный стрелок",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("dragon_lance", "Dragon Lance")]),
                ("5–9 раунд", [("hurricane_pike", "Pike"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("skadi", "Skadi"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Реликвии: Force Boots • Elven Tunic • Trickster Cloak",
        },
    },
    "snapfire": {
        "name": "Snapfire",
        "dota_slug": "snapfire",
        "hero_id": 128,
        "available": True,
        "unlock": "cogs",
        "tier": "B-Tier",
        "winrate": "54.7%",
        "role": "АоЕ-прокаст / Артиллерия",
        "icon": hero_url("snapfire"),
        "priority": [
            ("octarine_core", "Octarine Core", "MUST HAVE"),
            ("shivas_guard", "Shiva's Guard", "ТЕМП"),
            ("greater_crit", "Daedalus", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Артиллерия)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("octarine_core", "Octarine"), ("shivas_guard", "Shiva's")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("kaya_and_sange", "Kaya & Sange"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Реликвии: Ballista • Spell Prism • Timeless Relic",
        },
        "save_build": {
            "title": "Сейв / Саппорт-спасатель",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("glimmer_cape", "Glimmer")]),
                ("10–14 раунд", [("ultimate_scepter", "Aghanim's"), ("lotus_orb", "Lotus Orb"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Реликвии: Force Boots • Telescope • Trickster Cloak",
        },
    },
    "techies": {
        "name": "Techies",
        "dota_slug": "techies",
        "hero_id": 105,
        "available": True,
        "unlock": "cogs",
        "tier": "B-Tier",
        "winrate": "54.3%",
        "role": "Взрывной АоЕ-урон / Мины",
        "icon": hero_url("techies"),
        "priority": [
            ("octarine_core", "Octarine Core", "MUST HAVE"),
            ("ethereal_blade", "Ethereal Blade", "ТЕМП"),
            ("ultimate_scepter", "Aghanim's", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Мины + Прокаст)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("ethereal_blade", "E-Blade"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("ultimate_scepter", "Aghanim's"), ("shivas_guard", "Shiva's"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Реликвии: Spell Prism • Devil's Will • Timeless Relic",
        },
        "save_build": {
            "title": "Сейв / Кайт-минёр",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("glimmer_cape", "Glimmer"), ("wind_waker", "Wind Waker")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("lotus_orb", "Lotus Orb"), ("heart", "Heart")]),
            ],
            "gadgets": "Реликвии: Force Boots • Trickster Cloak • Wand of the Brine",
        },
    },
    "marci": {
        "name": "Marci",
        "dota_slug": "marci",
        "hero_id": 136,
        "available": True,
        "unlock": "cogs",
        "tier": "B-Tier",
        "winrate": "53.5%",
        "role": "Мобильный боец / Бафф",
        "icon": hero_url("marci"),
        "priority": [
            ("black_king_bar", "BKB", "MUST HAVE"),
            ("basher", "Skull Basher", "ТЕМП"),
            ("satanic", "Satanic", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Серия ударов)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("basher", "Basher")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("greater_crit", "Daedalus")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("assault", "Assault"), ("monkey_king_bar", "MKB")]),
            ],
            "gadgets": "Реликвии: Paladin Sword • Penta-Edged Sword • Slippers of the Abyss",
        },
        "save_build": {
            "title": "Сейв / Поддержка керри",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("solar_crest", "Solar Crest")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("vladmir", "Vladmir's")]),
                ("10–14 раунд", [("lotus_orb", "Lotus Orb"), ("heart", "Heart"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Реликвии: Minotaur Horn • Treads of Ermacor • Vambrace",
        },
    },

    # --- 9 ЗАБЛОКИРОВАННЫХ ГЕРОЕВ 2-Й ГЛАВЫ (Act II Chapter 2 — со скриншота) ---
    "invoker": {
        "name": "Invoker",
        "dota_slug": "invoker",
        "hero_id": 74,
        "available": False,
        "unlock": "chapter2",
        "tier": "Глава 2",
        "winrate": "Скоро",
        "role": "Ещё не доступен • 10 заклинаний",
        "icon": hero_url("invoker"),
        "priority": [
            ("octarine_core", "Octarine Core", "ГЛАВА 2"),
            ("ultimate_scepter", "Aghanim's", "ГЛАВА 2"),
            ("refresher", "Refresher Orb", "ГЛАВА 2"),
        ],
        "meta_build": {
            "title": "Откроется во 2-й главе (Предварительно)",
            "stages": [
                ("1–4 раунд", [("travel_boots", "Travels"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("refresher", "Refresher"), ("shivas_guard", "Shiva's")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("wind_waker", "Wind Waker")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("heart", "Heart")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
    },
    "ursa": {
        "name": "Ursa",
        "dota_slug": "ursa",
        "hero_id": 70,
        "available": False,
        "unlock": "chapter2",
        "tier": "Глава 2",
        "winrate": "Скоро",
        "role": "Ещё не доступен • Урон по боссам",
        "icon": hero_url("ursa"),
        "priority": [
            ("black_king_bar", "BKB", "ГЛАВА 2"),
            ("basher", "Skull Basher", "ГЛАВА 2"),
            ("satanic", "Satanic", "ГЛАВА 2"),
        ],
        "meta_build": {
            "title": "Откроется во 2-й главе (Предварительно)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("basher", "Basher")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("ultimate_scepter", "Aghanim's")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("greater_crit", "Daedalus")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("heart", "Heart")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
    },
    "dazzle": {
        "name": "Dazzle",
        "dota_slug": "dazzle",
        "hero_id": 50,
        "available": False,
        "unlock": "chapter2",
        "tier": "Глава 2",
        "winrate": "Скоро",
        "role": "Ещё не доступен • Подсейв и хил",
        "icon": hero_url("dazzle"),
        "priority": [
            ("ultimate_scepter", "Aghanim's", "ГЛАВА 2"),
            ("octarine_core", "Octarine Core", "ГЛАВА 2"),
            ("guardian_greaves", "Greaves", "ГЛАВА 2"),
        ],
        "meta_build": {
            "title": "Откроется во 2-й главе (Предварительно)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("mekansm", "Mekansm")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("guardian_greaves", "Greaves"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("glimmer_cape", "Glimmer")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("solar_crest", "Solar Crest")]),
                ("10–14 раунд", [("lotus_orb", "Lotus Orb"), ("pipe", "Pipe")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
    },
    "spirit_breaker": {
        "name": "Spirit Breaker",
        "dota_slug": "spirit_breaker",
        "hero_id": 71,
        "available": False,
        "unlock": "chapter2",
        "tier": "Глава 2",
        "winrate": "Скоро",
        "role": "Ещё не доступен • Разгон и баши",
        "icon": hero_url("spirit_breaker"),
        "priority": [
            ("octarine_core", "Octarine Core", "ГЛАВА 2"),
            ("blade_mail", "Blade Mail", "ГЛАВА 2"),
            ("black_king_bar", "BKB", "ГЛАВА 2"),
        ],
        "meta_build": {
            "title": "Откроется во 2-й главе (Предварительно)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("blade_mail", "Blade Mail")]),
                ("5–9 раунд", [("octarine_core", "Octarine"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("wind_waker", "Wind Waker"), ("kaya_and_sange", "Kaya & Sange")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("crimson_guard", "Crimson"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("heart", "Heart"), ("lotus_orb", "Lotus Orb")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
    },
    "arc_warden": {
        "name": "Arc Warden",
        "dota_slug": "arc_warden",
        "hero_id": 113,
        "available": False,
        "unlock": "chapter2",
        "tier": "Глава 2",
        "winrate": "Скоро",
        "role": "Ещё не доступен • Клон и ДПС",
        "icon": hero_url("arc_warden"),
        "priority": [
            ("mjollnir", "Mjollnir", "ГЛАВА 2"),
            ("octarine_core", "Octarine Core", "ГЛАВА 2"),
            ("greater_crit", "Daedalus", "ГЛАВА 2"),
        ],
        "meta_build": {
            "title": "Откроется во 2-й главе (Предварительно)",
            "stages": [
                ("1–4 раунд", [("travel_boots", "Travels"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("mjollnir", "Mjollnir"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("hurricane_pike", "Pike")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("travel_boots", "Travels"), ("dragon_lance", "Dragon Lance")]),
                ("5–9 раунд", [("hurricane_pike", "Pike"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("skadi", "Skadi"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
    },
    "oracle": {
        "name": "Oracle",
        "dota_slug": "oracle",
        "hero_id": 111,
        "available": False,
        "unlock": "chapter2",
        "tier": "Глава 2",
        "winrate": "Скоро",
        "role": "Ещё не доступен • Хил и диспел",
        "icon": hero_url("oracle"),
        "priority": [
            ("guardian_greaves", "Greaves", "ГЛАВА 2"),
            ("octarine_core", "Octarine Core", "ГЛАВА 2"),
            ("ultimate_scepter", "Aghanim's", "ГЛАВА 2"),
        ],
        "meta_build": {
            "title": "Откроется во 2-й главе (Предварительно)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("mekansm", "Mekansm")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("ultimate_scepter", "Aghanim's"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("glimmer_cape", "Glimmer")]),
                ("5–9 раунд", [("force_staff", "Force Staff"), ("lotus_orb", "Lotus Orb")]),
                ("10–14 раунд", [("pipe", "Pipe"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
    },
    "keeper_of_the_light": {
        "name": "Keeper of the Light",
        "dota_slug": "keeper_of_the_light",
        "hero_id": 90,
        "available": False,
        "unlock": "chapter2",
        "tier": "Глава 2",
        "winrate": "Скоро",
        "role": "Ещё не доступен • Откат КД и свет",
        "icon": hero_url("keeper_of_the_light"),
        "priority": [
            ("octarine_core", "Octarine Core", "ГЛАВА 2"),
            ("ultimate_scepter", "Aghanim's", "ГЛАВА 2"),
            ("ethereal_blade", "Ethereal Blade", "ГЛАВА 2"),
        ],
        "meta_build": {
            "title": "Откроется во 2-й главе (Предварительно)",
            "stages": [
                ("1–4 раунд", [("travel_boots", "Travels"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("octarine_core", "Octarine"), ("ultimate_scepter", "Aghanim's")]),
                ("10–14 раунд", [("ethereal_blade", "E-Blade"), ("shivas_guard", "Shiva's")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("tranquil_boots", "Tranquils"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("glimmer_cape", "Glimmer"), ("solar_crest", "Solar Crest")]),
                ("10–14 раунд", [("wind_waker", "Wind Waker"), ("lotus_orb", "Lotus Orb")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
    },
    "windranger": {
        "name": "Windranger",
        "dota_slug": "windrunner",
        "hero_id": 21,
        "available": False,
        "unlock": "chapter2",
        "tier": "Глава 2",
        "winrate": "Скоро",
        "role": "Ещё не доступен • Фокус по боссам",
        "icon": hero_url("windrunner"),
        "priority": [
            ("mjollnir", "Mjollnir", "ГЛАВА 2"),
            ("black_king_bar", "BKB", "ГЛАВА 2"),
            ("greater_crit", "Daedalus", "ГЛАВА 2"),
        ],
        "meta_build": {
            "title": "Откроется во 2-й главе (Предварительно)",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("mjollnir", "Mjollnir"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("monkey_king_bar", "MKB")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("ultimate_scepter", "Aghanim's")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
    },
    "mars": {
        "name": "Mars",
        "dota_slug": "mars",
        "hero_id": 129,
        "available": False,
        "unlock": "chapter2",
        "tier": "Глава 2",
        "winrate": "Скоро",
        "role": "Ещё не доступен • Арена и фронтлейн",
        "icon": hero_url("mars"),
        "priority": [
            ("black_king_bar", "BKB", "ГЛАВА 2"),
            ("desolator", "Desolator", "ГЛАВА 2"),
            ("refresher", "Refresher Orb", "ГЛАВА 2"),
        ],
        "meta_build": {
            "title": "Откроется во 2-й главе (Предварительно)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("desolator", "Desolator")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("greater_crit", "Daedalus")]),
                ("10–14 раунд", [("refresher", "Refresher"), ("satanic", "Satanic")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("crimson_guard", "Crimson"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("heart", "Heart"), ("shivas_guard", "Shiva's")]),
            ],
            "gadgets": "Закрыт до выхода 2-й главы ивента",
        },
    },
}


# ==============================================================================
# ВСЕ 21 РЕЦЕПТ РЕЛИКВИЙ «БАЛАГАНА БЕЗУМИЯ» (ТОЧНО ПО СКРИНШОТУ И РЕЖИМУ)
# ==============================================================================
RELIC_RECIPES = {
    "ballista": {
        "num": 1,
        "name": "Ballista",
        "rarity": "Топ-тир",
        "bonus": "+250 дальности атаки и отталкивание",
        "tip": "Мастхэв на Sniper, Gyrocopter, Muerta, Hoodwink",
        "icon_key": "ballista",
        "recipe_cost": 1800,
        "ingredients": [
            ("enchanted_quiver", "Enchanted Quiver"),
            ("dragon_lance", "Dragon Lance"),
        ],
    },
    "devils_will": {
        "num": 2,
        "name": "Devil's Will",
        "rarity": "Топ-тир",
        "bonus": "Усиленный взрывной маг-бёрст и вампиризм",
        "tip": "Собирать магам под быстрый снос боссов",
        "icon_key": "devils_will",
        "recipe_cost": 1100,
        "ingredients": [
            ("dagon_5", "Dagon 5"),
        ],
    },
    "elven_tunic": {
        "num": 3,
        "name": "Elven Tunic",
        "rarity": "Редкая",
        "bonus": "Скорость атаки, уклонение и бег",
        "tip": "Отличный слот ловкачам и стрелкам",
        "icon_key": "elven_tunic",
        "recipe_cost": 500,
        "ingredients": [
            ("pelt_of_the_old_wolf", "Pelt of the Old Wolf"),
            ("hyperstone", "Hyperstone"),
            ("talisman_of_evasion", "Talisman of Evasion"),
        ],
    },
    "force_boots": {
        "num": 4,
        "name": "Force Boots",
        "rarity": "Топ-тир",
        "bonus": "Диспел + рывок вперёд с малым КД",
        "tip": "Лучший сапог-сейв от механик финального босса",
        "icon_key": "force_boots",
        "recipe_cost": 0,
        "ingredients": [
            ("boots", "Boots of Speed"),
            ("force_staff", "Force Staff"),
            ("aether_lens", "Aether Lens"),
        ],
    },
    "giants_ring": {
        "num": 5,
        "name": "Giant's Ring",
        "rarity": "Топ-тир",
        "bonus": "Огромная сила, свободный проход и АоЕ-урон от шагов",
        "tip": "Топ-выбор для Axe, Timbersaw, Kunkka, LC",
        "icon_key": "giants_ring",
        "recipe_cost": 1200,
        "ingredients": [
            ("ring_of_health", "Ring of Health"),
            ("reaver", "Reaver"),
            ("ogre_axe", "Ogre Axe"),
        ],
    },
    "havoc_hammer": {
        "num": 6,
        "name": "Havoc Hammer",
        "rarity": "Редкая",
        "bonus": "Сила + отбрасывающий АоЕ-удар вокруг себя",
        "tip": "Помогает танкам скидывать толпу мобов",
        "icon_key": "havoc_hammer",
        "recipe_cost": 0,
        "ingredients": [
            ("reaver", "Reaver"),
            ("chasm_stone", "Chasm Stone"),
            ("mithril_hammer", "Mithril Hammer"),
        ],
    },
    "khanda": {
        "num": 7,
        "name": "Khanda",
        "rarity": "Редкая",
        "bonus": "Крит-урон от направленных скиллов + все статы",
        "tip": "Сильно бустит Sniper, Hoodwink и нюкеров",
        "icon_key": "khanda",
        "recipe_cost": 0,
        "ingredients": [
            ("phylactery", "Phylactery"),
            ("lesser_crit", "Crystalys"),
        ],
    },
    "minotaur_horn": {
        "num": 8,
        "name": "Minotaur Horn",
        "rarity": "Топ-тир",
        "bonus": "Активный иммунитет к магии (мини-БКБ) + сила",
        "tip": "Спасает от контроля на высоких сложностях",
        "icon_key": "minotaur_horn",
        "recipe_cost": 0,
        "ingredients": [
            ("sange", "Sange"),
            ("vanguard", "Vanguard"),
            ("wind_lace", "Wind Lace"),
        ],
    },
    "paladin_sword": {
        "num": 9,
        "name": "Paladin Sword",
        "rarity": "Редкая",
        "bonus": "Вампиризм, усиление лечения и урон",
        "tip": "Ключевой сустейн для физ-керри (LC, Kez, Troll, Marci)",
        "icon_key": "paladin_sword",
        "recipe_cost": 1000,
        "ingredients": [
            ("sange", "Sange"),
            ("vampire_fangs", "Vampire Fangs"),
        ],
    },
    "penta_edged_sword": {
        "num": 10,
        "name": "Penta-Edged Sword",
        "rarity": "Топ-тир",
        "bonus": "Урон, дальность ближнего боя и замедление",
        "tip": "Мощный урон с руки для мили-керри",
        "icon_key": "penta_edged_sword",
        "recipe_cost": 1500,
        "ingredients": [
            ("broom_handle", "Broom Handle"),
            ("broadsword", "Broadsword"),
            ("relic", "Sacred Relic"),
        ],
    },
    "princes_knife": {
        "num": 11,
        "name": "Prince's Knife",
        "rarity": "Редкая",
        "bonus": "Хекс с тычки + ускорение снарядов",
        "tip": "Отлично контролирует опасных мини-боссов на ренжах",
        "icon_key": "princes_knife",
        "recipe_cost": 750,
        "ingredients": [
            ("falcon_blade", "Falcon Blade"),
            ("mage_slayer", "Mage Slayer"),
        ],
    },
    "spell_prism": {
        "num": 12,
        "name": "Spell Prism",
        "rarity": "Топ-тир",
        "bonus": "Снижение КД способностей, мана-реген и статы",
        "tip": "Мастхэв для Largo, Lina, Timbersaw, Dark Seer, Techies",
        "icon_key": "spell_prism",
        "recipe_cost": 600,
        "ingredients": [
            ("quickening_charm", "Quickening Charm"),
            ("ultimate_orb", "Ultimate Orb"),
        ],
    },
    "telescope": {
        "num": 13,
        "name": "Telescope",
        "rarity": "Редкая",
        "bonus": "Аура дальности каста и атаки для всей пати",
        "tip": "Один на команду сильно упрощает позиционку",
        "icon_key": "telescope",
        "recipe_cost": 0,
        "ingredients": [
            ("keen_optic", "Keen Optic"),
            ("aether_lens", "Aether Lens"),
            ("ultimate_orb", "Ultimate Orb"),
        ],
    },
    "timeless_relic": {
        "num": 14,
        "name": "Timeless Relic",
        "rarity": "Топ-тир",
        "bonus": "+урон заклинаний и +длительность дебаффов",
        "tip": "Сильно разгоняет яд Venomancer и прокаст магов",
        "icon_key": "timeless_relic",
        "recipe_cost": 1000,
        "ingredients": [
            ("fairys_trinket", "Fairy's Trinket"),
            ("mystic_staff", "Mystic Staff"),
        ],
    },
    "trickster_cloak": {
        "num": 15,
        "name": "Trickster Cloak",
        "rarity": "Редкая",
        "bonus": "Уклонение, маг-резист и активный инвиз",
        "tip": "Отличный сейв для саппортов и тонких кастеров",
        "icon_key": "trickster_cloak",
        "recipe_cost": 1200,
        "ingredients": [
            ("solar_crest", "Solar Crest"),
            ("glimmer_cape", "Glimmer Cape"),
        ],
    },
    "vambrace": {
        "num": 16,
        "name": "Vambrace",
        "rarity": "Базовая",
        "bonus": "Переключаемые статы + компонент для Treads of Ermacor",
        "tip": "Дешёвый ранний разгон и база для апгрейда сапог",
        "icon_key": "vambrace",
        "recipe_cost": 990,
        "ingredients": [
            ("bracer", "Bracer / Wraith / Null"),
            ("bracer", "Bracer / Wraith / Null"),
        ],
    },
    "book_of_the_dead": {
        "num": 17,
        "name": "Book of the Dead",
        "rarity": "Топ-тир",
        "bonus": "Призыв сильных юнитов + аура скорости и урона",
        "tip": "Отвлекает мобов и помогает заливать боссов",
        "icon_key": "book_of_the_dead",
        "recipe_cost": 1250,
        "ingredients": [
            ("necronomicon_3", "Necronomicon 3"),
        ],
    },
    "slippers_of_the_abyss": {
        "num": 18,
        "name": "Slippers of the Abyss",
        "rarity": "Редкая",
        "bonus": "Высокая скорость, уклонение и вампиризм",
        "tip": "Темповый слот на агрессивных физ-керри",
        "icon_key": "slippers_of_the_abyss",
        "recipe_cost": 1150,
        "ingredients": [
            ("phase_boots", "Phase Boots"),
            ("mask_of_madness", "Mask of Madness"),
            ("talisman_of_evasion", "Talisman of Evasion"),
        ],
    },
    "treads_of_ermacor": {
        "num": 19,
        "name": "Treads of Ermacor",
        "rarity": "Топ-тир",
        "bonus": "Улучшенные ПТ с огромными статами и скоростью атаки",
        "tip": "Финальный сапог для большинства кор-героев",
        "icon_key": "treads_of_ermacor",
        "recipe_cost": 2000,
        "ingredients": [
            ("power_treads", "Power Treads"),
            ("vambrace", "Vambrace"),
        ],
    },
    "wand_of_the_brine": {
        "num": 20,
        "name": "Wand of the Brine",
        "rarity": "Редкая",
        "bonus": "Защитный пузырь с хилом и снятием дебаффов",
        "tip": "Сейвит себя или союзника от смертельных механик",
        "icon_key": "wand_of_the_brine",
        "recipe_cost": 600,
        "ingredients": [
            ("mystic_staff", "Mystic Staff"),
            ("kaya", "Kaya"),
        ],
    },
    "watchers_gaze": {
        "num": 21,
        "name": "Watcher's Gaze",
        "rarity": "Топ-тир",
        "bonus": "Срез брони + броня/реген и окаменение врагов",
        "tip": "Мощный дебафф брони против жирных боссов",
        "icon_key": "watchers_gaze",
        "recipe_cost": 1500,
        "ingredients": [
            ("desolator", "Desolator"),
            ("helm_of_iron_will", "Helm of Iron Will"),
        ],
    },
}

AVAILABLE_HERO_KEYS = [k for k, h in HERO_BUILDS.items() if h.get("available", True)]
HIDDEN_HERO_KEYS = [k for k, h in HERO_BUILDS.items() if not h.get("available", True)]

COURIER_HEROES = [HERO_BUILDS[k]["name"] for k in AVAILABLE_HERO_KEYS]
HIDDEN_HEROES = [HERO_BUILDS[k]["name"] for k in HIDDEN_HERO_KEYS]

HERO_ID_TO_KEY = {h["hero_id"]: k for k, h in HERO_BUILDS.items() if h.get("hero_id")}
HERO_ID_TO_NAME = {h["hero_id"]: h["name"] for h in HERO_BUILDS.values() if h.get("hero_id")}
