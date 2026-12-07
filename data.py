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
    "blade_mail": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/blade_mail.png",
    "solar_crest": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/solar_crest.png",
    "ethereal_blade": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/ethereal_blade.png",
    "refresher": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/refresher.png",
    "sheepstick": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/sheepstick.png",
    "monkey_king_bar": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/monkey_king_bar.png",
    "skadi": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/skadi.png",
    "desolator": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/desolator.png",
    "glimmer_cape": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/glimmer_cape.png",
    "phylactery": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/phylactery.png",
    "soul_ring": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/soul_ring.png",
    "talisman_of_evasion": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/items/talisman_of_evasion.png",
}

HUB_BANNER = "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/ringmaster.png"

DIFFICULTIES = {
    1: "Клоун",
    2: "Шут",
    3: "Арлекин",
    4: "Скоморох",
    5: "Король-кукловод",
}

# Полная база героев, билдов и приоритетных айтемов (16 героев)
HERO_BUILDS = {
    "largo": {
        "name": "Largo",
        "tier": "S-Tier",
        "winrate": "64.2%",
        "role": "Контроль / АоЕ-прокаст",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/ringmaster.png",
        "core_item_icon": ITEM_ICONS["octarine_core"],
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
        "core_item_icon": ITEM_ICONS["mjollnir"],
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
    "axe": {
        "name": "Axe",
        "tier": "S-Tier",
        "winrate": "62.8%",
        "role": "Танк / Агр волн и ответка",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/axe.png",
        "core_item_icon": ITEM_ICONS["blade_mail"],
        "priority": [
            ("Blade Mail", "MUST HAVE", "Возвращает огромный урон от толпы и боссов"),
            ("Heart of Tarrasque", "РАННИЙ ТЕМП", "Бесконечный сустейн между волнами"),
            ("Shiva's Guard", "НА БОССА", "Броня + замедление атаки боссов"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Шипы + Крутилка)",
            "steps": [
                "1–4 раунд: Phase Boots → Vanguard → Blade Mail",
                "5–9 раунд: Blink Dagger → Heart of Tarrasque",
                "10–14 раунд: Shiva's Guard → Aghanim's Scepter → Octarine Core",
            ],
            "gadgets": "Примочка: Шипастый Корсет • Сувенир: Топор Палача",
        },
        "save_build": {
            "title": "Сейв / Выживаемость (Непробиваемый щит)",
            "steps": [
                "1–4 раунд: Tranquil Boots → Vanguard",
                "5–9 раунд: Crimson Guard → Pipe of Insight",
                "10–14 раунд: Heart of Tarrasque → Lotus Orb → Assault Cuirass",
            ],
            "gadgets": "Примочка: Панцирь Акробата • Сувенир: Кровь Шута",
        },
    },
    "dazzle": {
        "name": "Dazzle",
        "tier": "S-Tier",
        "winrate": "60.9%",
        "role": "Подсейв пати / Срез брони",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/dazzle.png",
        "core_item_icon": ITEM_ICONS["aghanims_scepter"],
        "priority": [
            ("Aghanim's Scepter", "MUST HAVE", "Хил и урон по всей арене каждые пару секунд"),
            ("Octarine Core", "РАННИЙ ТЕМП", "Почти вечный Shallow Grave на союзниках"),
            ("Guardian Greaves", "НА БОССА", "Снятие дебаффов и моментальный подхил"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Спам хила и яда)",
            "steps": [
                "1–4 раунд: Arcane Boots → Mekansm",
                "5–9 раунд: Aghanim's Scepter → Octarine Core",
                "10–14 раунд: Guardian Greaves → Shiva's Guard → Wind Waker",
            ],
            "gadgets": "Примочка: Флакон Токсина • Сувенир: Колокольчик Маэстро",
        },
        "save_build": {
            "title": "Сейв / Выживаемость (Фулл-саппорт)",
            "steps": [
                "1–4 раунд: Arcane Boots → Glimmer Cape",
                "5–9 раунд: Guardian Greaves → Solar Crest",
                "10–14 раунд: Lotus Orb → Pipe of Insight → Wind Waker",
            ],
            "gadgets": "Примочка: Купол Иллюзиониста • Сувенир: Маска Пьеро",
        },
    },
    "venomancer": {
        "name": "Venomancer",
        "tier": "A-Tier",
        "winrate": "59.1%",
        "role": "Периодический урон / Кайт",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/venomancer.png",
        "core_item_icon": ITEM_ICONS["aghanims_scepter"],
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
        "core_item_icon": ITEM_ICONS["revenants_brooch"],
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
    "juggernaut": {
        "name": "Juggernaut",
        "tier": "A-Tier",
        "winrate": "58.0%",
        "role": "Физ-керри / Неуязвимость",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/juggernaut.png",
        "core_item_icon": ITEM_ICONS["mjollnir"],
        "priority": [
            ("Mjollnir", "MUST HAVE", "Молнии вылетают при каждом ударе Omnislash"),
            ("Aghanim's Scepter", "РАННИЙ ТЕМП", "Дополнительный сейв и урон через Swiftslash"),
            ("Satanic", "НА БОССА", "Мгновенный отхил после прокаста босса"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Скорость атаки + Криты)",
            "steps": [
                "1–4 раунд: Phase Boots → Maelstrom",
                "5–9 раунд: Mjollnir → Aghanim's Scepter",
                "10–14 раунд: Butterfly → Daedalus → Satanic",
            ],
            "gadgets": "Примочка: Клинок Арлекина • Сувенир: Маска Самурая",
        },
        "save_build": {
            "title": "Сейв / Выживаемость (Крутилка + Вард)",
            "steps": [
                "1–4 раунд: Phase Boots → Maelstrom",
                "5–9 раунд: Black King Bar → Eye of Skadi",
                "10–14 раунд: Satanic → Octarine Core → Wind Waker",
            ],
            "gadgets": "Примочка: Теневой Плащ • Сувенир: Кровь Шута",
        },
    },
    "lina": {
        "name": "Lina",
        "tier": "A-Tier",
        "winrate": "57.6%",
        "role": "Взрывной маг-урон / АоЕ",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/lina.png",
        "core_item_icon": ITEM_ICONS["ethereal_blade"],
        "priority": [
            ("Octarine Core", "РАННИЙ ТЕМП", "Постоянные стаки Fiery Soul и спам скиллами"),
            ("Ethereal Blade", "MUST HAVE", "Усиливает Laguna Blade по соло-боссам"),
            ("Aghanim's Scepter", "НА БОССА", "Полёт над препятствиями и +35% маг. урона"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Маг-нюкер)",
            "steps": [
                "1–4 раунд: Arcane Boots → Kaya",
                "5–9 раунд: Aghanim's Scepter → Octarine Core",
                "10–14 раунд: Ethereal Blade → Shiva's Guard → Wind Waker",
            ],
            "gadgets": "Примочка: Огненное Кольцо • Сувенир: Колокольчик Маэстро",
        },
        "save_build": {
            "title": "Сейв / Выживаемость (Кайт с дистанции)",
            "steps": [
                "1–4 раунд: Arcane Boots → Force Staff",
                "5–9 раунд: Black King Bar → Octarine Core",
                "10–14 раунд: Wind Waker → Bloodstone → Shiva's Guard",
            ],
            "gadgets": "Примочка: Купол Иллюзиониста • Сувенир: Маска Пьеро",
        },
    },
    "bristleback": {
        "name": "Bristleback",
        "tier": "A-Tier",
        "winrate": "57.3%",
        "role": "Живучий фронтлейн / Спам иглами",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/bristleback.png",
        "core_item_icon": ITEM_ICONS["bloodstone"],
        "priority": [
            ("Bloodstone", "MUST HAVE", "Огромный вампиризм от каждой волны игл"),
            ("Aghanim's Scepter", "РАННИЙ ТЕМП", "Залп иглами за секунду стирает пачки"),
            ("Heart of Tarrasque", "НА БОССА", "Позволяет танковать спиной любого босса"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Вампиризм от игл)",
            "steps": [
                "1–4 раунд: Arcane Boots → Vanguard",
                "5–9 раунд: Bloodstone → Aghanim's Scepter",
                "10–14 раунд: Shiva's Guard → Heart of Tarrasque → Octarine Core",
            ],
            "gadgets": "Примочка: Шипастый Корсет • Сувенир: Кровь Шута",
        },
        "save_build": {
            "title": "Сейв / Выживаемость (Фулл-танк)",
            "steps": [
                "1–4 раунд: Phase Boots → Vanguard",
                "5–9 раунд: Crimson Guard → Pipe of Insight",
                "10–14 раунд: Heart of Tarrasque → Lotus Orb → Assault Cuirass",
            ],
            "gadgets": "Примочка: Панцирь Акробата • Сувенир: Знамя Балагана",
        },
    },
    "witch_doctor": {
        "name": "Witch Doctor",
        "tier": "A-Tier",
        "winrate": "56.9%",
        "role": "Процентный урон по боссам / Хил",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/witch_doctor.png",
        "core_item_icon": ITEM_ICONS["aghanims_scepter"],
        "priority": [
            ("Aghanim's Scepter", "MUST HAVE", "Отскоки Death Ward уничтожают пачки и боссов"),
            ("Glimmer Cape", "РАННИЙ ТЕМП", "Сейвит во время каста ультимейта"),
            ("Black King Bar", "НА БОССА", "Не даёт сбить ульт на финальной фазе"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Maledict + Вард)",
            "steps": [
                "1–4 раунд: Arcane Boots → Glimmer Cape",
                "5–9 раунд: Aghanim's Scepter → Black King Bar",
                "10–14 раунд: Octarine Core → Shiva's Guard → Wind Waker",
            ],
            "gadgets": "Примочка: Флакон Токсина • Сувенир: Корень Мандрагоры",
        },
        "save_build": {
            "title": "Сейв / Выживаемость (Аура-лекарь)",
            "steps": [
                "1–4 раунд: Arcane Boots → Mekansm",
                "5–9 раунд: Guardian Greaves → Glimmer Cape",
                "10–14 раунд: Aghanim's Scepter → Lotus Orb → Pipe of Insight",
            ],
            "gadgets": "Примочка: Купол Иллюзиониста • Сувенир: Маска Пьеро",
        },
    },
    "sniper": {
        "name": "Sniper",
        "tier": "B-Tier",
        "winrate": "55.4%",
        "role": "Дальний ДПС / Зачистка с края арены",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/sniper.png",
        "core_item_icon": ITEM_ICONS["daedalus"],
        "priority": [
            ("Mjollnir", "РАННИЙ ТЕМП", "Зачищает мелких мобов пока они бегут"),
            ("Daedalus", "MUST HAVE", "Криты + Headshot разрывают соло-цели"),
            ("Hurricane Pike", "НА БОССА", "Дистанция и отпрыг от рывков босса"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Турель)",
            "steps": [
                "1–4 раунд: Power Treads → Dragon Lance → Maelstrom",
                "5–9 раунд: Mjollnir → Hurricane Pike",
                "10–14 раунд: Daedalus → Monkey King Bar → Satanic",
            ],
            "gadgets": "Примочка: Револьвер Призрака • Сувенир: Оптический Монокль",
        },
        "save_build": {
            "title": "Сейв / Выживаемость (Мобильный стрелок)",
            "steps": [
                "1–4 раунд: Power Treads → Dragon Lance",
                "5–9 раунд: Hurricane Pike → Black King Bar",
                "10–14 раунд: Satanic → Eye of Skadi → Wind Waker",
            ],
            "gadgets": "Примочка: Теневой Плащ • Сувенир: Свеча Спирита",
        },
    },
    "pudge": {
        "name": "Pudge",
        "tier": "B-Tier",
        "winrate": "55.0%",
        "role": "Жир / Контроль сквозь БКБ",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/pudge.png",
        "core_item_icon": ITEM_ICONS["heart"],
        "priority": [
            ("Aghanim's Scepter", "MUST HAVE", "Огромный радиус Rot и урон от силы"),
            ("Heart of Tarrasque", "РАННИЙ ТЕМП", "Разгоняет урон пассивки и реген"),
            ("Shiva's Guard", "НА БОССА", "Броня и усиление магического Rot"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Маг-мясник)",
            "steps": [
                "1–4 раунд: Phase Boots → Vanguard",
                "5–9 раунд: Aghanim's Scepter → Heart of Tarrasque",
                "10–14 раунд: Shiva's Guard → Bloodstone → Octarine Core",
            ],
            "gadgets": "Примочка: Шипастый Корсет • Сувенир: Кровь Шута",
        },
        "save_build": {
            "title": "Сейв / Выживаемость (Спасатель тиммейтов)",
            "steps": [
                "1–4 раунд: Tranquil Boots → Blink Dagger",
                "5–9 раунд: Aghanim's Shard → Pipe of Insight",
                "10–14 раунд: Heart of Tarrasque → Lotus Orb → Guardian Greaves",
            ],
            "gadgets": "Примочка: Панцирь Акробата • Сувенир: Маска Пьеро",
        },
    },
    "snapfire": {
        "name": "Snapfire",
        "tier": "B-Tier",
        "winrate": "54.7%",
        "role": "АоЕ-прокаст / Поддержка",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/snapfire.png",
        "core_item_icon": ITEM_ICONS["octarine_core"],
        "priority": [
            ("Octarine Core", "MUST HAVE", "Быстрый откат ульты и печеньки"),
            ("Shiva's Guard", "РАННИЙ ТЕМП", "Замедляет волну под залп Mortimer Kisses"),
            ("Daedalus", "НА БОССА", "С талантом на Lil' Shredder сносит боссов"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Артиллерия)",
            "steps": [
                "1–4 раунд: Arcane Boots → Kaya",
                "5–9 раунд: Octarine Core → Shiva's Guard",
                "10–14 раунд: Daedalus → Kaya and Sange → Wind Waker",
            ],
            "gadgets": "Примочка: Огненное Кольцо • Сувенир: Колокольчик Маэстро",
        },
        "save_build": {
            "title": "Сейв / Выживаемость (Саппорт-спасатель)",
            "steps": [
                "1–4 раунд: Arcane Boots → Force Staff",
                "5–9 раунд: Guardian Greaves → Glimmer Cape",
                "10–14 раунд: Aghanim's Scepter → Lotus Orb → Wind Waker",
            ],
            "gadgets": "Примочка: Купол Иллюзиониста • Сувенир: Маска Пьеро",
        },
    },
    "omniknight": {
        "name": "Omniknight",
        "tier": "B-Tier",
        "winrate": "54.2%",
        "role": "Иммунитет к магии / Лечение",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/omniknight.png",
        "core_item_icon": ITEM_ICONS["guardian_greaves"],
        "priority": [
            ("Octarine Core", "MUST HAVE", "Постоянный Repel на керри и частый ульт"),
            ("Guardian Greaves", "РАННИЙ ТЕМП", "Мана и лечение всей команды"),
            ("Refresher Orb", "НА БОССА", "Двойной Guardian Angel на финале"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Боевой паладин)",
            "steps": [
                "1–4 раунд: Phase Boots → Echo Sabre",
                "5–9 раунд: Aghanim's Shard → Octarine Core",
                "10–14 раунд: Assault Cuirass → Heart of Tarrasque → Refresher Orb",
            ],
            "gadgets": "Примочка: Клинок Арлекина • Сувенир: Знамя Балагана",
        },
        "save_build": {
            "title": "Сейв / Выживаемость (Бессмертие пати)",
            "steps": [
                "1–4 раунд: Arcane Boots → Mekansm",
                "5–9 раунд: Guardian Greaves → Octarine Core",
                "10–14 раунд: Aghanim's Scepter → Refresher Orb → Lotus Orb",
            ],
            "gadgets": "Примочка: Купол Иллюзиониста • Сувенир: Маска Пьеро",
        },
    },
    "shadow_fiend": {
        "name": "Shadow Fiend",
        "tier": "B-Tier",
        "winrate": "53.8%",
        "role": "Маг- или физ-бёрст",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/nevermore.png",
        "core_item_icon": ITEM_ICONS["black_king_bar"],
        "priority": [
            ("Black King Bar", "MUST HAVE", "Позволяет безопасно давать ульт в толпу"),
            ("Octarine Core", "РАННИЙ ТЕМП", "Бесконечные койлы по волнам"),
            ("Satanic", "НА БОССА", "Отхил с руки на поздних раундах"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Маг-койлы + Ульт)",
            "steps": [
                "1–4 раунд: Arcane Boots → Kaya",
                "5–9 раунд: Black King Bar → Octarine Core",
                "10–14 раунд: Shiva's Guard → Aghanim's Scepter → Wind Waker",
            ],
            "gadgets": "Примочка: Зеркало Шута • Сувенир: Череп Шута",
        },
        "save_build": {
            "title": "Сейв / Выживаемость (Физ-райтклик)",
            "steps": [
                "1–4 раунд: Power Treads → Dragon Lance",
                "5–9 раунд: Black King Bar → Hurricane Pike",
                "10–14 раунд: Satanic → Daedalus → Butterfly",
            ],
            "gadgets": "Примочка: Теневой Плащ • Сувенир: Свеча Спирита",
        },
    },
    "marci": {
        "name": "Marci",
        "tier": "B-Tier",
        "winrate": "53.5%",
        "role": "Мобильный боец / Бафф союзников",
        "icon": "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react/heroes/marci.png",
        "core_item_icon": ITEM_ICONS["black_king_bar"],
        "priority": [
            ("Black King Bar", "MUST HAVE", "Без него ульт сбивают любым станом"),
            ("Basher / Abyssal", "РАННИЙ ТЕМП", "Держит опасных мобов и мини-боссов в контроле"),
            ("Satanic", "НА БОССА", "Полный столб ХП за одну серию ударов"),
        ],
        "meta_build": {
            "title": "Основной мета-билд (Серия ударов)",
            "steps": [
                "1–4 раунд: Phase Boots → Skull Basher",
                "5–9 раунд: Black King Bar → Daedalus",
                "10–14 раунд: Satanic → Assault Cuirass → Monkey King Bar",
            ],
            "gadgets": "Примочка: Клинок Арлекина • Сувенир: Знамя Балагана",
        },
        "save_build": {
            "title": "Сейв / Выживаемость (Поддержка керри)",
            "steps": [
                "1–4 раунд: Phase Boots → Solar Crest",
                "5–9 раунд: Black King Bar → Vladmir's Offering",
                "10–14 раунд: Lotus Orb → Heart of Tarrasque → Wind Waker",
            ],
            "gadgets": "Примочка: Панцирь Акробата • Сувенир: Кровь Шута",
        },
    },
}

# Шпаргалка по крафту ключевых реликвий (8 рецептов с иконками)
RELIC_RECIPES = {
    "jester_doll": {
        "name": "Кукла Шута (Реликвия III)",
        "tier": "Редкая • +35% урона способностей",
        "recipe": "Тряпичная голова + Нить марионетки + Осколок смеха",
        "tip": "Собирать к 6–7 раунду перед первым мини-боссом.",
        "icon": ITEM_ICONS["phylactery"],
    },
    "harlequin_blade": {
        "name": "Клинок Арлекина (Реликвия III)",
        "tier": "Редкая • Крит 220% и вампиризм",
        "recipe": "Ржавый кинжал + Пружина балагана + Кровавый грим",
        "tip": "Топ-выбор для LC, Muerta, Juggernaut и любых физ-керри.",
        "icon": ITEM_ICONS["desolator"],
    },
    "puppet_crown": {
        "name": "Корона Кукловода (Мифическая)",
        "tier": "Топ-тир • Сброс КД раз в 18 сек",
        "recipe": "Кукла Шута + Скипетр Арены + Сердце Механизма",
        "tip": "Если упало Сердце Механизма — собирать в первую очередь.",
        "icon": ITEM_ICONS["refresher"],
    },
    "carnival_ring": {
        "name": "Кольцо Балагана (Реликвия II)",
        "tier": "Базовая • +25% золота за раунд",
        "recipe": "Медный жетон + Билет в шапито",
        "tip": "Идеально скрафтить в первые 3 раунда для разгона экономики.",
        "icon": ITEM_ICONS["soul_ring"],
    },
    "illusion_cloak": {
        "name": "Плащ Иллюзиониста (Реликвия III)",
        "tier": "Редкая • Уклонение 35% и инвиз при лоу-ХП",
        "recipe": "Лоскут кулис + Дымный порошок + Теневая пряжка",
        "tip": "Спасает тонких магов и стрелков от ваншотов на высоких сложностях.",
        "icon": ITEM_ICONS["glimmer_cape"],
    },
    "carnival_heart": {
        "name": "Сердце Балагана (Мифическая)",
        "tier": "Топ-тир • +1200 ХП и аура регена пати",
        "recipe": "Живой маятник + Кровь Шута + Панцирь Акробата",
        "tip": "Обязательный артефакт для танка (Axe, Bristleback, Pudge).",
        "icon": ITEM_ICONS["heart"],
    },
    "arena_scepter": {
        "name": "Скипетр Арены (Реликвия III)",
        "tier": "Редкая • Усиливает ультимейт и +20 ко всем статам",
        "recipe": "Трость конферансье + Осколок смеха + Кристалл маны",
        "tip": "Нужен для крафта Короны Кукловода и отлично сидит на саппортах.",
        "icon": ITEM_ICONS["aghanims_scepter"],
    },
    "laughter_talisman": {
        "name": "Талисман Смеха (Реликвия II)",
        "tier": "Базовая • +20% скорости атаки и передвижения",
        "recipe": "Бубенцы шута + Пружина балагана",
        "tip": "Дешёвый разгон темпа на 2–4 раунде для любого героя.",
        "icon": ITEM_ICONS["talisman_of_evasion"],
    },
}

# Все 16 героев для чек-листа на курьера (сложность «Арлекин»)
COURIER_HEROES = [h["name"] for h in HERO_BUILDS.values()]
