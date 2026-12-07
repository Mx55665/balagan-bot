# Базовый CDN Dota 2 (резервные зеркала подключены в card_renderer.py)
CDN_BASE = "https://cdn.akamai.steamstatic.com/apps/dota2/images/dota_react"

def item_url(key: str) -> str:
    return f"{CDN_BASE}/items/{key}.png"

def hero_url(key: str) -> str:
    return f"{CDN_BASE}/heroes/{key}.png"

# Иконки всех предметов Dota 2, используемых в билдах и рецептах
ITEM_ICONS = {
    "arcane_boots": item_url("arcane_boots"),
    "phase_boots": item_url("phase_boots"),
    "power_treads": item_url("power_treads"),
    "tranquil_boots": item_url("tranquil_boots"),
    "travel_boots": item_url("travel_boots"),
    "kaya": item_url("kaya"),
    "kaya_and_sange": item_url("kaya_and_sange"),
    "octarine_core": item_url("octarine_core"),
    "shivas_guard": item_url("shivas_guard"),
    "wind_waker": item_url("wind_waker"),
    "ultimate_scepter": item_url("ultimate_scepter"),
    "aghanims_shard": item_url("aghanims_shard"),
    "force_staff": item_url("force_staff"),
    "guardian_greaves": item_url("guardian_greaves"),
    "pipe": item_url("pipe"),
    "lotus_orb": item_url("lotus_orb"),
    "heart": item_url("heart"),
    "maelstrom": item_url("maelstrom"),
    "mjollnir": item_url("mjollnir"),
    "black_king_bar": item_url("black_king_bar"),
    "assault": item_url("assault"),
    "satanic": item_url("satanic"),
    "greater_crit": item_url("greater_crit"),
    "vanguard": item_url("vanguard"),
    "crimson_guard": item_url("crimson_guard"),
    "blade_mail": item_url("blade_mail"),
    "blink": item_url("blink"),
    "mekansm": item_url("mekansm"),
    "glimmer_cape": item_url("glimmer_cape"),
    "solar_crest": item_url("solar_crest"),
    "veil_of_discord": item_url("veil_of_discord"),
    "revenants_brooch": item_url("revenants_brooch"),
    "dragon_lance": item_url("dragon_lance"),
    "hurricane_pike": item_url("hurricane_pike"),
    "butterfly": item_url("butterfly"),
    "skadi": item_url("skadi"),
    "ethereal_blade": item_url("ethereal_blade"),
    "bloodstone": item_url("bloodstone"),
    "echo_sabre": item_url("echo_sabre"),
    "desolator": item_url("desolator"),
    "refresher": item_url("refresher"),
    "monkey_king_bar": item_url("monkey_king_bar"),
    "basher": item_url("basher"),
    "vladmir": item_url("vladmir"),
    "phylactery": item_url("phylactery"),
    "soul_ring": item_url("soul_ring"),
    "talisman_of_evasion": item_url("talisman_of_evasion"),
    "mystic_staff": item_url("mystic_staff"),
    "blades_of_attack": item_url("blades_of_attack"),
    "cloak": item_url("cloak"),
    "point_booster": item_url("point_booster"),
    "vitality_booster": item_url("vitality_booster"),
    "ring_of_regen": item_url("ring_of_regen"),
    "ogre_axe": item_url("ogre_axe"),
    "crown": item_url("crown"),
}

HUB_BANNER = hero_url("ringmaster")

DIFFICULTIES = {
    1: "Клоун",
    2: "Шут",
    3: "Арлекин",
    4: "Скоморох",
    5: "Король-кукловод",
}

# Полная база героев (19 открытых + 6 скрытых = 25 героев)
HERO_BUILDS = {
    "largo": {
        "name": "Largo",
        "available": True,
        "tier": "S-Tier",
        "winrate": "64.2%",
        "role": "Контроль / АоЕ-прокаст",
        "icon": hero_url("ringmaster"),
        "priority": [
            ("octarine_core", "Octarine Core", "MUST HAVE"),
            ("shivas_guard", "Shiva's Guard", "ТЕМП"),
            ("wind_waker", "Wind Waker", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("octarine_core", "Octarine"), ("shivas_guard", "Shiva's")]),
                ("10–14 раунд", [("kaya_and_sange", "Kaya & Sange"), ("wind_waker", "Wind Waker"), ("ultimate_scepter", "Aghanim's")]),
            ],
            "gadgets": "Примочка: Зеркало Шута • Сувенир: Колокольчик Маэстро",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("tranquil_boots", "Tranquils"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("lotus_orb", "Lotus Orb"), ("wind_waker", "Wind Waker"), ("heart", "Heart")]),
            ],
            "gadgets": "Примочка: Купол Иллюзиониста • Сувенир: Маска Пьеро",
        },
    },
    "legion_commander": {
        "name": "Legion Commander",
        "available": True,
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
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("mjollnir", "Mjollnir"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("assault", "Assault"), ("satanic", "Satanic"), ("greater_crit", "Daedalus")]),
            ],
            "gadgets": "Примочка: Клинок Арлекина • Сувенир: Знамя Балагана",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("crimson_guard", "Crimson"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("heart", "Heart"), ("assault", "Assault"), ("lotus_orb", "Lotus Orb")]),
            ],
            "gadgets": "Примочка: Панцирь Акробата • Сувенир: Кровь Шута",
        },
    },
    "axe": {
        "name": "Axe",
        "available": True,
        "tier": "S-Tier",
        "winrate": "62.8%",
        "role": "Танк / Агр волн",
        "icon": hero_url("axe"),
        "priority": [
            ("blade_mail", "Blade Mail", "MUST HAVE"),
            ("heart", "Heart", "ТЕМП"),
            ("shivas_guard", "Shiva's Guard", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("blade_mail", "Blade Mail")]),
                ("5–9 раунд", [("blink", "Blink"), ("heart", "Heart")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("ultimate_scepter", "Aghanim's"), ("octarine_core", "Octarine")]),
            ],
            "gadgets": "Примочка: Шипастый Корсет • Сувенир: Топор Палача",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("tranquil_boots", "Tranquils"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("crimson_guard", "Crimson"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("heart", "Heart"), ("lotus_orb", "Lotus Orb"), ("assault", "Assault")]),
            ],
            "gadgets": "Примочка: Панцирь Акробата • Сувенир: Кровь Шута",
        },
    },
    "dazzle": {
        "name": "Dazzle",
        "available": True,
        "tier": "S-Tier",
        "winrate": "60.9%",
        "role": "Подсейв пати / Срез брони",
        "icon": hero_url("dazzle"),
        "priority": [
            ("ultimate_scepter", "Aghanim's", "MUST HAVE"),
            ("octarine_core", "Octarine Core", "ТЕМП"),
            ("guardian_greaves", "Greaves", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("mekansm", "Mekansm")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("guardian_greaves", "Greaves"), ("shivas_guard", "Shiva's"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Примочка: Флакон Токсина • Сувенир: Колокольчик Маэстро",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("glimmer_cape", "Glimmer")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("solar_crest", "Solar Crest")]),
                ("10–14 раунд", [("lotus_orb", "Lotus Orb"), ("pipe", "Pipe"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Примочка: Купол Иллюзиониста • Сувенир: Маска Пьеро",
        },
    },
    "venomancer": {
        "name": "Venomancer",
        "available": True,
        "tier": "A-Tier",
        "winrate": "59.1%",
        "role": "Периодический урон / Кайт",
        "icon": hero_url("venomancer"),
        "priority": [
            ("ultimate_scepter", "Aghanim's", "MUST HAVE"),
            ("octarine_core", "Octarine Core", "ТЕМП"),
            ("shivas_guard", "Shiva's Guard", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("veil_of_discord", "Veil")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("kaya_and_sange", "Kaya & Sange"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Примочка: Флакон Токсина • Сувенир: Жало Балагана",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("mekansm", "Mekansm")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("ultimate_scepter", "Aghanim's"), ("force_staff", "Force Staff"), ("lotus_orb", "Lotus Orb")]),
            ],
            "gadgets": "Примочка: Дымовая Шашка • Сувенир: Корень Мандрагоры",
        },
    },
    "muerta": {
        "name": "Muerta",
        "available": True,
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
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("mjollnir", "Mjollnir"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("revenants_brooch", "Brooch"), ("satanic", "Satanic")]),
            ],
            "gadgets": "Примочка: Револьвер Призрака • Сувенир: Череп Шута",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("dragon_lance", "Dragon Lance")]),
                ("5–9 раунд", [("hurricane_pike", "Pike"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("wind_waker", "Wind Waker"), ("mjollnir", "Mjollnir")]),
            ],
            "gadgets": "Примочка: Теневой Плащ • Сувенир: Свеча Спирита",
        },
    },
    "juggernaut": {
        "name": "Juggernaut",
        "available": True,
        "tier": "A-Tier",
        "winrate": "58.0%",
        "role": "Физ-керри / Неуязвимость",
        "icon": hero_url("juggernaut"),
        "priority": [
            ("mjollnir", "Mjollnir", "MUST HAVE"),
            ("ultimate_scepter", "Aghanim's", "ТЕМП"),
            ("satanic", "Satanic", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("mjollnir", "Mjollnir"), ("ultimate_scepter", "Aghanim's")]),
                ("10–14 раунд", [("butterfly", "Butterfly"), ("greater_crit", "Daedalus"), ("satanic", "Satanic")]),
            ],
            "gadgets": "Примочка: Клинок Арлекина • Сувенир: Маска Самурая",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("skadi", "Skadi")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("octarine_core", "Octarine"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Примочка: Теневой Плащ • Сувенир: Кровь Шута",
        },
    },
    "lina": {
        "name": "Lina",
        "available": True,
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
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("ethereal_blade", "E-Blade"), ("shivas_guard", "Shiva's"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Примочка: Огненное Кольцо • Сувенир: Колокольчик Маэстро",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("wind_waker", "Wind Waker"), ("bloodstone", "Bloodstone"), ("shivas_guard", "Shiva's")]),
            ],
            "gadgets": "Примочка: Купол Иллюзиониста • Сувенир: Маска Пьеро",
        },
    },
    "bristleback": {
        "name": "Bristleback",
        "available": True,
        "tier": "A-Tier",
        "winrate": "57.3%",
        "role": "Фронтлейн / Спам иглами",
        "icon": hero_url("bristleback"),
        "priority": [
            ("bloodstone", "Bloodstone", "MUST HAVE"),
            ("ultimate_scepter", "Aghanim's", "ТЕМП"),
            ("heart", "Heart", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("bloodstone", "Bloodstone"), ("ultimate_scepter", "Aghanim's")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("heart", "Heart"), ("octarine_core", "Octarine")]),
            ],
            "gadgets": "Примочка: Шипастый Корсет • Сувенир: Кровь Шута",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("crimson_guard", "Crimson"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("heart", "Heart"), ("lotus_orb", "Lotus Orb"), ("assault", "Assault")]),
            ],
            "gadgets": "Примочка: Панцирь Акробата • Сувенир: Знамя Балагана",
        },
    },
    "witch_doctor": {
        "name": "Witch Doctor",
        "available": True,
        "tier": "A-Tier",
        "winrate": "56.9%",
        "role": "Урон по боссам / Хил",
        "icon": hero_url("witch_doctor"),
        "priority": [
            ("ultimate_scepter", "Aghanim's", "MUST HAVE"),
            ("glimmer_cape", "Glimmer Cape", "ТЕМП"),
            ("black_king_bar", "BKB", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("glimmer_cape", "Glimmer")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("octarine_core", "Octarine"), ("shivas_guard", "Shiva's"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Примочка: Флакон Токсина • Сувенир: Корень Мандрагоры",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("mekansm", "Mekansm")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("glimmer_cape", "Glimmer")]),
                ("10–14 раунд", [("ultimate_scepter", "Aghanim's"), ("lotus_orb", "Lotus Orb"), ("pipe", "Pipe")]),
            ],
            "gadgets": "Примочка: Купол Иллюзиониста • Сувенир: Маска Пьеро",
        },
    },
    "dawnbreaker": {
        "name": "Dawnbreaker",
        "available": True,
        "tier": "A-Tier",
        "winrate": "56.5%",
        "role": "Подхил пати / Крит-молот",
        "icon": hero_url("dawnbreaker"),
        "priority": [
            ("desolator", "Desolator", "ТЕМП"),
            ("black_king_bar", "BKB", "MUST HAVE"),
            ("ultimate_scepter", "Aghanim's", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("echo_sabre", "Echo Sabre")]),
                ("5–9 раунд", [("desolator", "Desolator"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("satanic", "Satanic"), ("assault", "Assault")]),
            ],
            "gadgets": "Примочка: Клинок Арлекина • Сувенир: Знамя Балагана",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("mekansm", "Mekansm")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("ultimate_scepter", "Aghanim's")]),
                ("10–14 раунд", [("octarine_core", "Octarine"), ("lotus_orb", "Lotus Orb"), ("heart", "Heart")]),
            ],
            "gadgets": "Примочка: Купол Иллюзиониста • Сувенир: Маска Пьеро",
        },
    },
    "disruptor": {
        "name": "Disruptor",
        "available": True,
        "tier": "A-Tier",
        "winrate": "56.1%",
        "role": "Купол / Сайленс волн",
        "icon": hero_url("disruptor"),
        "priority": [
            ("ultimate_scepter", "Aghanim's", "MUST HAVE"),
            ("octarine_core", "Octarine Core", "ТЕМП"),
            ("shivas_guard", "Shiva's Guard", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("wind_waker", "Wind Waker"), ("refresher", "Refresher")]),
            ],
            "gadgets": "Примочка: Зеркало Шута • Сувенир: Колокольчик Маэстро",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("glimmer_cape", "Glimmer")]),
                ("5–9 раунд", [("force_staff", "Force Staff"), ("guardian_greaves", "Greaves")]),
                ("10–14 раунд", [("ultimate_scepter", "Aghanim's"), ("lotus_orb", "Lotus Orb"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Примочка: Купол Иллюзиониста • Сувенир: Маска Пьеро",
        },
    },
    "viper": {
        "name": "Viper",
        "available": True,
        "tier": "B-Tier",
        "winrate": "55.7%",
        "role": "Слом пассивок / Маг-танк",
        "icon": hero_url("viper"),
        "priority": [
            ("bloodstone", "Bloodstone", "MUST HAVE"),
            ("ultimate_scepter", "Aghanim's", "ТЕМП"),
            ("shivas_guard", "Shiva's Guard", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("dragon_lance", "Dragon Lance")]),
                ("5–9 раунд", [("bloodstone", "Bloodstone"), ("ultimate_scepter", "Aghanim's")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("black_king_bar", "BKB"), ("octarine_core", "Octarine")]),
            ],
            "gadgets": "Примочка: Флакон Токсина • Сувенир: Жало Балагана",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("dragon_lance", "Dragon Lance")]),
                ("5–9 раунд", [("hurricane_pike", "Pike"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("heart", "Heart"), ("skadi", "Skadi"), ("lotus_orb", "Lotus Orb")]),
            ],
            "gadgets": "Примочка: Панцирь Акробата • Сувенир: Корень Мандрагоры",
        },
    },
    "sniper": {
        "name": "Sniper",
        "available": True,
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
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("dragon_lance", "Dragon Lance")]),
                ("5–9 раунд", [("mjollnir", "Mjollnir"), ("hurricane_pike", "Pike")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("monkey_king_bar", "MKB"), ("satanic", "Satanic")]),
            ],
            "gadgets": "Примочка: Револьвер Призрака • Сувенир: Оптический Монокль",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("dragon_lance", "Dragon Lance")]),
                ("5–9 раунд", [("hurricane_pike", "Pike"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("skadi", "Skadi"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Примочка: Теневой Плащ • Сувенир: Свеча Спирита",
        },
    },
    "pudge": {
        "name": "Pudge",
        "available": True,
        "tier": "B-Tier",
        "winrate": "55.0%",
        "role": "Жир / Контроль сквозь БКБ",
        "icon": hero_url("pudge"),
        "priority": [
            ("ultimate_scepter", "Aghanim's", "MUST HAVE"),
            ("heart", "Heart", "ТЕМП"),
            ("shivas_guard", "Shiva's Guard", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("vanguard", "Vanguard")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("heart", "Heart")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("bloodstone", "Bloodstone"), ("octarine_core", "Octarine")]),
            ],
            "gadgets": "Примочка: Шипастый Корсет • Сувенир: Кровь Шута",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("tranquil_boots", "Tranquils"), ("blink", "Blink")]),
                ("5–9 раунд", [("aghanims_shard", "Shard"), ("pipe", "Pipe")]),
                ("10–14 раунд", [("heart", "Heart"), ("lotus_orb", "Lotus Orb"), ("guardian_greaves", "Greaves")]),
            ],
            "gadgets": "Примочка: Панцирь Акробата • Сувенир: Маска Пьеро",
        },
    },
    "snapfire": {
        "name": "Snapfire",
        "available": True,
        "tier": "B-Tier",
        "winrate": "54.7%",
        "role": "АоЕ-прокаст / Поддержка",
        "icon": hero_url("snapfire"),
        "priority": [
            ("octarine_core", "Octarine Core", "MUST HAVE"),
            ("shivas_guard", "Shiva's Guard", "ТЕМП"),
            ("greater_crit", "Daedalus", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("octarine_core", "Octarine"), ("shivas_guard", "Shiva's")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("kaya_and_sange", "Kaya & Sange"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Примочка: Огненное Кольцо • Сувенир: Колокольчик Маэстро",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("glimmer_cape", "Glimmer")]),
                ("10–14 раунд", [("ultimate_scepter", "Aghanim's"), ("lotus_orb", "Lotus Orb"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Примочка: Купол Иллюзиониста • Сувенир: Маска Пьеро",
        },
    },
    "omniknight": {
        "name": "Omniknight",
        "available": True,
        "tier": "B-Tier",
        "winrate": "54.2%",
        "role": "Иммунитет / Лечение",
        "icon": hero_url("omniknight"),
        "priority": [
            ("octarine_core", "Octarine Core", "MUST HAVE"),
            ("guardian_greaves", "Greaves", "ТЕМП"),
            ("refresher", "Refresher Orb", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("echo_sabre", "Echo Sabre")]),
                ("5–9 раунд", [("aghanims_shard", "Shard"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("assault", "Assault"), ("heart", "Heart"), ("refresher", "Refresher")]),
            ],
            "gadgets": "Примочка: Клинок Арлекина • Сувенир: Знамя Балагана",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("mekansm", "Mekansm")]),
                ("5–9 раунд", [("guardian_greaves", "Greaves"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("ultimate_scepter", "Aghanim's"), ("refresher", "Refresher"), ("lotus_orb", "Lotus Orb")]),
            ],
            "gadgets": "Примочка: Купол Иллюзиониста • Сувенир: Маска Пьеро",
        },
    },
    "shadow_fiend": {
        "name": "Shadow Fiend",
        "available": True,
        "tier": "B-Tier",
        "winrate": "53.8%",
        "role": "Маг- или физ-бёрст",
        "icon": hero_url("nevermore"),
        "priority": [
            ("black_king_bar", "BKB", "MUST HAVE"),
            ("octarine_core", "Octarine Core", "ТЕМП"),
            ("satanic", "Satanic", "НА БОССА"),
        ],
        "meta_build": {
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("ultimate_scepter", "Aghanim's"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Примочка: Зеркало Шута • Сувенир: Череп Шута",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("dragon_lance", "Dragon Lance")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("hurricane_pike", "Pike")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("greater_crit", "Daedalus"), ("butterfly", "Butterfly")]),
            ],
            "gadgets": "Примочка: Теневой Плащ • Сувенир: Свеча Спирита",
        },
    },
    "marci": {
        "name": "Marci",
        "available": True,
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
            "title": "Основной мета-билд",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("basher", "Basher")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("greater_crit", "Daedalus")]),
                ("10–14 раунд", [("satanic", "Satanic"), ("assault", "Assault"), ("monkey_king_bar", "MKB")]),
            ],
            "gadgets": "Примочка: Клинок Арлекина • Сувенир: Знамя Балагана",
        },
        "save_build": {
            "title": "Сейв / Выживаемость",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("solar_crest", "Solar Crest")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("vladmir", "Vladmir's")]),
                ("10–14 раунд", [("lotus_orb", "Lotus Orb"), ("heart", "Heart"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Примочка: Панцирь Акробата • Сувенир: Кровь Шута",
        },
    },
    # --- СКРЫТЫЕ ПЕРСОНАЖИ (ЕЩЁ НЕ ДОСТУПНЫ В РЕЖИМЕ) ---
    "kez": {
        "name": "Kez",
        "available": False,
        "tier": "Скрыт",
        "winrate": "Скоро",
        "role": "Ещё не доступен • Ассасин",
        "icon": hero_url("kez"),
        "priority": [
            ("greater_crit", "Daedalus", "ПРЕДЗАГРУЗКА"),
            ("black_king_bar", "BKB", "ПРЕДЗАГРУЗКА"),
            ("satanic", "Satanic", "ПРЕДЗАГРУЗКА"),
        ],
        "meta_build": {
            "title": "Персонаж ещё не доступен",
            "stages": [
                ("1–4 раунд", [("phase_boots", "Phase Boots"), ("maelstrom", "Maelstrom")]),
                ("5–9 раунд", [("mjollnir", "Mjollnir"), ("black_king_bar", "BKB")]),
                ("10–14 раунд", [("greater_crit", "Daedalus"), ("satanic", "Satanic")]),
            ],
            "gadgets": "Закрыт в текущем патче • Откроется позже",
        },
        "save_build": {
            "title": "Персонаж ещё не доступен",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("skadi", "Skadi")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("satanic", "Satanic")]),
                ("10–14 раунд", [("wind_waker", "Wind Waker"), ("heart", "Heart")]),
            ],
            "gadgets": "Закрыт в текущем патче • Откроется позже",
        },
    },
    "invoker": {
        "name": "Invoker",
        "available": False,
        "tier": "Скрыт",
        "winrate": "Скоро",
        "role": "Ещё не доступен • 10 заклинаний",
        "icon": hero_url("invoker"),
        "priority": [
            ("octarine_core", "Octarine Core", "ПРЕДЗАГРУЗКА"),
            ("ultimate_scepter", "Aghanim's", "ПРЕДЗАГРУЗКА"),
            ("refresher", "Refresher Orb", "ПРЕДЗАГРУЗКА"),
        ],
        "meta_build": {
            "title": "Персонаж ещё не доступен",
            "stages": [
                ("1–4 раунд", [("travel_boots", "Travels"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("refresher", "Refresher"), ("shivas_guard", "Shiva's")]),
            ],
            "gadgets": "Закрыт в текущем патче • Откроется позже",
        },
        "save_build": {
            "title": "Персонаж ещё не доступен",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("black_king_bar", "BKB"), ("wind_waker", "Wind Waker")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("heart", "Heart")]),
            ],
            "gadgets": "Закрыт в текущем патче • Откроется позже",
        },
    },
    "rubick": {
        "name": "Rubick",
        "available": False,
        "tier": "Скрыт",
        "winrate": "Скоро",
        "role": "Ещё не доступен • Кража скиллов",
        "icon": hero_url("rubick"),
        "priority": [
            ("ultimate_scepter", "Aghanim's", "ПРЕДЗАГРУЗКА"),
            ("octarine_core", "Octarine Core", "ПРЕДЗАГРУЗКА"),
            ("wind_waker", "Wind Waker", "ПРЕДЗАГРУЗКА"),
        ],
        "meta_build": {
            "title": "Персонаж ещё не доступен",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Закрыт в текущем патче • Откроется позже",
        },
        "save_build": {
            "title": "Персонаж ещё не доступен",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("glimmer_cape", "Glimmer")]),
                ("5–9 раунд", [("force_staff", "Force Staff"), ("lotus_orb", "Lotus Orb")]),
                ("10–14 раунд", [("wind_waker", "Wind Waker"), ("heart", "Heart")]),
            ],
            "gadgets": "Закрыт в текущем патче • Откроется позже",
        },
    },
    "void_spirit": {
        "name": "Void Spirit",
        "available": False,
        "tier": "Скрыт",
        "winrate": "Скоро",
        "role": "Ещё не доступен • Маг-боец",
        "icon": hero_url("void_spirit"),
        "priority": [
            ("kaya_and_sange", "Kaya & Sange", "ПРЕДЗАГРУЗКА"),
            ("octarine_core", "Octarine Core", "ПРЕДЗАГРУЗКА"),
            ("black_king_bar", "BKB", "ПРЕДЗАГРУЗКА"),
        ],
        "meta_build": {
            "title": "Персонаж ещё не доступен",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("kaya_and_sange", "Kaya & Sange")]),
                ("5–9 раунд", [("ultimate_scepter", "Aghanim's"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Закрыт в текущем патче • Откроется позже",
        },
        "save_build": {
            "title": "Персонаж ещё не доступен",
            "stages": [
                ("1–4 раунд", [("power_treads", "Treads"), ("black_king_bar", "BKB")]),
                ("5–9 раунд", [("wind_waker", "Wind Waker"), ("shivas_guard", "Shiva's")]),
                ("10–14 раунд", [("heart", "Heart"), ("lotus_orb", "Lotus Orb")]),
            ],
            "gadgets": "Закрыт в текущем патче • Откроется позже",
        },
    },
    "queen_of_pain": {
        "name": "Queen of Pain",
        "available": False,
        "tier": "Скрыт",
        "winrate": "Скоро",
        "role": "Ещё не доступен • АоЕ-прокаст",
        "icon": hero_url("queenofpain"),
        "priority": [
            ("shivas_guard", "Shiva's Guard", "ПРЕДЗАГРУЗКА"),
            ("octarine_core", "Octarine Core", "ПРЕДЗАГРУЗКА"),
            ("bloodstone", "Bloodstone", "ПРЕДЗАГРУЗКА"),
        ],
        "meta_build": {
            "title": "Персонаж ещё не доступен",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("kaya_and_sange", "Kaya & Sange")]),
                ("5–9 раунд", [("shivas_guard", "Shiva's"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("bloodstone", "Bloodstone"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Закрыт в текущем патче • Откроется позже",
        },
        "save_build": {
            "title": "Персонаж ещё не доступен",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("black_king_bar", "BKB")]),
                ("5–9 раунд", [("bloodstone", "Bloodstone"), ("wind_waker", "Wind Waker")]),
                ("10–14 раунд", [("lotus_orb", "Lotus Orb"), ("heart", "Heart")]),
            ],
            "gadgets": "Закрыт в текущем патче • Откроется позже",
        },
    },
    "techies": {
        "name": "Techies",
        "available": False,
        "tier": "Скрыт",
        "winrate": "Скоро",
        "role": "Ещё не доступен • Взрывной АоЕ",
        "icon": hero_url("techies"),
        "priority": [
            ("octarine_core", "Octarine Core", "ПРЕДЗАГРУЗКА"),
            ("ethereal_blade", "Ethereal Blade", "ПРЕДЗАГРУЗКА"),
            ("ultimate_scepter", "Aghanim's", "ПРЕДЗАГРУЗКА"),
        ],
        "meta_build": {
            "title": "Персонаж ещё не доступен",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("kaya", "Kaya")]),
                ("5–9 раунд", [("ethereal_blade", "E-Blade"), ("octarine_core", "Octarine")]),
                ("10–14 раунд", [("ultimate_scepter", "Aghanim's"), ("wind_waker", "Wind Waker")]),
            ],
            "gadgets": "Закрыт в текущем патче • Откроется позже",
        },
        "save_build": {
            "title": "Персонаж ещё не доступен",
            "stages": [
                ("1–4 раунд", [("arcane_boots", "Arcane Boots"), ("force_staff", "Force Staff")]),
                ("5–9 раунд", [("glimmer_cape", "Glimmer"), ("wind_waker", "Wind Waker")]),
                ("10–14 раунд", [("shivas_guard", "Shiva's"), ("lotus_orb", "Lotus Orb")]),
            ],
            "gadgets": "Закрыт в текущем патче • Откроется позже",
        },
    },
}

# Шпаргалка по крафту ключевых реликвий (каждый ингредиент привязан к визуальной иконке)
RELIC_RECIPES = {
    "jester_doll": {
        "name": "Кукла Шута (Реликвия III)",
        "rarity": "Редкая",
        "bonus": "+35% урона способностей",
        "tip": "Собирать к 6–7 раунду перед мини-боссом",
        "icon_key": "phylactery",
        "ingredients": [
            ("crown", "Тряпичная голова"),
            ("mystic_staff", "Нить марионетки"),
            ("point_booster", "Осколок смеха"),
        ],
    },
    "harlequin_blade": {
        "name": "Клинок Арлекина (Реликвия III)",
        "rarity": "Редкая",
        "bonus": "Крит 220% и вампиризм",
        "tip": "Топ-выбор для LC, Muerta, Juggernaut",
        "icon_key": "desolator",
        "ingredients": [
            ("blades_of_attack", "Ржавый кинжал"),
            ("talisman_of_evasion", "Пружина балагана"),
            ("ogre_axe", "Кровавый грим"),
        ],
    },
    "puppet_crown": {
        "name": "Корона Кукловода (Мифическая)",
        "rarity": "Мифическая",
        "bonus": "Сброс КД раз в 18 сек",
        "tip": "Упало Сердце Механизма — собирать сразу!",
        "icon_key": "refresher",
        "ingredients": [
            ("phylactery", "Кукла Шута"),
            ("ultimate_scepter", "Скипетр Арены"),
            ("heart", "Сердце Механизма"),
        ],
    },
    "carnival_ring": {
        "name": "Кольцо Балагана (Реликвия II)",
        "rarity": "Базовая",
        "bonus": "+25% золота за раунд",
        "tip": "Крафтить в 1–3 раунде для экономики",
        "icon_key": "soul_ring",
        "ingredients": [
            ("ring_of_regen", "Медный жетон"),
            ("soul_ring", "Билет в шапито"),
        ],
    },
    "illusion_cloak": {
        "name": "Плащ Иллюзиониста (Реликвия III)",
        "rarity": "Редкая",
        "bonus": "35% уклонения и инвиз при лоу-ХП",
        "tip": "Сейвит тонких магов от ваншотов",
        "icon_key": "glimmer_cape",
        "ingredients": [
            ("cloak", "Лоскут кулис"),
            ("glimmer_cape", "Дымный порошок"),
            ("talisman_of_evasion", "Теневая пряжка"),
        ],
    },
    "carnival_heart": {
        "name": "Сердце Балагана (Мифическая)",
        "rarity": "Мифическая",
        "bonus": "+1200 ХП и аура регена пати",
        "tip": "Обязательно на танка (Axe, Bristle, Pudge)",
        "icon_key": "heart",
        "ingredients": [
            ("vitality_booster", "Живой маятник"),
            ("ogre_axe", "Кровь Шута"),
            ("vanguard", "Панцирь Акробата"),
        ],
    },
    "arena_scepter": {
        "name": "Скипетр Арены (Реликвия III)",
        "rarity": "Редкая",
        "bonus": "Усиливает ульт и +20 ко всем статам",
        "tip": "Компонент для Короны Кукловода",
        "icon_key": "ultimate_scepter",
        "ingredients": [
            ("mystic_staff", "Трость конферансье"),
            ("point_booster", "Осколок смеха"),
            ("crown", "Кристалл маны"),
        ],
    },
    "laughter_talisman": {
        "name": "Талисман Смеха (Реликвия II)",
        "rarity": "Базовая",
        "bonus": "+20% скорости атаки и бега",
        "tip": "Дешёвый разгон темпа на 2–4 раунде",
        "icon_key": "talisman_of_evasion",
        "ingredients": [
            ("ring_of_regen", "Бубенцы шута"),
            ("talisman_of_evasion", "Пружина балагана"),
        ],
    },
}

COURIER_HEROES = [h["name"] for h in HERO_BUILDS.values() if h.get("available", True)]
HIDDEN_HEROES = [h["name"] for h in HERO_BUILDS.values() if not h.get("available", True)]
