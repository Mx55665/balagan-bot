import os
import io
import glob
import asyncio
import aiohttp
from PIL import Image, ImageDraw, ImageFont, ImageEnhance

from data import HERO_BUILDS, RELIC_RECIPES, DIFFICULTIES

CACHE_DIR = "icon_cache"
os.makedirs(CACHE_DIR, exist_ok=True)

_MEM_ICON_CACHE: dict[str, Image.Image] = {}
_MEM_CARD_CACHE: dict[str, bytes] = {}
_FONT_PATHS: dict[str, str | None] = {"regular": None, "bold": None}

MIRRORS = [
    "https://cdn.akamai.steamstatic.com/apps/dota2/images/dota_react",
    "https://cdn.cloudflare.steamstatic.com/apps/dota2/images/dota_react",
    "https://api.opendota.com/apps/dota2/images/dota_react",
]

FONT_URLS = {
    "regular": [
        "https://cdn.jsdelivr.net/npm/dejavu-fonts-ttf@2.37.3/ttf/DejaVuSans.ttf",
        "https://raw.githubusercontent.com/dejavu-fonts/dejavu-fonts/master/ttf/DejaVuSans.ttf",
    ],
    "bold": [
        "https://cdn.jsdelivr.net/npm/dejavu-fonts-ttf@2.37.3/ttf/DejaVuSans-Bold.ttf",
        "https://raw.githubusercontent.com/dejavu-fonts/dejavu-fonts/master/ttf/DejaVuSans-Bold.ttf",
    ],
}


def _find_local_cyrillic_fonts() -> None:
    if _FONT_PATHS["regular"] and os.path.exists(_FONT_PATHS["regular"]):
        return

    cached_reg = os.path.join(CACHE_DIR, "DejaVuSans.ttf")
    cached_bold = os.path.join(CACHE_DIR, "DejaVuSans-Bold.ttf")
    if os.path.exists(cached_reg):
        _FONT_PATHS["regular"] = cached_reg
    if os.path.exists(cached_bold):
        _FONT_PATHS["bold"] = cached_bold

    if _FONT_PATHS["regular"] and _FONT_PATHS["bold"]:
        return

    search_roots = ["/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts")]
    candidates_reg = ("DejaVuSans.ttf", "LiberationSans-Regular.ttf", "NotoSans-Regular.ttf", "FreeSans.ttf", "Ubuntu-R.ttf")
    candidates_bold = ("DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "NotoSans-Bold.ttf", "FreeSansBold.ttf", "Ubuntu-B.ttf")

    for root in search_roots:
        if not os.path.isdir(root):
            continue
        for dirpath, _, filenames in os.walk(root):
            for fname in filenames:
                full = os.path.join(dirpath, fname)
                if not _FONT_PATHS["regular"] and fname in candidates_reg:
                    _FONT_PATHS["regular"] = full
                if not _FONT_PATHS["bold"] and fname in candidates_bold:
                    _FONT_PATHS["bold"] = full
            if _FONT_PATHS["regular"] and _FONT_PATHS["bold"]:
                return

    if _FONT_PATHS["regular"] and not _FONT_PATHS["bold"]:
        _FONT_PATHS["bold"] = _FONT_PATHS["regular"]


async def ensure_cyrillic_fonts() -> None:
    """Гарантирует наличие TTF-шрифтов с поддержкой кириллицы (ищет в системе или скачивает DejaVuSans)."""
    _find_local_cyrillic_fonts()
    if _FONT_PATHS["regular"] and _FONT_PATHS["bold"]:
        return

    timeout = aiohttp.ClientTimeout(total=15)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        for style, target_name in (("regular", "DejaVuSans.ttf"), ("bold", "DejaVuSans-Bold.ttf")):
            if _FONT_PATHS[style] and os.path.exists(_FONT_PATHS[style]):
                continue
            disk_path = os.path.join(CACHE_DIR, target_name)
            for url in FONT_URLS[style]:
                try:
                    async with session.get(url) as resp:
                        if resp.status == 200:
                            raw = await resp.read()
                            if len(raw) > 50_000:
                                with open(disk_path, "wb") as f:
                                    f.write(raw)
                                _FONT_PATHS[style] = disk_path
                                break
                except Exception:
                    continue

    if _FONT_PATHS["regular"] and not _FONT_PATHS["bold"]:
        _FONT_PATHS["bold"] = _FONT_PATHS["regular"]


def _get_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    _find_local_cyrillic_fonts()
    path = _FONT_PATHS["bold"] if bold else _FONT_PATHS["regular"]
    if not path:
        path = _FONT_PATHS["regular"] or _FONT_PATHS["bold"]
    if path and os.path.exists(path):
        try:
            return ImageFont.truetype(path, size=size)
        except Exception:
            pass
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _make_fallback_icon(label: str, size: tuple[int, int], accent=(245, 158, 11)) -> Image.Image:
    w, h = size
    img = Image.new("RGBA", (w, h), (28, 34, 48, 255))
    draw = ImageDraw.Draw(img)
    draw.rectangle([0, 0, w - 1, h - 1], outline=accent, width=2)
    abbr = "".join([part[0] for part in label.split()[:3]]).upper() or "?"
    font = _get_font(max(13, int(h * 0.34)), bold=True)
    bbox = draw.textbbox((0, 0), abbr, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((w - tw) // 2, (h - th) // 2 - 2), abbr, fill=(240, 244, 255, 255), font=font)
    return img


async def get_dota_icon(
    session: aiohttp.ClientSession,
    kind: str,
    slug: str,
    size: tuple[int, int],
    fallback_label: str = "",
) -> tuple[Image.Image, bool]:
    """Скачивает иконку героя или предмета с резервных зеркал Steam/OpenDota и кэширует на диск."""
    cache_key = f"{kind}_{slug}"
    base_img = _MEM_ICON_CACHE.get(cache_key)

    if base_img is None:
        disk_path = os.path.join(CACHE_DIR, f"{cache_key}.png")
        if os.path.exists(disk_path):
            try:
                base_img = Image.open(disk_path).convert("RGBA")
                _MEM_ICON_CACHE[cache_key] = base_img
            except Exception:
                base_img = None

    if base_img is None:
        for mirror in MIRRORS:
            url = f"{mirror}/{kind}/{slug}.png"
            try:
                async with session.get(url) as resp:
                    if resp.status == 200:
                        raw = await resp.read()
                        if len(raw) > 200:
                            base_img = Image.open(io.BytesIO(raw)).convert("RGBA")
                            _MEM_ICON_CACHE[cache_key] = base_img
                            try:
                                with open(disk_path, "wb") as f:
                                    f.write(raw)
                            except Exception:
                                pass
                            break
            except Exception:
                continue

    if base_img is None:
        return _make_fallback_icon(fallback_label or slug, size), False

    return base_img.resize(size, Image.Resampling.LANCZOS), True


def _round_corners(img: Image.Image, radius: int) -> Image.Image:
    mask = Image.new("L", img.size, 0)
    draw = ImageDraw.Draw(mask)
    draw.rounded_rectangle([0, 0, img.size[0], img.size[1]], radius=radius, fill=255)
    out = img.copy()
    out.putalpha(mask)
    return out


def _draw_strikethrough_text(
    draw: ImageDraw.Draw,
    xy: tuple[int, int],
    text: str,
    font,
    fill=(160, 168, 184, 255),
    line_color=(239, 68, 68, 255),
):
    draw.text(xy, text, fill=fill, font=font)
    bbox = draw.textbbox(xy, text, font=font)
    mid_y = (bbox[1] + bbox[3]) // 2 + 1
    draw.line([(bbox[0] - 2, mid_y), (bbox[2] + 2, mid_y)], fill=line_color, width=2)


def _draw_arrow(draw: ImageDraw.Draw, cx: int, cy: int, color=(245, 158, 11, 255), length: int = 14):
    """Рисует аккуратную векторную стрелку вправо без зависимости от шрифта."""
    half = length // 2
    draw.line([(cx - half, cy), (cx + half - 4, cy)], fill=color, width=3)
    draw.polygon(
        [(cx + half, cy), (cx + half - 6, cy - 5), (cx + half - 6, cy + 5)],
        fill=color,
    )


def _draw_crown(draw: ImageDraw.Draw, x: int, y: int, color=(250, 204, 21, 255)):
    """Рисует мини-корону лидера."""
    pts = [
        (x, y + 11),
        (x, y + 3),
        (x + 4, y + 7),
        (x + 8, y + 1),
        (x + 12, y + 7),
        (x + 16, y + 3),
        (x + 16, y + 11),
    ]
    draw.polygon(pts, fill=color)


def _fit_text(draw: ImageDraw.Draw, text: str, font, max_width: int) -> str:
    if draw.textbbox((0, 0), text, font=font)[2] <= max_width:
        return text
    trimmed = text
    while len(trimmed) > 3 and draw.textbbox((0, 0), trimmed + "...", font=font)[2] > max_width:
        trimmed = trimmed[:-1]
    return trimmed + "..."


def _tier_colors(tier: str, available: bool) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    if not available:
        return (100, 116, 139), (51, 65, 85)
    if "S" in tier:
        return (245, 158, 11), (120, 53, 15)
    if "A" in tier:
        return (56, 189, 248), (12, 74, 110)
    return (167, 139, 250), (76, 29, 149)


def _tag_colors(tag: str) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    t = tag.upper()
    if "MUST" in t:
        return (245, 158, 11), (69, 26, 3)
    if "ТЕМП" in t:
        return (34, 211, 238), (8, 51, 68)
    if "БОСС" in t:
        return (244, 114, 182), (80, 7, 36)
    return (148, 163, 184), (30, 41, 59)


async def render_build_card(hero_key: str, mode: str = "meta_build") -> bytes:
    """Генерирует визуальную карточку билда героя с крупными иконками предметов."""
    await ensure_cyrillic_fonts()
    cache_id = f"build_{hero_key}_{mode}"
    if cache_id in _MEM_CARD_CACHE:
        return _MEM_CARD_CACHE[cache_id]

    hero = HERO_BUILDS[hero_key]
    build = hero[mode]
    is_avail = hero.get("available", True)
    hero_slug = hero["icon"].rsplit("/", 1)[-1].replace(".png", "")

    tasks_map: dict[str, asyncio.Task] = {}
    timeout = aiohttp.ClientTimeout(total=8)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        tasks_map["hero"] = asyncio.create_task(
            get_dota_icon(session, "heroes", hero_slug, (156, 88), hero["name"])
        )
        for idx, (slug, label, _) in enumerate(hero["priority"]):
            tasks_map[f"prio_{idx}"] = asyncio.create_task(
                get_dota_icon(session, "items", slug, (104, 76), label)
            )
        for s_idx, (_, items_list) in enumerate(build["stages"]):
            for i_idx, (slug, label) in enumerate(items_list):
                tasks_map[f"st_{s_idx}_{i_idx}"] = asyncio.create_task(
                    get_dota_icon(session, "items", slug, (74, 54), label)
                )

        raw_fetched = {k: await t for k, t in tasks_map.items()}

    all_ok = all(ok for _, ok in raw_fetched.values())
    fetched = {k: im for k, (im, _) in raw_fetched.items()}

    W, H = 920, 560
    accent, accent_dark = _tier_colors(hero["tier"], is_avail)
    img = Image.new("RGBA", (W, H), (13, 16, 24, 255))
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle([10, 10, W - 10, H - 10], radius=20, fill=(20, 24, 36, 255), outline=accent, width=2)

    hero_img = fetched["hero"]
    if not is_avail:
        hero_img = ImageEnhance.Color(hero_img).enhance(0.15)
        hero_img = ImageEnhance.Brightness(hero_img).enhance(0.75)
    hero_img = _round_corners(hero_img, 12)
    draw.rounded_rectangle([24, 24, 186, 118], radius=14, fill=(10, 12, 18, 255), outline=accent, width=2)
    img.paste(hero_img, (27, 27), hero_img)

    f_title = _get_font(26, bold=True)
    f_sub = _get_font(14, bold=False)
    f_sec = _get_font(13, bold=True)
    f_item = _get_font(14, bold=True)
    f_sm = _get_font(12, bold=False)
    f_badge = _get_font(11, bold=True)

    if is_avail:
        draw.text((204, 22), hero["name"].upper(), fill=(255, 255, 255, 255), font=f_title)
    else:
        _draw_strikethrough_text(draw, (204, 22), f"{hero['name'].upper()} (ЕЩЁ НЕ ДОСТУПЕН)", f_title)

    tier_txt = f"{hero['tier']} • {hero['winrate']}" if is_avail else "СКРЫТЫЙ ПЕРСОНАЖ"
    tb = draw.textbbox((0, 0), tier_txt, font=f_badge)
    tw = tb[2] - tb[0] + 18
    draw.rounded_rectangle([204, 60, 204 + tw, 82], radius=8, fill=accent_dark, outline=accent, width=1)
    draw.text((213, 64), tier_txt, fill=(255, 255, 255, 255), font=f_badge)

    draw.text((204 + tw + 12, 63), hero["role"], fill=(180, 192, 212, 255), font=f_sub)

    mode_label = f"[МЕТА] {build['title']}" if mode == "meta_build" else f"[СЕЙВ] {build['title']}"
    mode_col = (245, 158, 11) if mode == "meta_build" else (56, 189, 248)
    draw.text((204, 92), mode_label, fill=mode_col, font=f_sub)

    draw.text((26, 134), "КЛЮЧЕВЫЕ СЛОТЫ (БРАТЬ В ПЕРВУЮ ОЧЕРЕДЬ)", fill=(248, 250, 252, 255), font=f_sec)

    card_w = 278
    for idx, (slug, label, tag) in enumerate(hero["priority"]):
        cx = 26 + idx * (card_w + 17)
        cy = 160
        t_fg, t_bg = _tag_colors(tag)
        draw.rounded_rectangle([cx, cy, cx + card_w, cy + 104], radius=14, fill=(27, 33, 49, 255), outline=t_fg, width=2)

        ic = _round_corners(fetched[f"prio_{idx}"], 10)
        draw.rounded_rectangle([cx + 12, cy + 12, cx + 120, cy + 92], radius=11, outline=t_fg, width=2)
        img.paste(ic, (cx + 14, cy + 14), ic)

        bb = draw.textbbox((0, 0), tag, font=f_badge)
        bw = bb[2] - bb[0] + 14
        draw.rounded_rectangle([cx + 132, cy + 16, cx + 132 + bw, cy + 36], radius=6, fill=t_bg, outline=t_fg, width=1)
        draw.text((cx + 139, cy + 19), tag, fill=t_fg, font=f_badge)

        fit_lbl = _fit_text(draw, label, f_item, card_w - 144)
        draw.text((cx + 132, cy + 48), fit_lbl, fill=(255, 255, 255, 255), font=f_item)

    draw.text((26, 282), "СБОРКА ПО РАУНДАМ", fill=(248, 250, 252, 255), font=f_sec)

    stage_widths = [254, 254, 334]
    cur_x = 26
    for s_idx, (stage_title, items_list) in enumerate(build["stages"]):
        sw = stage_widths[s_idx]
        sy = 308
        sh = 184
        draw.rounded_rectangle([cur_x, sy, cur_x + sw, sy + sh], radius=14, fill=(24, 29, 43, 255), outline=(51, 65, 85, 255), width=1)

        draw.rounded_rectangle([cur_x + 12, sy + 10, cur_x + sw - 12, sy + 34], radius=8, fill=(33, 41, 60, 255))
        draw.text((cur_x + 22, sy + 15), stage_title.upper(), fill=(226, 232, 240, 255), font=f_badge)

        n_items = len(items_list)
        slot_w = 74
        gap = 26 if n_items == 2 else 22
        total_row_w = n_items * slot_w + (n_items - 1) * gap
        start_ix = cur_x + (sw - total_row_w) // 2
        iy = sy + 54

        for i_idx, (slug, label) in enumerate(items_list):
            ix = start_ix + i_idx * (slot_w + gap)
            ic = _round_corners(fetched[f"st_{s_idx}_{i_idx}"], 8)
            draw.rounded_rectangle([ix - 2, iy - 2, ix + slot_w + 2, iy + 54 + 2], radius=9, outline=(71, 85, 105, 255), width=1)
            img.paste(ic, (ix, iy), ic)

            lb = draw.textbbox((0, 0), label, font=f_sm)
            lw = lb[2] - lb[0]
            draw.text((ix + (slot_w - lw) // 2, iy + 64), label, fill=(226, 232, 240, 255), font=f_sm)

            if i_idx < n_items - 1:
                ax = ix + slot_w + (gap // 2)
                _draw_arrow(draw, ax, iy + 27, color=accent, length=14)

        cur_x += sw + 13

    draw.rounded_rectangle([26, 504, W - 26, 538], radius=10, fill=(27, 33, 49, 255))
    draw.text((40, 514), build["gadgets"], fill=(203, 213, 225, 255), font=f_sm)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    data = buf.getvalue()
    if all_ok:
        _MEM_CARD_CACHE[cache_id] = data
    return data


async def render_roster_card() -> bytes:
    """Генерирует визуальную сетку всех 25 персонажей (19 открытых + 6 скрытых)."""
    await ensure_cyrillic_fonts()
    cache_id = "roster_all_25"
    if cache_id in _MEM_CARD_CACHE:
        return _MEM_CARD_CACHE[cache_id]

    heroes_list = list(HERO_BUILDS.items())
    timeout = aiohttp.ClientTimeout(total=10)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        tasks = {}
        for key, h in heroes_list:
            slug = h["icon"].rsplit("/", 1)[-1].replace(".png", "")
            tasks[key] = asyncio.create_task(get_dota_icon(session, "heroes", slug, (152, 74), h["name"]))
        raw_fetched = {k: await t for k, t in tasks.items()}

    all_ok = all(ok for _, ok in raw_fetched.values())
    fetched = {k: im for k, (im, _) in raw_fetched.items()}

    W, H = 940, 690
    img = Image.new("RGBA", (W, H), (13, 16, 24, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([10, 10, W - 10, H - 10], radius=20, fill=(20, 24, 36, 255), outline=(245, 158, 11, 255), width=2)

    f_title = _get_font(20, bold=True)
    f_name = _get_font(12, bold=True)
    f_badge = _get_font(10, bold=True)

    draw.text((26, 22), "ВСЕ ПЕРСОНАЖИ «БАЛАГАН БЕЗУМИЯ» (19 ОТКРЫТО • 6 СКРЫТО)", fill=(255, 255, 255, 255), font=f_title)

    cols = 5
    cell_w, cell_h = 168, 110
    gap_x, gap_y = 13, 12
    start_x, start_y = 24, 62

    for idx, (key, h) in enumerate(heroes_list):
        r, c = divmod(idx, cols)
        cx = start_x + c * (cell_w + gap_x)
        cy = start_y + r * (cell_h + gap_y)
        is_avail = h.get("available", True)
        accent, accent_dark = _tier_colors(h["tier"], is_avail)

        draw.rounded_rectangle([cx, cy, cx + cell_w, cy + cell_h], radius=12, fill=(26, 32, 46, 255), outline=accent, width=2 if is_avail else 1)

        ic = fetched[key]
        if not is_avail:
            ic = ImageEnhance.Color(ic).enhance(0.1)
            ic = ImageEnhance.Brightness(ic).enhance(0.55)
        ic = _round_corners(ic, 9)
        img.paste(ic, (cx + 8, cy + 7), ic)

        badge_txt = h["tier"].split("-")[0] if is_avail else "СКОРО"
        bb = draw.textbbox((0, 0), badge_txt, font=f_badge)
        bw = bb[2] - bb[0] + 12
        draw.rounded_rectangle([cx + 12, cy + 11, cx + 12 + bw, cy + 28], radius=5, fill=accent_dark, outline=accent, width=1)
        draw.text((cx + 18, cy + 13), badge_txt, fill=(255, 255, 255, 255), font=f_badge)

        name_txt = h["name"]
        nb = draw.textbbox((0, 0), name_txt, font=f_name)
        nw = nb[2] - nb[0]
        nx = cx + (cell_w - nw) // 2
        ny = cy + 86
        if is_avail:
            draw.text((nx, ny), name_txt, fill=(248, 250, 252, 255), font=f_name)
        else:
            _draw_strikethrough_text(draw, (nx, ny), name_txt, f_name)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    data = buf.getvalue()
    if all_ok:
        _MEM_CARD_CACHE[cache_id] = data
    return data


async def render_relic_card(relic_key: str) -> bytes:
    """Генерирует визуальный рецепт крафта реликвии: [Компонент 1] + [Компонент 2] -> [Реликвия]."""
    await ensure_cyrillic_fonts()
    cache_id = f"relic_{relic_key}"
    if cache_id in _MEM_CARD_CACHE:
        return _MEM_CARD_CACHE[cache_id]

    relic = RELIC_RECIPES[relic_key]
    ingredients = relic["ingredients"]
    res_slug = relic["icon_key"]

    timeout = aiohttp.ClientTimeout(total=8)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        tasks = {
            "res": asyncio.create_task(get_dota_icon(session, "items", res_slug, (124, 90), relic["name"]))
        }
        for idx, (slug, label) in enumerate(ingredients):
            tasks[f"ing_{idx}"] = asyncio.create_task(get_dota_icon(session, "items", slug, (96, 70), label))
        raw_fetched = {k: await t for k, t in tasks.items()}

    all_ok = all(ok for _, ok in raw_fetched.values())
    fetched = {k: im for k, (im, _) in raw_fetched.items()}

    rarity = relic["rarity"]
    if "Миф" in rarity:
        accent, accent_dark = (245, 158, 11), (120, 53, 15)
    elif "Ред" in rarity:
        accent, accent_dark = (192, 132, 252), (88, 28, 135)
    else:
        accent, accent_dark = (56, 189, 248), (12, 74, 110)

    W, H = 880, 350
    img = Image.new("RGBA", (W, H), (13, 16, 24, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([10, 10, W - 10, H - 10], radius=20, fill=(20, 24, 36, 255), outline=accent, width=2)

    f_title = _get_font(22, bold=True)
    f_sub = _get_font(14, bold=True)
    f_lbl = _get_font(12, bold=False)
    f_op = _get_font(26, bold=True)

    draw.text((28, 22), relic["name"].upper(), fill=(255, 255, 255, 255), font=f_title)
    draw.text((28, 54), f"{rarity} • {relic['bonus']}", fill=accent, font=f_sub)

    n_ing = len(ingredients)
    box_w = 148
    op_w = 36
    res_w = 186
    total_w = n_ing * box_w + (n_ing - 1) * op_w + 48 + res_w
    sx = (W - total_w) // 2
    by = 98
    bh = 176

    for idx, (slug, label) in enumerate(ingredients):
        draw.rounded_rectangle([sx, by, sx + box_w, by + bh], radius=14, fill=(27, 33, 49, 255), outline=(71, 85, 105, 255), width=1)
        ic = _round_corners(fetched[f"ing_{idx}"], 10)
        img.paste(ic, (sx + (box_w - 96) // 2, by + 22), ic)

        words = label.split()
        if len(words) >= 2 and len(label) > 13:
            line1 = words[0]
            line2 = " ".join(words[1:])
            b1 = draw.textbbox((0, 0), line1, font=f_lbl)
            b2 = draw.textbbox((0, 0), line2, font=f_lbl)
            draw.text((sx + (box_w - (b1[2] - b1[0])) // 2, by + 108), line1, fill=(226, 232, 240, 255), font=f_lbl)
            draw.text((sx + (box_w - (b2[2] - b2[0])) // 2, by + 128), line2, fill=(226, 232, 240, 255), font=f_lbl)
        else:
            b1 = draw.textbbox((0, 0), label, font=f_lbl)
            draw.text((sx + (box_w - (b1[2] - b1[0])) // 2, by + 116), label, fill=(226, 232, 240, 255), font=f_lbl)

        sx += box_w
        if idx < n_ing - 1:
            draw.text((sx + 10, by + 68), "+", fill=(148, 163, 184, 255), font=f_op)
            sx += op_w

    _draw_arrow(draw, sx + 24, by + 84, color=accent, length=24)
    sx += 48

    draw.rounded_rectangle([sx, by - 6, sx + res_w, by + bh + 6], radius=16, fill=accent_dark, outline=accent, width=3)
    res_ic = _round_corners(fetched["res"], 12)
    img.paste(res_ic, (sx + (res_w - 124) // 2, by + 18), res_ic)

    short_res = relic["name"].split("(")[0].strip()
    rb = draw.textbbox((0, 0), short_res, font=f_sub)
    draw.text((sx + (res_w - (rb[2] - rb[0])) // 2, by + 124), short_res, fill=(255, 255, 255, 255), font=f_sub)

    draw.rounded_rectangle([26, 294, W - 26, 328], radius=10, fill=(27, 33, 49, 255))
    draw.text((40, 304), f"Совет: {relic['tip']}", fill=(226, 232, 240, 255), font=f_lbl)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    data = buf.getvalue()
    if all_ok:
        _MEM_CARD_CACHE[cache_id] = data
    return data


async def render_progress_card(
    player_name: str,
    completed: list[str],
    max_diff: int,
    wins: int,
    matches: int,
    deaths: int,
) -> bytes:
    """Генерирует визуальную сетку прогресса: портреты 19 героев с зелёными рамками + 6 скрытых."""
    await ensure_cyrillic_fonts()
    avail_heroes = [(k, h) for k, h in HERO_BUILDS.items() if h.get("available", True)]
    hidden_heroes = [(k, h) for k, h in HERO_BUILDS.items() if not h.get("available", True)]

    timeout = aiohttp.ClientTimeout(total=10)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        tasks = {}
        for key, h in avail_heroes:
            slug = h["icon"].rsplit("/", 1)[-1].replace(".png", "")
            tasks[key] = asyncio.create_task(get_dota_icon(session, "heroes", slug, (144, 68), h["name"]))
        raw_fetched = {k: await t for k, t in tasks.items()}

    fetched = {k: im for k, (im, _) in raw_fetched.items()}

    W, H = 940, 620
    img = Image.new("RGBA", (W, H), (13, 16, 24, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([10, 10, W - 10, H - 10], radius=20, fill=(20, 24, 36, 255), outline=(34, 197, 94, 255), width=2)

    f_title = _get_font(22, bold=True)
    f_sub = _get_font(14, bold=False)
    f_name = _get_font(12, bold=True)
    f_badge = _get_font(11, bold=True)

    done_set = set(completed)
    total = len(avail_heroes)
    done_cnt = len([1 for _, h in avail_heroes if h["name"] in done_set])
    pct = int((done_cnt / total) * 100) if total else 0
    wr = int((wins / matches) * 100) if matches > 0 else 0
    diff_name = DIFFICULTIES.get(max_diff, "Клоун")

    fit_player = _fit_text(draw, player_name.upper(), f_title, 510)
    draw.text((26, 22), fit_player, fill=(255, 255, 255, 255), font=f_title)
    draw.text(
        (26, 54),
        f"Сложность: {diff_name}  •  WR: {wr}% ({wins}/{matches})  •  Смертей: {deaths}",
        fill=(180, 192, 212, 255),
        font=f_sub,
    )

    bar_x, bar_y, bar_w, bar_h = 560, 28, 350, 38
    draw.rounded_rectangle([bar_x, bar_y, bar_x + bar_w, bar_y + bar_h], radius=10, fill=(30, 41, 59, 255), outline=(71, 85, 105, 255), width=1)
    fill_w = int((done_cnt / total) * (bar_w - 6)) if total else 0
    if fill_w > 0:
        draw.rounded_rectangle([bar_x + 3, bar_y + 3, bar_x + 3 + fill_w, bar_y + bar_h - 3], radius=8, fill=(34, 197, 94, 255))
    p_txt = f"КУРЬЕР «АРЛЕКИН»: {done_cnt}/{total} ({pct}%)"
    pb = draw.textbbox((0, 0), p_txt, font=f_badge)
    draw.text((bar_x + (bar_w - (pb[2] - pb[0])) // 2, bar_y + 12), p_txt, fill=(255, 255, 255, 255), font=f_badge)

    cols = 5
    cell_w, cell_h = 168, 102
    gap_x, gap_y = 13, 10
    start_x, start_y = 24, 92

    for idx, (key, h) in enumerate(avail_heroes):
        r, c = divmod(idx, cols)
        cx = start_x + c * (cell_w + gap_x)
        cy = start_y + r * (cell_h + gap_y)
        is_done = h["name"] in done_set

        border_col = (34, 197, 94, 255) if is_done else (51, 65, 85, 255)
        bg_col = (20, 46, 33, 255) if is_done else (24, 29, 43, 255)
        draw.rounded_rectangle([cx, cy, cx + cell_w, cy + cell_h], radius=11, fill=bg_col, outline=border_col, width=2 if is_done else 1)

        ic = fetched[key]
        if not is_done:
            ic = ImageEnhance.Color(ic).enhance(0.35)
            ic = ImageEnhance.Brightness(ic).enhance(0.6)
        ic = _round_corners(ic, 8)
        img.paste(ic, (cx + 12, cy + 6), ic)

        if is_done:
            draw.rounded_rectangle([cx + cell_w - 34, cy + 8, cx + cell_w - 10, cy + 28], radius=6, fill=(34, 197, 94, 255))
            draw.text((cx + cell_w - 27, cy + 11), "OK", fill=(255, 255, 255, 255), font=f_badge)

        nb = draw.textbbox((0, 0), h["name"], font=f_name)
        nw = nb[2] - nb[0]
        draw.text(
            (cx + (cell_w - nw) // 2, cy + 79),
            h["name"],
            fill=(255, 255, 255, 255) if is_done else (148, 163, 184, 255),
            font=f_name,
        )

    draw.rounded_rectangle([24, 546, W - 24, 594], radius=12, fill=(24, 28, 40, 255), outline=(71, 85, 105, 255), width=1)
    draw.text((38, 562), "Ещё не доступны:", fill=(148, 163, 184, 255), font=f_name)
    hx = 175
    for _, h in hidden_heroes:
        _draw_strikethrough_text(draw, (hx, 562), h["name"], f_name)
        hb = draw.textbbox((0, 0), h["name"], font=f_name)
        hx += (hb[2] - hb[0]) + 22

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


async def render_compare_card(
    my_name: str,
    my_diff: int,
    my_wins: int,
    my_matches: int,
    my_deaths: int,
    my_heroes: list[str],
    fr_name: str,
    fr_diff: int,
    fr_wins: int,
    fr_matches: int,
    fr_deaths: int,
    fr_heroes: list[str],
) -> bytes:
    """Генерирует визуальную карточку сравнения игрока и друга с портретами уникальных героев."""
    await ensure_cyrillic_fonts()
    avail_map = {h["name"]: (k, h) for k, h in HERO_BUILDS.items() if h.get("available", True)}
    my_set = set(my_heroes) & set(avail_map.keys())
    fr_set = set(fr_heroes) & set(avail_map.keys())
    only_me = sorted(my_set - fr_set)[:6]
    only_fr = sorted(fr_set - my_set)[:6]
    both = sorted(my_set & fr_set)[:6]

    needed_names = set(only_me + only_fr + both)
    timeout = aiohttp.ClientTimeout(total=10)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        tasks = {}
        for hname in needed_names:
            key, h = avail_map[hname]
            slug = h["icon"].rsplit("/", 1)[-1].replace(".png", "")
            tasks[hname] = asyncio.create_task(get_dota_icon(session, "heroes", slug, (62, 34), hname))
        raw_fetched = {k: await t for k, t in tasks.items()}

    fetched = {k: im for k, (im, _) in raw_fetched.items()}

    W, H = 920, 520
    img = Image.new("RGBA", (W, H), (13, 16, 24, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([10, 10, W - 10, H - 10], radius=20, fill=(20, 24, 36, 255), outline=(245, 158, 11, 255), width=2)

    f_title = _get_font(22, bold=True)
    f_sec = _get_font(12, bold=True)
    f_sm = _get_font(11, bold=False)
    f_sm_b = _get_font(11, bold=True)

    title_txt = _fit_text(draw, f"{my_name.upper()}   VS   {fr_name.upper()}", f_title, W - 60)
    tb = draw.textbbox((0, 0), title_txt, font=f_title)
    draw.text(((W - (tb[2] - tb[0])) // 2, 22), title_txt, fill=(255, 255, 255, 255), font=f_title)

    total = len(avail_map)
    my_wr = int((my_wins / my_matches) * 100) if my_matches > 0 else 0
    fr_wr = int((fr_wins / fr_matches) * 100) if fr_matches > 0 else 0

    short_me = _fit_text(draw, my_name, f_sm_b, 120)
    short_fr = _fit_text(draw, fr_name, f_sm_b, 120)

    metrics = [
        (
            "МАКС. СЛОЖНОСТЬ",
            short_me,
            DIFFICULTIES.get(my_diff, "Клоун"),
            my_diff > fr_diff,
            short_fr,
            DIFFICULTIES.get(fr_diff, "Клоун"),
            fr_diff > my_diff,
            my_diff / 5.0,
            fr_diff / 5.0,
        ),
        (
            "ВИНРЕЙТ И СМЕРТИ",
            short_me,
            f"{my_wr}% ({my_wins}/{my_matches}) • {my_deaths} см.",
            my_wr > fr_wr,
            short_fr,
            f"{fr_wr}% ({fr_wins}/{fr_matches}) • {fr_deaths} см.",
            fr_wr > my_wr,
            my_wr / 100.0,
            fr_wr / 100.0,
        ),
        (
            "КУРЬЕР («АРЛЕКИН»)",
            short_me,
            f"{len(my_set)}/{total} ({int((len(my_set)/total)*100)}%)",
            len(my_set) > len(fr_set),
            short_fr,
            f"{len(fr_set)}/{total} ({int((len(fr_set)/total)*100)}%)",
            len(fr_set) > len(my_set),
            len(my_set) / total if total else 0,
            len(fr_set) / total if total else 0,
        ),
    ]

    mw = 278
    for idx, (m_title, n1, v1, win1, n2, v2, win2, r1, r2) in enumerate(metrics):
        mx = 26 + idx * (mw + 17)
        my = 64
        draw.rounded_rectangle([mx, my, mx + mw, my + 144], radius=14, fill=(27, 33, 49, 255), outline=(71, 85, 105, 255), width=1)
        draw.text((mx + 14, my + 12), m_title, fill=(245, 158, 11, 255), font=f_sec)

        # Игрок 1
        draw.text((mx + 14, my + 38), n1, fill=(248, 250, 252, 255), font=f_sm_b)
        v1_w = draw.textbbox((0, 0), v1, font=f_sm)[2]
        vx1 = mx + mw - 14 - v1_w - (20 if win1 else 0)
        draw.text((vx1, my + 38), v1, fill=(134, 239, 172, 255) if win1 else (203, 213, 225, 255), font=f_sm)
        if win1:
            _draw_crown(draw, mx + mw - 30, my + 38)

        draw.rounded_rectangle([mx + 14, my + 58, mx + mw - 14, my + 70], radius=5, fill=(15, 23, 42, 255))
        if r1 > 0:
            draw.rounded_rectangle([mx + 14, my + 58, mx + 14 + int((mw - 28) * min(1.0, r1)), my + 70], radius=5, fill=(34, 197, 94, 255))

        # Игрок 2
        draw.text((mx + 14, my + 84), n2, fill=(248, 250, 252, 255), font=f_sm_b)
        v2_w = draw.textbbox((0, 0), v2, font=f_sm)[2]
        vx2 = mx + mw - 14 - v2_w - (20 if win2 else 0)
        draw.text((vx2, my + 84), v2, fill=(125, 211, 252, 255) if win2 else (203, 213, 225, 255), font=f_sm)
        if win2:
            _draw_crown(draw, mx + mw - 30, my + 84)

        draw.rounded_rectangle([mx + 14, my + 104, mx + mw - 14, my + 116], radius=5, fill=(15, 23, 42, 255))
        if r2 > 0:
            draw.rounded_rectangle([mx + 14, my + 104, mx + 14 + int((mw - 28) * min(1.0, r2)), my + 116], radius=5, fill=(56, 189, 248, 255))

    rows_spec = [
        (f"ЕСТЬ У {my_name.upper()}, НЕТ У {fr_name.upper()}", only_me, (34, 197, 94, 255), 224),
        (f"ЕСТЬ У {fr_name.upper()}, НЕТ У {my_name.upper()}", only_fr, (56, 189, 248, 255), 318),
        ("ЗАКРЫТО У ОБОИХ", both, (245, 158, 11, 255), 412),
    ]

    for r_title, h_list, col, ry in rows_spec:
        draw.rounded_rectangle([26, ry, W - 26, ry + 82], radius=12, fill=(24, 29, 43, 255), outline=col, width=1)
        fit_rt = _fit_text(draw, r_title, f_sec, W - 80)
        draw.text((40, ry + 9), fit_rt, fill=col, font=f_sec)
        if not h_list:
            draw.text((40, ry + 42), "Пока пусто", fill=(148, 163, 184, 255), font=f_sm)
        else:
            hx = 40
            for hname in h_list:
                ic = _round_corners(fetched[hname], 6)
                img.paste(ic, (hx, ry + 32), ic)
                draw.text((hx + 68, ry + 41), hname, fill=(241, 245, 249, 255), font=f_sm_b)
                nb = draw.textbbox((0, 0), hname, font=f_sm_b)
                hx += 68 + (nb[2] - nb[0]) + 18

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
