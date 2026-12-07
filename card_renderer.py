import os
import io
import asyncio
import aiohttp
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter

from data import (
    HERO_BUILDS,
    HERO_SOUVENIRS,
    COMMON_SOUVENIRS,
    RELIC_RECIPES,
    DIFFICULTIES,
    ICON_SLUG_ALIASES,
    get_damage_rarity,
)
from online_meta import get_exact_icon_url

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

DIFF_ACCENT_COLORS = {
    1: (148, 163, 184),
    2: (56, 189, 248),
    3: (34, 197, 94),
    4: (192, 132, 252),
    5: (245, 158, 11),
}


def clear_card_cache() -> None:
    """Сбрасывает кэш готовых карточек (например, после обновления онлайн-меты)."""
    _MEM_CARD_CACHE.clear()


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
    font = _get_font(max(9, int(h * 0.36)), bold=True)
    bbox = draw.textbbox((0, 0), abbr, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.text(((w - tw) // 2, (h - th) // 2 - 1), abbr, fill=(240, 244, 255, 255), font=font)
    return img


async def get_dota_icon(
    session: aiohttp.ClientSession,
    kind: str,
    slug: str,
    size: tuple[int, int],
    fallback_label: str = "",
) -> tuple[Image.Image, bool]:
    """
    Скачивает иконку героя или предмета:
      1) Проверяем кэш в памяти и на диске (icon_cache/)
      2) Пробуем точный URL из OpenDota constants (включая Largo / Kez / нейтральные реликвии)
      3) Перебираем все алиасы слага и 3 зеркала CDN Steam/OpenDota
    """
    clean_slug = slug.lower().strip()
    cache_key = f"{kind}_{clean_slug}"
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
        candidate_urls: list[str] = []
        exact_url = get_exact_icon_url(kind, clean_slug)
        if exact_url:
            candidate_urls.append(exact_url)

        alias_key = f"{'hero' if kind == 'heroes' else 'item'}:{clean_slug}"
        slugs_to_try = [clean_slug] + [s for s in ICON_SLUG_ALIASES.get(alias_key, []) if s != clean_slug]
        for s in slugs_to_try:
            for mirror in MIRRORS:
                u = f"{mirror}/{kind}/{s}.png"
                if u not in candidate_urls:
                    candidate_urls.append(u)

        disk_path = os.path.join(CACHE_DIR, f"{cache_key}.png")
        for url in candidate_urls:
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
        return _make_fallback_icon(fallback_label or clean_slug, size), False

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
    half = length // 2
    draw.line([(cx - half, cy), (cx + half - 4, cy)], fill=color, width=3)
    draw.polygon(
        [(cx + half, cy), (cx + half - 6, cy - 5), (cx + half - 6, cy + 5)],
        fill=color,
    )


def _draw_crown(draw: ImageDraw.Draw, x: int, y: int, color=(250, 204, 21, 255)):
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


def _draw_sparkle(draw: ImageDraw.Draw, cx: int, cy: int, r: int, color=(250, 204, 21, 255)):
    """Рисует 4-лучевую звезду-вспышку для редких/уникальных результатов."""
    inner = max(2, r // 3)
    pts = [
        (cx, cy - r),
        (cx + inner, cy - inner),
        (cx + r, cy),
        (cx + inner, cy + inner),
        (cx, cy + r),
        (cx - inner, cy + inner),
        (cx - r, cy),
        (cx - inner, cy - inner),
    ]
    draw.polygon(pts, fill=color)


def _fit_text(draw: ImageDraw.Draw, text: str, font, max_width: int) -> str:
    if draw.textbbox((0, 0), text, font=font)[2] <= max_width:
        return text
    trimmed = text
    while len(trimmed) > 3 and draw.textbbox((0, 0), trimmed + "...", font=font)[2] > max_width:
        trimmed = trimmed[:-1]
    return trimmed + "..."


def _wrap_text(draw: ImageDraw.Draw, text: str, font, max_width: int, max_lines: int = 2) -> list[str]:
    words = text.split()
    if not words:
        return [""]
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        test = f"{cur} {w}"
        if draw.textbbox((0, 0), test, font=font)[2] <= max_width:
            cur = test
        else:
            lines.append(cur)
            cur = w
            if len(lines) == max_lines - 1:
                break
    remaining_idx = sum(len(l.split()) for l in lines)
    tail = " ".join(words[remaining_idx:])
    if tail:
        lines.append(_fit_text(draw, tail, font, max_width))
    return lines[:max_lines]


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


def _wr_color(wr: float | None) -> tuple[int, int, int, int]:
    if wr is None:
        return (148, 163, 184, 255)
    if wr >= 55.0:
        return (74, 222, 128, 255)
    if wr >= 48.0:
        return (250, 204, 21, 255)
    return (248, 113, 113, 255)


def _fmt_item_stats(item_stats: dict, slug: str) -> tuple[str, str, tuple[int, int, int, int]]:
    st = item_stats.get(slug.lower()) if item_stats else None
    if not st:
        return "Пик: —", "WR: —", (148, 163, 184, 255)
    p = st.get("pick_pct")
    w = st.get("win_pct")
    p_str = f"Пик {int(round(p))}%" if p is not None else "Пик —"
    w_str = f"WR {w:.1f}%" if w is not None else "WR —"
    return p_str, w_str, _wr_color(w)


def _fmt_num(val: int) -> str:
    return f"{int(val):,}".replace(",", " ")


# ==============================================================================
# 1. КАРТОЧКА БИЛДА ГЕРОЯ (С ПРОЦЕНТОМ ЧАСТОТЫ И ПОБЕД НА КАЖДОМ ПРЕДМЕТЕ)
# ==============================================================================
async def render_build_card(hero_key: str, mode: str = "meta_build", live_meta: dict | None = None) -> bytes:
    await ensure_cyrillic_fonts()
    hero = HERO_BUILDS[hero_key]
    build = hero[mode]
    is_avail = hero.get("available", True)
    hero_slug = hero.get("dota_slug") or hero["icon"].rsplit("/", 1)[-1].replace(".png", "")

    item_stats = (live_meta or {}).get("item_stats") or {}
    hero_wr_str = (live_meta or {}).get("hero_winrate") or hero["winrate"]
    source_label = (live_meta or {}).get("source_label") or "Онлайн: OpenDota API"

    tasks_map: dict[str, asyncio.Task] = {}
    timeout = aiohttp.ClientTimeout(total=8)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        tasks_map["hero"] = asyncio.create_task(
            get_dota_icon(session, "heroes", hero_slug, (156, 88), hero["name"])
        )
        for idx, (slug, label, _) in enumerate(hero["priority"]):
            tasks_map[f"prio_{idx}"] = asyncio.create_task(
                get_dota_icon(session, "items", slug, (96, 70), label)
            )
        for s_idx, (_, items_list) in enumerate(build["stages"]):
            for i_idx, (slug, label) in enumerate(items_list):
                tasks_map[f"st_{s_idx}_{i_idx}"] = asyncio.create_task(
                    get_dota_icon(session, "items", slug, (74, 54), label)
                )

        raw_fetched = {k: await t for k, t in tasks_map.items()}

    fetched = {k: im for k, (im, _) in raw_fetched.items()}

    W, H = 940, 620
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
    f_sm = _get_font(11, bold=False)
    f_sm_b = _get_font(11, bold=True)
    f_xs = _get_font(10, bold=True)
    f_badge = _get_font(11, bold=True)

    if is_avail:
        draw.text((204, 22), hero["name"].upper(), fill=(255, 255, 255, 255), font=f_title)
    else:
        _draw_strikethrough_text(draw, (204, 22), f"{hero['name'].upper()} (ГЛАВА 2)", f_title)

    tier_txt = f"{hero['tier']} • WR {hero_wr_str}" if is_avail else "ГЛАВА 2 • ЕЩЁ НЕ ДОСТУПЕН"
    tb = draw.textbbox((0, 0), tier_txt, font=f_badge)
    tw = tb[2] - tb[0] + 18
    draw.rounded_rectangle([204, 58, 204 + tw, 80], radius=8, fill=accent_dark, outline=accent, width=1)
    draw.text((213, 62), tier_txt, fill=(255, 255, 255, 255), font=f_badge)

    if is_avail:
        unlock_txt = "БЕСПЛАТНЫЙ" if hero.get("unlock") == "free" else "100 ШЕСТЕРЁНОК"
        u_col = (34, 197, 94) if hero.get("unlock") == "free" else (245, 158, 11)
        ub = draw.textbbox((0, 0), unlock_txt, font=f_xs)
        uw = ub[2] - ub[0] + 14
        ux = 204 + tw + 8
        draw.rounded_rectangle([ux, 59, ux + uw, 79], radius=7, fill=(25, 32, 46, 255), outline=u_col, width=1)
        draw.text((ux + 7, 63), unlock_txt, fill=u_col, font=f_xs)
        draw.text((ux + uw + 10, 61), hero["role"], fill=(180, 192, 212, 255), font=f_sub)
    else:
        draw.text((204 + tw + 10, 61), hero["role"], fill=(180, 192, 212, 255), font=f_sub)

    mode_label = f"[МЕТА] {build['title']}" if mode == "meta_build" else f"[СЕЙВ] {build['title']}"
    mode_col = (245, 158, 11) if mode == "meta_build" else (56, 189, 248)
    draw.text((204, 90), mode_label, fill=mode_col, font=f_sub)

    draw.text((26, 134), "КЛЮЧЕВЫЕ СЛОТЫ (ЧАСТОТА ИСПОЛЬЗОВАНИЯ И ПОБЕДЫ)", fill=(248, 250, 252, 255), font=f_sec)

    card_w = 285
    for idx, (slug, label, tag) in enumerate(hero["priority"]):
        cx = 26 + idx * (card_w + 16)
        cy = 158
        t_fg, t_bg = _tag_colors(tag)
        draw.rounded_rectangle([cx, cy, cx + card_w, cy + 112], radius=14, fill=(27, 33, 49, 255), outline=t_fg, width=2)

        ic = _round_corners(fetched[f"prio_{idx}"], 10)
        draw.rounded_rectangle([cx + 12, cy + 18, cx + 112, cy + 92], radius=11, outline=t_fg, width=2)
        img.paste(ic, (cx + 14, cy + 20), ic)

        bb = draw.textbbox((0, 0), tag, font=f_xs)
        bw = bb[2] - bb[0] + 12
        draw.rounded_rectangle([cx + 124, cy + 14, cx + 124 + bw, cy + 32], radius=6, fill=t_bg, outline=t_fg, width=1)
        draw.text((cx + 130, cy + 17), tag, fill=t_fg, font=f_xs)

        fit_lbl = _fit_text(draw, label, f_item, card_w - 134)
        draw.text((cx + 124, cy + 40), fit_lbl, fill=(255, 255, 255, 255), font=f_item)

        p_str, w_str, w_col = _fmt_item_stats(item_stats, slug)
        draw.rounded_rectangle([cx + 124, cy + 66, cx + card_w - 10, cy + 100], radius=8, fill=(18, 22, 33, 255))
        draw.text((cx + 132, cy + 70), p_str, fill=(125, 211, 252, 255), font=f_xs)
        draw.text((cx + 132, cy + 84), w_str, fill=w_col, font=f_xs)

    draw.text((26, 286), "СБОРКА ПО РАУНДАМ (ПИКРЕЙТ / ВИНРЕЙТ ПРЕДМЕТА)", fill=(248, 250, 252, 255), font=f_sec)

    stage_widths = [258, 258, 344]
    cur_x = 26
    for s_idx, (stage_title, items_list) in enumerate(build["stages"]):
        sw = stage_widths[s_idx]
        sy = 310
        sh = 224
        draw.rounded_rectangle([cur_x, sy, cur_x + sw, sy + sh], radius=14, fill=(24, 29, 43, 255), outline=(51, 65, 85, 255), width=1)

        draw.rounded_rectangle([cur_x + 12, sy + 10, cur_x + sw - 12, sy + 34], radius=8, fill=(33, 41, 60, 255))
        draw.text((cur_x + 22, sy + 15), stage_title.upper(), fill=(226, 232, 240, 255), font=f_badge)

        n_items = len(items_list)
        slot_w = 74
        gap = 30 if n_items == 2 else 26
        total_row_w = n_items * slot_w + (n_items - 1) * gap
        start_ix = cur_x + (sw - total_row_w) // 2
        iy = sy + 52

        for i_idx, (slug, label) in enumerate(items_list):
            ix = start_ix + i_idx * (slot_w + gap)
            ic = _round_corners(fetched[f"st_{s_idx}_{i_idx}"], 8)
            draw.rounded_rectangle([ix - 2, iy - 2, ix + slot_w + 2, iy + 54 + 2], radius=9, outline=(71, 85, 105, 255), width=1)
            img.paste(ic, (ix, iy), ic)

            fit_n = _fit_text(draw, label, f_sm_b, slot_w + 18)
            lb = draw.textbbox((0, 0), fit_n, font=f_sm_b)
            lw = lb[2] - lb[0]
            draw.text((ix + (slot_w - lw) // 2, iy + 62), fit_n, fill=(241, 245, 249, 255), font=f_sm_b)

            p_str, w_str, w_col = _fmt_item_stats(item_stats, slug)
            draw.rounded_rectangle([ix - 6, iy + 82, ix + slot_w + 6, iy + 120], radius=7, fill=(16, 20, 30, 255), outline=(45, 55, 72, 255), width=1)
            pb = draw.textbbox((0, 0), p_str, font=f_xs)
            draw.text((ix + (slot_w - (pb[2] - pb[0])) // 2, iy + 86), p_str, fill=(125, 211, 252, 255), font=f_xs)
            wb = draw.textbbox((0, 0), w_str, font=f_xs)
            draw.text((ix + (slot_w - (wb[2] - wb[0])) // 2, iy + 102), w_str, fill=w_col, font=f_xs)

            if i_idx < n_items - 1:
                ax = ix + slot_w + (gap // 2)
                _draw_arrow(draw, ax, iy + 27, color=accent, length=14)

        cur_x += sw + 14

    draw.rounded_rectangle([26, 548, W - 26, 594], radius=10, fill=(27, 33, 49, 255))
    draw.text((40, 556), _fit_text(draw, build["gadgets"], f_sm, W - 80), fill=(226, 232, 240, 255), font=f_sm)
    draw.text((40, 574), f"База данных: {source_label}", fill=(148, 163, 184, 255), font=f_xs)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


# ==============================================================================
# 1.5. КАРТОЧКА ПЕРСОНАЛЬНОГО ТИР-ЛИСТА СУВЕНИРОВ (S / A / B + ОБЩИЙ ПУЛ)
# ==============================================================================
async def render_souvenirs_card(hero_key: str) -> bytes:
    """Генерирует визуальную карточку тир-листа сувениров (S / A / B + общий пул) для выбранного героя."""
    await ensure_cyrillic_fonts()
    cache_id = f"souvenirs_{hero_key}"
    if cache_id in _MEM_CARD_CACHE:
        return _MEM_CARD_CACHE[cache_id]

    hero = HERO_BUILDS[hero_key]
    souv = HERO_SOUVENIRS[hero_key]
    is_avail = hero.get("available", True)
    hero_slug = hero.get("dota_slug") or hero_key

    timeout = aiohttp.ClientTimeout(total=8)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        hero_img, ok = await get_dota_icon(session, "heroes", hero_slug, (156, 88), hero["name"])

    W, H = 960, 660
    accent, accent_dark = _tier_colors(hero["tier"], is_avail)
    img = Image.new("RGBA", (W, H), (13, 16, 24, 255))
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle([10, 10, W - 10, H - 10], radius=20, fill=(20, 24, 36, 255), outline=accent, width=2)

    # Шапка героя
    h_ic = hero_img
    if not is_avail:
        h_ic = ImageEnhance.Color(h_ic).enhance(0.15)
        h_ic = ImageEnhance.Brightness(h_ic).enhance(0.75)
    h_ic = _round_corners(h_ic, 12)
    draw.rounded_rectangle([24, 24, 186, 118], radius=14, fill=(10, 12, 18, 255), outline=accent, width=2)
    img.paste(h_ic, (27, 27), h_ic)

    f_title = _get_font(24, bold=True)
    f_sub = _get_font(13, bold=False)
    f_sec = _get_font(12, bold=True)
    f_card_t = _get_font(14, bold=True)
    f_card_s = _get_font(11, bold=False)
    f_badge = _get_font(11, bold=True)
    f_tier_lbl = _get_font(22, bold=True)
    f_xs = _get_font(10, bold=True)

    title_str = f"{hero['name'].upper()} — ТИР-ЛИСТ СУВЕНИРОВ"
    if is_avail:
        draw.text((204, 22), _fit_text(draw, title_str, f_title, W - 235), fill=(255, 255, 255, 255), font=f_title)
    else:
        _draw_strikethrough_text(draw, (204, 22), f"{hero['name'].upper()} (ГЛАВА 2 — СУВЕНИРЫ)", f_title)

    # Бейдж силы / проходимости
    delta_txt = souv.get("pass_delta", "")
    db = draw.textbbox((0, 0), delta_txt, font=f_badge)
    dw = db[2] - db[0] + 18
    draw.rounded_rectangle([204, 56, 204 + dw, 78], radius=8, fill=accent_dark, outline=accent, width=1)
    draw.text((213, 60), delta_txt, fill=(255, 255, 255, 255), font=f_badge)

    draw.text(
        (204, 88),
        _fit_text(draw, f"Топ-билд: {souv['best_build']}", f_sub, W - 235),
        fill=(245, 158, 11) if is_avail else (148, 163, 184),
        font=f_sub,
    )

    if is_avail:
        # 3 полосы тир-листа: S, A, B
        tier_rows = [
            ("S", "МАСТХЭВ / СТАРТ", souv["s_tier"], (245, 158, 11), (66, 32, 6), 134, 114),
            ("A", "2-Й СЛОТ / АЛЬТ", souv["a_tier"], (56, 189, 248), (12, 46, 70), 258, 134),
            ("B", "СИТУАТИВНЫЕ", souv["b_tier"], (167, 139, 250), (46, 24, 82), 402, 102),
        ]

        for t_code, t_sub, items_list, t_col, t_bg, ry, rh in tier_rows:
            # Левая плашка тира (S / A / B)
            draw.rounded_rectangle([24, ry, 108, ry + rh], radius=14, fill=t_bg, outline=t_col, width=2)
            tb = draw.textbbox((0, 0), t_code, font=f_tier_lbl)
            draw.text((24 + (84 - (tb[2] - tb[0])) // 2, ry + rh // 2 - 22), t_code, fill=t_col, font=f_tier_lbl)
            sb = draw.textbbox((0, 0), t_sub.split("/")[0].strip(), font=f_xs)
            draw.text((24 + (84 - (sb[2] - sb[0])) // 2, ry + rh // 2 + 10), t_sub.split("/")[0].strip(), fill=(226, 232, 240, 255), font=f_xs)

            # Правый контейнер карточек сувениров
            draw.rounded_rectangle([118, ry, W - 24, ry + rh], radius=14, fill=(24, 29, 43, 255), outline=(51, 65, 85, 255), width=1)

            n = len(items_list)
            if n == 0:
                draw.text((136, ry + rh // 2 - 8), "Нет данных", fill=(148, 163, 184, 255), font=f_sub)
                continue

            pad = 10
            area_x = 118 + pad
            area_w = (W - 24 - pad) - area_x

            # Если в A-Tier 4 элемента — раскладываем в 2×2 сетку, иначе в 1 строку
            if n >= 4:
                cols = 2
                rows_cnt = (n + 1) // 2
                gap_x, gap_y = 10, 8
                cw = (area_w - gap_x) // cols
                ch = (rh - 2 * pad - gap_y * (rows_cnt - 1)) // rows_cnt
                for idx, (sname, snote) in enumerate(items_list[:4]):
                    r_i, c_i = divmod(idx, cols)
                    cx = area_x + c_i * (cw + gap_x)
                    cy = ry + pad + r_i * (ch + gap_y)
                    draw.rounded_rectangle([cx, cy, cx + cw, cy + ch], radius=10, fill=(30, 37, 54, 255), outline=t_col, width=1)
                    draw.text((cx + 12, cy + 7), _fit_text(draw, sname, f_card_t, cw - 24), fill=(255, 255, 255, 255), font=f_card_t)
                    draw.text((cx + 12, cy + 28), _fit_text(draw, snote, f_card_s, cw - 24), fill=(190, 204, 224, 255), font=f_card_s)
            else:
                gap_x = 10
                cw = (area_w - gap_x * (n - 1)) // n
                ch = rh - 2 * pad
                for idx, (sname, snote) in enumerate(items_list):
                    cx = area_x + idx * (cw + gap_x)
                    cy = ry + pad
                    draw.rounded_rectangle([cx, cy, cx + cw, cy + ch], radius=11, fill=(30, 37, 54, 255), outline=t_col, width=2 if t_code == "S" else 1)
                    draw.text((cx + 14, cy + 10), _fit_text(draw, sname, f_card_t, cw - 28), fill=(254, 240, 138, 255) if t_code == "S" else (255, 255, 255, 255), font=f_card_t)
                    lines = _wrap_text(draw, snote, f_card_s, cw - 28, max_lines=3 if ch >= 86 else 2)
                    ly = cy + 34
                    for ln in lines:
                        draw.text((cx + 14, ly), ln, fill=(203, 213, 225, 255), font=f_card_s)
                        ly += 16
    else:
        # Заглушка для 9 героев 2-й главы (без выдуманных сувениров!)
        draw.rounded_rectangle([24, 146, W - 24, 492], radius=16, fill=(24, 29, 43, 255), outline=(71, 85, 105, 255), width=2)
        m1 = "ГЕРОЙ ОТКРОЕТСЯ В ГЛАВЕ 2 («РИТУАЛ ПРИЗЫВА»)"
        m2 = "Персональные сувениры и статистика побед появятся сразу после открытия героя в игре."
        m3 = "Ниже показаны подходящие сувениры общего пула из лавки (3600–5200g):"
        b1 = draw.textbbox((0, 0), m1, font=f_title)
        b2 = draw.textbbox((0, 0), m2, font=f_sub)
        b3 = draw.textbbox((0, 0), m3, font=f_sub)
        draw.text(((W - (b1[2] - b1[0])) // 2, 250), m1, fill=(245, 158, 11, 255), font=f_title)
        draw.text(((W - (b2[2] - b2[0])) // 2, 298), m2, fill=(203, 213, 225, 255), font=f_sub)
        draw.text(((W - (b3[2] - b3[0])) // 2, 330), m3, fill=(148, 163, 184, 255), font=f_sub)

    # Нижняя панель: топ-3 сувенира общего пула из лавки (с точной ценой и эффектом)
    pool_y = 516
    draw.rounded_rectangle([24, pool_y, W - 24, 636], radius=14, fill=(24, 30, 44, 255), outline=(71, 85, 105, 255), width=1)
    draw.text((38, pool_y + 10), "ЛУЧШИЙ ОБЩИЙ ПУЛ В ЛАВКЕ (ЕСЛИ НЕ ЗАШЁЛ СВОЙ 2-Й СУВЕНИР)", fill=(245, 158, 11, 255), font=f_sec)

    pool_keys = [k for k in souv.get("pool_tags", []) if k in COMMON_SOUVENIRS][:3]
    if pool_keys:
        p_gap = 12
        pw = ((W - 48) - 24 - p_gap * (len(pool_keys) - 1)) // len(pool_keys)
        for idx, pname in enumerate(pool_keys):
            pinfo = COMMON_SOUVENIRS[pname]
            px = 36 + idx * (pw + p_gap)
            py = pool_y + 32
            draw.rounded_rectangle([px, py, px + pw, pool_y + 108], radius=10, fill=(17, 22, 34, 255), outline=(56, 70, 94, 255), width=1)
            cost_str = f"{pinfo['cost']}g"
            cb = draw.textbbox((0, 0), cost_str, font=f_xs)
            cw_cost = cb[2] - cb[0]
            draw.text((px + 10, py + 8), _fit_text(draw, pname, f_card_t, pw - cw_cost - 26), fill=(125, 211, 252, 255), font=f_card_t)
            draw.text((px + pw - cw_cost - 10, py + 10), cost_str, fill=(250, 204, 21, 255), font=f_xs)
            eff_lines = _wrap_text(draw, pinfo["effect"], f_card_s, pw - 20, max_lines=2)
            ey = py + 32
            for ln in eff_lines:
                draw.text((px + 10, ey), ln, fill=(203, 213, 225, 255), font=f_card_s)
                ey += 16

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    data = buf.getvalue()
    if ok:
        _MEM_CARD_CACHE[cache_id] = data
    return data


# ==============================================================================
# 2. СЕТКА ВСЕХ 29 ПЕРСОНАЖЕЙ (20 ОТКРЫТО + 9 ИЗ 2-Й ГЛАВЫ)
# ==============================================================================
async def render_roster_card() -> bytes:
    await ensure_cyrillic_fonts()
    cache_id = "roster_all_29"
    if cache_id in _MEM_CARD_CACHE:
        return _MEM_CARD_CACHE[cache_id]

    heroes_list = list(HERO_BUILDS.items())
    timeout = aiohttp.ClientTimeout(total=10)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        tasks = {}
        for key, h in heroes_list:
            slug = h.get("dota_slug") or key
            tasks[key] = asyncio.create_task(get_dota_icon(session, "heroes", slug, (148, 72), h["name"]))
        raw_fetched = {k: await t for k, t in tasks.items()}

    all_ok = all(ok for _, ok in raw_fetched.values())
    fetched = {k: im for k, (im, _) in raw_fetched.items()}

    W, H = 1080, 700
    img = Image.new("RGBA", (W, H), (13, 16, 24, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([10, 10, W - 10, H - 10], radius=20, fill=(20, 24, 36, 255), outline=(245, 158, 11, 255), width=2)

    f_title = _get_font(20, bold=True)
    f_name = _get_font(11, bold=True)
    f_badge = _get_font(10, bold=True)

    draw.text(
        (26, 22),
        "ВСЕ 29 ПЕРСОНАЖЕЙ «БАЛАГАН БЕЗУМИЯ» (8 FREE • 12 ЗА COGS • 9 ГЛАВА 2)",
        fill=(255, 255, 255, 255),
        font=f_title,
    )

    cols = 6
    cell_w, cell_h = 162, 108
    gap_x, gap_y = 12, 12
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
            ic = ImageEnhance.Brightness(ic).enhance(0.5)
        ic = _round_corners(ic, 9)
        img.paste(ic, (cx + 7, cy + 7), ic)

        if is_avail:
            badge_txt = "FREE" if h.get("unlock") == "free" else h["tier"].split("-")[0]
            b_bg = (20, 83, 45) if h.get("unlock") == "free" else accent_dark
            b_out = (34, 197, 94) if h.get("unlock") == "free" else accent
        else:
            badge_txt = "ГЛАВА 2"
            b_bg = (51, 65, 85)
            b_out = (148, 163, 184)

        bb = draw.textbbox((0, 0), badge_txt, font=f_badge)
        bw = bb[2] - bb[0] + 10
        draw.rounded_rectangle([cx + 11, cy + 11, cx + 11 + bw, cy + 27], radius=5, fill=b_bg, outline=b_out, width=1)
        draw.text((cx + 16, cy + 13), badge_txt, fill=(255, 255, 255, 255), font=f_badge)

        name_txt = _fit_text(draw, h["name"], f_name, cell_w - 12)
        nb = draw.textbbox((0, 0), name_txt, font=f_name)
        nw = nb[2] - nb[0]
        nx = cx + (cell_w - nw) // 2
        ny = cy + 85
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


# ==============================================================================
# 3. ОБЩИЙ ВИЗУАЛЬНЫЙ СПИСОК ВСЕХ 21 РЕЛИКВИЙ (ПОКАЗЫВАЕТСЯ ПРИ ОТКРЫТИИ КРАФТА)
# ==============================================================================
async def render_all_relics_card() -> bytes:
    await ensure_cyrillic_fonts()
    cache_id = "all_relics_21"
    if cache_id in _MEM_CARD_CACHE:
        return _MEM_CARD_CACHE[cache_id]

    relics = list(RELIC_RECIPES.items())
    timeout = aiohttp.ClientTimeout(total=12)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        tasks = {
            "recipe": asyncio.create_task(get_dota_icon(session, "items", "recipe", (42, 32), "REC"))
        }
        for key, r in relics:
            tasks[f"res_{key}"] = asyncio.create_task(get_dota_icon(session, "items", r["icon_key"], (48, 36), r["name"]))
            for idx, (slug, lbl) in enumerate(r["ingredients"]):
                tkey = f"ing_{slug}"
                if tkey not in tasks:
                    tasks[tkey] = asyncio.create_task(get_dota_icon(session, "items", slug, (42, 32), lbl))
        raw_fetched = {k: await t for k, t in tasks.items()}

    all_ok = all(ok for _, ok in raw_fetched.values())
    fetched = {k: im for k, (im, _) in raw_fetched.items()}

    W, H = 1160, 740
    img = Image.new("RGBA", (W, H), (13, 16, 24, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([10, 10, W - 10, H - 10], radius=20, fill=(20, 24, 36, 255), outline=(192, 132, 252, 255), width=2)

    f_title = _get_font(22, bold=True)
    f_name = _get_font(13, bold=True)
    f_num = _get_font(12, bold=True)
    f_op = _get_font(16, bold=True)
    f_gold = _get_font(12, bold=True)
    f_foot = _get_font(12, bold=False)

    draw.text((28, 22), "ВСЕ 21 РЕЦЕПТ РЕЛИКВИЙ «БАЛАГАН БЕЗУМИЯ»", fill=(255, 255, 255, 255), font=f_title)
    draw.text((28, 50), "Выбери конкретную реликвию в меню ниже для детальной карточки с названиями компонентов", fill=(180, 192, 212, 255), font=f_foot)

    col_w = 548
    row_h = 52
    start_y = 78

    for idx, (key, r) in enumerate(relics):
        col = 0 if idx < 11 else 1
        row = idx if idx < 11 else idx - 11
        rx = 24 + col * (col_w + 16)
        ry = start_y + row * (row_h + 4)

        rarity = r["rarity"]
        if "Топ" in rarity:
            r_col = (245, 158, 11)
        elif "Ред" in rarity:
            r_col = (192, 132, 252)
        else:
            r_col = (56, 189, 248)

        draw.rounded_rectangle([rx, ry, rx + col_w, ry + row_h], radius=10, fill=(26, 31, 46, 255), outline=(48, 58, 82, 255), width=1)

        draw.text((rx + 10, ry + 18), f"{r['num']:02d}", fill=(148, 163, 184, 255), font=f_num)

        res_ic = _round_corners(fetched[f"res_{key}"], 6)
        draw.rounded_rectangle([rx + 34, ry + 7, rx + 84, ry + 45], radius=7, outline=r_col, width=2)
        img.paste(res_ic, (rx + 35, ry + 8), res_ic)

        fit_nm = _fit_text(draw, r["name"], f_name, 160)
        draw.text((rx + 94, ry + 17), fit_nm, fill=(248, 250, 252, 255), font=f_name)

        eq_x = rx + 260
        draw.text((eq_x, ry + 15), "=", fill=(148, 163, 184, 255), font=f_op)

        ix = eq_x + 22
        for i_idx, (slug, _) in enumerate(r["ingredients"]):
            ing_ic = _round_corners(fetched[f"ing_{slug}"], 5)
            draw.rounded_rectangle([ix - 1, ry + 9, ix + 43, ry + 43], radius=6, outline=(71, 85, 105, 255), width=1)
            img.paste(ing_ic, (ix, ry + 10), ing_ic)
            ix += 46
            if i_idx < len(r["ingredients"]) - 1 or r.get("recipe_cost", 0) > 0:
                draw.text((ix, ry + 15), "+", fill=(148, 163, 184, 255), font=f_op)
                ix += 16

        cost = r.get("recipe_cost", 0)
        if cost > 0:
            rec_ic = _round_corners(fetched["recipe"], 5)
            draw.rounded_rectangle([ix - 1, ry + 9, ix + 43, ry + 43], radius=6, outline=(245, 158, 11, 255), width=1)
            img.paste(rec_ic, (ix, ry + 10), rec_ic)
            draw.text((ix + 48, ry + 18), f"{cost}", fill=(250, 204, 21, 255), font=f_gold)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    data = buf.getvalue()
    if all_ok:
        _MEM_CARD_CACHE[cache_id] = data
    return data


# ==============================================================================
# 4. ДЕТАЛЬНАЯ КАРТОЧКА ВЫБРАННОЙ РЕЛИКВИИ
# ==============================================================================
async def render_relic_card(relic_key: str) -> bytes:
    await ensure_cyrillic_fonts()
    cache_id = f"relic_{relic_key}"
    if cache_id in _MEM_CARD_CACHE:
        return _MEM_CARD_CACHE[cache_id]

    relic = RELIC_RECIPES[relic_key]
    ingredients = list(relic["ingredients"])
    cost = relic.get("recipe_cost", 0)
    res_slug = relic["icon_key"]

    timeout = aiohttp.ClientTimeout(total=8)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        tasks = {
            "res": asyncio.create_task(get_dota_icon(session, "items", res_slug, (124, 90), relic["name"]))
        }
        for idx, (slug, label) in enumerate(ingredients):
            tasks[f"ing_{idx}"] = asyncio.create_task(get_dota_icon(session, "items", slug, (86, 64), label))
        if cost > 0:
            tasks["recipe"] = asyncio.create_task(get_dota_icon(session, "items", "recipe", (86, 64), "Свиток"))
        raw_fetched = {k: await t for k, t in tasks.items()}

    all_ok = all(ok for _, ok in raw_fetched.values())
    fetched = {k: im for k, (im, _) in raw_fetched.items()}

    rarity = relic["rarity"]
    if "Топ" in rarity:
        accent, accent_dark = (245, 158, 11), (120, 53, 15)
    elif "Ред" in rarity:
        accent, accent_dark = (192, 132, 252), (88, 28, 135)
    else:
        accent, accent_dark = (56, 189, 248), (12, 74, 110)

    W, H = 940, 360
    img = Image.new("RGBA", (W, H), (13, 16, 24, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([10, 10, W - 10, H - 10], radius=20, fill=(20, 24, 36, 255), outline=accent, width=2)

    f_title = _get_font(22, bold=True)
    f_sub = _get_font(14, bold=True)
    f_lbl = _get_font(11, bold=False)
    f_gold = _get_font(13, bold=True)
    f_op = _get_font(24, bold=True)

    draw.text((28, 22), f"#{relic['num']} {relic['name'].upper()}", fill=(255, 255, 255, 255), font=f_title)
    draw.text((28, 54), f"{rarity} • {relic['bonus']}", fill=accent, font=f_sub)

    slots = [(f"ing_{idx}", lbl, False) for idx, (_, lbl) in enumerate(ingredients)]
    if cost > 0:
        slots.append(("recipe", f"Свиток ({cost}g)", True))

    n_slots = len(slots)
    box_w = 132 if n_slots <= 3 else 124
    op_w = 26
    res_w = 186
    total_w = n_slots * box_w + (n_slots - 1) * op_w + 46 + res_w
    sx = (W - total_w) // 2
    by = 100
    bh = 174

    for idx, (fkey, label, is_rec) in enumerate(slots):
        out_c = (245, 158, 11, 255) if is_rec else (71, 85, 105, 255)
        draw.rounded_rectangle([sx, by, sx + box_w, by + bh], radius=14, fill=(27, 33, 49, 255), outline=out_c, width=1)
        ic = _round_corners(fetched[fkey], 10)
        img.paste(ic, (sx + (box_w - 86) // 2, by + 22), ic)

        words = label.split()
        if len(words) >= 2 and len(label) > 13:
            mid = len(words) // 2
            line1 = " ".join(words[:mid])
            line2 = " ".join(words[mid:])
            b1 = draw.textbbox((0, 0), line1, font=f_lbl)
            b2 = draw.textbbox((0, 0), line2, font=f_lbl)
            draw.text((sx + (box_w - (b1[2] - b1[0])) // 2, by + 106), line1, fill=(250, 204, 21, 255) if is_rec else (226, 232, 240, 255), font=f_lbl)
            draw.text((sx + (box_w - (b2[2] - b2[0])) // 2, by + 124), line2, fill=(250, 204, 21, 255) if is_rec else (226, 232, 240, 255), font=f_lbl)
        else:
            b1 = draw.textbbox((0, 0), label, font=f_gold if is_rec else f_lbl)
            draw.text((sx + (box_w - (b1[2] - b1[0])) // 2, by + 112), label, fill=(250, 204, 21, 255) if is_rec else (226, 232, 240, 255), font=f_gold if is_rec else f_lbl)

        sx += box_w
        if idx < n_slots - 1:
            draw.text((sx + 6, by + 68), "+", fill=(148, 163, 184, 255), font=f_op)
            sx += op_w

    _draw_arrow(draw, sx + 23, by + 84, color=accent, length=24)
    sx += 46

    draw.rounded_rectangle([sx, by - 6, sx + res_w, by + bh + 6], radius=16, fill=accent_dark, outline=accent, width=3)
    res_ic = _round_corners(fetched["res"], 12)
    img.paste(res_ic, (sx + (res_w - 124) // 2, by + 18), res_ic)

    fit_res = _fit_text(draw, relic["name"], f_sub, res_w - 16)
    rb = draw.textbbox((0, 0), fit_res, font=f_sub)
    draw.text((sx + (res_w - (rb[2] - rb[0])) // 2, by + 124), fit_res, fill=(255, 255, 255, 255), font=f_sub)

    draw.rounded_rectangle([26, 300, W - 26, 336], radius=10, fill=(27, 33, 49, 255))
    draw.text((40, 310), f"Совет: {relic['tip']}", fill=(226, 232, 240, 255), font=f_lbl)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    data = buf.getvalue()
    if all_ok:
        _MEM_CARD_CACHE[cache_id] = data
    return data


# ==============================================================================
# 5. КАРТОЧКА ПРОГРЕССА (С УЧЁТОМ ВЫБРАННОЙ СЛОЖНОСТИ 1–5)
# ==============================================================================
async def render_progress_card(
    player_name: str,
    completed: list[str],
    max_diff: int,
    wins: int,
    matches: int,
    deaths: int,
    view_diff: int | None = None,
) -> bytes:
    await ensure_cyrillic_fonts()
    avail_heroes = [(k, h) for k, h in HERO_BUILDS.items() if h.get("available", True)]
    hidden_heroes = [(k, h) for k, h in HERO_BUILDS.items() if not h.get("available", True)]

    active_diff = max(1, min(5, int(view_diff if view_diff is not None else (max_diff or 1))))
    accent = DIFF_ACCENT_COLORS.get(active_diff, (34, 197, 94))

    timeout = aiohttp.ClientTimeout(total=10)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        tasks = {}
        for key, h in avail_heroes:
            slug = h.get("dota_slug") or key
            tasks[key] = asyncio.create_task(get_dota_icon(session, "heroes", slug, (144, 68), h["name"]))
        raw_fetched = {k: await t for k, t in tasks.items()}

    fetched = {k: im for k, (im, _) in raw_fetched.items()}

    W, H = 940, 646
    img = Image.new("RGBA", (W, H), (13, 16, 24, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([10, 10, W - 10, H - 10], radius=20, fill=(20, 24, 36, 255), outline=accent, width=2)

    f_title = _get_font(22, bold=True)
    f_sub = _get_font(14, bold=False)
    f_name = _get_font(11, bold=True)
    f_badge = _get_font(11, bold=True)

    done_set = set(completed)
    total = len(avail_heroes)
    done_cnt = len([1 for _, h in avail_heroes if h["name"] in done_set])
    pct = int((done_cnt / total) * 100) if total else 0
    wr = int((wins / matches) * 100) if matches > 0 else 0
    max_diff_name = DIFFICULTIES.get(max_diff, "Клоун")
    active_diff_name = DIFFICULTIES.get(active_diff, "Клоун")

    fit_player = _fit_text(draw, player_name.upper(), f_title, 490)
    draw.text((26, 22), fit_player, fill=(255, 255, 255, 255), font=f_title)
    draw.text(
        (26, 54),
        f"Макс.: {max_diff_name}  •  WR: {wr}% ({wins}/{matches})  •  Смертей: {deaths}",
        fill=(180, 192, 212, 255),
        font=f_sub,
    )

    bar_x, bar_y, bar_w, bar_h = 530, 28, 380, 38
    draw.rounded_rectangle([bar_x, bar_y, bar_x + bar_w, bar_y + bar_h], radius=10, fill=(30, 41, 59, 255), outline=accent, width=1)
    fill_w = int((done_cnt / total) * (bar_w - 6)) if total else 0
    if fill_w > 0:
        draw.rounded_rectangle([bar_x + 3, bar_y + 3, bar_x + 3 + fill_w, bar_y + bar_h - 3], radius=8, fill=accent)
    p_txt = f"{active_diff}. {active_diff_name.upper()}: {done_cnt}/{total} ({pct}%)"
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

        border_col = (*accent, 255) if is_done else (51, 65, 85, 255)
        bg_col = (20, 46, 33, 255) if is_done else (24, 29, 43, 255)
        draw.rounded_rectangle([cx, cy, cx + cell_w, cy + cell_h], radius=11, fill=bg_col, outline=border_col, width=2 if is_done else 1)

        ic = fetched[key]
        if not is_done:
            ic = ImageEnhance.Color(ic).enhance(0.35)
            ic = ImageEnhance.Brightness(ic).enhance(0.6)
        ic = _round_corners(ic, 8)
        img.paste(ic, (cx + 12, cy + 6), ic)

        if is_done:
            draw.rounded_rectangle([cx + cell_w - 34, cy + 8, cx + cell_w - 10, cy + 28], radius=6, fill=(*accent, 255))
            draw.text((cx + cell_w - 28, cy + 11), "OK", fill=(15, 23, 42, 255) if active_diff in (1, 5) else (255, 255, 255, 255), font=f_badge)

        nm = _fit_text(draw, h["name"], f_name, cell_w - 10)
        nb = draw.textbbox((0, 0), nm, font=f_name)
        nw = nb[2] - nb[0]
        draw.text(
            (cx + (cell_w - nw) // 2, cy + 79),
            nm,
            fill=(255, 255, 255, 255) if is_done else (148, 163, 184, 255),
            font=f_name,
        )

    draw.rounded_rectangle([24, 546, W - 24, 622], radius=12, fill=(24, 28, 40, 255), outline=(71, 85, 105, 255), width=1)
    draw.text((38, 558), "Глава 2 (ещё не доступны — 9 героев):", fill=(148, 163, 184, 255), font=f_name)
    hx, hy = 38, 582
    for _, h in hidden_heroes:
        hb = draw.textbbox((0, 0), h["name"], font=f_name)
        hw = hb[2] - hb[0]
        if hx + hw > W - 40:
            hx = 38
            hy += 20
        _draw_strikethrough_text(draw, (hx, hy), h["name"], f_name)
        hx += hw + 20

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


# ==============================================================================
# 6. КАРТОЧКА СРАВНЕНИЯ С ДРУГОМ (ПО ВЫБРАННОЙ СЛОЖНОСТИ)
# ==============================================================================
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
    view_diff: int = 3,
) -> bytes:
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
            slug = h.get("dota_slug") or key
            tasks[hname] = asyncio.create_task(get_dota_icon(session, "heroes", slug, (62, 34), hname))
        raw_fetched = {k: await t for k, t in tasks.items()}

    fetched = {k: im for k, (im, _) in raw_fetched.items()}

    active_diff_name = DIFFICULTIES.get(view_diff, "Арлекин")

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
    draw.text(((W - (tb[2] - tb[0])) // 2, 20), title_txt, fill=(255, 255, 255, 255), font=f_title)

    total = len(avail_map)
    my_wr = int((my_wins / my_matches) * 100) if my_matches > 0 else 0
    fr_wr = int((fr_wins / fr_matches) * 100) if fr_matches > 0 else 0

    short_me = _fit_text(draw, my_name, f_sm_b, 115)
    short_fr = _fit_text(draw, fr_name, f_sm_b, 115)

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
            f"ГЕРОИ «{active_diff_name.upper()}»",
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
        draw.text((mx + 14, my + 12), _fit_text(draw, m_title, f_sec, mw - 28), fill=(245, 158, 11, 255), font=f_sec)

        draw.text((mx + 14, my + 38), n1, fill=(248, 250, 252, 255), font=f_sm_b)
        v1_w = draw.textbbox((0, 0), v1, font=f_sm)[2]
        vx1 = mx + mw - 14 - v1_w - (20 if win1 else 0)
        draw.text((vx1, my + 38), v1, fill=(134, 239, 172, 255) if win1 else (203, 213, 225, 255), font=f_sm)
        if win1:
            _draw_crown(draw, mx + mw - 30, my + 38)

        draw.rounded_rectangle([mx + 14, my + 58, mx + mw - 14, my + 70], radius=5, fill=(15, 23, 42, 255))
        if r1 > 0:
            draw.rounded_rectangle([mx + 14, my + 58, mx + 14 + int((mw - 28) * min(1.0, r1)), my + 70], radius=5, fill=(34, 197, 94, 255))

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
        (f"«{active_diff_name.upper()}» — ЕСТЬ У {my_name.upper()}, НЕТ У {fr_name.upper()}", only_me, (34, 197, 94, 255), 224),
        (f"«{active_diff_name.upper()}» — ЕСТЬ У {fr_name.upper()}, НЕТ У {my_name.upper()}", only_fr, (56, 189, 248, 255), 318),
        (f"«{active_diff_name.upper()}» — ЗАКРЫТО У ОБОИХ", both, (245, 158, 11, 255), 412),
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
                if hx + 130 > W - 36:
                    break
                ic = _round_corners(fetched[hname], 6)
                img.paste(ic, (hx, ry + 32), ic)
                draw.text((hx + 68, ry + 41), hname, fill=(241, 245, 249, 255), font=f_sm_b)
                nb = draw.textbbox((0, 0), hname, font=f_sm_b)
                hx += 68 + (nb[2] - nb[0]) + 16

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


# ==============================================================================
# 7. ВИЗУАЛЬНЫЙ ОТЧЁТ СОЛО-МАТЧА + ВЫДЕЛЕНИЕ РЕДКОГО/АНОМАЛЬНОГО УРОНА
# ==============================================================================
async def render_match_report_card(match_data: dict) -> bytes:
    await ensure_cyrillic_fonts()

    player_name = match_data.get("player_name") or "Игрок"
    hero_name = match_data.get("hero_name") or "Неизвестный герой"
    hero_slug = match_data.get("hero_slug") or "ringmaster"
    won = bool(match_data.get("won"))
    diff_lvl = int(match_data.get("difficulty") or 1)
    diff_name = DIFFICULTIES.get(diff_lvl, "Клоун")
    level = int(match_data.get("level") or 0)
    kills = int(match_data.get("kills") or 0)
    deaths = int(match_data.get("deaths") or 0)
    assists = int(match_data.get("assists") or 0)
    last_hits = int(match_data.get("last_hits") or 0)
    hero_damage = int(match_data.get("hero_damage") or 0)
    hero_healing = int(match_data.get("hero_healing") or 0)
    gpm = int(match_data.get("gpm") or 0)
    xpm = int(match_data.get("xpm") or 0)
    net_worth = int(match_data.get("net_worth") or 0)
    duration = int(match_data.get("duration") or 0)
    match_id = match_data.get("match_id") or 0
    item_slugs: list[str | None] = (match_data.get("item_slugs") or [])[:6]
    neutral_slug: str | None = match_data.get("neutral_slug")

    rarity = get_damage_rarity(hero_damage)
    dmg_accent = rarity["accent"]
    dmg_bg = rarity["bg"]
    dmg_glow = rarity["glow"]
    dmg_stars = rarity["stars"]

    timeout = aiohttp.ClientTimeout(total=8)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        tasks = {
            "hero": asyncio.create_task(get_dota_icon(session, "heroes", hero_slug, (168, 94), hero_name))
        }
        for idx, s in enumerate(item_slugs):
            if s:
                tasks[f"it_{idx}"] = asyncio.create_task(get_dota_icon(session, "items", s, (64, 46), s))
        if neutral_slug:
            tasks["neutral"] = asyncio.create_task(get_dota_icon(session, "items", neutral_slug, (52, 52), neutral_slug))
        raw_fetched = {k: await t for k, t in tasks.items()}

    fetched = {k: im for k, (im, _) in raw_fetched.items()}

    W, H = 940, 468
    main_border = dmg_accent if dmg_stars >= 3 else ((34, 197, 94) if won else (239, 68, 68))
    img = Image.new("RGBA", (W, H), (12, 15, 22, 255))

    dmg_box = [534, 140, 912, 396]
    if dmg_glow > 0:
        glow_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        g_draw = ImageDraw.Draw(glow_layer)
        g_draw.rounded_rectangle(
            [dmg_box[0] - 4, dmg_box[1] - 4, dmg_box[2] + 4, dmg_box[3] + 4],
            radius=20,
            fill=(dmg_accent[0], dmg_accent[1], dmg_accent[2], 115 if dmg_stars >= 3 else 75),
        )
        if dmg_stars >= 4:
            g_draw.rounded_rectangle(
                [10, 10, W - 10, H - 10],
                radius=20,
                outline=(dmg_accent[0], dmg_accent[1], dmg_accent[2], 140),
                width=6,
            )
        glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=dmg_glow))
        img = Image.alpha_composite(img, glow_layer)

    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([10, 10, W - 10, H - 10], radius=20, fill=(20, 24, 36, 240), outline=main_border, width=2)

    if dmg_glow > 0:
        inner_glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ig_draw = ImageDraw.Draw(inner_glow)
        ig_draw.rounded_rectangle(
            [dmg_box[0] - 2, dmg_box[1] - 2, dmg_box[2] + 2, dmg_box[3] + 2],
            radius=18,
            fill=(dmg_accent[0], dmg_accent[1], dmg_accent[2], 95 if dmg_stars >= 3 else 55),
        )
        inner_glow = inner_glow.filter(ImageFilter.GaussianBlur(radius=max(6, dmg_glow - 2)))
        img = Image.alpha_composite(img, inner_glow)
        draw = ImageDraw.Draw(img)

    f_title = _get_font(24, bold=True)
    f_sub = _get_font(14, bold=False)
    f_sec = _get_font(12, bold=True)
    f_stat = _get_font(20, bold=True)
    f_dmg = _get_font(36, bold=True)
    f_sm = _get_font(12, bold=False)
    f_badge = _get_font(11, bold=True)
    f_xs = _get_font(10, bold=True)

    hero_ic = _round_corners(fetched["hero"], 12)
    draw.rounded_rectangle([24, 24, 198, 124], radius=14, fill=(10, 12, 18, 255), outline=main_border, width=2)
    img.paste(hero_ic, (27, 27), hero_ic)

    if level > 0:
        draw.rounded_rectangle([144, 96, 194, 118], radius=6, fill=(15, 23, 42, 235), outline=(245, 158, 11, 255), width=1)
        draw.text((150, 100), f"LVL {level}", fill=(250, 204, 21, 255), font=f_xs)

    fit_pl = _fit_text(draw, f"{player_name.upper()} — {hero_name}", f_title, 510)
    draw.text((214, 24), fit_pl, fill=(255, 255, 255, 255), font=f_title)

    res_txt = "ПОБЕДА" if won else "ПОРАЖЕНИЕ"
    res_bg = (20, 83, 45) if won else (127, 29, 29)
    res_out = (34, 197, 94) if won else (239, 68, 68)
    rb = draw.textbbox((0, 0), res_txt, font=f_badge)
    rw = rb[2] - rb[0] + 20
    draw.rounded_rectangle([214, 60, 214 + rw, 84], radius=8, fill=res_bg, outline=res_out, width=1)
    draw.text((224, 65), res_txt, fill=(255, 255, 255, 255), font=f_badge)

    diff_txt = f"Сложность: {diff_name}"
    db_box = draw.textbbox((0, 0), diff_txt, font=f_badge)
    dw = db_box[2] - db_box[0] + 18
    dx = 214 + rw + 10
    draw.rounded_rectangle([dx, 60, dx + dw, 84], radius=8, fill=(33, 41, 60, 255), outline=(148, 163, 184, 255), width=1)
    draw.text((dx + 9, 65), diff_txt, fill=(226, 232, 240, 255), font=f_badge)

    mins, secs = divmod(duration, 60)
    time_str = f"Время: {mins}:{secs:02d}" if duration > 0 else "Ручная запись"
    id_str = f"  •  Match #{match_id}" if match_id else ""
    draw.text((214, 96), f"{time_str}{id_str}", fill=(160, 174, 192, 255), font=f_sub)

    stat_tiles = [
        ("K / D / A", f"{kills} / {deaths} / {assists}", (248, 250, 252)),
        ("ДОБИТО КРИПОВ", _fmt_num(last_hits), (56, 189, 248)),
        ("GPM / XPM", f"{gpm} / {xpm}" if (gpm or xpm) else "—", (250, 204, 21)),
        ("ОБЩАЯ ЦЕННОСТЬ", _fmt_num(net_worth) if net_worth else "—", (74, 222, 128)),
    ]

    tw_box, th_box = 236, 74
    for idx, (st_lbl, st_val, st_col) in enumerate(stat_tiles):
        r, c = divmod(idx, 2)
        sx = 24 + c * (tw_box + 14)
        sy = 140 + r * (th_box + 12)
        draw.rounded_rectangle([sx, sy, sx + tw_box, sy + th_box], radius=12, fill=(26, 32, 47, 255), outline=(51, 65, 85, 255), width=1)
        draw.text((sx + 14, sy + 10), st_lbl, fill=(148, 163, 184, 255), font=f_xs)
        draw.text((sx + 14, sy + 32), st_val, fill=st_col, font=f_stat)

    inv_y = 314
    draw.rounded_rectangle([24, inv_y, 510, 396], radius=12, fill=(24, 29, 43, 255), outline=(51, 65, 85, 255), width=1)
    draw.text((38, inv_y + 8), "ПРЕДМЕТЫ В КОНЦЕ МАТЧА", fill=(148, 163, 184, 255), font=f_xs)

    for idx in range(6):
        ix = 36 + idx * 68
        iy = inv_y + 26
        draw.rounded_rectangle([ix, iy, ix + 64, iy + 46], radius=7, fill=(15, 20, 30, 255), outline=(64, 76, 98, 255), width=1)
        if f"it_{idx}" in fetched:
            ic = _round_corners(fetched[f"it_{idx}"], 6)
            img.paste(ic, (ix, iy), ic)

    nx, ny = 448, inv_y + 23
    draw.ellipse([nx, ny, nx + 52, ny + 52], fill=(15, 20, 30, 255), outline=(245, 158, 11, 255), width=2)
    if "neutral" in fetched:
        nic = _round_corners(fetched["neutral"], 26)
        img.paste(nic, (nx, ny), nic)

    draw.rounded_rectangle(dmg_box, radius=16, fill=(dmg_bg[0], dmg_bg[1], dmg_bg[2], 245), outline=dmg_accent, width=3 if dmg_stars >= 2 else 2)
    if dmg_stars >= 3:
        draw.rounded_rectangle(
            [dmg_box[0] + 5, dmg_box[1] + 5, dmg_box[2] - 5, dmg_box[3] - 5],
            radius=12,
            outline=(250, 204, 21, 220),
            width=1,
        )

    bx_mid = (dmg_box[0] + dmg_box[2]) // 2
    draw.text((dmg_box[0] + 18, dmg_box[1] + 16), "НАНЕСЁННЫЙ УРОН ЗА МАТЧ", fill=(226, 232, 240, 255), font=f_sec)

    if dmg_stars >= 4:
        _draw_crown(draw, dmg_box[2] - 38, dmg_box[1] + 14, color=(250, 204, 21, 255))
    if dmg_stars >= 2:
        _draw_sparkle(draw, dmg_box[0] + 34, dmg_box[1] + 92, 9 if dmg_stars >= 3 else 6, color=(250, 204, 21, 255))
        _draw_sparkle(draw, dmg_box[2] - 34, dmg_box[1] + 92, 9 if dmg_stars >= 3 else 6, color=(250, 204, 21, 255))
    if dmg_stars >= 3:
        _draw_sparkle(draw, dmg_box[0] + 56, dmg_box[1] + 64, 5, color=dmg_accent)
        _draw_sparkle(draw, dmg_box[2] - 56, dmg_box[1] + 122, 5, color=dmg_accent)

    dmg_txt = _fmt_num(hero_damage) if hero_damage > 0 else "Нет данных"
    db = draw.textbbox((0, 0), dmg_txt, font=f_dmg)
    dw_txt = db[2] - db[0]
    dmg_color = (255, 255, 255, 255) if dmg_stars < 3 else (254, 240, 138, 255)
    draw.text((bx_mid - dw_txt // 2 + 2, dmg_box[1] + 72), dmg_txt, fill=(10, 12, 18, 200), font=f_dmg)
    draw.text((bx_mid - dw_txt // 2, dmg_box[1] + 70), dmg_txt, fill=dmg_color, font=f_dmg)

    rt_txt = rarity["title"]
    rtb = draw.textbbox((0, 0), rt_txt, font=f_badge)
    rtw = rtb[2] - rtb[0] + 24
    draw.rounded_rectangle(
        [bx_mid - rtw // 2, dmg_box[1] + 132, bx_mid + rtw // 2, dmg_box[1] + 158],
        radius=10,
        fill=(15, 20, 32, 230),
        outline=dmg_accent,
        width=2,
    )
    draw.text((bx_mid - (rtb[2] - rtb[0]) // 2, dmg_box[1] + 138), rt_txt, fill=dmg_accent, font=f_badge)

    sub_b = draw.textbbox((0, 0), rarity["subtitle"], font=f_sm)
    draw.text((bx_mid - (sub_b[2] - sub_b[0]) // 2, dmg_box[1] + 168), rarity["subtitle"], fill=(226, 232, 240, 255), font=f_sm)

    tier_cols = [
        (148, 163, 184),
        (56, 189, 248),
        (192, 132, 252),
        (245, 158, 11),
        (251, 113, 133),
    ]
    seg_w, seg_gap = 60, 8
    seg_total = 5 * seg_w + 4 * seg_gap
    seg_x0 = bx_mid - seg_total // 2
    seg_y = dmg_box[1] + 206
    active_idx = dmg_stars
    for s_i in range(5):
        sx_i = seg_x0 + s_i * (seg_w + seg_gap)
        filled_col = tier_cols[s_i] if s_i <= active_idx else (30, 38, 54)
        draw.rounded_rectangle([sx_i, seg_y, sx_i + seg_w, seg_y + 12], radius=4, fill=filled_col)

    draw.text((seg_x0, seg_y + 18), "0", fill=(148, 163, 184, 255), font=f_xs)
    draw.text((seg_x0 + 135, seg_y + 18), "400K", fill=(192, 132, 252, 255), font=f_xs)
    draw.text((seg_x0 + 210, seg_y + 18), "1M", fill=(245, 158, 11, 255), font=f_xs)
    draw.text((seg_x0 + 286, seg_y + 18), "1.5M+", fill=(251, 113, 133, 255), font=f_xs)

    draw.rounded_rectangle([24, 412, W - 24, 446], radius=10, fill=(27, 33, 49, 255))
    heal_txt = f"Лечение союзников: {_fmt_num(hero_healing)}" if hero_healing > 0 else "Режим: Балаган Безумия (Midway of Madness)"
    draw.text((38, 422), heal_txt, fill=(203, 213, 225, 255), font=f_sm)

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


# ==============================================================================
# 8. СКЛЕЕННАЯ КАРТОЧКА ПАТИ-МАТЧА (ОДИН ПОСТ НА ВСЮ КОМАНДУ СЕРВЕРА)
# ==============================================================================
async def render_party_report_card(
    party_entries: list[dict],
    match_id: int,
    duration: int,
    won: bool,
    difficulty: int,
) -> bytes:
    """
    Генерирует единую карточку совместного пати-забега для 2–5 участников сервера:
    портрет героя, ник, K/D/A, LH, слоты инвентаря и выделение редкого урона по каждому игроку.
    """
    await ensure_cyrillic_fonts()
    entries = sorted(party_entries, key=lambda x: int(x.get("hero_damage") or 0), reverse=True)[:5]

    timeout = aiohttp.ClientTimeout(total=10)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        tasks = {}
        for idx, p in enumerate(entries):
            tasks[f"h_{idx}"] = asyncio.create_task(
                get_dota_icon(session, "heroes", p.get("hero_slug") or "ringmaster", (108, 60), p.get("hero_name") or "Hero")
            )
            for i_idx, s in enumerate((p.get("item_slugs") or [])[:6]):
                if s:
                    tasks[f"it_{idx}_{i_idx}"] = asyncio.create_task(
                        get_dota_icon(session, "items", s, (38, 28), s)
                    )
        raw_fetched = {k: await t for k, t in tasks.items()}

    fetched = {k: im for k, (im, _) in raw_fetched.items()}

    top_dmg = max((int(p.get("hero_damage") or 0) for p in entries), default=0)
    top_rarity = get_damage_rarity(top_dmg)
    main_border = top_rarity["accent"] if top_rarity["stars"] >= 3 else ((34, 197, 94) if won else (239, 68, 68))

    row_h = 88
    row_gap = 10
    W = 960
    H = 122 + len(entries) * (row_h + row_gap) + 32

    img = Image.new("RGBA", (W, H), (12, 15, 22, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([10, 10, W - 10, H - 10], radius=20, fill=(20, 24, 36, 255), outline=main_border, width=2)

    f_title = _get_font(22, bold=True)
    f_sub = _get_font(13, bold=False)
    f_name = _get_font(15, bold=True)
    f_stat = _get_font(13, bold=True)
    f_dmg = _get_font(18, bold=True)
    f_badge = _get_font(11, bold=True)
    f_xs = _get_font(10, bold=True)

    diff_name = DIFFICULTIES.get(difficulty, "Клоун")
    mins, secs = divmod(duration, 60)

    res_txt = "ПОБЕДА ПАТИ" if won else "ПОРАЖЕНИЕ ПАТИ"
    res_bg = (20, 83, 45) if won else (127, 29, 29)
    res_out = (34, 197, 94) if won else (239, 68, 68)
    rb = draw.textbbox((0, 0), res_txt, font=f_badge)
    rw = rb[2] - rb[0] + 22
    draw.rounded_rectangle([24, 24, 24 + rw, 48], radius=8, fill=res_bg, outline=res_out, width=1)
    draw.text((35, 29), res_txt, fill=(255, 255, 255, 255), font=f_badge)

    draw.text((24 + rw + 14, 22), f"СОВМЕСТНЫЙ ЗАБЕГ ({len(entries)} ИГР.)", fill=(255, 255, 255, 255), font=f_title)
    draw.text(
        (24, 60),
        f"Сложность: {diff_name}  •  Время: {mins}:{secs:02d}  •  Match #{match_id}",
        fill=(180, 192, 212, 255),
        font=f_sub,
    )

    if top_rarity["stars"] >= 2:
        tr_txt = f"ПИК УРОНА: {top_rarity['title']}"
        trb = draw.textbbox((0, 0), tr_txt, font=f_badge)
        trw = trb[2] - trb[0] + 20
        draw.rounded_rectangle([W - 24 - trw, 26, W - 24, 52], radius=8, fill=top_rarity["bg"], outline=top_rarity["accent"], width=2)
        draw.text((W - 24 - trw + 10, 32), tr_txt, fill=top_rarity["accent"], font=f_badge)

    y_cur = 96
    for idx, p in enumerate(entries):
        dmg = int(p.get("hero_damage") or 0)
        rar = get_damage_rarity(dmg)
        r_acc = rar["accent"]
        r_bg = rar["bg"]
        r_stars = rar["stars"]

        row_outline = r_acc if r_stars >= 2 else (51, 65, 85)
        draw.rounded_rectangle([24, y_cur, W - 24, y_cur + row_h], radius=14, fill=(26, 32, 47, 255), outline=row_outline, width=2 if r_stars >= 2 else 1)

        hic = _round_corners(fetched[f"h_{idx}"], 8)
        draw.rounded_rectangle([34, y_cur + 12, 146, y_cur + 76], radius=9, outline=row_outline, width=1)
        img.paste(hic, (36, y_cur + 14), hic)

        lvl = int(p.get("level") or 0)
        if lvl > 0:
            draw.rounded_rectangle([114, y_cur + 56, 144, y_cur + 73], radius=4, fill=(15, 23, 42, 235), outline=(245, 158, 11, 255), width=1)
            draw.text((119, y_cur + 58), str(lvl), fill=(250, 204, 21, 255), font=f_xs)

        pname = _fit_text(draw, p.get("player_name") or "Игрок", f_name, 220)
        hname = p.get("hero_name") or "Hero"
        draw.text((158, y_cur + 12), pname, fill=(255, 255, 255, 255), font=f_name)
        draw.text((158, y_cur + 34), hname, fill=(148, 163, 184, 255), font=f_sub)

        kda_txt = f"KDA {int(p.get('kills') or 0)}/{int(p.get('deaths') or 0)}/{int(p.get('assists') or 0)}  •  LH {int(p.get('last_hits') or 0)}"
        draw.text((158, y_cur + 56), kda_txt, fill=(203, 213, 225, 255), font=f_stat)

        ix0 = 420
        for i_idx in range(6):
            ix = ix0 + i_idx * 42
            iy = y_cur + 30
            draw.rounded_rectangle([ix, iy, ix + 38, iy + 28], radius=5, fill=(15, 20, 30, 255), outline=(64, 76, 98, 255), width=1)
            if f"it_{idx}_{i_idx}" in fetched:
                iic = _round_corners(fetched[f"it_{idx}_{i_idx}"], 4)
                img.paste(iic, (ix, iy), iic)

        dx1, dx2 = 688, W - 36
        draw.rounded_rectangle([dx1, y_cur + 12, dx2, y_cur + row_h - 12], radius=10, fill=r_bg, outline=r_acc, width=2 if r_stars >= 2 else 1)

        if r_stars >= 4:
            _draw_crown(draw, dx2 - 24, y_cur + 16, color=(250, 204, 21, 255))
        elif r_stars >= 2:
            _draw_sparkle(draw, dx2 - 16, y_cur + 24, 6, color=(250, 204, 21, 255))

        d_str = _fmt_num(dmg) if dmg > 0 else "—"
        draw.text((dx1 + 14, y_cur + 18), d_str, fill=(254, 240, 138, 255) if r_stars >= 3 else (255, 255, 255, 255), font=f_dmg)
        draw.text((dx1 + 14, y_cur + 46), rar["title"], fill=r_acc, font=f_xs)

        y_cur += row_h + row_gap

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
