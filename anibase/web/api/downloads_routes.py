# anibase/web/api/downloads_routes.py
"""Samehadaku and Lendrive scraper & download queue endpoints."""

from flask import jsonify, request

from anibase.web.api._compat import routes_api as _api
from anibase.web.helpers import (
    get_json_body,
    host_only,
    json_error,
    require_action_token,
)


def _enrich_provider_episodes_with_library(api, details: dict, fallback_name: str) -> dict:
    """Attach local episode availability (`is_local` & `missing_episodes`) to scraped details."""
    if not details.get("ok"):
        return details

    anime_title = details.get("title") or fallback_name
    local_info = api.get_anime_local_episodes(anime_title)
    details["local_library"] = local_info

    existing_eps = set(local_info.get("existing_episodes", []))
    missing_eps = []
    for ep in details.get("episodes", []):
        ep_num = ep.get("episode")
        num_val = None
        try:
            if ep_num is not None:
                num_val = float(ep_num)
                if num_val.is_integer():
                    num_val = int(num_val)
        except (ValueError, TypeError):
            pass

        is_local = (num_val in existing_eps) if num_val is not None else False
        ep["is_local"] = is_local
        if not is_local:
            missing_eps.append(ep)

    details["missing_episodes"] = missing_eps
    return details


@host_only
def api_samehadaku_latest():
    """Mengambil daftar episode anime terbaru dari Samehadaku."""
    api = _api()
    page = max(1, min(10, request.args.get("page", default=1, type=int)))
    force_refresh = request.args.get("refresh") in ("1", "true", "True")
    results = api.get_samehadaku_latest_episodes(page=page, force_refresh=force_refresh)
    return jsonify({"ok": True, "page": page, "results": results})


@host_only
def api_samehadaku_search():
    """Pencarian anime di Samehadaku berdasarkan query."""
    api = _api()
    query = request.args.get("q", "").strip()
    if not query:
        return json_error("invalid_query", "Search query cannot be empty", 400)
    results = api.search_samehadaku(query)
    return jsonify({"ok": True, "results": results})


@host_only
def api_samehadaku_episodes():
    """Mengambil daftar episode dan info anime Samehadaku, diperkaya status library lokal."""
    api = _api()
    raw_url = request.args.get("url", "").strip()
    is_valid, page_url, err_msg = api.validate_external_provider_url(
        raw_url,
        allowed_hosts=api.get_samehadaku_allowed_hosts(),
    )
    if not is_valid:
        return json_error("invalid_url", err_msg or "Invalid anime or episode URL", 400)
    details = api.get_samehadaku_anime_details(page_url)
    _enrich_provider_episodes_with_library(api, details, request.args.get("anime_name", "").strip())
    return jsonify(details)


@host_only
def api_samehadaku_downloads():
    """Mengambil daftar link download per resolusi dan host dari halaman episode Samehadaku."""
    api = _api()
    raw_url = request.args.get("url", "").strip()
    is_valid, page_url, err_msg = api.validate_external_provider_url(
        raw_url,
        allowed_hosts=api.get_samehadaku_allowed_hosts(),
    )
    if not is_valid:
        return json_error("invalid_url", err_msg or "Invalid download URL", 400)
    downloads = api.get_samehadaku_download_links(page_url)
    return jsonify({"ok": True, "downloads": downloads})


@host_only
@require_action_token
def api_samehadaku_start_download():
    """Memulai pengunduhan video di latar belakang."""
    api = _api()
    body, error_response = get_json_body()
    if error_response:
        return error_response

    url = body.get("url", "").strip()
    if not url:
        return json_error("missing_url", "Download file URL cannot be empty", 400)

    result = api.start_download(
        url=url,
        anime_name=body.get("anime_name", "").strip(),
        episode=body.get("episode", "").strip(),
        filename=body.get("filename", "").strip(),
        custom_dest_dir=body.get("destination_dir", "").strip(),
    )
    if not result.get("ok"):
        return json_error("download_start_failed", result.get("error", "Failed to start download"), 400)
    return jsonify(result)


@host_only
@require_action_token
def api_samehadaku_start_batch_download():
    """Memulai proses antrean unduhan batch beberapa episode secara berurutan."""
    api = _api()
    body, error_response = get_json_body()
    if error_response:
        return error_response

    anime_name = body.get("anime_name", "").strip()
    episodes = body.get("episodes", [])
    if not anime_name:
        return json_error("missing_anime_name", "Anime name cannot be empty", 400)
    if not episodes or not isinstance(episodes, list):
        return json_error("missing_episodes", "Episode list cannot be empty", 400)

    result = api.start_batch_download(
        anime_name=anime_name,
        episodes=episodes,
        preferred_quality=body.get("preferred_quality", "1080p").strip(),
        preferred_format=body.get("preferred_format", "MKV").strip(),
        custom_dest_dir=body.get("destination_dir", "").strip(),
    )
    if not result.get("ok"):
        return json_error("batch_start_failed", result.get("error", "Failed to start batch download"), 400)
    return jsonify(result)


@host_only
def api_samehadaku_batch_status():
    """Memeriksa status progres antrean batch unduhan."""
    api = _api()
    batch_id = request.args.get("batch_id", "").strip()
    if batch_id:
        batch = api.get_batch_task(batch_id)
        if not batch:
            return json_error("batch_not_found", "Batch download task not found", 404)
        return jsonify({"ok": True, "batch": batch})
    return jsonify({"ok": True, "batches": api.get_all_batch_tasks()})


@host_only
@require_action_token
def api_samehadaku_cancel_batch():
    """Membatalkan antrean batch unduhan."""
    api = _api()
    body, error_response = get_json_body()
    if error_response:
        return error_response

    batch_id = body.get("batch_id", "").strip()
    if not batch_id:
        return json_error("missing_batch_id", "Batch ID is required", 400)
    return jsonify({"ok": True, "cancelled": api.cancel_batch_download(batch_id)})


@host_only
def api_samehadaku_download_status():
    """Memeriksa status progres pengunduhan berkas dan gambaran antrean."""
    api = _api()
    task_id = request.args.get("task_id", "").strip()
    queue_info = api.get_queue_overview()
    if task_id:
        task = api.get_download_task(task_id)
        if not task:
            return json_error("task_not_found", "Download task not found", 404)
        return jsonify({"ok": True, "task": task, "queue_info": queue_info})
    return jsonify({"ok": True, "tasks": api.get_all_download_tasks(), "queue_info": queue_info})


@host_only
@require_action_token
def api_samehadaku_pause_download():
    """Menjeda tugas pengunduhan yang sedang berjalan atau mengantre."""
    api = _api()
    body, error_response = get_json_body()
    if error_response:
        return error_response

    task_id = body.get("task_id", "").strip()
    if not task_id:
        return json_error("missing_task_id", "Download task ID is required", 400)
    success = api.pause_download(task_id)
    return jsonify({"ok": True, "paused": success, "queue_info": api.get_queue_overview()})


@host_only
@require_action_token
def api_samehadaku_resume_download():
    """Melanjutkan tugas unduhan yang dijeda atau mencoba ulang unduhan yang gagal."""
    api = _api()
    body, error_response = get_json_body()
    if error_response:
        return error_response

    task_id = body.get("task_id", "").strip()
    if not task_id:
        return json_error("missing_task_id", "Download task ID is required", 400)
    success = api.resume_download(task_id)
    return jsonify({"ok": True, "resumed": success, "queue_info": api.get_queue_overview()})


@host_only
@require_action_token
def api_samehadaku_set_queue_settings():
    """Mengubah batas antrean download paralel (download_max_concurrent)."""
    api = _api()
    body, error_response = get_json_body()
    if error_response:
        return error_response

    max_concurrent = body.get("max_concurrent")
    if max_concurrent is None:
        return json_error("missing_max_concurrent", "Max concurrent downloads limit is required", 400)
    try:
        val = int(max_concurrent)
        if val < 1 or val > 10:
            return json_error("invalid_range", "Max concurrent downloads must be between 1 and 10", 400)
    except (ValueError, TypeError):
        return json_error("invalid_value", "Nilai batas paralel harus berupa angka bilangan bulat", 400)

    updated_val = api.set_max_concurrent_downloads(val, save=True)
    return jsonify({
        "ok": True,
        "max_concurrent": updated_val,
        "queue_info": api.get_queue_overview(),
    })


@host_only
@require_action_token
def api_samehadaku_cancel_download():
    """Membatalkan tugas pengunduhan yang sedang berjalan."""
    api = _api()
    body, error_response = get_json_body()
    if error_response:
        return error_response

    task_id = body.get("task_id", "").strip()
    if not task_id:
        return json_error("missing_task_id", "Download task ID is required", 400)
    return jsonify({"ok": True, "cancelled": api.cancel_download(task_id)})


@host_only
@require_action_token
def api_samehadaku_clear_downloads():
    """Membersihkan riwayat unduhan yang sudah selesai/gagal/batal."""
    api = _api()
    from anibase.download_manager import clear_completed_batch_tasks
    cleared_tasks = api.clear_completed_download_tasks()
    cleared_batches = clear_completed_batch_tasks()
    return jsonify({
        "ok": True,
        "cleared_count": cleared_tasks + cleared_batches,
        "cleared_tasks": cleared_tasks,
        "cleared_batches": cleared_batches,
    })


@host_only
def api_lendrive_latest():
    """Rilisan episode terbaru dari Lendrive (x265 HEVC / Dual Subs)."""
    api = _api()
    from anibase.integrations.lendrive import get_lendrive_challenge_status

    page = max(1, min(10, request.args.get("page", default=1, type=int)))
    force_refresh = request.args.get("refresh") in ("1", "true", "True")
    results = api.get_lendrive_latest_episodes(page=page, force_refresh=force_refresh)
    is_protected = get_lendrive_challenge_status()
    cookie_configured = bool(str(api.load_settings().get("lendrive_cookie") or "").strip())
    return jsonify({
        "ok": True,
        "page": page,
        "results": results,
        "count": len(results),
        "is_protected": is_protected,
        "cookie_configured": cookie_configured,
        "message": "Anti-bot verification active on Lendrive" if is_protected else "",
    })


@host_only
@require_action_token
def api_lendrive_set_cookie():
    """Menyimpan cookie sesi browser untuk Lendrive agar dapat melewati proteksi WAF."""
    api = _api()
    from anibase.integrations.lendrive import clear_lendrive_cache, set_lendrive_challenge_status

    body, error_response = get_json_body()
    if error_response:
        return error_response
    cookie = str(body.get("cookie") or "").strip()
    settings = api.load_settings()
    settings["lendrive_cookie"] = cookie
    api.save_settings(settings)
    clear_lendrive_cache()
    set_lendrive_challenge_status(False)
    return jsonify({
        "ok": True,
        "cookie_configured": bool(cookie),
        "message": "Lendrive session cookie updated",
    })


@host_only
def api_lendrive_search():
    """Pencarian anime di Lendrive berdasarkan query."""
    api = _api()
    from anibase.integrations.lendrive import get_lendrive_challenge_status

    query = request.args.get("q", "").strip()
    if not query:
        return json_error("invalid_query", "Search query cannot be empty", 400)
    results = api.search_lendrive(query)
    return jsonify({
        "ok": True,
        "results": results,
        "count": len(results),
        "is_protected": get_lendrive_challenge_status(),
    })


@host_only
def api_lendrive_episodes():
    """Mengambil daftar episode dan info anime Lendrive, diperkaya status library lokal."""
    api = _api()
    raw_url = request.args.get("url", "").strip()
    is_valid, page_url, err_msg = api.validate_external_provider_url(
        raw_url,
        allowed_hosts=api.get_lendrive_allowed_hosts(),
    )
    if not is_valid:
        return json_error("invalid_url", err_msg or "Invalid anime or episode URL", 400)
    details = api.get_lendrive_anime_details(page_url)
    _enrich_provider_episodes_with_library(api, details, request.args.get("anime_name", "").strip())
    return jsonify(details)


@host_only
def api_lendrive_downloads():
    """Mengambil daftar link download per resolusi dan host dari halaman Lendrive."""
    api = _api()
    raw_url = request.args.get("url", "").strip()
    is_valid, page_url, err_msg = api.validate_external_provider_url(
        raw_url,
        allowed_hosts=api.get_lendrive_allowed_hosts(),
    )
    if not is_valid:
        return json_error("invalid_url", err_msg or "Invalid download URL", 400)
    downloads = api.get_lendrive_download_links(page_url)
    return jsonify({"ok": True, "downloads": downloads})


@host_only
@require_action_token
def api_lendrive_start_download():
    """Memulai pengunduhan video dari Lendrive di latar belakang."""
    api = _api()
    body, error_response = get_json_body()
    if error_response:
        return error_response

    url = body.get("url", "").strip()
    if not url:
        return json_error("missing_url", "Download file URL cannot be empty", 400)

    result = api.start_download(
        url=url,
        anime_name=body.get("anime_name", "").strip(),
        episode=body.get("episode", "").strip(),
        filename=body.get("filename", "").strip(),
        custom_dest_dir=body.get("destination_dir", "").strip(),
        provider="lendrive",
    )
    if not result.get("ok"):
        return json_error("download_start_failed", result.get("error", "Failed to start download"), 400)
    return jsonify(result)
