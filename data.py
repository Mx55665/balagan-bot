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
            "gadgets": "Сувенир-старт: Arctic Coat • Реликвии: Spell Prism • Timeless Relic • Wand of the Brine",
        },
        "save_build": {
            "title": "Сейв / Поддержка пати",
            "stages": [
                ("1–4 раунд", [("tranquil_boots", "Tranquils"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("glimmer_cape", "Glimmer"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("lotus_orb", "Lotus Orb"), ("wind_waker", "Wind Waker"), ("guardian_greaves", "Greaves")]),
            ],
            "gadgets": "Сувенир-старт: Miniature Igloo / Gorgon's Gem • Реликвии: Force Boots • Trickster Cloak",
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
            "title": "Основной мета-билд (Ion Shell / Surge)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("mekansm", "Mekansm")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("shivas_guard", "Shiva's")]),
                ("10–14 раунд", [("octarine_core", "Octarine"), ("ultimate_scepter", "Aghanim's"), ("refresher", "Refresher")]),
            ],
            "gadgets": "Сувенир-старт: Pocket Mirror / Ishkafel's Kaleidoscope • Реликвии: Spell Prism • Giant's Ring",
        },
        "save_build": {
            "title": "Сейв / Фулл-ауры",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("crimson_guard", "Crimson"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("lotus_orb", "Lotus Orb"), ("heart", "Heart"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Сувенир-старт: Pocket Mirror / Frostburn Skull • Реликвии: Minotaur Horn • Force Boots",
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
            "gadgets": "Сувенир-старт: Napalm Array / Wingman's Badge • Реликвии: Ballista • Paladin Sword",
        },
        "save_build": {
            "title": "Сейв / Живучий стрелок",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("dragon_lance", "Dragon Lance")]),
                ("5–9 раунд", [("hurricane_pike", "Pike"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("skadi", "Skadi"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Сувенир-старт: Jaw of the Vile / Slyrak's Heart • Реликвии: Minotaur Horn • Force Boots",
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
                ("1–4 раунд", [("power_treads", "Treads"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("mjollnir", "Mjollnir"), ("greater_crit", "Daedalus")]),
                ("10–14 раунд", [("butterfly", "Butterfly"), ("desolator", "Desolator"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Сувенир-старт: Seed Repeater / Conifer Caltrops • Реликвии: Ballista • Watcher's Gaze",
        },
        "save_build": {
            "title": "Сейв / Кайт-саппорт",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("glimmer_cape", "Glimmer"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("wind_waker", "Wind Waker"), ("lotus_orb", "Lotus Orb"), ("shivas_guard", "Shiva's")]),
            ],
            "gadgets": "Сувенир-старт: Conifer Caltrops / Bandit's Net • Реликвии: Trickster Cloak • Spell Prism",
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
            ("octarine_core", "Octarine Core", "ТЕМП"),
            ("shivas_guard", "Shiva's Guard", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Ghostship + Torrent)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("blade_mail", "Blade Mail")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("assault", "Assault"), ("refresher", "Refresher")]),
            ],
            "gadgets": "Сувенир-старт: Captain's Wheel / Tiny Boat • Реликвии: Spell Prism • Giant's Ring",
        },
        "save_build": {
            "title": "Сейв / Физ-танк",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("crimson_guard", "Crimson"), ("heart", "Heart")]),
                ("10–14 раунд", [("assault", "Assault"), ("greater_crit", "Daedalus"), ("satanic", "Satanic")]),
            ],
            "gadgets": "Сувенир-старт: Claddish Cutlass / Sea Legs • Реликвии: Minotaur Horn • Havoc Hammer",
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
            ("assault", "Assault Cuirass", "MUST HAVE"),
            ("ultimate_scepter", "Aghanim's", "ТЕМП"),
            ("greater_crit", "Daedalus", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Gladiators, Unite!)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("assault", "Assault"), ("ultimate_scepter", "Aghanim's")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("satanic", "Satanic"), ("sange_and_yasha", "S&Y")]),
            ],
            "gadgets": "Сувенир-старт: Commander's Warhorn / Stonehall Gauntlet • Реликвии: Spell Prism • Watcher's Gaze",
        },
        "save_build": {
            "title": "Сейв / Танк-инициатор",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("blade_mail", "Blade Mail")]),
                ("5–9 раунд", [("crimson_guard", "Crimson"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("heart", "Heart"), ("assault", "Assault"), ("lotus_orb", "Lotus Orb")]),
            ],
            "gadgets": "Сувенир-старт: Bronze Legion Emblem / Jaw of the Vile • Реликвии: Minotaur Horn • Giant's Ring",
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
            ("greater_crit", "Daedalus", "MUST HAVE"),
            ("octarine_core", "Octarine Core", "ТЕМП"),
            ("ultimate_scepter", "Aghanim's", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Fiery Soul / Laguna)",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("satanic", "Satanic"), ("mjollnir", "Mjollnir")]),
            ],
            "gadgets": "Сувенир-старт: Splintered Bolt / Smoldering Soul • Реликвии: Spell Prism • Timeless Relic",
        },
        "save_build": {
            "title": "Сейв / Кайт с дистанции",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("wind_waker", "Wind Waker"), ("bloodstone", "Bloodstone"), ("shivas_guard", "Shiva's")]),
            ],
            "gadgets": "Сувенир-старт: Olympian Gauntlets / Slyrak's Heart • Реликвии: Force Boots • Trickster Cloak",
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
            ("kaya_and_sange", "Kaya & Sange", "MUST HAVE"),
            ("ultimate_scepter", "Aghanim's", "ТЕМП"),
            ("shivas_guard", "Shiva's Guard", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Chakram + Вампиризм)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("kaya_and_sange", "Kaya & Sange"), ("ultimate_scepter", "Aghanim's")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("bloodstone", "Bloodstone"), ("octarine_core", "Octarine")]),
            ],
            "gadgets": "Сувенир-старт: Warped Saw / Barbed Plate • Реликвии: Timeless Relic • Spell Prism",
        },
        "save_build": {
            "title": "Сейв / Неубиваемый танк",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("crimson_guard", "Crimson"), ("lotus_orb", "Lotus Orb")]),
                ("10–14 раунд", [("heart", "Heart"), ("shivas_guard", "Shiva's"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Сувенир-старт: Barbed Plate / Nishai Totem • Реликвии: Giant's Ring • Minotaur Horn",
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
        "role": "Контроль / АоЕ-прокаст и хил",
        "icon": hero_url("largo"),
        "priority": [
            ("ultimate_scepter", "Aghanim's", "MUST HAVE"),
            ("kaya_and_sange", "Kaya & Sange", "ТЕМП"),
            ("shivas_guard", "Shiva's Guard", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Frogstomp / Island Elixir)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("kaya_and_sange", "Kaya & Sange")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("bloodstone", "Bloodstone"), ("octarine_core", "Octarine")]),
            ],
            "gadgets": "Сувенир-старт: Stomping Metronome (33%) • Реликвии: Spell Prism • Wand of the Brine",
        },
        "save_build": {
            "title": "Сейв / Хил-саппорт пати",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("mekansm", "Mekansm")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("ultimate_scepter", "Aghanim's"), ("wind_waker", "Wind Waker"), ("lotus_orb", "Lotus Orb")]),
            ],
            "gadgets": "Сувенир-старт: Stomping Metronome / Circlet of the Omniscience • Реликвии: Wand of the Brine",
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
        "role": "Танк / Агр волн и крутилка",
        "icon": hero_url("axe"),
        "priority": [
            ("ultimate_scepter", "Aghanim's", "MUST HAVE"),
            ("shivas_guard", "Shiva's Guard", "ТЕМП"),
            ("crimson_guard", "Crimson Guard", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Counter Helix)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("blade_mail", "Blade Mail")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("shivas_guard", "Shiva's")]),
                ("10–14 раунд", [("crimson_guard", "Crimson"), ("sange_and_yasha", "S&Y"), ("heart", "Heart")]),
            ],
            "gadgets": "Сувенир-старт: Raging Rotor (32%) / Bloody Banner • Реликвии: Giant's Ring • Havoc Hammer",
        },
        "save_build": {
            "title": "Сейв / Непробиваемый щит",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("crimson_guard", "Crimson"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("heart", "Heart"), ("assault", "Assault"), ("lotus_orb", "Lotus Orb")]),
            ],
            "gadgets": "Сувенир-старт: Rigwarl's Backplate / Veil of Avernus • Реликвии: Giant's Ring • Minotaur Horn",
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
            ("ultimate_scepter", "Aghanim's", "ТЕМП"),
            ("satanic", "Satanic", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Falcon Rush / Shodo Sai)",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("greater_crit", "Daedalus"), ("ultimate_scepter", "Aghanim's")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("butterfly", "Butterfly"), ("mjollnir", "Mjollnir")]),
            ],
            "gadgets": "Сувенир-старт: Resonant Uchigatana / Yurnero's Katana • Реликвии: Watcher's Gaze • Penta-Edged Sword",
        },
        "save_build": {
            "title": "Сейв / Живучий дуэлянт",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("skadi", "Skadi")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("satanic", "Satanic")]),
                ("10–14 раунд", [("assault", "Assault"), ("wind_waker", "Wind Waker"), ("heart", "Heart")]),
            ],
            "gadgets": "Сувенир-старт: Kraw's Old Faithful / Jaw of the Vile • Реликвии: Minotaur Horn • Treads of Ermacor",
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
            ("bloodstone", "Bloodstone", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Noxious Plague / Snakekiss)",
            "stages": [
                ("1–4 раунд", [("tranquil_boots", "Tranquils"), ("veil_of_discord", "Veil")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("bloodstone", "Bloodstone"), ("shivas_guard", "Shiva's"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Сувенир-старт: Spiteblood Gland / Serpent Locket • Реликвии: Spell Prism • Wand of the Brine",
        },
        "save_build": {
            "title": "Сейв / Ауры для пати",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("mekansm", "Mekansm")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("ultimate_scepter", "Aghanim's"), ("force_staff", "Force Staff"), ("lotus_orb", "Lotus Orb")]),
            ],
            "gadgets": "Сувенир-старт: Miasma Fang / Nesting Urn • Реликвии: Telescope • Force Boots",
        },
    },
    "muerta": {
        "name": "Muerta",
        "dota_slug": "muerta",
        "hero_id": 138,
        "available": True,
        "unlock": "cogs",
        "tier": "S-Tier",
        "winrate": "61.8%",
        "role": "Маг-керри / Бёрст боссов",
        "icon": hero_url("muerta"),
        "priority": [
            ("greater_crit", "Daedalus", "MUST HAVE"),
            ("mjollnir", "Mjollnir", "ТЕМП"),
            ("black_king_bar", "BKB", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Gunslinger / Pierce the Veil)",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("greater_crit", "Daedalus"), ("mjollnir", "Mjollnir")]),
                ("10–14 раунд", [("black_king_bar", "BKB"), ("revenants_brooch", "Brooch"), ("satanic", "Satanic")]),
            ],
            "gadgets": "Сувенир-старт: Veilwalker's Shroud / Deadeye Flintlocks • Реликвии: Ballista • Timeless Relic",
        },
        "save_build": {
            "title": "Сейв / Кайт",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("dragon_lance", "Dragon Lance")]),
                ("5–9 раунд", [("hurricane_pike", "Pike"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("wind_waker", "Wind Waker"), ("mjollnir", "Mjollnir")]),
            ],
            "gadgets": "Сувенир-старт: Olympian Gauntlets / Nightsilver Glaive • Реликвии: Force Boots • Trickster Cloak",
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
            ("greater_crit", "Daedalus", "MUST HAVE"),
            ("satanic", "Satanic", "ТЕМП"),
            ("butterfly", "Butterfly", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Whirling Axes / Fervor)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("greater_crit", "Daedalus"), ("satanic", "Satanic")]),
                ("10–14 раунд", [("butterfly", "Butterfly"), ("mjollnir", "Mjollnir"), ("ultimate_scepter", "Aghanim's")]),
            ],
            "gadgets": "Сувенир-старт: Hypnotic Salts / Rage Band • Реликвии: Watcher's Gaze • Paladin Sword",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("skadi", "Skadi")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("assault", "Assault"), ("heart", "Heart")]),
            ],
            "gadgets": "Сувенир-старт: Jaw of the Vile / Yurnero's Katana • Реликвии: Minotaur Horn • Treads of Ermacor",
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
            ("octarine_core", "Octarine Core", "MUST HAVE"),
            ("ultimate_scepter", "Aghanim's", "ТЕМП"),
            ("greater_crit", "Daedalus", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Astral Step / Aether Remnant)",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("octarine_core", "Octarine"), ("ultimate_scepter", "Aghanim's")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("bloodstone", "Bloodstone"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Сувенир-старт: Aether Echoes / Dimensional Blade • Реликвии: Spell Prism • Wand of the Brine",
        },
        "save_build": {
            "title": "Сейв / Щит и мобильность",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("black_king_bar", "BKB")]),
                ("5–9 раунд", [("wind_waker", "Wind Waker"), ("shivas_guard", "Shiva's")]),
                ("10–14 раунд", [("heart", "Heart"), ("lotus_orb", "Lotus Orb"), ("octarine_core", "Octarine")]),
            ],
            "gadgets": "Сувенир-старт: Reverberating Gloves / Nishai Totem • Реликвии: Trickster Cloak • Minotaur Horn",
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
        "role": "Solar Flare / Starstorm АоЕ",
        "icon": hero_url("mirana"),
        "priority": [
            ("greater_crit", "Daedalus", "MUST HAVE"),
            ("mjollnir", "Mjollnir", "ТЕМП"),
            ("ultimate_scepter", "Aghanim's", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Solar Flare + ДПС)",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("greater_crit", "Daedalus"), ("mjollnir", "Mjollnir")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("butterfly", "Butterfly"), ("octarine_core", "Octarine")]),
            ],
            "gadgets": "Сувенир-старт: Sunburst Quiver / Moonstrider Saddle • Реликвии: Ballista • Spell Prism",
        },
        "save_build": {
            "title": "Сейв / Поддержка пати",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("mekansm", "Mekansm")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("solar_crest", "Solar Crest")]),
                ("10–14 раунд", [("lotus_orb", "Lotus Orb"), ("wind_waker", "Wind Waker"), ("pipe", "Pipe")]),
            ],
            "gadgets": "Сувенир-старт: Starcaller's Sight / Nightsilver Glaive • Реликвии: Trickster Cloak • Force Boots",
        },
    },
    "sniper": {
        "name": "Sniper",
        "dota_slug": "sniper",
        "hero_id": 35,
        "available": True,
        "unlock": "cogs",
        "tier": "A-Tier",
        "winrate": "58.4%",
        "role": "Дальний ДПС / Assassinate",
        "icon": hero_url("sniper"),
        "priority": [
            ("greater_crit", "Daedalus", "MUST HAVE"),
            ("mjollnir", "Mjollnir", "ТЕМП"),
            ("satanic", "Satanic", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Take Aim / Assassinate)",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("dragon_lance", "Dragon Lance")]),
                ("5–9 раунд", [("greater_crit", "Daedalus"), ("mjollnir", "Mjollnir")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("butterfly", "Butterfly"), ("ultimate_scepter", "Aghanim's")]),
            ],
            "gadgets": "Сувенир-старт: Training Scope / Drum Magazine • Реликвии: Ballista • Spell Prism",
        },
        "save_build": {
            "title": "Сейв / Мобильный стрелок",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("dragon_lance", "Dragon Lance")]),
                ("5–9 раунд", [("hurricane_pike", "Pike"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("skadi", "Skadi"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Сувенир-старт: Nightsilver Glaive / Slyrak's Heart • Реликвии: Force Boots • Elven Tunic",
        },
    },
    "snapfire": {
        "name": "Snapfire",
        "dota_slug": "snapfire",
        "hero_id": 128,
        "available": True,
        "unlock": "cogs",
        "tier": "A-Tier",
        "winrate": "57.7%",
        "role": "Lil' Shredder / Артиллерия",
        "icon": hero_url("snapfire"),
        "priority": [
            ("greater_crit", "Daedalus", "MUST HAVE"),
            ("satanic", "Satanic", "ТЕМП"),
            ("mjollnir", "Mjollnir", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Lil' Shredder)",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("greater_crit", "Daedalus"), ("satanic", "Satanic")]),
                ("10–14 раунд", [("mjollnir", "Mjollnir"), ("desolator", "Desolator"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Сувенир-старт: Spread Shooter (36%, +3.7 п.п.) • Реликвии: Watcher's Gaze • Ballista",
        },
        "save_build": {
            "title": "Сейв / Маг-артиллерия",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("octarine_core", "Octarine"), ("kaya_and_sange", "Kaya & Sange")]),
                ("10–14 раунд", [("bloodstone", "Bloodstone"), ("lotus_orb", "Lotus Orb"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Сувенир-старт: Autocannon / Dragon Shells • Реликвии: Spell Prism • Force Boots",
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
            ("ultimate_scepter", "Aghanim's", "ТЕМП"),
            ("bloodstone", "Bloodstone", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Proximity Mines)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("octarine_core", "Octarine"), ("ultimate_scepter", "Aghanim's")]),
                ("10–14 раунд", [("bloodstone", "Bloodstone"), ("shivas_guard", "Shiva's"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Сувенир-старт: Bombastic Ordnance / Cluster Charge • Реликвии: Spell Prism • Wand of the Brine",
        },
        "save_build": {
            "title": "Сейв / Кайт-минёр",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("glimmer_cape", "Glimmer"), ("wind_waker", "Wind Waker")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("lotus_orb", "Lotus Orb"), ("heart", "Heart")]),
            ],
            "gadgets": "Сувенир-старт: Spare Coil / Aggron's Lucky Tibia • Реликвии: Force Boots • Trickster Cloak",
        },
    },
    "marci": {
        "name": "Marci",
        "dota_slug": "marci",
        "hero_id": 136,
        "available": True,
        "unlock": "cogs",
        "tier": "A-Tier",
        "winrate": "59.4%",
        "role": "Мобильный боец / Серия ударов",
        "icon": hero_url("marci"),
        "priority": [
            ("ultimate_scepter", "Aghanim's", "MUST HAVE"),
            ("greater_crit", "Daedalus", "ТЕМП"),
            ("satanic", "Satanic", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Unleash)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("basher", "Basher")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("greater_crit", "Daedalus")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("sange_and_yasha", "S&Y"), ("black_king_bar", "BKB")]),
            ],
            "gadgets": "Сувенир-старт: Tempest Wraps (32%) / Springstep Boots • Реликвии: Penta-Edged Sword • Paladin Sword",
        },
        "save_build": {
            "title": "Сейв / Поддержка (Bodyguard)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("solar_crest", "Solar Crest")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("vladmir", "Vladmir's")]),
                ("10–14 раунд", [("lotus_orb", "Lotus Orb"), ("heart", "Heart"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Сувенир-старт: Royal Escort Sash / Aziyog Scythe • Реликвии: Minotaur Horn • Treads of Ermacor",
        },
    },

    # --- 9 ЗАБЛОКИРОВАННЫХ ГЕРОЕВ 2-Й ГЛАВЫ (Act II Chapter 2 — «Ритуал призыва») ---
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
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("wind_waker", "Wind Waker")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("heart", "Heart")]),
            ],
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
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
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("heart", "Heart")]),
            ],
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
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
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("glimmer_cape", "Glimmer")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("solar_crest", "Solar Crest")]),
                ("10–14 раунд", [("lotus_orb", "Lotus Orb"), ("pipe", "Pipe")]),
            ],
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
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
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("crimson_guard", "Crimson"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("heart", "Heart"), ("lotus_orb", "Lotus Orb")]),
            ],
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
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
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("travel_boots", "Travels"), ("dragon_lance", "Dragon Lance")]),
                ("5–9 раунд", [("hurricane_pike", "Pike"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("skadi", "Skadi"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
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
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("glimmer_cape", "Glimmer")]),
                ("5–9 раунд", [("force_staff", "Force Staff"), ("lotus_orb", "Lotus Orb")]),
                ("10–14 раунд", [("pipe", "Pipe"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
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
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("tranquil_boots", "Tranquils"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("glimmer_cape", "Glimmer"), ("solar_crest", "Solar Crest")]),
                ("10–14 раунд", [("wind_waker", "Wind Waker"), ("lotus_orb", "Lotus Orb")]),
            ],
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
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
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("ultimate_scepter", "Aghanim's")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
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
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
        },
        "save_build": {
            "title": "Откроется во 2-й главе (Сейв)",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("crimson_guard", "Crimson"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("heart", "Heart"), ("shivas_guard", "Shiva's")]),
            ],
            "gadgets": "Закрыт до выхода главы «Ритуал призыва»",
        },
    },
}


# ==============================================================================
# УНИВЕРСАЛЬНЫЕ СУВЕНИРЫ ОБЩЕГО ПУЛА (СВЕРЕНО С BATTLEPASS.RU, СБОРКА 27160998)
# ==============================================================================
COMMON_SOUVENIRS = {
    "Nightsilver Glaive": {
        "cost": 4400,
        "effect": "Атаки отскакивают 3 раза в радиусе 500 (-50% урона за отскок)",
    },
    "Slyrak's Heart": {
        "cost": 4400,
        "effect": "После 20 убийств — форма дракона 15с (+300 дальн., +35 МС, 50% сплэш)",
    },
    "Jaw of the Vile": {
        "cost": 3600,
        "effect": "18% вампиризма; навсегда +1 ХП за 10 крипов и +10 ХП за капитана",
    },
    "Gatling Core": {
        "cost": 4400,
        "effect": "+20 скорости атаки за тычку (до +200); сбрасывается при движении",
    },
    "Aggron's Lucky Tibia": {
        "cost": 4400,
        "effect": "25% шанс мгновенно обновить способность после применения",
    },
    "Olympian Gauntlets": {
        "cost": 3600,
        "effect": "50% шанс при атаке выпустить Arc Lightning (0.35×инт., до 6 целей)",
    },
    "Frostburn Skull": {
        "cost": 3600,
        "effect": "Маг/чистый урон вешает Frostbite (+3% замедл., 10% инт./с за стак)",
    },
    "Gorgon's Gem": {
        "cost": 4400,
        "effect": "Баз. сила → инт., мана-щит от любого урона, 15% мана-вампиризма",
    },
    "Nishai Totem": {
        "cost": 4400,
        "effect": "Каст оглушает в рад. 350 (1.1с); убитые скиллами отлетают с уроном",
    },
    "Veil of Avernus": {
        "cost": 3600,
        "effect": "20% ХП → барьер с сильным развеиванием и взрывом (80%) раз в 22с",
    },
    "Claszureme Cloak": {
        "cost": 3600,
        "effect": "20% шанс при уроне: неуязвимость и 1000 МС на 1.5с (КД 5с)",
    },
    "Phoenix Ash": {
        "cost": 5200,
        "effect": "Воскрешение через 6с (8 хитов солнца) с полным ХП и сбросом КД",
    },
    "Old Pebble": {
        "cost": 4400,
        "effect": "+1 броня, +20 баз. урона, +4 МС, -5% скорости атаки за каждый этап",
    },
    "Strygwyr's Tooth": {
        "cost": 3600,
        "effect": "+1% ХП за убийство; 1-й скилл рисует Blood Rite (150 + 10% ХП, КД 10с)",
    },
    "Flightless Tachi": {
        "cost": 3600,
        "effect": "Атаки накладывают суммирующееся кровотечение (4% урона/с на 7с)",
    },
}


# ==============================================================================
# ПЕРСОНАЛЬНЫЙ ТИР-ЛИСТ СУВЕНИРОВ ДЛЯ КАЖДОГО ИЗ 29 ГЕРОЕВ
# Источник: BattlePass.ru (41 945+ матчей / ~170 тыс. забегов на «Шут», 7 дек 2026)
# ==============================================================================
HERO_SOUVENIRS = {
    "largo": {
        "best_build": "Frogstomp (22%) / Island Elixir (+1.2 п.п.)",
        "pass_delta": "+5.2 п.п. к средней (№1 по силе)",
        "s_tier": [
            ("Stomping Metronome", "Топ-старт во всех билдах (33%) • Amphibian Rhapsody с 1-го ур. и +1 макс. ур."),
        ],
        "a_tier": [
            ("Frogling Flippers", "2-й слот в Frogstomp (24%) и Bullbelly Blitz (18%)"),
            ("Swan Song Score", "Синергия с Croak of Genius (21%) и Frogstomp (20%)"),
            ("Circlet of the Omniscience", "Топ под хил-билд Island Elixir (21%)"),
        ],
        "b_tier": [
            ("Nishai Totem", "Общий пул • 14% в Bullbelly Blitz"),
            ("Shadow Priest's Chasuble", "Ситуативный саппорт-слот (15% в Island Elixir)"),
        ],
        "pool_tags": ["Nishai Totem", "Veil of Avernus", "Gorgon's Gem"],
    },
    "legion_commander": {
        "best_build": "Gladiators, Unite! (43% • +2.1 п.п.)",
        "pass_delta": "+3.9 п.п. к средней (№2 по силе)",
        "s_tier": [
            ("Commander's Warhorn", "Старт #1 в Gladiators, Unite! (27% • ×1.3 чаще)"),
            ("Stonehall Gauntlet", "Топ-слот под Moment of Courage и Gladiators (26%)"),
        ],
        "a_tier": [
            ("Bronze Legion Emblem", "Сильный 2-й слот и старт в Overwhelming Odds (22–28%)"),
        ],
        "b_tier": [
            ("Pyrebrand", "Под Press The Attack (22% старт, ×2.4 чаще)"),
            ("Jaw of the Vile", "Общий пул • сустейн и стак ХП (11%)"),
        ],
        "pool_tags": ["Jaw of the Vile", "Veil of Avernus", "Old Pebble"],
    },
    "muerta": {
        "best_build": "Gunslinger (39% • +1.3 п.п.) / Pierce the Veil (35%)",
        "pass_delta": "+2.6 п.п. к средней (№3 по силе)",
        "s_tier": [
            ("Veilwalker's Shroud", "Старт #1 в Gunslinger (19%) и Pierce the Veil (22%)"),
            ("Deadeye Flintlocks", "Мастхэв 1–2 слот во всех билдах (20–23%)"),
        ],
        "a_tier": [
            ("Olympian Gauntlets", "Общий пул • молнии от инт. (14% в мета-билдах)"),
            ("Nightsilver Glaive", "Общий пул • отскоки атак (14% в Gunslinger)"),
            ("Gatling Core", "Общий пул • +200 скорости атаки (13% в Pierce the Veil)"),
        ],
        "b_tier": [
            ("Restless Stage", "Нишевый слот в Dead Shot / The Calling (19%)"),
            ("Revenant Charm", "Старт только под слабый билд The Calling (17%)"),
        ],
        "pool_tags": ["Olympian Gauntlets", "Nightsilver Glaive", "Gatling Core"],
    },
    "venomancer": {
        "best_build": "Noxious Plague (33%) / Snakekiss (+2.2 п.п.)",
        "pass_delta": "+1.0 п.п. к средней",
        "s_tier": [
            ("Spiteblood Gland", "Главный старт в Noxious Plague (29% • ×1.6 чаще)"),
            ("Serpent Locket", "Старт самого победного билда Snakekiss (22% • +2.2 п.п.)"),
        ],
        "a_tier": [
            ("Miasma Fang", "Топ 2-й слот (25%) и старт в Venomous Gale (30%)"),
            ("Ultimyr Hellchains", "Сильный урон к финалу в Noxious/Snakekiss (14–18%)"),
        ],
        "b_tier": [
            ("Nesting Urn", "Под билд Plague Ward (26% старт, −2 п.п.)"),
            ("Keen Beacon", "Ситуативный слот под варды (15%)"),
        ],
        "pool_tags": ["Frostburn Skull", "Gorgon's Gem", "Aggron's Lucky Tibia"],
    },
    "marci": {
        "best_build": "Unleash (54% • +1.0 п.п.)",
        "pass_delta": "+1.0 п.п. к средней",
        "s_tier": [
            ("Tempest Wraps", "Топ-1 по герою (32%) • Unleash с 1-го ур. и +1 макс. ур."),
            ("Springstep Boots", "Топ 2-й слот в Unleash (25%) и старт в Rebound (25%)"),
        ],
        "a_tier": [
            ("Royal Escort Sash", "Старт Bodyguard (25%) и 2-й слот в Unleash (22%)"),
            ("Aziyog Scythe", "Докуп на урон к финалу (12–13%)"),
        ],
        "b_tier": [
            ("Porter's Gauntlets", "Нишевый старт под Dispose (23%)"),
        ],
        "pool_tags": ["Jaw of the Vile", "Flightless Tachi", "Veil of Avernus"],
    },
    "timbersaw": {
        "best_build": "Chakram (41% • +2.1 п.п.)",
        "pass_delta": "+0.7 п.п. к средней",
        "s_tier": [
            ("Warped Saw", "Главный старт в Chakram (21% • ×1.4 чаще, +2.1 п.п.)"),
            ("Barbed Plate", "Топ 2-й слот в Chakram (24%) и старт в Reactive Armor (23%)"),
        ],
        "a_tier": [
            ("Nishai Totem", "Общий пул • 15–19% в мета-билдах (стан + отлёт)"),
            ("Whirlwind Rig", "Старт в Whirling Death (15%) и Timber Chain (16%)"),
        ],
        "b_tier": [
            ("Lifeline Chain", "Только под слабый билд Timber Chain (21%)"),
            ("Rigwarl's Backplate", "Защитный слот в Reactive Armor (12%)"),
        ],
        "pool_tags": ["Nishai Totem", "Veil of Avernus", "Aggron's Lucky Tibia"],
    },
    "kunkka": {
        "best_build": "Ghostship (35% • +3.1 п.п.) / Torrent (+2.1 п.п.)",
        "pass_delta": "+0.4 п.п. к средней",
        "s_tier": [
            ("Captain's Wheel", "Главный старт в Ghostship (31%) и Torrent (26%)"),
            ("Tiny Boat", "Обязательный 2-й слот в Ghostship (29%) и Torrent (32%)"),
        ],
        "a_tier": [
            ("Sea Legs", "Хорош в Torrent (24%) и старт в X Marks (26%)"),
        ],
        "b_tier": [
            ("Claddish Cutlass", "Старт под физ-билд Tidebringer (34%, −3.9 п.п.)"),
            ("Old Pebble", "Общий пул • физ-скейлинг в Tidebringer (9%)"),
        ],
        "pool_tags": ["Veil of Avernus", "Old Pebble", "Strygwyr's Tooth"],
    },
    "gyrocopter": {
        "best_build": "Flak Cannon (48%) / Call Down (+0.6 п.п.)",
        "pass_delta": "+0.3 п.п. к средней",
        "s_tier": [
            ("Napalm Array", "Главный старт в Flak Cannon (23% • ×1.3 чаще)"),
            ("Wingman's Badge", "Старт в Call Down (26%, +0.6 п.п.) и 2-й слот в Rocket Barrage"),
        ],
        "a_tier": [
            ("Nightsilver Glaive", "Общий пул • отскоки атак в Flak Cannon (15%)"),
            ("Jaw of the Vile", "Общий пул • вампиризм и стак ХП (15%)"),
            ("Slyrak's Heart", "Общий пул • форма дракона и сплэш (15%)"),
            ("Rocket Rig", "Старт под билд Rocket Barrage (24% • ×2.4 чаще)"),
        ],
        "b_tier": [
            ("Aviator's Radio", "Под Homing Missile (18%) и Call Down (19%)"),
        ],
        "pool_tags": ["Nightsilver Glaive", "Jaw of the Vile", "Slyrak's Heart"],
    },
    "hoodwink": {
        "best_build": "Acorn Shot (50% • +1.8 п.п.) / Scurry (+0.6 п.п.)",
        "pass_delta": "+0.2 п.п. к средней",
        "s_tier": [
            ("Seed Repeater", "Топ-старт Acorn Shot (34%) • 24% шанс выпустить Acorn Shot с тычки"),
            ("Conifer Caltrops", "33% в Acorn Shot / 46% в Scurry • сажает деревья при беге"),
        ],
        "a_tier": [
            ("Bandit's Net", "Старт в Bushwhack (49%) и доп-контроль в Acorn (17%)"),
            ("Nightsilver Glaive", "Общий пул • доп. зачистка волн (10%)"),
        ],
        "b_tier": [
            ("Squirrel Scope", "Только под слабый билд Sharpshooter (43%, −4.4 п.п.)"),
        ],
        "pool_tags": ["Nightsilver Glaive", "Claszureme Cloak", "Gorgon's Gem"],
    },
    "lina": {
        "best_build": "Fiery Soul (39%) / Laguna Blade (+1.8 п.п.)",
        "pass_delta": "−0.2 п.п. (на равных)",
        "s_tier": [
            ("Splintered Bolt", "Старт сильнейшего билда Laguna Blade (36% • +1.8 п.п.)"),
            ("Smoldering Soul", "Главный старт в физ-мета билде Fiery Soul (21%)"),
        ],
        "a_tier": [
            ("Olympian Gauntlets", "Общий пул • молнии от инт. в Fiery Soul (15%)"),
            ("Brightest Core", "Универсальный слот (12%) и старт Light Strike Array (22%)"),
            ("Slyrak's Heart", "Общий пул • форма дракона в Fiery Soul (11%)"),
            ("Aggron's Lucky Tibia", "Общий пул • 25% сброс КД в Laguna Blade (10%)"),
        ],
        "b_tier": [
            ("Dragon Wings", "Под слабый билд Dragon Slave (14%, −2.2 п.п.)"),
        ],
        "pool_tags": ["Olympian Gauntlets", "Slyrak's Heart", "Aggron's Lucky Tibia"],
    },
    "troll_warlord": {
        "best_build": "Whirling Axes (28%) / Berserker's Rage (+0.9 п.п.)",
        "pass_delta": "−0.4 п.п. (на равных)",
        "s_tier": [
            ("Hypnotic Salts", "Топ 1–2 слот в Fervor (23%), Battle Trance (19%), Rage (21%)"),
            ("Rage Band", "Старт в Fervor (15%) и Berserker's Rage (15% • +0.9 п.п.)"),
        ],
        "a_tier": [
            ("Yurnero's Katana", "Сильный 2-й слот во всех физ-билдах (16–17%)"),
            ("Trick Hatchets", "Старт в мета-билде Whirling Axes Melee (14% • ×1.6 чаще)"),
            ("Jaw of the Vile", "Общий пул • вампиризм + бесконечное ХП (13–14%)"),
        ],
        "b_tier": [
            ("Berserker's Kit", "Нишевый слот в Whirling Axes (15%)"),
        ],
        "pool_tags": ["Jaw of the Vile", "Flightless Tachi", "Slyrak's Heart"],
    },
    "sniper": {
        "best_build": "Take Aim (30%) / Assassinate (+1.6 п.п.)",
        "pass_delta": "−0.6 п.п. (№1 по пикрейту 12.8%)",
        "s_tier": [
            ("Training Scope", "47% старт в Assassinate (+1.6 п.п.) • пробивной ульт с 1-го ур. и стак ловкости"),
            ("Drum Magazine", "Главный старт в Take Aim (23%) и Headshot (13%)"),
        ],
        "a_tier": [
            ("Gatling Core", "Общий пул • +200 скорости атаки с места (16%)"),
            ("Nightsilver Glaive", "Общий пул • 3 отскока атак (15–16%)"),
            ("Slyrak's Heart", "Общий пул • форма дракона +300 дальности и сплэш (14%)"),
            ("Sawed-off Barrel", "Сильный слот в Headshot (16%)"),
        ],
        "b_tier": [
            ("Flak Bombs", "Только под слабый билд Shrapnel (22%, −3.4 п.п.)"),
        ],
        "pool_tags": ["Nightsilver Glaive", "Gatling Core", "Slyrak's Heart"],
    },
    "dark_seer": {
        "best_build": "Ion Shell (37%) / Surge (+1.6 п.п., 91% до босса)",
        "pass_delta": "−0.8 п.п. (на равных)",
        "s_tier": [
            ("Pocket Mirror", "Старт в Wall of Replica (28%) и Surge (17% • +1.6 п.п.)"),
            ("Ishkafel's Kaleidoscope", "Главный старт в Ion Shell (19% • ×1.5 чаще)"),
        ],
        "a_tier": [
            ("Explosive Boots", "Топ 2-й слот в Surge (20%) и Wall of Replica (12%)"),
            ("Damathryx' Belt", "Сильный слот в Surge (17%)"),
            ("Trample Claws", "Доп. урон на бегу в Surge (15%)"),
            ("Frostburn Skull", "Общий пул • стак маг-урона от инт. в Ion Shell (13%)"),
        ],
        "b_tier": [
            ("Quantum Knuckles", "Под самый слабый билд Vacuum (18%, −1.8 п.п.)"),
        ],
        "pool_tags": ["Frostburn Skull", "Veil of Avernus", "Olympian Gauntlets"],
    },
    "mirana": {
        "best_build": "Solar Flare (35% • +2.4 п.п.)",
        "pass_delta": "−1.2 п.п. (на равных)",
        "s_tier": [
            ("Sunburst Quiver", "Главный старт сильнейшего билда Solar Flare (29% • +2.4 п.п.)"),
            ("Moonstrider Saddle", "Топ 2-й слот в Solar Flare (21%) и старт в Leap (17%)"),
        ],
        "a_tier": [
            ("Starcaller's Sight", "Старт в маг-билде Starstorm (37% • ×2.1 чаще)"),
            ("Nightsilver Glaive", "Общий пул • отскоки атак в Solar Flare / Leap (11–17%)"),
        ],
        "b_tier": [
            ("Moonlit Fletching", "Под слабый билд Sacred Arrow (36%, −2.7 п.п.)"),
            ("Side Gunner", "Ситуативный 2-й слот в Leap (11%)"),
        ],
        "pool_tags": ["Nightsilver Glaive", "Slyrak's Heart", "Olympian Gauntlets"],
    },
    "snapfire": {
        "best_build": "Lil' Shredder (54% • +3.7 п.п.)",
        "pass_delta": "−1.5 п.п. (на равных)",
        "s_tier": [
            ("Spread Shooter", "Топ-старт Lil' Shredder (36%, +3.7 п.п.) • атаки бьют ещё по 2 врагам"),
            ("Nightsilver Glaive", "Общий пул • 2-й слот в Lil' Shredder (15% • отскоки)"),
        ],
        "a_tier": [
            ("Dragon Shells", "Старт в Scatterblast (35%) и 2-й слот в Mortimer (26%)"),
            ("Autocannon", "Старт в Mortimer Kisses (33% • ×2.4 чаще)"),
            ("Slyrak's Heart", "Общий пул • сплэш и дальность в Lil' Shredder (10%)"),
        ],
        "b_tier": [
            ("Aggron's Lucky Tibia", "Общий пул • сброс КД в Scatterblast (13%)"),
            ("Sugarsnaps", "Под самый слабый билд Firesnap Cookie (20%, −8.5 п.п.)"),
        ],
        "pool_tags": ["Nightsilver Glaive", "Slyrak's Heart", "Frostburn Skull"],
    },
    "kez": {
        "best_build": "Falcon Rush (30% • +0.9 п.п.)",
        "pass_delta": "−1.6 п.п. (на равных)",
        "s_tier": [
            ("Resonant Uchigatana", "Старт в Falcon Rush (15%) и Shodo Sai (11%), 19% в Veil"),
            ("Yurnero's Katana", "Самый частый 2-й слот во всех билдах (16–18%)"),
        ],
        "a_tier": [
            ("Kraw's Old Faithful", "Альт-старт во всех 4 билдах (14–17%)"),
            ("Azwraith's Spear", "Сильный доп. урон в Falcon Rush (14%) и Shodo Sai (13%)"),
        ],
        "b_tier": [
            ("Shadowhawk's Charm", "Нишевый слот в Talon Toss / Raven's Veil (12–15%)"),
        ],
        "pool_tags": ["Jaw of the Vile", "Strygwyr's Tooth", "Claszureme Cloak"],
    },
    "techies": {
        "best_build": "Proximity Mines (41% • +1.7 п.п.)",
        "pass_delta": "−2.9 п.п. (слабее)",
        "s_tier": [
            ("Bombastic Ordnance", "Главный старт Proximity Mines (30% • +1.7 п.п.)"),
            ("Cluster Charge", "Старт Sticky Bomb (42% • ×2.4 чаще) и 2-й слот в минах"),
        ],
        "a_tier": [
            ("Spare Coil", "Старт в Reactive Tazer (42%) и 2-й слот в минах (17%)"),
            ("Aggron's Lucky Tibia", "Общий пул • 25% шанс сброса КД мин (13%)"),
        ],
        "b_tier": [
            ("Keen Beacon", "Ситуативный слот в Sticky Bomb (11%)"),
            ("Voodoo Staff", "Ситуативный слот в Reactive Tazer (12%)"),
            ("Medic Spring", "Нишевый старт под Blast Off! (25%)"),
        ],
        "pool_tags": ["Aggron's Lucky Tibia", "Phoenix Ash", "Gorgon's Gem"],
    },
    "axe": {
        "best_build": "Counter Helix (50% • +2.2 п.п.)",
        "pass_delta": "−3.2 п.п. (слабее)",
        "s_tier": [
            ("Raging Rotor", "Мастхэв (32% по герою) • Counter Helix активен за 50 маны без КД"),
            ("Bloody Banner", "Топ 2-й слот в Helix (18%) и старт в Call (22%)"),
        ],
        "a_tier": [
            ("Rigwarl's Backplate", "Стабильный 2-й слот на выживаемость во всех билдах (13–14%)"),
            ("Fishing Pole", "Доп. контроль и урон в Counter Helix (12%)"),
        ],
        "b_tier": [
            ("Bloody Stew", "Под Battle Hunger (17%)"),
            ("Executioner's Whetstone", "Под слабый билд Culling Blade (19%, −2.4 п.п.)"),
        ],
        "pool_tags": ["Veil of Avernus", "Old Pebble", "Phoenix Ash"],
    },
    "crystal_maiden": {
        "best_build": "Freezing Field (44% • +2.4 п.п.)",
        "pass_delta": "−3.8 п.п. (слабее)",
        "s_tier": [
            ("Arctic Coat", "Главный старт сильнейшего билда Freezing Field (23% • +2.4 п.п.)"),
            ("Miniature Igloo", "Топ 2-й слот в ульте (16%) и старт в Frostbite (22%)"),
        ],
        "a_tier": [
            ("Frosty Locket", "2-й слот в Freezing Field (17%) и старт в Crystal Nova (19%)"),
            ("Gorgon's Gem", "Общий пул • мана-щит и 15% мана-вампиризма (13–18%)"),
        ],
        "b_tier": [
            ("Chilling Cane", "Ситуативный слот в Freezing Field / Nova (14%)"),
        ],
        "pool_tags": ["Gorgon's Gem", "Frostburn Skull", "Claszureme Cloak"],
    },
    "void_spirit": {
        "best_build": "Astral Step (37%) / Aether Remnant (+2.1 п.п.)",
        "pass_delta": "−3.8 п.п. (слабее)",
        "s_tier": [
            ("Aether Echoes", "Старт самого победного билда Aether Remnant (27% • +2.1 п.п.)"),
            ("Dimensional Blade", "Главный старт в Astral Step (28% • ×1.4 чаще)"),
        ],
        "a_tier": [
            ("Reverberating Gloves", "Старт Resonant Pulse (20%) и 2-й слот в Astral Step (14%)"),
            ("Nishai Totem", "Общий пул • стан вокруг при касте + отлёт (14%)"),
            ("Aggron's Lucky Tibia", "Общий пул • 25% обновление скиллов (12%)"),
        ],
        "b_tier": [
            ("Rift Aid Kit", "Только под слабый билд Dissimilate (17%, −2.4 п.п.)"),
        ],
        "pool_tags": ["Nishai Totem", "Aggron's Lucky Tibia", "Veil of Avernus"],
    },

    # --- 9 ЗАБЛОКИРОВАННЫХ ГЕРОЕВ 2-Й ГЛАВЫ (статистики матчей ещё нет) ---
    "invoker": {
        "best_build": "Откроется в главе «Ритуал призыва»",
        "pass_delta": "Статистика появится после релиза Главы 2",
        "s_tier": [],
        "a_tier": [],
        "b_tier": [],
        "pool_tags": ["Aggron's Lucky Tibia", "Olympian Gauntlets", "Frostburn Skull"],
    },
    "ursa": {
        "best_build": "Откроется в главе «Ритуал призыва»",
        "pass_delta": "Статистика появится после релиза Главы 2",
        "s_tier": [],
        "a_tier": [],
        "b_tier": [],
        "pool_tags": ["Jaw of the Vile", "Flightless Tachi", "Veil of Avernus"],
    },
    "dazzle": {
        "best_build": "Откроется в главе «Ритуал призыва»",
        "pass_delta": "Статистика появится после релиза Главы 2",
        "s_tier": [],
        "a_tier": [],
        "b_tier": [],
        "pool_tags": ["Gorgon's Gem", "Claszureme Cloak", "Aggron's Lucky Tibia"],
    },
    "spirit_breaker": {
        "best_build": "Откроется в главе «Ритуал призыва»",
        "pass_delta": "Статистика появится после релиза Главы 2",
        "s_tier": [],
        "a_tier": [],
        "b_tier": [],
        "pool_tags": ["Jaw of the Vile", "Veil of Avernus", "Old Pebble"],
    },
    "arc_warden": {
        "best_build": "Откроется в главе «Ритуал призыва»",
        "pass_delta": "Статистика появится после релиза Главы 2",
        "s_tier": [],
        "a_tier": [],
        "b_tier": [],
        "pool_tags": ["Gatling Core", "Slyrak's Heart", "Flightless Tachi"],
    },
    "oracle": {
        "best_build": "Откроется в главе «Ритуал призыва»",
        "pass_delta": "Статистика появится после релиза Главы 2",
        "s_tier": [],
        "a_tier": [],
        "b_tier": [],
        "pool_tags": ["Gorgon's Gem", "Frostburn Skull", "Veil of Avernus"],
    },
    "keeper_of_the_light": {
        "best_build": "Откроется в главе «Ритуал призыва»",
        "pass_delta": "Статистика появится после релиза Главы 2",
        "s_tier": [],
        "a_tier": [],
        "b_tier": [],
        "pool_tags": ["Gorgon's Gem", "Frostburn Skull", "Claszureme Cloak"],
    },
    "windranger": {
        "best_build": "Откроется в главе «Ритуал призыва»",
        "pass_delta": "Статистика появится после релиза Главы 2",
        "s_tier": [],
        "a_tier": [],
        "b_tier": [],
        "pool_tags": ["Nightsilver Glaive", "Slyrak's Heart", "Olympian Gauntlets"],
    },
    "mars": {
        "best_build": "Откроется в главе «Ритуал призыва»",
        "pass_delta": "Статистика появится после релиза Главы 2",
        "s_tier": [],
        "a_tier": [],
        "b_tier": [],
        "pool_tags": ["Veil of Avernus", "Old Pebble", "Phoenix Ash"],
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
