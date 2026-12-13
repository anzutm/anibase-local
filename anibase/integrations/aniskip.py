# anibase/integrations/aniskip.py
"""AniSkip API integration for opening and ending skip detection."""

import os
import json
import time
import requests
import anibase.constants as _constants
from anibase import __version__
from anibase.logging import app_log
from anibase.utils import sanitize_log_text


_ANISKIP_SESSION = None
_ANISKIP_SESSION_LOCK = __import__("threading").Lock()


def get_aniskip_session():
    global _ANISKIP_SESSION
    with _ANISKIP_SESSION_LOCK:
        if _ANISKIP_SESSION is None:
            _ANISKIP_SESSION = requests.Session()
            _ANISKIP_SESSION.headers.update({
                "User-Agent": f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) {_constants.APP_NAME}/{__version__}",
                "Accept": "application/json",
            })
        return _ANISKIP_SESSION


def get_aniskip_times(mal_id, episode_num, episode_length=0):
    """Retrieve opening and ending skip times from AniSkip with disk caching."""
    try:
        safe_mal_id = int(mal_id)
        safe_ep = int(episode_num)
    except (TypeError, ValueError):
        return {"found": False, "results": [], "reason": "invalid_parameters"}

    if safe_mal_id <= 0 or safe_ep <= 0:
        return {"found": False, "results": [], "reason": "invalid_parameters"}

    os.makedirs(_constants.ANISKIP_CACHE, exist_ok=True)
    cache_file = os.path.join(_constants.ANISKIP_CACHE, f"{safe_mal_id}_{safe_ep}.json")

    # 1. Check local cache
    if os.path.isfile(cache_file):
        try:
            with open(cache_file, "r", encoding="utf-8") as handle:
                cached = json.load(handle)
            if isinstance(cached, dict):
                cached_at = float(cached.get("cached_at") or 0)
                if cached.get("found") or (time.time() - cached_at < 7 * 86400):
                    return cached
        except (OSError, ValueError, TypeError, KeyError):
            pass

    # 2. Query AniSkip API
    # AniSkip v2 API requires episodeLength param (0 indicates any length)
    try:
        safe_length = max(0, int(round(float(episode_length or 0))))
    except (TypeError, ValueError):
        safe_length = 0
    url = f"{_constants.ANISKIP_BASE_URL}/skip-times/{safe_mal_id}/{safe_ep}"
    params = [
        ("types[]", "op"),
        ("types[]", "ed"),
        ("types[]", "mixed-op"),
        ("types[]", "mixed-ed"),
        ("types[]", "recap"),
        ("episodeLength", str(safe_length)),
    ]

    last_error = None
    headers = {
        "User-Agent": f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) {_constants.APP_NAME}/{__version__}",
        "Accept": "application/json",
    }
    from anibase.utils import _is_unpatched_requests_get
    http_get = _get_aniskip_session().get if _is_unpatched_requests_get(requests.get) else requests.get
    for attempt in range(2):
        try:
            response = http_get(url, params=params, headers=headers, timeout=_constants.ANISKIP_TIMEOUT_SECONDS)
            if response.status_code == 200:
                data = response.json()
                raw_results = (data.get("results") or []) if isinstance(data, dict) else []
                results = []
                for item in raw_results:
                    if not isinstance(item, dict):
                        continue
                    interval = item.get("interval")
                    if not isinstance(interval, dict):
                        continue
                    raw_start = interval.get("startTime")
                    raw_end = interval.get("endTime")
                    try:
                        start = float(0 if raw_start is None else raw_start)
                        end = float(0 if raw_end is None else raw_end)
                    except (TypeError, ValueError):
                        continue
                    skip_type = str(item.get("skipType") or "").lower()
                    name_map = {
                        "op": "Opening",
                        "ed": "Ending",
                        "mixed-op": "Opening",
                        "mixed-ed": "Ending",
                        "recap": "Recap"
                    }
                    name = name_map.get(skip_type, "Segment")
                    if end > start:
                        results.append({
                            "type": skip_type,
                            "name": name,
                            "start": start,
                            "end": end
                        })

                payload = {
                    "found": bool(results),
                    "results": results,
                    "cached_at": time.time()
                }
                try:
                    from anibase.utils import atomic_write_json_file
                    atomic_write_json_file(cache_file, payload, "AniSkip cache")
                except OSError:
                    pass
                return payload

            elif response.status_code == 404:
                payload = {
                    "found": False,
                    "results": [],
                    "cached_at": time.time()
                }
                try:
                    from anibase.utils import atomic_write_json_file
                    atomic_write_json_file(cache_file, payload, "AniSkip cache")
                except OSError:
                    pass
                return payload

            else:
                app_log(f"AniSkip returned status {response.status_code} for mal_id={mal_id}, ep={episode_num}: {sanitize_log_text(response.text)}", "WARN")

        except (requests.RequestException, ValueError, TypeError, OSError) as error:
            last_error = error
            if attempt < 1:
                time.sleep(1.0)
                continue
            app_log(f"AniSkip request failed for mal_id={mal_id}, ep={episode_num}: {error}", "WARN")

    return {"found": False, "results": [], "reason": "network_unavailable"}

