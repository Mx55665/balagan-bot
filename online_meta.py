import os
import json
import time
import asyncio
from urllib.parse import quote
from collections import defaultdict
import aiohttp
import aiosqlite

from data import HERO_BUILDS, ICON_SLUG_ALIASES

CACHE_DIR = "icon_cache"
os.makedirs(CACHE_DIR, exist_ok=True)

CONSTANTS_CACHE_PATH = os.path.join(CACHE_DIR, "opendota_constants.json")
META_CACHE_PATH = os.path.join(CACHE_DIR, "online_meta_cache.json")

CONSTANTS_TTL = 24 * 3600  # 24 часа
META_TTL = 6 * 3600        # 6 часов

OPENDOTA_API_KEY = os.getenv("OPENDOTA_API_KEY", "").strip()

# В памяти храним актуальные справочники из OpenDota API
HERO_ID_MAP: dict[int, dict] = {}             # hero_id -> {slug, name, img}
HERO_SLUG_TO_ID: dict[str, int] = {}          # dota_slug / localized_lower -> hero_id
HERO_SLUG_TO_IMG: dict[str, str] = {}         # slug -> full https url

ITEM_ID_MAP: dict[int, dict] = {}             # item_id -> {slug, dname, img}
ITEM_SLUG_TO_IMG: dict[str, str] = {}         # slug -> full https url

ABILITY_SLUG_MAP: dict[str, dict] = {}        # ability_slug -> {slug, dname, img}
HERO_ABILITIES_MAP: dict[str, list[str]] = {} # hero_slug -> ordered list of real non-hidden ability slugs

_ONLINE_META_MEM: dict = {}
_HERO_STATS_GLOBAL: dict[int, dict] = {}
_CONSTANTS_LOADED = False


def _od_url(path: str) -> str:
    base = f"https://api.opendota.com/api/{path.lstrip('/')}"
    if OPENDOTA_API_KEY:
        sep = "&" if "?" in base else "?"
        return f"{base}{sep}api_key={quote(OPENDOTA_API_KEY, safe='')}"
    return base


def _normalize_dota_img(img_path: str | None) -> str | None:
    if not img_path:
        return None
    clean = img_path.split("?")[0].strip()
    if clean.startswith("http"):
        return clean
    if clean.startswith("/"):
        return f"https://cdn.akamai.steamstatic.com{clean}"
    return f"https://cdn.akamai.steamstatic.com/{clean}"


def _populate_constants_maps(
    heroes_raw: dict,
    items_raw: dict,
    abilities_raw: dict | None = None,
    hero_abilities_raw: dict | None = None,
) -> None:
    HERO_ID_MAP.clear()
    HERO_SLUG_TO_ID.clear()
    HERO_SLUG_TO_IMG.clear()
    ITEM_ID_MAP.clear()
    ITEM_SLUG_TO_IMG.clear()
    ABILITY_SLUG_MAP.clear()
    HERO_ABILITIES_MAP.clear()

    if isinstance(heroes_raw, dict):
        for _, h in heroes_raw.items():
            if not isinstance(h, dict):
                continue
            hid = h.get("id")
            raw_name = (h.get("name") or "").replace("npc_dota_hero_", "").strip()
            loc_name = (h.get("localized_name") or "").strip()
            img_url = _normalize_dota_img(h.get("img"))
            if hid and raw_name:
                hid_int = int(hid)
                HERO_ID_MAP[hid_int] = {
                    "slug": raw_name,
                    "name": loc_name or raw_name,
                    "img": img_url,
                }
                HERO_SLUG_TO_ID[raw_name.lower()] = hid_int
                if loc_name:
                    HERO_SLUG_TO_ID[loc_name.lower()] = hid_int
                if img_url:
                    HERO_SLUG_TO_IMG[raw_name.lower()] = img_url
                if loc_name:
                    HERO_SLUG_TO_IMG[loc_name.lower()] = img_url

    if isinstance(items_raw, dict):
        for slug, it in items_raw.items():
            if not isinstance(it, dict):
                continue
            iid = it.get("id")
            dname = (it.get("dname") or slug).strip()
            img_url = _normalize_dota_img(it.get("img"))
            clean_slug = slug.lower().strip()
            if img_url:
                ITEM_SLUG_TO_IMG[clean_slug] = img_url
            if iid is not None:
                try:
                    ITEM_ID_MAP[int(iid)] = {
                        "slug": clean_slug,
                        "dname": dname,
                        "img": img_url,
                    }
                except (ValueError, TypeError):
                    pass

    if isinstance(abilities_raw, dict):
        for slug, ab in abilities_raw.items():
            if not isinstance(ab, dict):
                continue
            clean_slug = slug.lower().strip()
            dname = (ab.get("dname") or "").strip()
            img_url = _normalize_dota_img(ab.get("img"))
            if dname or img_url:
                ABILITY_SLUG_MAP[clean_slug] = {
                    "slug": clean_slug,
                    "dname": dname,
                    "img": img_url,
                }

    if isinstance(hero_abilities_raw, dict):
        for npc_name, entry in hero_abilities_raw.items():
            if not isinstance(entry, dict):
                continue
            h_slug = npc_name.replace("npc_dota_hero_", "").lower().strip()
            raw_list = entry.get("abilities") or []
            filtered = [
                str(a).lower().strip()
                for a in raw_list
                if isinstance(a, str)
                and a
                and "generic_hidden" not in a
                and not a.startswith("special_bonus_")
            ]
            if filtered:
                HERO_ABILITIES_MAP[h_slug] = filtered

    # Синхронизируем динамические hero_id и точные URL-иконки в HERO_BUILDS (включая Largo / Kez)
    for key, hdata in HERO_BUILDS.items():
        slug = (hdata.get("dota_slug") or key).lower()
        name_l = hdata["name"].lower()
        found_id = HERO_SLUG_TO_ID.get(slug) or HERO_SLUG_TO_ID.get(name_l)
        if found_id:
            hdata["hero_id"] = found_id
            real_info = HERO_ID_MAP.get(found_id)
            if real_info and real_info.get("img"):
                hdata["icon"] = real_info["img"]
                hdata["dota_slug"] = real_info["slug"]


async def ensure_constants(force: bool = False) -> bool:
    """Загружает официальные справочники героев, предметов и способностей из OpenDota API (кэш 24ч)."""
    global _CONSTANTS_LOADED
    if _CONSTANTS_LOADED and not force and HERO_ID_MAP and ITEM_ID_MAP and ABILITY_SLUG_MAP:
        return True

    if not force and os.path.exists(CONSTANTS_CACHE_PATH):
        try:
            with open(CONSTANTS_CACHE_PATH, "r", encoding="utf-8") as f:
                cached = json.load(f)
            if (
                time.time() - cached.get("ts", 0) < CONSTANTS_TTL
                and cached.get("abilities")
                and cached.get("hero_abilities")
            ):
                _populate_constants_maps(
                    cached.get("heroes", {}),
                    cached.get("items", {}),
                    cached.get("abilities", {}),
                    cached.get("hero_abilities", {}),
                )
                if HERO_ID_MAP:
                    _CONSTANTS_LOADED = True
                    return True
        except Exception:
            pass

    timeout = aiohttp.ClientTimeout(total=18)
    heroes_raw, items_raw, abilities_raw, hero_abilities_raw = {}, {}, {}, {}
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for endpoint, target_name in (
                ("constants/heroes", "heroes"),
                ("constants/items", "items"),
                ("constants/abilities", "abilities"),
                ("constants/hero_abilities", "hero_abilities"),
            ):
                try:
                    async with session.get(_od_url(endpoint)) as resp:
                        if resp.status == 200:
                            payload = await resp.json()
                            if target_name == "heroes":
                                heroes_raw = payload
                            elif target_name == "items":
                                items_raw = payload
                            elif target_name == "abilities":
                                abilities_raw = payload
                            elif target_name == "hero_abilities":
                                hero_abilities_raw = payload
                except Exception:
                    continue
    except Exception:
        pass

    if heroes_raw or items_raw or abilities_raw:
        _populate_constants_maps(heroes_raw, items_raw, abilities_raw, hero_abilities_raw)
        try:
            with open(CONSTANTS_CACHE_PATH, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "ts": time.time(),
                        "heroes": heroes_raw,
                        "items": items_raw,
                        "abilities": abilities_raw,
                        "hero_abilities": hero_abilities_raw,
                    },
                    f,
                    ensure_ascii=False,
                )
        except Exception:
            pass
        _CONSTANTS_LOADED = True
        return True

    if os.path.exists(CONSTANTS_CACHE_PATH):
        try:
            with open(CONSTANTS_CACHE_PATH, "r", encoding="utf-8") as f:
                cached = json.load(f)
            _populate_constants_maps(
                cached.get("heroes", {}),
                cached.get("items", {}),
                cached.get("abilities", {}),
                cached.get("hero_abilities", {}),
            )
            _CONSTANTS_LOADED = True
            return True
        except Exception:
            pass

    return False


def get_hero_info_by_id(hero_id: int) -> dict:
    if hero_id in HERO_ID_MAP:
        return HERO_ID_MAP[hero_id]
    for key, h in HERO_BUILDS.items():
        if h.get("hero_id") == hero_id:
            return {
                "slug": h.get("dota_slug", key),
                "name": h["name"],
                "img": h["icon"],
            }
    return {"slug": "ringmaster", "name": f"Hero #{hero_id}", "img": None}


def get_item_info_by_id(item_id: int) -> dict | None:
    if not item_id or item_id <= 0:
        return None
    return ITEM_ID_MAP.get(int(item_id))


def resolve_hero_ability_live(
    hero_slug: str,
    slot_idx: int,
    fallback_slug: str,
    fallback_name: str,
) -> tuple[str, str]:
    """
    Возвращает актуальные (ability_slug, display_name) для способности героя.
    Если fallback_slug пустой (например, у Largo) или переименован в свежем патче,
    автоматически подтягивает реальный слаг и официальное имя из OpenDota hero_abilities!
    """
    clean_fb = (fallback_slug or "").lower().strip()
    if clean_fb and clean_fb in ABILITY_SLUG_MAP:
        info = ABILITY_SLUG_MAP[clean_fb]
        return clean_fb, info.get("dname") or fallback_name

    # Проверяем алиасы
    if clean_fb:
        for alias in ICON_SLUG_ALIASES.get(f"ability:{clean_fb}", []):
            if alias in ABILITY_SLUG_MAP:
                info = ABILITY_SLUG_MAP[alias]
                return alias, info.get("dname") or fallback_name

    # Пробуем определить по слоту из OpenDota hero_abilities (0=Q, 1=W, 2=E, 3=R/ульт)
    h_abilities = HERO_ABILITIES_MAP.get((hero_slug or "").lower().strip(), [])
    if h_abilities:
        if slot_idx == 3:
            idx = min(3, len(h_abilities) - 1)
            cand_slug = h_abilities[-1] if len(h_abilities) >= 4 else h_abilities[idx]
        else:
            cand_slug = h_abilities[slot_idx] if slot_idx < len(h_abilities) else ""

        if cand_slug:
            ab_info = ABILITY_SLUG_MAP.get(cand_slug)
            if ab_info:
                return cand_slug, ab_info.get("dname") or fallback_name
            return cand_slug, fallback_name

    return clean_fb, fallback_name


def get_exact_icon_url(kind: str, slug: str) -> str | None:
    """Возвращает точный URL картинки из OpenDota constants, если он известен."""
    s = slug.lower().strip()
    if not s:
        return None
    if kind == "heroes":
        if s in HERO_SLUG_TO_IMG:
            return HERO_SLUG_TO_IMG[s]
        for alias in ICON_SLUG_ALIASES.get(f"hero:{s}", []):
            if alias in HERO_SLUG_TO_IMG:
                return HERO_SLUG_TO_IMG[alias]
    elif kind == "items":
        if s in ITEM_SLUG_TO_IMG:
            return ITEM_SLUG_TO_IMG[s]
        for alias in ICON_SLUG_ALIASES.get(f"item:{s}", []):
            if alias in ITEM_SLUG_TO_IMG:
                return ITEM_SLUG_TO_IMG[alias]
    elif kind == "abilities":
        ab = ABILITY_SLUG_MAP.get(s)
        if ab and ab.get("img"):
            return ab["img"]
        for alias in ICON_SLUG_ALIASES.get(f"ability:{s}", []):
            ab_a = ABILITY_SLUG_MAP.get(alias)
            if ab_a and ab_a.get("img"):
                return ab_a["img"]
    return None


def _load_meta_disk_cache() -> dict:
    global _ONLINE_META_MEM
    if _ONLINE_META_MEM:
        return _ONLINE_META_MEM
    if os.path.exists(META_CACHE_PATH):
        try:
            with open(META_CACHE_PATH, "r", encoding="utf-8") as f:
                _ONLINE_META_MEM = json.load(f)
        except Exception:
            _ONLINE_META_MEM = {}
    return _ONLINE_META_MEM


def _save_meta_disk_cache() -> None:
    try:
        with open(META_CACHE_PATH, "w", encoding="utf-8") as f:
            json.dump(_ONLINE_META_MEM, f, ensure_ascii=False)
    except Exception:
        pass


async def _ensure_global_hero_stats(session: aiohttp.ClientSession, force: bool = False) -> None:
    if _HERO_STATS_GLOBAL and not force:
        return
    try:
        async with session.get(_od_url("heroStats")) as resp:
            if resp.status == 200:
                rows = await resp.json()
                if isinstance(rows, list):
                    for r in rows:
                        hid = r.get("id")
                        if not hid:
                            continue
                        picks = sum(int(r.get(f"{b}_pick") or 0) for b in range(1, 9))
                        wins = sum(int(r.get(f"{b}_win") or 0) for b in range(1, 9))
                        if picks <= 0:
                            picks = int(r.get("pub_pick") or 0)
                            wins = int(r.get("pub_win") or 0)
                        wr = round((wins / picks) * 100.0, 1) if picks > 0 else None
                        _HERO_STATS_GLOBAL[int(hid)] = {
                            "picks": picks,
                            "wins": wins,
                            "winrate": wr,
                        }
    except Exception:
        pass


async def _aggregate_event_db_stats(db_path: str, hero_id: int) -> dict:
    res = {
        "hero_matches": 0,
        "hero_wins": 0,
        "items": {},
    }
    if not db_path or not os.path.exists(db_path) or not hero_id:
        return res

    try:
        async with aiosqlite.connect(db_path) as db:
            cur_tbl = await db.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='event_match_players'"
            )
            if not await cur_tbl.fetchone():
                return res

            cur = await db.execute(
                "SELECT won, items_json FROM event_match_players WHERE hero_id = ?",
                (hero_id,),
            )
            rows = await cur.fetchall()
    except Exception:
        return res

    if not rows:
        return res

    item_picks: dict[str, int] = defaultdict(int)
    item_wins: dict[str, int] = defaultdict(int)

    for won, items_json in rows:
        res["hero_matches"] += 1
        if won:
            res["hero_wins"] += 1
        try:
            item_ids = json.loads(items_json) if items_json else []
        except Exception:
            item_ids = []
        seen_in_match: set[str] = set()
        for iid in item_ids:
            info = get_item_info_by_id(iid)
            if not info:
                continue
            slug = info["slug"]
            if slug in seen_in_match:
                continue
            seen_in_match.add(slug)
            item_picks[slug] += 1
            if won:
                item_wins[slug] += 1

    total_m = res["hero_matches"]
    for slug, cnt in item_picks.items():
        w = item_wins[slug]
        res["items"][slug] = {
            "picks": cnt,
            "wins": w,
            "pick_pct": round((cnt / total_m) * 100.0, 1),
            "win_pct": round((w / cnt) * 100.0, 1) if cnt > 0 else None,
            "source": "event",
        }
    return res


async def get_hero_live_meta(
    hero_key: str,
    db_path: str = "balagan_bot.db",
    force: bool = False,
) -> dict:
    await ensure_constants()
    hero = HERO_BUILDS[hero_key]
    hid = hero.get("hero_id")

    cache = _load_meta_disk_cache()
    cached_entry = cache.get(hero_key)
    now = time.time()

    event_agg = await _aggregate_event_db_stats(db_path, hid) if hid else {"hero_matches": 0, "hero_wins": 0, "items": {}}

    need_api = force or (not cached_entry) or (now - cached_entry.get("ts", 0) > META_TTL)
    api_items: dict[str, dict] = {}
    api_hero_wr: float | None = None

    if need_api and hid:
        timeout = aiohttp.ClientTimeout(total=10)
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                await _ensure_global_hero_stats(session, force=force)
                g_stat = _HERO_STATS_GLOBAL.get(hid)
                if g_stat and g_stat.get("winrate") is not None:
                    api_hero_wr = g_stat["winrate"]

                async with session.get(_od_url(f"heroes/{hid}/itemPopularity")) as resp:
                    if resp.status == 200:
                        pop_data = await resp.json()
                        if isinstance(pop_data, dict):
                            slug_best_pct: dict[str, float] = {}
                            for stage_name in ("start_game_items", "early_game_items", "mid_game_items", "late_game_items"):
                                stage_dict = pop_data.get(stage_name) or {}
                                if not isinstance(stage_dict, dict) or not stage_dict:
                                    continue
                                vals = [int(v) for v in stage_dict.values() if isinstance(v, (int, float)) and v > 0]
                                if not vals:
                                    continue
                                top_val = max(vals)
                                for raw_iid, cnt in stage_dict.items():
                                    try:
                                        iid = int(raw_iid)
                                        c = int(cnt)
                                    except (ValueError, TypeError):
                                        continue
                                    info = get_item_info_by_id(iid)
                                    if not info:
                                        continue
                                    slug = info["slug"]
                                    pct = round(min(99.0, (c / top_val) * 85.0), 1)
                                    if pct > slug_best_pct.get(slug, 0.0):
                                        slug_best_pct[slug] = pct

                            for slug, pct in slug_best_pct.items():
                                api_items[slug] = {
                                    "pick_pct": pct,
                                    "win_pct": api_hero_wr,
                                    "source": "opendota",
                                }
        except Exception:
            pass

        if api_items or api_hero_wr is not None:
            cache[hero_key] = {
                "ts": now,
                "api_hero_wr": api_hero_wr,
                "api_items": api_items,
            }
            _save_meta_disk_cache()
    elif cached_entry:
        api_hero_wr = cached_entry.get("api_hero_wr")
        api_items = cached_entry.get("api_items") or {}

    merged_items: dict[str, dict] = {}
    for slug, st in api_items.items():
        merged_items[slug] = dict(st)

    for slug, est in event_agg["items"].items():
        if est["picks"] >= 2 or slug not in merged_items:
            merged_items[slug] = {
                "pick_pct": est["pick_pct"],
                "win_pct": est["win_pct"],
                "source": "event",
            }

    ev_n = event_agg["hero_matches"]
    if ev_n >= 5:
        ev_wr = round((event_agg["hero_wins"] / ev_n) * 100.0, 1)
        hero_wr_str = f"{ev_wr}%"
        source_label = f"Онлайн: Ивент-матчи ({ev_n}) + OpenDota"
    elif api_hero_wr is not None:
        hero_wr_str = f"{api_hero_wr}%"
        source_label = (
            f"Онлайн: OpenDota API + Ивент ({ev_n})" if ev_n > 0 else "Онлайн: OpenDota API"
        )
    else:
        hero_wr_str = hero["winrate"]
        source_label = "Локальный кэш (OpenDota недоступен)"

    return {
        "hero_winrate": hero_wr_str if hero.get("available", True) else "Скоро",
        "source_label": source_label,
        "item_stats": merged_items,
        "event_sample": ev_n,
    }


async def refresh_all_online_meta(db_path: str = "balagan_bot.db") -> int:
    await ensure_constants(force=True)
    updated = 0
    for key, h in HERO_BUILDS.items():
        if not h.get("available", True):
            continue
        meta = await get_hero_live_meta(key, db_path=db_path, force=True)
        if meta.get("item_stats"):
            updated += 1
        await asyncio.sleep(0.35)
    return updated
