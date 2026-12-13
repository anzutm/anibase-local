# anibase/integrations/lendrive.py
"""Integrasi scraper dan direct link Lendrive (lendrive.web.id).

Menyediakan fungsi pencarian anime, parsing daftar episode dari postingan anime/hub,
parsing tautan unduhan (spesialisasi x265/HEVC Dual Subtitle Indonesia & English
dengan berbagai resolusi: 1080p, 720p, 480p, 10-bit), dan resolusi tautan langsung
(direct download) untuk file hosting seperti Pixeldrain dan Mediafire.
"""

import os
import re
import html
import time
import json
import hashlib
import urllib.parse
from typing import Optional, List, Dict, Any

import requests
from anibase.constants import CACHE_DIR
from anibase.logging import app_log
from anibase.settings import load_settings
from anibase.utils import (
    validate_external_provider_url,
    safe_provider_get,
    host_matches_allowlist,
    get_lendrive_allowed_hosts,
    is_lendrive_provider_url,
)
from anibase.integrations.samehadaku import (
    resolve_mediafire_direct_url,
    get_pixeldrain_file_info,
)

LENDRIVE_DEFAULT_BASE_URL = "https://lendrive.web.id"
DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
DEFAULT_TIMEOUT = 15
CACHE_TTL_SECONDS = 3600  # 1 jam


def get_lendrive_base_url() -> str:
    """Mengambil base URL Lendrive dari settings jika ada, atau menggunakan default."""
    try:
        st = load_settings()
        custom = st.get("lendrive_base_url", "").strip()
        if custom and (custom.startswith("http://") or custom.startswith("https://")):
            return custom.rstrip("/")
    except Exception:
        pass
    return LENDRIVE_DEFAULT_BASE_URL


def _get_cache_dir() -> str:
    cache_path = os.path.join(CACHE_DIR, "lendrive")
    try:
        os.makedirs(cache_path, exist_ok=True)
    except OSError:
        pass
    return cache_path


def _get_cached_data(cache_key: str) -> Optional[Any]:
    cache_file = os.path.join(_get_cache_dir(), f"{cache_key}.json")
    if not os.path.isfile(cache_file):
        return None
    try:
        mtime = os.path.getmtime(cache_file)
        if time.time() - mtime > CACHE_TTL_SECONDS:
            return None
        with open(cache_file, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as error:
        app_log(f"Failed to read Lendrive cache: {error}", "DEBUG")
        return None


_LAST_LENDRIVE_CHALLENGE = False


def is_lendrive_challenge_page(html_text: str, status_code: int = 200) -> bool:
    """Mengecek apakah respon HTML adalah gerbang verifikasi bot/WAF challenge."""
    if status_code in (403, 503):
        return True
    if not html_text:
        return False
    low = html_text.lower()
    return (
        "please wait while your request is being verified" in low
        or "<title>one moment, please...</title>" in low
        or "just a moment..." in low
        or "wsidchk" in low
        or "wssplashchk" in low
        or "cf-browser-verification" in low
    )


def get_lendrive_challenge_status() -> bool:
    """Mengembalikan status apakah request terakhir terhambat WAF challenge."""
    global _LAST_LENDRIVE_CHALLENGE
    return bool(_LAST_LENDRIVE_CHALLENGE)


def set_lendrive_challenge_status(status: bool) -> None:
    """Menyetel status challenge Lendrive."""
    global _LAST_LENDRIVE_CHALLENGE
    _LAST_LENDRIVE_CHALLENGE = bool(status)


def clear_lendrive_cache() -> int:
    """Membersihkan seluruh berkas cache Lendrive di disk."""
    cache_dir = _get_cache_dir()
    count = 0
    try:
        for f in os.listdir(cache_dir):
            fp = os.path.join(cache_dir, f)
            if os.path.isfile(fp) and f.endswith(".json"):
                try:
                    os.remove(fp)
                    count += 1
                except OSError:
                    pass
    except OSError:
        pass
    return count


def _set_cached_data(cache_key: str, data: Any) -> None:
    if not data:
        return
    cache_file = os.path.join(_get_cache_dir(), f"{cache_key}.json")
    try:
        from anibase.utils import atomic_write_json_file
        atomic_write_json_file(cache_file, data, "Lendrive cache", ensure_ascii=False)
    except Exception as error:
        app_log(f"Failed to write Lendrive cache: {error}", "DEBUG")


def _get_headers() -> Dict[str, str]:
    headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "id,en-US;q=0.9,en;q=0.8",
        "Referer": get_lendrive_base_url(),
    }
    try:
        settings = load_settings()
        ua = str(settings.get("lendrive_user_agent") or "").strip()
        if ua:
            headers["User-Agent"] = ua
        cookie = str(settings.get("lendrive_cookie") or "").strip()
        if cookie:
            if "=" not in cookie:
                cookie = f"wssplashchk={cookie}"
            headers["Cookie"] = cookie
    except Exception:
        pass
    return headers


def clean_lendrive_title(raw_title: str) -> str:
    """Membersihkan judul anime dari tag rilis seperti [Dual Subs], [HEVC], Sub Indo, dll."""
    title = html.unescape(raw_title or "").strip()
    # Hapus tag kurung siku di awal/akhir
    title = re.sub(r'\[(?:LENDRIVE|Dual\s*Subs?|HEVC|x265|1080p|720p|480p|10bit|Batch|BD|BluRay)[^\]]*\]', '', title, flags=re.I)
    # Hapus pola episode spesifik di belakang judul, misal " - Ep 07 (Dual subs)..."
    title = re.sub(r'\s*(?:[-–—]\s*)?(?:Ep|Eps|Episode)\s*[-_.]?\s*\d+(?:\.\d+)?.*$', '', title, flags=re.I)
    # Hapus pola dash diikuti nomor episode di akhir judul, misal " - 07" atau " – 2"
    title = re.sub(r'\s*[-–—]\s*\d{1,4}(?:\.\d+)?\s*$', '', title)
    # Hapus suffix umum Lendrive/Samehadaku
    title = re.sub(r'\s*(?:[-–—]\s*)?(?:Dual\s*Subs?|Subtitle\s*Indonesia|Sub\s*Indo|Lendrive|HEVC|x265).*$', '', title, flags=re.I)
    # Hapus sisa kurung buka/strip/simbol di akhir
    title = re.sub(r'[\s\-–—\(\[\{]+$', '', title).strip()
    return title


def extract_lendrive_episode_number(text: str) -> Optional[str]:
    """Ekstraksi nomor episode dari string judul atau link Lendrive."""
    patterns = [
        r'\b(?:Ep|Eps|Episode)\s*[-_.]?\s*(\d+(?:\.\d+)?)\b',
        r'[-_]\s*(\d{1,4})\s*(?:\[|\(|\.mkv|\.mp4|$)',
        r'[-_]ep(?:isode)?[-_](\d+)',
        r'\b(\d{1,3})\s*(?:Dual\s*Subs?|HEVC)',
    ]
    for p in patterns:
        m = re.search(p, text, re.I)
        if m:
            val = m.group(1).lstrip("0") or "0"
            return val
    return None


def _parse_lendrive_post_cards(html_text: str) -> List[Dict[str, Any]]:
    """Helper untuk mem-parsing kartu artikel/postingan dari HTML Lendrive."""
    results = []
    seen_urls = set()

    # 1. Target section utama: jika ada "releases latesthome" (Update x265/HEVC), prioritaskan itu
    m_latest = re.search(
        r'(<div[^>]*class=["\'][^"\']*releases\s+latesthome[^"\']*["\'][\s\S]*?)(?:<div[^>]*class=["\'][^"\']*bixbox[^"\']*["\']|<footer|$)',
        html_text,
    )
    if m_latest:
        section_html = m_latest.group(1)
    else:
        # Fallback ke listupd (misal di halaman search atau filter arsip)
        m_list = re.search(
            r'(<div[^>]*class=["\'][^"\']*listupd[^"\']*["\'][\s\S]*?)(?:<div[^>]*class=["\'][^"\']*bixbox[^"\']*["\']|<footer|$)',
            html_text,
        )
        if m_list:
            section_html = m_list.group(1)
        else:
            section_html = html_text

    # 2. Temukan semua <article>...</article>
    articles = re.findall(r'<article[^>]*>([\s\S]*?)</article>', section_html)
    if not articles:
        # Fallback pencarian kontainer post-item / box-item jika format tema berbeda
        articles = re.findall(
            r'<(?:article|div)[^>]*class=["\'][^"\']*(?:post-item|bsx|box-item)[^"\']*["\'][^>]*>([\s\S]*?)</(?:article|div)>',
            section_html,
        )

    for card in articles:
        # Link & URL
        a_m = re.search(r'<a\s+[^>]*href=["\']([^"\']+)["\']', card)
        if not a_m:
            continue
        href = a_m.group(1).strip()

        # Validasi URL agar bukan navigasi / filter / kategori / tombol "View All"
        if not href or href in seen_urls:
            continue
        if any(ign in href for ign in ("/tag/", "/category/", "/author/", "/feed/", "wp-json", "comments", "?status=", "?order=")):
            continue
        if href.rstrip("/").endswith("/anime") and "?" in href:
            continue

        seen_urls.add(href)

        # Title extraction:
        # 1. Cek <div class="tt">
        clean_title = ""
        tt_m = re.search(r'<div[^>]*class=["\'][^"\']*\btt\b[^"\']*["\'][^>]*>([\s\S]*?)</div>', card)
        if tt_m:
            tt_inner = tt_m.group(1)
            tt_clean = re.sub(r'<h[1-6][^>]*>[\s\S]*?</h[1-6]>', '', tt_inner)
            tt_clean = html.unescape(re.sub(r'<[^>]+>', '', tt_clean)).strip()
            if tt_clean:
                clean_title = tt_clean

        # 2. Cek <h2 itemprop="headline"> atau <h2/h3>
        raw_headline = ""
        h_m = re.search(r'<h[1-6][^>]*itemprop=["\']headline["\'][^>]*>([\s\S]*?)</h[1-6]>', card)
        if not h_m:
            h_m = re.search(r'<h[1-6][^>]*class=["\'][^"\']*(?:entry-title|title)[^"\']*["\'][^>]*>([\s\S]*?)</h[1-6]>', card)
        if not h_m:
            h_m = re.search(r'<h[1-6][^>]*>([\s\S]*?)</h[1-6]>', card)
        if h_m:
            raw_headline = html.unescape(re.sub(r'<[^>]+>', '', h_m.group(1))).strip()

        # 3. Cek title attribute di <a>
        title_attr_m = re.search(r'<a\s+[^>]*title=["\']([^"\']+)["\']', card)
        title_attr = html.unescape(title_attr_m.group(1)).strip() if title_attr_m else ""

        full_raw_title = raw_headline or title_attr or clean_title
        if not clean_title:
            clean_title = clean_lendrive_title(full_raw_title)
        else:
            clean_title = clean_lendrive_title(clean_title)

        if not clean_title:
            continue

        # Thumbnail extraction
        img_src = ""
        img_m = re.search(r'<img\s+[^>]*?\bsrc=["\']([^"\']+)["\']', card)
        if img_m:
            img_src = img_m.group(1).strip()
        if not img_src or "data:image" in img_src:
            data_src_m = re.search(r'data-(?:lazy-)?src=["\']([^"\']+)["\']', card)
            if data_src_m:
                img_src = data_src_m.group(1).strip()
        if not img_src or "data:image" in img_src:
            srcset_m = re.search(r'srcset=["\']([^"\']+)["\']', card)
            if srcset_m:
                first_src = srcset_m.group(1).split(",")[0].strip().split(" ")[0].strip()
                if first_src and "data:image" not in first_src:
                    img_src = first_src

        # Episode number & batch detection
        ep_m = re.search(r'<span[^>]*class=["\'][^"\']*\bepx\b[^"\']*["\'][^>]*>([\s\S]*?)</span>', card)
        ep_badge_text = html.unescape(re.sub(r'<[^>]+>', '', ep_m.group(1))).strip() if ep_m else ""

        ep_num = extract_lendrive_episode_number(ep_badge_text) or extract_lendrive_episode_number(full_raw_title) or extract_lendrive_episode_number(href)
        is_batch = bool(re.search(r'\bbatch\b', full_raw_title, re.I) or "/batch/" in href or "batch" in ep_badge_text.lower())
        is_episode = bool(ep_num and not is_batch)
        is_anime = not is_episode and not is_batch

        # Release date / time label (e.g. "22 hours ago")
        date_m = re.search(r'<span[^>]*class=["\'][^"\']*\bdatex\b[^"\']*["\'][^>]*>([\s\S]*?)</span>', card)
        released_on = html.unescape(re.sub(r'<[^>]+>', '', date_m.group(1))).strip() if date_m else ""

        # Format label (x265 HEVC / DualSubs)
        has_hevc = bool(re.search(r'hevc|x265', full_raw_title, re.I))
        has_dualsubs = bool(re.search(r'dual\s*subs?', full_raw_title, re.I))
        badge_label = "x265 HEVC" if has_hevc else "Anime"
        if has_dualsubs:
            badge_label += " (DualSubs)"

        results.append({
            "title": clean_title,
            "raw_title": full_raw_title,
            "url": href,
            "thumbnail": img_src,
            "episode": f"Episode {ep_num}" if ep_num else (ep_badge_text or ("Batch" if is_batch else "")),
            "episode_number": ep_num,
            "released_on": released_on,
            "is_batch": is_batch,
            "is_episode": is_episode,
            "is_anime": is_anime,
            "format_badge": badge_label,
            "provider": "lendrive",
        })

    return results


def search_lendrive(query: str, timeout: int = DEFAULT_TIMEOUT) -> List[Dict[str, Any]]:
    """Cari anime di Lendrive berdasarkan judul."""
    global _LAST_LENDRIVE_CHALLENGE
    clean_query = str(query or "").strip()
    if not clean_query:
        return []

    cache_key = "search_" + hashlib.md5(clean_query.lower().encode("utf-8")).hexdigest()
    cached = _get_cached_data(cache_key)
    if cached is not None:
        return cached

    base_url = get_lendrive_base_url()
    search_url = f"{base_url}/?s={urllib.parse.quote_plus(clean_query)}"
    results = []

    try:
        response = safe_provider_get(
            search_url,
            headers=_get_headers(),
            timeout=timeout,
            allowed_hosts=get_lendrive_allowed_hosts(),
            requester=requests.get,
        )
        if is_lendrive_challenge_page(response.text, response.status_code):
            _LAST_LENDRIVE_CHALLENGE = True
            app_log(f"Lendrive search received WAF anti-bot verification challenge (HTTP {response.status_code})", "WARN")
            return []
        if response.status_code == 200:
            _LAST_LENDRIVE_CHALLENGE = False
            results = _parse_lendrive_post_cards(response.text)
        else:
            app_log(f"Lendrive search returned HTTP {response.status_code} for query: {clean_query}", "WARN")
    except Exception as error:
        app_log(f"Lendrive search network error: {error}", "ERROR")

    if results:
        _set_cached_data(cache_key, results)
    return results


def get_lendrive_latest_episodes(page: int = 1, timeout: int = DEFAULT_TIMEOUT, force_refresh: bool = False) -> List[Dict[str, Any]]:
    """Mengambil rilisan anime/episode terbaru dari Lendrive."""
    global _LAST_LENDRIVE_CHALLENGE
    cache_key = f"latest_page_{page}"
    if not force_refresh:
        cached = _get_cached_data(cache_key)
        if cached is not None:
            return cached

    base_url = get_lendrive_base_url()
    url = f"{base_url}/page/{page}/" if page > 1 else f"{base_url}/"

    results = []
    try:
        response = safe_provider_get(
            url,
            headers=_get_headers(),
            timeout=timeout,
            allowed_hosts=get_lendrive_allowed_hosts(),
            requester=requests.get,
        )
        if is_lendrive_challenge_page(response.text, response.status_code):
            _LAST_LENDRIVE_CHALLENGE = True
            app_log(f"Lendrive latest releases received WAF anti-bot verification challenge (HTTP {response.status_code})", "WARN")
            return []
        if response.status_code == 200:
            _LAST_LENDRIVE_CHALLENGE = False
            results = _parse_lendrive_post_cards(response.text)
        else:
            app_log(f"Lendrive latest releases returned HTTP {response.status_code}", "WARN")
    except Exception as error:
        app_log(f"Lendrive latest releases network error: {error}", "ERROR")

    if results:
        _set_cached_data(cache_key, results)
    return results


def _parse_lendrive_link_elements(links_html: str) -> List[Dict[str, Any]]:
    """Helper mengekstrak mirror links dan menandai direct link seperti Pixeldrain dan Mediafire."""
    links: List[Dict[str, Any]] = []
    for a_match in re.finditer(r'<a\s+[^>]*href=["\']([^"\']+)["\'][^>]*>([\s\S]*?)</a>', links_html):
        link_url = a_match.group(1).strip()
        host_name = html.unescape(re.sub(r'<[^>]+>', '', a_match.group(2))).strip()
        if not link_url or not host_name:
            continue

        # Abaikan tautan internal situs
        if is_lendrive_provider_url(link_url) and not any(k in link_url for k in ("download", "file", "drive")):
            continue

        # Deteksi apakah URL dibungkus safelink / shortener iklan
        is_safelink = any(dom in link_url.lower() for dom in (
            "sfe.ad", "ouo.io", "ouo.press", "urlwebsite.com", "shorturl", "linkvertise", "adf.ly"
        ))

        parsed_link = urllib.parse.urlparse(link_url)
        link_host = (parsed_link.hostname or "").lower()
        is_pixeldrain = not is_safelink and host_matches_allowlist(link_host, ("pixeldrain.com",))
        is_mediafire = not is_safelink and host_matches_allowlist(link_host, ("mediafire.com",))
        is_gofile = not is_safelink and host_matches_allowlist(link_host, ("gofile.io",))
        is_gdrive = not is_safelink and host_matches_allowlist(link_host, ("drive.google.com",))
        is_kraken = not is_safelink and host_matches_allowlist(link_host, ("krakenfiles.com",))

        pixeldrain_id = None
        direct_download_url = None

        if is_pixeldrain:
            pd_match = re.search(r'^/(?:u|api/file)/([a-zA-Z0-9]+)', parsed_link.path or "")
            if pd_match:
                pixeldrain_id = pd_match.group(1)
                direct_download_url = f"https://pixeldrain.com/api/file/{pixeldrain_id}?download"

        links.append({
            "host": host_name,
            "url": link_url,
            "is_direct": bool(direct_download_url),
            "is_safelink": is_safelink,
            "is_pixeldrain": is_pixeldrain,
            "is_mediafire": is_mediafire,
            "is_gofile": is_gofile,
            "is_gdrive": is_gdrive,
            "is_kraken": is_kraken,
            "pixeldrain_id": pixeldrain_id,
            "direct_download_url": direct_download_url,
        })
    return links


def get_lendrive_download_links(page_url: str, timeout: int = DEFAULT_TIMEOUT) -> List[Dict[str, Any]]:
    """Mengambil dan mem-parsing tabel/blok link unduhan dari postingan Lendrive."""
    is_valid, clean_url, _ = validate_external_provider_url(
        page_url,
        allowed_hosts=get_lendrive_allowed_hosts(),
    )
    if not is_valid:
        return []

    cache_key = "dl_links_" + hashlib.md5(clean_url.encode("utf-8")).hexdigest()
    cached = _get_cached_data(cache_key)
    if cached is not None:
        return cached

    results: List[Dict[str, Any]] = []

    try:
        response = safe_provider_get(
            clean_url,
            headers=_get_headers(),
            timeout=timeout,
            allowed_hosts=get_lendrive_allowed_hosts(),
            requester=requests.get,
        )
        if response.status_code != 200:
            app_log(f"Lendrive download links page returned HTTP {response.status_code}", "WARN")
            return []
        html_text = response.text
    except Exception as error:
        app_log(f"Lendrive download links network error: {error}", "ERROR")
        return []

    # 1. Cari kontainer download khas WordPress anime (download-box, soraurl, box-download, dl-box)
    dl_blocks = re.findall(
        r'<(?:div|section|table)[^>]*class=["\'][^"\']*(?:download|soraurl|box-download|dl-box|soraddl|links_table)[^"\']*["\'][^>]*>([\s\S]*?)</(?:div|section|table)>',
        html_text,
    )

    if not dl_blocks:
        # Fallback: ambil blok di dalam <div class="entry-content"> yang memuat resolusi
        entry_content = re.search(r'<div[^>]*class=["\'][^"\']*entry-content[^"\']*["\'][^>]*>([\s\S]*?)</div>', html_text)
        if entry_content:
            dl_blocks = [entry_content.group(1)]

    for block in dl_blocks:
        # Ekstraksi per baris kualitas: <strong>1080p HEVC DualSubs</strong> atau <b>720p</b>
        rows = re.findall(
            r'<(?:strong|b|div|span|h4)[^>]*>\s*([0-9]{3,4}p[^\s<]*.*?)\s*</(?:strong|b|div|span|h4)>\s*([\s\S]*?)(?=<(?:strong|b|div|span|h4)[^>]*>\s*[0-9]{3,4}p|$)',
            block,
            re.I,
        )
        for quality_raw, links_html in rows:
            quality = re.sub(r'<[^>]+>', '', quality_raw).strip()
            # Standarisasi kualitas: "1080p HEVC DualSubs" -> "1080p"
            q_match = re.search(r'\b(480p|720p|1080p|2160p|4k)\b', quality, re.I)
            norm_quality = q_match.group(1).lower() if q_match else quality

            # Format default Lendrive adalah HEVC (x265)
            fmt = "MKV (x265 HEVC)"
            if "mp4" in quality.lower():
                fmt = "MP4 (x265 HEVC)"

            links = _parse_lendrive_link_elements(links_html)
            if links:
                results.append({
                    "format": fmt,
                    "quality": norm_quality,
                    "quality_full": quality,
                    "is_hevc": True,
                    "is_dualsubs": "dual" in quality.lower() or "dualsubs" in quality.lower(),
                    "links": links,
                })

    # Jika parsing baris di atas belum menemukan link, coba pola <li><strong>Quality</strong>...</li>
    if not results:
        li_items = re.findall(
            r'<li[^>]*>\s*<strong[^>]*>(.*?)</strong>\s*([\s\S]*?)</li>',
            html_text,
        )
        for quality_raw, links_html in li_items:
            quality = re.sub(r'<[^>]+>', '', quality_raw).strip()
            q_match = re.search(r'\b(480p|720p|1080p|2160p|4k)\b', quality, re.I)
            if not q_match:
                continue
            norm_quality = q_match.group(1).lower()
            links = _parse_lendrive_link_elements(links_html)
            if links:
                results.append({
                    "format": "MKV (x265 HEVC)",
                    "quality": norm_quality,
                    "quality_full": quality,
                    "is_hevc": True,
                    "is_dualsubs": True,
                    "links": links,
                })

    _set_cached_data(cache_key, results)
    return results


def get_lendrive_anime_details(page_url: str, timeout: int = DEFAULT_TIMEOUT) -> Dict[str, Any]:
    """Mengambil detail anime, informasi sinopsis, poster, dan daftar episode dari pos Lendrive."""
    is_valid, clean_url, err_msg = validate_external_provider_url(
        page_url,
        allowed_hosts=get_lendrive_allowed_hosts(),
    )
    if not is_valid:
        return {"ok": False, "error": err_msg or "URL halaman tidak valid"}

    cache_key = "anime_details_" + hashlib.md5(clean_url.encode("utf-8")).hexdigest()
    cached = _get_cached_data(cache_key)
    if cached is not None:
        return cached

    try:
        response = safe_provider_get(
            clean_url,
            headers=_get_headers(),
            timeout=timeout,
            allowed_hosts=get_lendrive_allowed_hosts(),
            requester=requests.get,
        )
        if response.status_code != 200:
            return {"ok": False, "error": f"HTTP status {response.status_code}"}
        html_text = response.text
    except Exception as error:
        return {"ok": False, "error": str(error)}

    # Jika URL yang dibuka adalah halaman episode (bukan hub serial /anime/), cari link ke hub serial
    if "/anime/" not in clean_url:
        hub_link_m = re.search(r'<div[^>]*class=["\'][^"\']*nvsc[^"\']*["\'][^>]*>\s*<a\s+[^>]*href=["\']([^"\']+)["\']', html_text)
        if not hub_link_m:
            hub_link_m = re.search(r'More episodes\s*<a\s+[^>]*href=["\']([^"\']+)["\']', html_text, re.I)
        if hub_link_m and "/anime/" in hub_link_m.group(1):
            hub_url = hub_link_m.group(1).strip()
            hub_ok, safe_hub_url, _ = validate_external_provider_url(
                hub_url,
                allowed_hosts=get_lendrive_allowed_hosts(),
            )
            if hub_ok:
                try:
                    hub_resp = safe_provider_get(
                        safe_hub_url,
                        headers=_get_headers(),
                        timeout=timeout,
                        allowed_hosts=get_lendrive_allowed_hosts(),
                        requester=requests.get,
                    )
                    if hub_resp.status_code == 200:
                        html_text = hub_resp.text
                        clean_url = safe_hub_url
                except Exception:
                    pass

    # 1. Judul Anime
    title = ""
    h1_m = re.search(r'<h1[^>]*class=["\'][^"\']*(?:entry-title|title)[^"\']*["\'][^>]*>([\s\S]*?)</h1>', html_text)
    if not h1_m:
        h1_m = re.search(r'<h1[^>]*>([\s\S]*?)</h1>', html_text)
    if h1_m:
        title = clean_lendrive_title(re.sub(r'<[^>]+>', '', h1_m.group(1)))

    if not title:
        og_title = re.search(r'<meta[^>]*property=["\']og:title["\'][^>]*content=["\']([^"\']*)["\']', html_text)
        if og_title:
            title = clean_lendrive_title(og_title.group(1))

    # 2. Poster / Thumbnail
    poster = ""
    thumb_m = re.search(r'<div[^>]*class=["\'][^"\']*(?:thumb|poster|thumbook)[^"\']*["\'][^>]*>[\s\S]*?<img\s+[^>]*?\bsrc=["\']([^"\']+)["\']', html_text)
    if thumb_m:
        poster = thumb_m.group(1).strip()
    if not poster or "data:image" in poster:
        data_src_m = re.search(r'<div[^>]*class=["\'][^"\']*(?:thumb|poster|thumbook)[^"\']*["\'][^>]*>[\s\S]*?data-(?:lazy-)?src=["\']([^"\']+)["\']', html_text)
        if data_src_m:
            poster = data_src_m.group(1).strip()
    if not poster:
        og_img = re.search(r'<meta[^>]*property=["\']og:image["\'][^>]*content=["\']([^"\']*)["\']', html_text)
        if og_img:
            poster = og_img.group(1).strip()

    # 3. Sinopsis
    synopsis = ""
    syn_m = re.search(r'<(?:div|p)[^>]*class=["\'][^"\']*(?:synopsis|entry-content|desc)[^"\']*["\'][^>]*>([\s\S]*?)</(?:div|p)>', html_text)
    if syn_m:
        raw_syn = re.sub(r'<[^>]+>', '', syn_m.group(1)).strip()
        synopsis = html.unescape(raw_syn)

    # 4. Daftar Episode
    episodes: List[Dict[str, Any]] = []
    seen_eps = set()

    # Cek kontainer daftar episode: .eplister, .episodelist, atau .listeps
    ep_container_m = re.search(r'<div[^>]*class=["\'][^"\']*(?:eplister|episodelist|listeps)[^"\']*["\'][\s\S]*?<ul>([\s\S]*?)</ul>', html_text)
    if not ep_container_m:
        ep_container_m = re.search(r'<ul[^>]*class=["\'][^"\']*(?:episodelist|eplister)[^"\']*["\']([\s\S]*?)</ul>', html_text)

    if ep_container_m:
        ul_content = ep_container_m.group(1)
        li_matches = re.findall(r'<li[^>]*>([\s\S]*?)</li>', ul_content)
        for li in li_matches:
            a_m = re.search(r'<a\s+[^>]*href=["\']([^"\']+)["\']', li)
            if not a_m:
                continue
            ep_url = a_m.group(1).strip()
            
            # ep num
            num_m = re.search(r'<div[^>]*class=["\'][^"\']*epl-num[^"\']*["\'][^>]*>([^<]+)</div>', li)
            raw_li_text = re.sub(r'<[^>]+>', ' ', li).strip()
            ep_num = num_m.group(1).strip() if num_m else (extract_lendrive_episode_number(raw_li_text) or extract_lendrive_episode_number(ep_url) or "")
            
            # ep title
            t_m = re.search(r'<div[^>]*class=["\'][^"\']*epl-title[^"\']*["\'][^>]*>([^<]+)</div>', li)
            ep_title = html.unescape(t_m.group(1)).strip() if t_m else (f"Episode {ep_num}" if ep_num else raw_li_text)
            
            # date
            d_m = re.search(r'<div[^>]*class=["\'][^"\']*epl-date[^"\']*["\'][^>]*>([^<]+)</div>', li)
            ep_date = d_m.group(1).strip() if d_m else ""
            
            if ep_num and ep_num not in seen_eps:
                seen_eps.add(ep_num)
                ep_obj = {
                    "episode": ep_num,
                    "title": ep_title,
                    "url": ep_url,
                    "provider": "lendrive",
                }
                if ep_date:
                    ep_obj["released_on"] = ep_date
                episodes.append(ep_obj)

    # Fallback jika eplister tidak ada: cari daftar link episode lokal
    if not episodes:
        ep_links = re.findall(
            r'<a\s+[^>]*href=["\']([^"\']+)["\'][^>]*>([\s\S]*?)</a>',
            html_text,
        )
        for href, text in ep_links:
            raw_t = re.sub(r'<[^>]+>', '', text).strip()
            ep_val = extract_lendrive_episode_number(raw_t) or extract_lendrive_episode_number(href)
            if ep_val and ep_val not in seen_eps:
                if any(k in href for k in ("/category/", "/tag/", "/genre/", "/page/")):
                    continue
                seen_eps.add(ep_val)
                episodes.append({
                    "episode": ep_val,
                    "title": f"Episode {ep_val}",
                    "url": href,
                    "provider": "lendrive",
                })

    # Jika postingan ini sendiri adalah halaman episode tunggal dan daftar di atas kosong
    if not episodes:
        current_ep = extract_lendrive_episode_number(title) or extract_lendrive_episode_number(clean_url)
        if current_ep:
            episodes.append({
                "episode": current_ep,
                "title": f"Episode {current_ep}",
                "url": clean_url,
                "provider": "lendrive",
            })

    # Urutkan episode berdasarkan angka secara menurun (terbaru di atas)
    try:
        episodes.sort(key=lambda x: float(x.get("episode") or 0), reverse=True)
    except (ValueError, TypeError):
        pass

    details = {
        "ok": True,
        "title": title or "Anime Details",
        "url": clean_url,
        "poster": poster,
        "synopsis": synopsis,
        "episodes": episodes,
        "total_episodes": len(episodes),
        "is_hevc": True,
        "is_dualsubs": True,
        "provider": "lendrive",
    }

    _set_cached_data(cache_key, details)
    return details


def resolve_lendrive_best_direct_link(page_url: str, preferred_quality: str = "1080p") -> Optional[Dict[str, Any]]:
    """Mencari dan menyelesaikan direct download link terbaik untuk sebuah episode Lendrive.

    Memprioritaskan resolusi preferred_quality (default 1080p, fallback 720p),
    dan host Pixeldrain -> Mediafire -> direct link.
    """
    downloads = get_lendrive_download_links(page_url)
    if not downloads:
        return None

    # Normalisasi kualitas pilihan
    pref_q = preferred_quality.lower().strip()
    target_tier = None

    # 1. Cari kualitas yang cocok
    for dl in downloads:
        if dl.get("quality", "").lower() == pref_q:
            target_tier = dl
            break

    # Fallback ke kualitas lain jika preferensi tidak tersedia
    if not target_tier and downloads:
        # Urutan fallback: 1080p -> 720p -> 480p -> pertama yang ada
        for fallback_q in ["1080p", "720p", "480p"]:
            for dl in downloads:
                if dl.get("quality", "").lower() == fallback_q:
                    target_tier = dl
                    break
            if target_tier:
                break
        if not target_tier:
            target_tier = downloads[0]

    if not target_tier or not target_tier.get("links"):
        return None

    links = target_tier["links"]

    # 2. Prioritas Host: Pixeldrain (direct API) -> Mediafire -> Direct URL
    for l in links:
        if l.get("is_pixeldrain") and l.get("direct_download_url"):
            return {
                "direct_url": l["direct_download_url"],
                "host": "Pixeldrain",
                "quality": target_tier.get("quality", "1080p"),
                "format": target_tier.get("format", "MKV"),
                "is_direct": True,
                "is_hevc": True,
                "is_dualsubs": target_tier.get("is_dualsubs", True),
                "provider": "lendrive",
            }

    for l in links:
        if l.get("is_mediafire"):
            direct_mf = resolve_mediafire_direct_url(l["url"])
            if direct_mf:
                return {
                    "direct_url": direct_mf,
                    "host": "Mediafire",
                    "quality": target_tier.get("quality", "1080p"),
                    "format": target_tier.get("format", "MKV"),
                    "is_direct": True,
                    "is_hevc": True,
                    "is_dualsubs": target_tier.get("is_dualsubs", True),
                    "provider": "lendrive",
                }

    for l in links:
        if l.get("is_direct") and l.get("direct_download_url"):
            return {
                "direct_url": l["direct_download_url"],
                "host": l.get("host", "Direct"),
                "quality": target_tier.get("quality", "1080p"),
                "format": target_tier.get("format", "MKV"),
                "is_direct": True,
                "is_hevc": True,
                "is_dualsubs": target_tier.get("is_dualsubs", True),
                "provider": "lendrive",
            }

    return None
