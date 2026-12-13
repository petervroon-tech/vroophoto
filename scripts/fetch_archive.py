#!/usr/bin/env python3
"""
Verzamelt foto's en video's van Peter Vroon / Vroonphoto van het internet
(petervroon.nl, apeldoorndirect.nl media & artikelen, YouTube) en bundelt ze
per jaar, categorie, maand en weekdag in data/archive.json.
"""

import concurrent.futures
import html
import json
import os
import re
import ssl
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

MONTHS_NL = [
    "", "Januari", "Februari", "Maart", "April", "Mei", "Juni",
    "Juli", "Augustus", "September", "Oktober", "November", "December"
]
WEEKDAYS_NL = [
    "Maandag", "Dinsdag", "Woensdag", "Donderdag", "Vrijdag", "Zaterdag", "Zondag"
]

CTX = ssl.create_default_context()
HEADERS = {"User-Agent": "VroophotoArchiveBot/1.0 (+https://petervroon-tech.github.io/vroophoto/)"}


def fetch_json(url: str, retries: int = 3):
    import time
    last_err = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=30, context=CTX) as resp:
                total_pages = int(resp.headers.get("X-WP-TotalPages", "1"))
                data = json.loads(resp.read().decode("utf-8"))
                return data, total_pages
        except Exception as e:
            last_err = e
            time.sleep(1.5 * (attempt + 1))
    raise last_err


def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=20, context=CTX) as resp:
        return resp.read().decode("utf-8", errors="replace")


def clean_text(raw: str) -> str:
    if not raw:
        return ""
    no_tags = re.sub(r"<[^>]+>", " ", raw)
    unescaped = html.unescape(no_tags)
    return re.sub(r"\s+", " ", unescaped).strip()


def parse_date_fields(iso_str: str):
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
    except Exception:
        dt = datetime(2023, 1, 1)
    return {
        "date": dt.strftime("%Y-%m-%d"),
        "year": dt.year,
        "month": dt.month,
        "month_name": MONTHS_NL[dt.month],
        "weekday": dt.weekday(),
        "weekday_name": WEEKDAYS_NL[dt.weekday()],
    }


def categorize_item(title: str, text: str, url: str, source: str) -> str:
    blob = f"{title} {text} {url}".lower()
    if "apeldoorn vroeg" in blob or "apeldoorn-vroeg" in blob:
        return "Apeldoorn Vroeg"
    if "karelogie" in blob or "karel" in blob:
        return "Karelogie"
    if any(k in blob for k in ["expo", "expositie", "kiespijn", "levenskunst", "7 deugden", "7 zonden", "backtothefuture", "lensbaby"]):
        return "Exposities & Projecten"
    if any(k in blob for k in [
        "dans", "muziek", "music", "blues", "bluescafe", "gigant", "concert", "orpheus",
        "band", "zanger", "zangeres", "singer", "festival", "jazz", "rock", "pop",
        "gitaar", "guitar", "optreden", "podium", "album", "vinyl", "saxofoon", "piano",
        "orkest", "koor", "hedon", "paradiso", "tivoli", "drummer", "bassist"
    ]):
        return "Muziek"
    if any(k in blob for k in ["portret", "helpportret", "help & heal", "help-heal", "emotie", "waldenaars", "eline", "lola", "hair"]):
        return "Portretten & Emotie"
    if source.startswith("Apeldoorn Direct") or "journalistiek" in blob or "apeldoorndirect" in blob:
        return "Journalistiek & Stad"
    return "Archief & Overig"


def extract_youtube_ids(html_str: str):
    if not html_str:
        return []
    patterns = [
        r"youtube\.com/embed/([a-zA-Z0-9_-]{11})",
        r"youtube\.com/watch\?v=([a-zA-Z0-9_-]{11})",
        r"youtu\.be/([a-zA-Z0-9_-]{11})",
    ]
    found = []
    for pat in patterns:
        for m in re.findall(pat, html_str):
            if m not in found:
                found.append(m)
    return found


def fetch_wp_paginated(base_url: str, max_workers: int = 2):
    try:
        first_data, total_pages = fetch_json(f"{base_url}&page=1")
    except Exception as e:
        print(f"  ⚠️ Fout pagina 1 ({base_url}): {e}")
        return []
    all_rows = list(first_data)
    if total_pages <= 1:
        return all_rows

    def _get(p):
        try:
            d, _ = fetch_json(f"{base_url}&page={p}")
            return d
        except Exception as e:
            print(f"  ⚠️ Fout pagina {p}: {e}")
            return []

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as ex:
        for chunk in ex.map(_get, range(2, total_pages + 1)):
            all_rows.extend(chunk)
    return all_rows


def normalize_filename_title(raw_title: str) -> str:
    t = raw_title.replace("-", " ").replace("_", " ").strip()
    t = re.sub(r"\b(apd|pv|scaled)\b", "", t, flags=re.I)
    return re.sub(r"\s+", " ", t).strip()


def check_youtube_video(embed_id: str, item: dict) -> bool:
    if not embed_id or embed_id == "videoseries":
        return False
    url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={embed_id}&format=json"
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=10, context=CTX) as resp:
            if resp.status != 200:
                return False
            meta = json.loads(resp.read().decode("utf-8"))
            author = (meta.get("author_name") or "").lower()
            yt_title = (meta.get("title") or "").lower()
            item_title = (item.get("title") or "").lower()
            item_source = (item.get("source") or "").lower()

            # Alleen video's van Peter Vroon / Vroonphoto zelf (geen externe bands/kanalen zoals bzbo)
            if "vroon" in author or "vroonphotomotion" in author:
                return True
            if item_source == "petervroon.nl":
                return True
            if "apeldoorn direct" in author and (
                "apeldoorn vroeg" in yt_title
                or "apeldoorn vroeg" in item_title
                or "peter vroon" in yt_title
                or "karelogie" in yt_title
            ):
                return True
            if "peter vroon" in yt_title or "karelogie" in yt_title:
                return True
            return False
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403, 404):
            return False
        return True
    except Exception:
        return True


def _photo_base_key(url: str) -> str:
    fname = os.path.basename(url.split("?")[0]).lower()
    fname = re.sub(r"-\d+x\d+(?=\.[a-z]+$)", "", fname)
    fname = re.sub(r"-e\d{10,}(?=\.[a-z]+$)", "", fname)
    fname = re.sub(r"-scaled(?=\.[a-z]+$)", "", fname)
    return fname


def _get_remote_file_size(url: str) -> int:
    try:
        req = urllib.request.Request(url, method="HEAD", headers=HEADERS)
        with urllib.request.urlopen(req, timeout=8, context=CTX) as resp:
            return int(resp.headers.get("Content-Length", "0") or "0")
    except Exception:
        return 0


def deduplicate_photos(items: list) -> list:
    """Verwijdert dubbele foto's en behoudt alleen de versie met de hoogste resolutie/bestandsgrootte."""
    import collections
    by_key = collections.defaultdict(list)
    for it in items:
        if it.get("type") == "photo" and it.get("full_url"):
            by_key[_photo_base_key(it["full_url"])].append(it)

    remove_ids = set()
    for group in by_key.values():
        if len(group) <= 1:
            continue
        scored = []
        for it in group:
            u = it["full_url"]
            sz = _get_remote_file_size(u)
            is_orig = 0 if re.search(r"(-scaled|-e\d{10,}|-\d+x\d+)\.[a-z]+$", u, re.I) else 1
            scored.append((sz, is_orig, it))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        for _, _, loser in scored[1:]:
            remove_ids.add(loser["id"])

    if remove_ids:
        print(f"🖼️ {len(remove_ids)} dubbele foto's met lagere resolutie verwijderd.")
    return [i for i in items if i.get("id") not in remove_ids]


def filter_available_videos(items):
    videos = [i for i in items if i.get("type") == "video" and i.get("embed_id")]
    if not videos:
        return items
    bad_ids = set()

    def _check(v):
        return v["id"], check_youtube_video(v["embed_id"], v)

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
        for vid, ok in ex.map(_check, videos):
            if not ok:
                bad_ids.add(vid)

    if bad_ids:
        print(f"🧹 {len(bad_ids)} privé/externe video's verwijderd.")
    return [i for i in items if i.get("id") not in bad_ids]


# Voeg hier openbare Telegram-kanaalnamen toe (zonder @ of https://t.me/)
TELEGRAM_CHANNELS = ["vroonphoto_archief"]


def fetch_telegram_channels(channels: list, seen_urls: set) -> list:
    """Haalt foto's en berichten op uit openbare Telegram-kanalen via t.me/s/<kanaal>."""
    found_items = []
    for ch in channels:
        slug = ch.strip().lstrip("@").replace("https://t.me/s/", "").replace("https://t.me/", "").strip("/")
        if not slug:
            continue
        print(f"✈️ Ophalen Telegram-kanaal @{slug}...")
        try:
            page_html = fetch_text(f"https://t.me/s/{slug}")
        except Exception as e:
            print(f"  ⚠️ Telegram @{slug} fout: {e}")
            continue

        # Splits per berichtblok
        blocks = page_html.split('class="tgme_widget_message ')
        for blk in blocks[1:]:
            post_m = re.search(r'data-post="([^"]+)"', blk)
            post_ref = post_m.group(1) if post_m else f"{slug}/0"
            post_url = f"https://t.me/{post_ref}"

            date_m = re.search(r'<time[^>]+datetime="([^"]+)"', blk)
            iso_date = date_m.group(1) if date_m else datetime.now(timezone.utc).isoformat()
            df = parse_date_fields(iso_date)

            txt_m = re.search(r'class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>', blk, re.S)
            caption = clean_text(txt_m.group(1)) if txt_m else ""
            title = caption.split(".")[0][:120].strip() if caption else f"Telegram {slug}"

            photo_urls = re.findall(r"tgme_widget_message_photo_wrap[^>]+style=\"[^\"]*background-image:url\('([^']+)'\)", blk)
            for idx, purl in enumerate(photo_urls):
                if purl in seen_urls:
                    continue
                seen_urls.add(purl)
                item_title = title if idx == 0 else f"{title} ({idx + 1})"
                found_items.append({
                    "id": f"tg-{post_ref.replace('/', '-')}-{idx}",
                    "type": "photo",
                    "title": item_title,
                    **df,
                    "category": categorize_item(item_title, caption, post_url, "Telegram"),
                    "source": f"Telegram (@{slug})",
                    "thumb_url": purl,
                    "full_url": purl,
                    "embed_id": None,
                    "post_url": post_url,
                    "description": caption[:180],
                })
    return found_items


def main():
    out_path = os.path.join(os.path.dirname(__file__), "..", "data", "archive.json")
    items = []
    seen_urls = set()
    yt_ids_found = set()

    # Bestaande archiefdata inladen zodat eerdere items behouden blijven bij tijdelijke netwerkfouten
    if os.path.exists(out_path):
        try:
            with open(out_path, "r", encoding="utf-8") as f:
                existing = json.load(f).get("items", [])
            for it in existing:
                u = it.get("full_url")
                if u and u not in seen_urls:
                    seen_urls.add(u)
                    items.append(it)
                    if it.get("embed_id"):
                        yt_ids_found.add(it["embed_id"])
            print(f"📦 Bestaand archief geladen: {len(items)} items")
        except Exception as e:
            print(f"  ⚠️ Kon bestaand archief niet laden: {e}")

    # 1. petervroon.nl posts & pages
    print("📥 Ophalen petervroon.nl posts & pages...")
    pv_post_map = {}
    for endpoint in ["posts", "pages"]:
        try:
            data, _ = fetch_json(f"https://petervroon.nl/wp-json/wp/v2/{endpoint}?per_page=100")
            for p in data:
                pid = p["id"]
                ptitle = clean_text(p.get("title", {}).get("rendered", ""))
                pcontent = p.get("content", {}).get("rendered", "")
                pexcerpt = clean_text(p.get("excerpt", {}).get("rendered", ""))
                plink = p.get("link", "")
                pv_post_map[pid] = {
                    "title": ptitle,
                    "link": plink,
                    "excerpt": pexcerpt or clean_text(pcontent)[:180],
                }
                for yid in extract_youtube_ids(pcontent):
                    yt_ids_found.add(yid)
                    yt_url = f"https://www.youtube.com/watch?v={yid}"
                    if yt_url not in seen_urls:
                        seen_urls.add(yt_url)
                        df = parse_date_fields(p.get("date", "2023-01-01"))
                        items.append({
                            "id": f"yt-{yid}",
                            "type": "video",
                            "title": ptitle or f"Video {yid}",
                            **df,
                            "category": categorize_item(ptitle, pexcerpt, plink, "YouTube"),
                            "source": "YouTube",
                            "thumb_url": f"https://i.ytimg.com/vi/{yid}/hqdefault.jpg",
                            "full_url": yt_url,
                            "embed_id": yid,
                            "post_url": plink,
                            "description": pexcerpt[:180],
                        })
        except Exception as e:
            print(f"  ⚠️ petervroon.nl {endpoint} fout: {e}")

    # 2. petervroon.nl media
    print("📸 Ophalen petervroon.nl media bibliotheek...")
    pv_media = fetch_wp_paginated("https://petervroon.nl/wp-json/wp/v2/media?per_page=100", max_workers=4)
    print(f"  petervroon.nl media opgehaald: {len(pv_media)}")
    for m in pv_media:
        mtype = m.get("media_type", "image")
        src = m.get("source_url", "")
        if not src or src in seen_urls or mtype not in ("image", "video"):
            continue
        raw_title = clean_text(m.get("title", {}).get("rendered", ""))
        alt = clean_text(m.get("alt_text", ""))
        caption = clean_text(m.get("caption", {}).get("rendered", ""))
        if "portfolio caption" in f"{raw_title} {alt} {caption}".lower():
            continue
        seen_urls.add(src)
        parent = pv_post_map.get(m.get("post"), {})
        title = alt or caption or normalize_filename_title(raw_title)
        if re.match(r"^(IMG|DSC|_DSC|P\d|Screenshot|photo|image)[ _-]?\d*", title, re.I) and parent.get("title"):
            title = f"{parent['title']} ({raw_title})"
        elif not title:
            title = parent.get("title") or "Peter Vroon Foto"

        sizes = m.get("media_details", {}).get("sizes", {})
        thumb = (
            sizes.get("medium_large", {}).get("source_url")
            or sizes.get("medium", {}).get("source_url")
            or sizes.get("large", {}).get("source_url")
            or src
        )
        df = parse_date_fields(m.get("date", "2020-01-01"))
        cat = categorize_item(title, f"{parent.get('title', '')} {caption}", src, "petervroon.nl")
        items.append({
            "id": f"pv-{m['id']}",
            "type": "video" if mtype == "video" else "photo",
            "title": title[:120],
            **df,
            "category": cat,
            "source": "petervroon.nl",
            "thumb_url": thumb,
            "full_url": src,
            "embed_id": None,
            "post_url": parent.get("link") or src,
            "description": (caption or parent.get("excerpt") or "")[:180],
        })

    # 3. Apeldoorn Direct artikelen (voor YouTube video's en artikel-koppeling)
    print("📰 Ophalen Apeldoorn Direct artikelen (Peter Vroon & Apeldoorn Vroeg)...")
    ad_post_map = {}
    for query in ["Apeldoorn Vroeg", "Peter Vroon", "Vroonphoto"]:
        q_enc = urllib.parse.quote(query)
        posts = fetch_wp_paginated(f"https://www.apeldoorndirect.nl/wp-json/wp/v2/posts?search={q_enc}&per_page=50", max_workers=5)
        print(f"  Apeldoorn Direct '{query}': {len(posts)} artikelen")
        for post in posts:
            pid = post["id"]
            ptitle = clean_text(post.get("title", {}).get("rendered", ""))
            plink = post.get("link", "")
            pcontent = post.get("content", {}).get("rendered", "")
            pexcerpt = clean_text(post.get("excerpt", {}).get("rendered", ""))
            ad_post_map[pid] = {"title": ptitle, "link": plink, "excerpt": pexcerpt}
            df = parse_date_fields(post.get("date", "2020-01-01"))

            for yid in extract_youtube_ids(pcontent):
                yt_ids_found.add(yid)
                yt_url = f"https://www.youtube.com/watch?v={yid}"
                if yt_url not in seen_urls:
                    seen_urls.add(yt_url)
                    items.append({
                        "id": f"ad-yt-{yid}",
                        "type": "video",
                        "title": ptitle or f"Video {yid}",
                        **df,
                        "category": categorize_item(ptitle, pexcerpt, plink, "Apeldoorn Direct"),
                        "source": "YouTube / Apeldoorn Direct",
                        "thumb_url": f"https://i.ytimg.com/vi/{yid}/hqdefault.jpg",
                        "full_url": yt_url,
                        "embed_id": yid,
                        "post_url": plink,
                        "description": pexcerpt[:180],
                    })

    # 4. Apeldoorn Direct media bibliotheek (4.000+ foto's van Peter Vroon / Vroonphoto)
    print("📸 Ophalen Apeldoorn Direct media bibliotheek (Peter Vroon / Vroonphoto)...")
    ad_media_all = []
    for query in ["Peter Vroon", "Vroonphoto"]:
        q_enc = urllib.parse.quote(query)
        rows = fetch_wp_paginated(f"https://www.apeldoorndirect.nl/wp-json/wp/v2/media?search={q_enc}&per_page=100", max_workers=2)
        print(f"  Apeldoorn Direct media '{query}': {len(rows)} items")
        ad_media_all.extend(rows)

    for m in ad_media_all:
        mtype = m.get("media_type", "image")
        src = m.get("source_url", "")
        if not src or src in seen_urls or mtype not in ("image", "video"):
            continue
        raw_title = clean_text(m.get("title", {}).get("rendered", ""))
        alt = clean_text(m.get("alt_text", ""))
        caption = clean_text(m.get("caption", {}).get("rendered", ""))
        blob = f"{raw_title} {alt} {caption} {src}".lower()
        if not any(k in blob for k in ["vroon", "vroonphoto", "vroophoto"]):
            continue
        seen_urls.add(src)
        parent = ad_post_map.get(m.get("post"), {})
        title = alt or caption or normalize_filename_title(raw_title) or parent.get("title") or "Peter Vroon (Apeldoorn Direct)"
        sizes = m.get("media_details", {}).get("sizes", {})
        thumb = (
            sizes.get("medium_large", {}).get("source_url")
            or sizes.get("medium", {}).get("source_url")
            or sizes.get("large", {}).get("source_url")
            or src
        )
        df = parse_date_fields(m.get("date", "2020-01-01"))
        cat = categorize_item(title, f"{parent.get('title', '')} {caption}", src, "Apeldoorn Direct")
        items.append({
            "id": f"ad-m-{m['id']}",
            "type": "video" if mtype == "video" else "photo",
            "title": title[:120],
            **df,
            "category": cat,
            "source": "Apeldoorn Direct",
            "thumb_url": thumb,
            "full_url": src,
            "embed_id": None,
            "post_url": parent.get("link") or src,
            "description": (caption or parent.get("excerpt") or "")[:180],
        })

    # 5. Regionale dag-/weekbladen, muziekmedia & podia (GIGANT, BluesMagazine, Maxazine, Stedendriehoek, ApeldoornActueel, Apeldoorn.photo)
    external_wp_sites = [
        {"name": "GIGANT.nl", "base": "https://www.gigant.nl", "cat": "Muziek"},
        {"name": "BluesMagazine.nl", "base": "https://www.bluesmagazine.nl", "cat": "Muziek"},
        {"name": "Maxazine.nl", "base": "https://www.maxazine.nl", "cat": "Muziek"},
        {"name": "ApeldoornActueel.nl", "base": "https://www.apeldoornactueel.nl", "cat": "Journalistiek & Stad"},
        {"name": "Nieuwsblad Stedendriehoek", "base": "https://www.stedendriehoek.nl", "cat": "Journalistiek & Stad"},
        {"name": "Apeldoorn Photo", "base": "https://apeldoorn.photo", "cat": "Exposities & Projecten"},
    ]
    strict_pv_re = re.compile(r"(peter[\s._-]*vroon|vroonphoto|vroonphotomotion|bluescafevroon)", re.I)

    for site in external_wp_sites:
        print(f"🌐 Ophalen {site['name']}...")
        ext_post_map = {}
        for pq in ["Peter Vroon", "Vroonphoto"]:
            q_enc = urllib.parse.quote(pq)
            posts = fetch_wp_paginated(f"{site['base']}/wp-json/wp/v2/posts?search={q_enc}&per_page=50", max_workers=2)
            for post in posts:
                pid = post.get("id")
                ptitle = clean_text(post.get("title", {}).get("rendered", ""))
                plink = post.get("link", "")
                pcontent = post.get("content", {}).get("rendered", "")
                pexcerpt = clean_text(post.get("excerpt", {}).get("rendered", ""))
                ext_post_map[pid] = {"title": ptitle, "link": plink, "excerpt": pexcerpt}
                df = parse_date_fields(post.get("date", "2020-01-01"))
                for yid in extract_youtube_ids(pcontent):
                    yt_ids_found.add(yid)
                    yt_url = f"https://www.youtube.com/watch?v={yid}"
                    if yt_url not in seen_urls:
                        seen_urls.add(yt_url)
                        items.append({
                            "id": f"ext-yt-{yid}",
                            "type": "video",
                            "title": ptitle or f"Video {yid}",
                            **df,
                            "category": site["cat"],
                            "source": f"YouTube / {site['name']}",
                            "thumb_url": f"https://i.ytimg.com/vi/{yid}/hqdefault.jpg",
                            "full_url": yt_url,
                            "embed_id": yid,
                            "post_url": plink,
                            "description": pexcerpt[:180],
                        })

        for mq in ["Peter Vroon", "Vroonphoto", "Vroon"]:
            q_enc = urllib.parse.quote(mq)
            m_rows = fetch_wp_paginated(f"{site['base']}/wp-json/wp/v2/media?search={q_enc}&per_page=100", max_workers=2)
            for m in m_rows:
                mtype = m.get("media_type", "image")
                src = m.get("source_url", "")
                if not src or src in seen_urls or mtype not in ("image", "video"):
                    continue
                raw_title = clean_text(m.get("title", {}).get("rendered", ""))
                alt = clean_text(m.get("alt_text", ""))
                caption = clean_text(m.get("caption", {}).get("rendered", ""))
                blob = f"{raw_title} {alt} {caption} {src}"
                if not strict_pv_re.search(blob):
                    continue
                seen_urls.add(src)
                parent = ext_post_map.get(m.get("post"), {})
                title = alt or caption or normalize_filename_title(raw_title) or parent.get("title") or f"{site['name']} (Peter Vroon)"
                sizes = m.get("media_details", {}).get("sizes", {})
                thumb = (
                    sizes.get("medium_large", {}).get("source_url")
                    or sizes.get("medium", {}).get("source_url")
                    or sizes.get("large", {}).get("source_url")
                    or src
                )
                df = parse_date_fields(m.get("date", "2020-01-01"))
                items.append({
                    "id": f"ext-{site['name'][:4].lower()}-{m['id']}",
                    "type": "video" if mtype == "video" else "photo",
                    "title": title[:120],
                    **df,
                    "category": site["cat"],
                    "source": site["name"],
                    "thumb_url": thumb,
                    "full_url": src,
                    "embed_id": None,
                    "post_url": parent.get("link") or m.get("link") or src,
                    "description": (caption or parent.get("excerpt") or "")[:180],
                })

    # 6. YouTube RSS feed van Peter Vroon (incl. eigen kanaal UCvQyJWhwgdnKs30pndTcu3Q)
    channel_ids = {"UCvQyJWhwgdnKs30pndTcu3Q"}
    for yid in list(yt_ids_found)[:5]:
        try:
            html_page = fetch_text(f"https://www.youtube.com/watch?v={yid}")
            m = re.search(r'"channelId":"(UC[a-zA-Z0-9_-]+)"', html_page)
            if m:
                channel_ids.add(m.group(1))
        except Exception:
            pass

    # Zoek ook direct op YouTube naar WaldenaarsWereld, De Waldenaars & Danny & Peter (Peter Vroon)
    yt_search_ids = set()
    for yq in [
        "WaldenaarsWereld",
        "De Waldenaars Peter Vroon",
        "Danny en Peter podcast Peter Vroon",
        "Danny & Peter De tijdlozen",
        "Karelogie",
        "Karelogie Peter Vroon",
        "Karel spreekt Peter Vroon",
        "Karel in gesprek Peter Vroon",
    ]:
        try:
            s_html = fetch_text(f"https://www.youtube.com/results?search_query={urllib.parse.quote(yq)}")
            for vid in re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', s_html):
                yt_search_ids.add(vid)
        except Exception as e:
            print(f"  ⚠️ YouTube zoekopdracht ({yq}) fout: {e}")

    for vid in yt_search_ids:
        yt_url = f"https://www.youtube.com/watch?v={vid}"
        if yt_url in seen_urls:
            continue
        try:
            o_data, _ = fetch_json(f"https://www.youtube.com/oembed?url={urllib.parse.quote(yt_url)}&format=json")
            author = (o_data.get("author_name") or "").lower()
            vtitle = o_data.get("title") or ""
            if "vroon" not in author:
                continue
            w_html = fetch_text(yt_url)
            dm = re.search(r'"publishDate":"(\d{4}-\d{2}-\d{2})', w_html) or re.search(r'itemprop="datePublished" content="(\d{4}-\d{2}-\d{2})', w_html)
            pub_date = dm.group(1) if dm else "2023-01-01"
            seen_urls.add(yt_url)
            df = parse_date_fields(pub_date)
            items.append({
                "id": f"yt-search-{vid}",
                "type": "video",
                "title": vtitle,
                **df,
                "category": categorize_item(vtitle, vtitle, yt_url, "YouTube"),
                "source": "YouTube (Peter Vroon)",
                "thumb_url": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                "full_url": yt_url,
                "embed_id": vid,
                "post_url": yt_url,
                "description": f"YouTube video van {o_data.get('author_name', 'Peter Vroon')}",
            })
        except Exception:
            pass

    for cid in channel_ids:
        print(f"🎬 Ophalen YouTube RSS feed voor kanaal {cid}...")
        try:
            xml_str = fetch_text(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}")
            root = ET.fromstring(xml_str)
            ns = {"atom": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015", "media": "http://search.yahoo.com/mrss/"}
            author_el = root.find("atom:author/atom:name", ns)
            author_name = author_el.text if author_el is not None else ""
            if "vroon" not in author_name.lower():
                continue
            for entry in root.findall("atom:entry", ns):
                vid_el = entry.find("yt:videoId", ns)
                if vid_el is None:
                    continue
                yid = vid_el.text
                yt_url = f"https://www.youtube.com/watch?v={yid}"
                if yt_url in seen_urls:
                    continue
                seen_urls.add(yt_url)
                vtitle = entry.findtext("atom:title", default="", namespaces=ns)
                pub = entry.findtext("atom:published", default="2023-01-01", namespaces=ns)
                desc = entry.findtext("media:group/media:description", default="", namespaces=ns)
                df = parse_date_fields(pub)
                items.append({
                    "id": f"yt-rss-{yid}",
                    "type": "video",
                    "title": vtitle,
                    **df,
                    "category": categorize_item(vtitle, desc, yt_url, "YouTube"),
                    "source": "YouTube (Peter Vroon)",
                    "thumb_url": f"https://i.ytimg.com/vi/{yid}/hqdefault.jpg",
                    "full_url": yt_url,
                    "embed_id": yid,
                    "post_url": yt_url,
                    "description": clean_text(desc)[:180],
                })
        except Exception as e:
            print(f"  ⚠️ YouTube RSS fout: {e}")

    if TELEGRAM_CHANNELS:
        tg_items = fetch_telegram_channels(TELEGRAM_CHANNELS, seen_urls)
        items.extend(tg_items)
        if tg_items:
            print(f"  ✈️ {len(tg_items)} Telegram-items toegevoegd.")

    items = deduplicate_photos(items)
    items = filter_available_videos(items)
    items.sort(key=lambda x: x["date"], reverse=True)

    out_path = os.path.join(os.path.dirname(__file__), "..", "data", "archive.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total": len(items),
        "photos": sum(1 for i in items if i["type"] == "photo"),
        "videos": sum(1 for i in items if i["type"] == "video"),
        "items": items,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)

    print(f"✅ Klaar! {payload['total']} items opgeslagen ({payload['photos']} foto's, {payload['videos']} video's) -> {out_path}")


if __name__ == "__main__":
    main()
