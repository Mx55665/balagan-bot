# Иконки предметов с официального CDN Dota 2
ITEM_ICONS = {
    "octarine_core": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/octarine_core.png",
    "shivas_guard": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/shivas_guard.png",
    "bloodstone": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/bloodstone.png",
    "kaya_and_sange": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/kaya_and_sange.png",
    "wind_waker": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/wind_waker.png",
    "heart": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/heart.png",
    "black_king_bar": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/black_king_bar.png",
    "mjollnir": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/mjollnir.png",
    "satanic": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/satanic.png",
    "assault": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/assault.png",
    "aghanims_scepter": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/ultimate_scepter.png",
    "guardian_greaves": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/guardian_greaves.png",
    "pipe": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/pipe.png",
    "lotus_orb": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/lotus_orb.png",
    "daedalus": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/greater_crit.png",
    "revenants_brooch": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/revenants_brooch.png",
}

DIFFICULTIES = {
    1: "Клоун",
    2: "Шут",
    3: "Арлекин",
    4: "Скоморох",
    5: "Король-кукловод",
}

# Герои, билды и приоритетные айтемы
HERO_BUILDS = {
    "largo": {
        "name": "Largo",
        "tier": "S-Tier",
        "winrate": "64.2%",
        "role": "Контроль / АоЕ-прокаст",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/ringmaster.png",
        "priority": [
            ("Octarine Core", "MUST HAVE", "Срезает КД ульты и контроля под волны"),
            ("Shiva's Guard", "РАННИЙ ТЕМП", "Режет хил боссов и замедляет пачки"),
            ("Wind Waker", "НА БОССА", "Сейвит от ваншот-механик Кукловода"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Урон + Контроль)",
            "steps": [
                "1–4 раунд: Arcane Boots → Kaya",
                "5–9 раунд: Octarine Core → Shiva's Guard",
                "10–14 раунд: Kaya and Sange → Wind Waker → Aghanim's Scepter",
            ],
            "gadgets": "Примочка: Зеркало Шута • Сувенир: Колокольчик Маэстро",
        },
        "save_build": {
            "title": "Сейв / Выживаемость (Для высоких сложностей)",
            "steps": [
                "1–4 раунд: Tranquil Boots → Force Staff",
                "5–9 раунд: Guardian Greaves → Pipe of Insight",
                "10–14 раунд: Lotus Orb → Wind Waker → Heart of Tarrasque",
            ],
            "gadgets": "Примочка: Купол Иллюзиониста • Сувенир: Маска Пьеро",
        },
    },
    "legion_commander": {
        "name": "Legion Commander",
        "tier": "S-Tier",
        "winrate": "61.5%",
        "role": "Фронтлейн / Соло-цель",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/legion_commander.png",
        "priority": [
            ("Mjollnir", "РАННИЙ ТЕМП", "Быстрая зачистка волн через молнии и щит"),
            ("Black King Bar", "MUST HAVE", "Обязателен на 2-м и 3-м боссе"),
            ("Satanic", "НА БОССА", "Полный отхил с критов в затяжной фазе"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Керри-танк)",
            "steps": [
                "1–4 раунд: Phase Boots → Maelstrom",
                "5–9 раунд: Mjollnir → Black King Bar",
                "10–14 раунд: Assault Cuirass → Satanic → Daedalus",
            ],
            "gadgets": "Примочка: Клинок Арлекина • Сувенир: Знамя Балагана",
        },
        "save_build": {
            "title": "Сейв / Выживаемость (Танк-инициатор)",
            "steps": [
                "1–4 раунд: Phase Boots → Vanguard",
                "5–9 раунд: Crimson Guard → Black King Bar",
                "10–14 раунд: Heart of Tarrasque → Assault Cuirass → Lotus Orb",
            ],
            "gadgets": "Примочка: Панцирь Акробата • Сувенир: Кровь Шута",
        },
    },
    "venomancer": {
        "name": "Venomancer",
        "tier": "A-Tier",
        "winrate": "59.1%",
        "role": "Периодический урон / Кайт",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/venomancer.png",
        "priority": [
            ("Aghanim's Scepter", "MUST HAVE", "Главный источник урона по толпе и боссам"),
            ("Octarine Core", "РАННИЙ ТЕМП", "Спам вард-стенками по всей арене"),
            ("Shiva's Guard", "НА БОССА", "Усиливает маг. урон и даёт броню"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Яд + Варды)",
            "steps": [
                "1–4 раунд: Arcane Boots → Veil of Discord",
                "5–9 раунд: Aghanim's Scepter → Octarine Core",
                "10–14 раунд: Shiva's Guard → Kaya and Sange → Wind Waker",
            ],
            "gadgets": "Примочка: Флакон Токсина • Сувенир: Жало Балагана",
        },
        "save_build": {
            "title": "Сейв / Выживаемость (Ауры для пати)",
            "steps": [
                "1–4 раунд: Arcane Boots → Mekansm",
                "5–9 раунд: Guardian Greaves → Pipe of Insight",
                "10–14 раунд: Aghanim's Scepter → Force Staff → Lotus Orb",
            ],
            "gadgets": "Примочка: Дымовая Шашка • Сувенир: Корень Мандрагоры",
        },
    },
    "muerta": {
        "name": "Muerta",
        "tier": "A-Tier",
        "winrate": "58.4%",
        "role": "Маг-керри / Бёрст боссов",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/muerta.png",
        "priority": [
            ("Mjollnir", "РАННИЙ ТЕМП", "Ускоряет фарм и прокает с пассивки"),
            ("Revenant's Brooch", "MUST HAVE", "Пробивает любую броню в ульте"),
            ("Black King Bar", "НА БОССА", "Защита от контроля во время ультимейта"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Фулл-урон)",
            "steps": [
                "1–4 раунд: Power Treads → Maelstrom",
                "5–9 раунд: Mjollnir → Black King Bar",
                "10–14 раунд: Daedalus → Revenant's Brooch → Satanic",
            ],
            "gadgets": "Примочка: Револьвер Призрака • Сувенир: Череп Шута",
        },
        "save_build": {
            "title": "Сейв / Выживаемость (Кайт)",
            "steps": [
                "1–4 раунд: Power Treads → Dragon Lance",
                "5–9 раунд: Hurricane Pike → Black King Bar",
                "10–14 раунд: Satanic → Wind Waker → Mjollnir",
            ],
            "gadgets": "Примочка: Теневой Плащ • Сувенир: Свеча Спирита",
        },
    },
}

# Шпаргалка по крафту ключевых реликвий
RELIC_RECIPES = {
    "jester_doll": {
        "name": "Кукла Шута (Реликвия III)",
        "tier": "Редкая • +35% урона способностей",
        "recipe": "Тряпичная голова + Нить марионетки + Осколок смеха",
        "tip": "Собирать к 6–7 раунду перед первым мини-боссом.",
    },
    "harlequin_blade": {
        "name": "Клинок Арлекина (Реликвия III)",
        "tier": "Редкая • Крит 220% и вампиризм",
        "recipe": "Ржавый кинжал + Пружина балагана + Кровавый грим",
        "tip": "Топ-выбор для LC, Muerta и любых физ-керри.",
    },
    "puppet_crown": {
        "name": "Корона Кукловода (Мифическая)",
        "tier": "Топ-тир • Сброс КД раз в 18 сек",
        "recipe": "Кукла Шута + Скипетр Арены + Сердце Механизма",
        "tip": "Если упало Сердце Механизма — собирать в первую очередь.",
    },
    "carnival_ring": {
        "name": "Кольцо Балагана (Реликвия II)",
        "tier": "Базовая • +25% золота за раунд",
        "recipe": "Медный жетон + Билет в шапито",
        "tip": "Идеально скрафтить в первые 3 раунда для разгона экономики.",
    },
}

# Герои для чек-листа на курьера (сложность «Арлекин»)
COURIER_HEROES = ["Largo", "Legion Commander", "Venomancer", "Muerta", "Axe", "Dazzle", "Juggernaut", "Lina"]
