# anibase/web/api/media_routes.py
"""Video streaming, thumbnails, seek previews, subtitles, skip-times, playback, and screenshots."""

import base64
import email.utils
import mimetypes
import os
import re
import secrets
import select
import socket
import subprocess
import threading
from datetime import datetime

from werkzeug.wsgi import ClosingIterator
from anibase.utils import open_media_file
from anibase.watch import WatchStorageError
from anibase.web.api.tracking_routes import watch_storage_error_response

from flask import Response, abort, jsonify, request, send_file, url_for

from anibase.web.api._compat import routes_api as _api
from anibase.web.helpers import (
    get_json_body,
    host_only,
    json_error,
    require_action_token,
)

STREAM_CHUNK_SIZE = 262144  # 256 KB per I/O read block


def _parse_stream_byte_range(range_header, file_size):
    """
    Mengurai header HTTP Range dan mengembalikan tuple (start, end, length).
    Jika range_header kosong, mengembalikan None.
    Jika tidak valid / out of bounds, melempar ValueError.
    Mengikuti RFC 7233: open range 'bytes=start-' mencakup hingga file_size - 1.
    """
    if not range_header or not range_header.startswith("bytes="):
        return None

    range_val = range_header[6:].strip()
    if "," in range_val:
        range_val = range_val.split(",", 1)[0].strip()

    if range_val.startswith("-"):
        try:
            suffix_len = int(range_val[1:])
        except ValueError:
            raise ValueError("Invalid suffix range")
        if suffix_len <= 0:
            raise ValueError("Invalid suffix length")
        start = max(0, file_size - suffix_len)
        end = file_size - 1
    elif "-" in range_val:
        parts = range_val.split("-", 1)
        try:
            start = int(parts[0])
        except ValueError:
            raise ValueError("Invalid range start")

        if parts[1].strip():
            try:
                end = int(parts[1])
            except ValueError:
                raise ValueError("Invalid range end")
            end = min(end, file_size - 1)
        else:
            end = file_size - 1
    else:
        raise ValueError("Malformed range header")

    if start < 0 or start >= file_size or end < start:
        raise ValueError("Range Not Satisfiable")

    length = end - start + 1
    return start, end, length


def _generate_video_chunks(file_handle, start, length, sock=None):
    """Membaca segmen video dengan chunk bertahap, auto-close, dan deteksi disconnect instan."""
    bytes_remaining = length
    chunk_count = 0
    try:
        if start > 0:
            file_handle.seek(start)
        while bytes_remaining > 0:
            if sock is not None:
                try:
                    r, _, _ = select.select([sock], [], [], 0)
                    if r and len(sock.recv(1, socket.MSG_PEEK)) == 0:
                        break
                except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, OSError):
                    break

            chunk_size = 65536 if chunk_count < 2 else STREAM_CHUNK_SIZE
            to_read = min(chunk_size, bytes_remaining)
            chunk = file_handle.read(to_read)
            if not chunk:
                break
            bytes_remaining -= len(chunk)
            chunk_count += 1
            yield chunk
    except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError, OSError):
        pass
    finally:
        if file_handle is not None:
            try:
                file_handle.close()
            except Exception:
                pass


def seek_preview(anime_name, episode):
    api = _api()
    video_path = api.safe_join_media_path(api.find_media_path(anime_name), episode)
    if (
        not video_path
        or not os.path.isfile(video_path)
        or not video_path.lower().endswith(api.VIDEO_EXTENSIONS)
    ):
        abort(404)
    identity = api.seek_preview_identity(video_path)
    if identity is None:
        abort(404)
    folder, version = identity
    data = api.read_seek_preview(folder, version)
    asset = request.args.get("asset")
    if asset:
        if request.args.get("v") != version or data is None:
            abort(404)
        allowed = {frame["text"] for frame in data["frames"]}
        if asset not in allowed or not re.fullmatch(r"sprite-\d{2}\.jpg", asset):
            abort(404)
        response = send_file(
            os.path.join(folder, asset),
            mimetype="image/jpeg",
            conditional=True,
            max_age=86400,
        )
        response.cache_control.public = False
        response.cache_control.private = True
        return response
    if data is None:
        status = api.request_seek_preview(video_path, folder, version)
        response = jsonify(status=status)
        response.status_code = 202 if status == "pending" else 503
        response.headers["Retry-After"] = "3"
    else:
        frames = [
            {
                **frame,
                "text": url_for(
                    "seek_preview",
                    anime_name=anime_name,
                    episode=episode,
                    asset=frame["text"],
                    v=version,
                ),
            }
            for frame in data["frames"]
        ]
        if request.args.get("format") == "vtt":
            lines = ["WEBVTT", ""]
            for frame in frames:
                lines.extend([
                    f'{api.format_timestamp(frame["startTime"])}.000 --> '
                    f'{api.format_timestamp(frame["endTime"])}.000',
                    f'{frame["text"]}#xywh={frame["x"]},{frame["y"]},{frame["w"]},{frame["h"]}',
                    "",
                ])
            response = Response("\n".join(lines), mimetype="text/vtt")
        else:
            response = jsonify(status="ready", frames=frames)
    response.headers["Cache-Control"] = "no-store"
    return response


def thumbnail(anime_name, episode):
    api = _api()
    anime_path = api.find_media_path(anime_name)
    if not anime_path:
        return "", 404

    episode_path = api.safe_join_media_path(anime_path, episode)
    if (
        not episode_path
        or not os.path.isfile(episode_path)
        or not episode_path.lower().endswith(api.VIDEO_EXTENSIONS)
    ):
        return "", 404

    thumbnail_result = api.get_thumbnail_result(episode_path)
    if thumbnail_result.get("ok"):
        return send_file(thumbnail_result["path"], max_age=86400)

    return api.media_generation_error_response(thumbnail_result)


def hero_frame(anime_name, episode):
    api = _api()
    anime_path = api.find_media_path(anime_name)
    if not anime_path:
        return "", 404

    episode_path = api.safe_join_media_path(anime_path, episode)
    if (
        not episode_path
        or not os.path.isfile(episode_path)
        or not episode_path.lower().endswith(api.VIDEO_EXTENSIONS)
    ):
        return "", 404

    try:
        scene = int(request.args.get("scene", 0))
    except (TypeError, ValueError):
        scene = 0
    scene = max(0, min(3, scene))

    frame_result = api.get_hero_frame_result(episode_path, variant=scene)
    if frame_result.get("ok"):
        return send_file(frame_result["path"], max_age=86400)

    return api.media_generation_error_response(frame_result)


def stream_video(anime_name, episode):
    api = _api()
    anime_path = api.find_media_path(anime_name)
    video_path = api.safe_join_media_path(anime_path, episode)

    if (
        not video_path
        or not os.path.isfile(video_path)
        or not video_path.lower().endswith(api.VIDEO_EXTENSIONS)
    ):
        api.app_log("Video path invalid or not found.", "WARN")
        abort(404)

    video_file = None
    try:
        video_file = open_media_file(anime_path, episode)
        stat_result = os.fstat(video_file.fileno())
    except OSError:
        if video_file is not None:
            video_file.close()
        abort(404)
    file_size = stat_result.st_size

    ext = os.path.splitext(video_path)[1].lower()
    mime_map = {
        ".mp4": "video/mp4",
        ".m4v": "video/mp4",
        ".mov": "video/mp4",
        ".mkv": "video/x-matroska",
        ".webm": "video/webm",
    }
    mime_type = mime_map.get(ext) or mimetypes.guess_type(video_path)[0] or "video/mp4"

    sock = request.environ.get("werkzeug.socket")
    if sock is not None:
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except OSError:
            pass

    etag = f'"{int(stat_result.st_mtime)}-{file_size}"'
    last_modified = email.utils.formatdate(stat_result.st_mtime, usegmt=True)
    expose_headers = "Content-Range, Accept-Ranges, Content-Length, Content-Type, ETag, Last-Modified"
    range_header = request.headers.get("Range")

    if range_header:
        try:
            range_info = _parse_stream_byte_range(range_header, file_size)
        except ValueError:
            video_file.close()
            return Response(
                "",
                status=416,
                headers={
                    "Content-Range": f"bytes */{file_size}",
                    "Accept-Ranges": "bytes",
                    "Access-Control-Expose-Headers": expose_headers,
                },
            )

        if range_info is not None:
            start, end, length = range_info
            headers = {
                "Content-Type": mime_type,
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Content-Length": str(length),
                "Accept-Ranges": "bytes",
                "Cache-Control": "private, max-age=3600",
                "Access-Control-Expose-Headers": expose_headers,
                "Last-Modified": last_modified,
                "ETag": etag,
            }

            if request.method == "HEAD":
                video_file.close()
                return Response(b"", status=206, headers=headers)

            return Response(
                ClosingIterator(_generate_video_chunks(video_file, start, length, sock=sock), video_file.close),
                status=206,
                headers=headers,
                direct_passthrough=True,
            )

    headers = {
        "Content-Type": mime_type,
        "Content-Length": str(file_size),
        "Accept-Ranges": "bytes",
        "Cache-Control": "private, max-age=3600",
        "Access-Control-Expose-Headers": expose_headers,
        "Last-Modified": last_modified,
        "ETag": etag,
    }

    if request.method == "HEAD":
        video_file.close()
        return Response(b"", status=200, headers=headers)

    return Response(
        ClosingIterator(_generate_video_chunks(video_file, 0, file_size, sock=sock), video_file.close),
        status=200,
        headers=headers,
        direct_passthrough=True,
    )


def get_subtitle(anime_name, episode):
    api = _api()
    anime_path = api.find_media_path(anime_name)
    if not anime_path:
        abort(404)

    video_path = api.safe_join_media_path(anime_path, episode)
    if not video_path or not os.path.isfile(video_path):
        abort(404)

    track_id = request.args.get("track")
    if track_id:
        clean_track = track_id.strip()
        is_sidecar = clean_track.startswith("sidecar:") and not any(
            c in clean_track for c in ("/", "\\", "..")
        )
        is_stream = bool(re.match(r"^(?:0:)?\d+$", clean_track))
        if not (is_sidecar or is_stream):
            abort(400)
        track_id = clean_track

    vtt_path = api.get_subtitle_vtt_path(anime_name, episode, track_id=track_id)

    subtitle_format = request.args.get("format", "vtt")
    if subtitle_format in {"manifest", "asset"}:
        try:
            if track_id:
                folder, manifest = api.get_ass_subtitle_assets(
                    video_path,
                    os.path.dirname(vtt_path),
                    track_id=track_id,
                )
            else:
                folder, manifest = api.get_ass_subtitle_assets(
                    video_path,
                    os.path.dirname(vtt_path),
                )
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            api.app_log(f"ASS subtitle preparation failed: {error}", "WARN")
            return json_error("subtitle_unavailable", "Original subtitle is unavailable.", 503)
        if subtitle_format == "manifest":
            payload = {"renderer": manifest["renderer"], "fonts": []}
            if manifest["renderer"] == "ass":
                def asset_url(name):
                    extra = {"track": track_id} if track_id else {}
                    return url_for(
                        "get_subtitle",
                        anime_name=anime_name,
                        episode=episode,
                        format="asset",
                        asset=name,
                        version=os.path.basename(folder),
                        **extra,
                    )

                payload["subtitle"] = asset_url(manifest["subtitle"])
                payload["fonts"] = [asset_url(name) for name in manifest["fonts"]]
            response = jsonify(payload)
            response.headers["Cache-Control"] = "no-store"
            return response
        name = request.args.get("asset", "")
        allowed = [manifest.get("subtitle")] + manifest["fonts"]
        if not name or name not in allowed:
            abort(404)
        asset_path = api.resolve_ass_asset_path(folder, manifest, name)
        if not asset_path or not os.path.isfile(asset_path):
            abort(404)
        is_pooled_font = isinstance(manifest.get("font_map"), dict) and name in manifest["font_map"]
        response = send_file(
            asset_path,
            mimetype="text/plain" if name == "track.ass" else "application/octet-stream",
            max_age=31536000 if is_pooled_font else None,
        )
        if is_pooled_font:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response

    if api.subtitle_cache_is_current(video_path, vtt_path, track_id=track_id):
        return send_file(vtt_path, mimetype="text/vtt")

    if track_id:
        subtitle_result = api.generate_subtitle_vtt_result(video_path, vtt_path, track_id=track_id)
    else:
        subtitle_result = api.generate_subtitle_vtt_result(video_path, vtt_path)
    if subtitle_result.get("ok"):
        return send_file(subtitle_result["path"], mimetype="text/vtt")

    return api.media_generation_error_response(subtitle_result)


def get_media_subtitles(anime_name, episode):
    api = _api()
    anime_path = api.find_media_path(anime_name)
    if not anime_path:
        return json_error("anime_not_found", "Anime was not found.", 404)

    video_path = api.safe_join_media_path(anime_path, episode)
    if not video_path or not os.path.isfile(video_path):
        return json_error("episode_not_found", "Episode was not found.", 404)

    try:
        track_info = api.get_available_subtitle_tracks(video_path)
        response = jsonify({
            "status": "success",
            "tracks": track_info.get("tracks", []),
            "default_track_id": track_info.get("default_track_id"),
        })
        response.headers["Cache-Control"] = "no-cache"
        return response
    except Exception as error:
        api.app_log(f"Failed to probe subtitle tracks for {anime_name}/{episode}: {error}", "WARN")
        return json_error("probe_failed", "Failed to probe subtitle tracks.", 500)


def get_episode_skip_times(anime_name, episode):
    api = _api()
    anime_path = api.find_media_path(anime_name)
    if not anime_path:
        return json_error("anime_not_found", "Anime was not found.", 404)

    video_path = api.safe_join_media_path(anime_path, episode)
    if not video_path or not os.path.isfile(video_path):
        return json_error("episode_not_found", "Episode was not found.", 404)

    meta = api.resolve_episode_metadata(anime_name, episode)
    mal_id = meta.get("mal_id")

    if not mal_id:
        return jsonify({
            "status": "success",
            "found": False,
            "results": [],
            "reason": "no_mal_id",
        })

    ep_num = api.get_episode_number(os.path.basename(video_path))
    if not ep_num or ep_num <= 0:
        return jsonify({
            "status": "success",
            "found": False,
            "results": [],
            "reason": "no_episode_number",
        })

    episode_length = request.args.get("episodeLength", type=float) or 0
    if episode_length <= 0:
        try:
            episode_length = float(api.get_video_duration_seconds(video_path) or 0)
        except Exception:
            episode_length = 0

    skip_data = api.get_aniskip_times(mal_id, ep_num, episode_length=episode_length)
    response = jsonify({
        "status": "success",
        "found": skip_data.get("found", False),
        "results": skip_data.get("results", []),
    })
    response.headers["Cache-Control"] = "no-cache"
    return response


@host_only
@require_action_token
def play_episode(anime_name, episode):
    api = _api()
    anime_path = api.find_media_path(anime_name)
    if not anime_path:
        return json_error("anime_not_found", "Anime was not found.", 404)

    episode_path = api.safe_join_media_path(anime_path, episode)
    if (
        not episode_path
        or not os.path.isfile(episode_path)
        or not episode_path.lower().endswith(api.VIDEO_EXTENSIONS)
    ):
        return json_error("episode_not_found", "Episode was not found.", 404)

    effective_player = api.constants.VLC_PATH
    if not effective_player:
        bundled_player = api.shutil.which("vlc") or api.shutil.which("mpv")
        if bundled_player and os.path.isfile(bundled_player):
            effective_player = bundled_player

    vlc_diagnostics = api.diagnose_vlc_path(effective_player)
    if vlc_diagnostics["status"] == "not_configured":
        return jsonify({
            "ok": False,
            "error": "vlc_not_configured",
            "status": "vlc_not_configured",
            "message": "Set player path in Settings first.",
        }), 400

    if not vlc_diagnostics["available"]:
        return jsonify({
            "ok": False,
            "error": "vlc_not_found",
            "status": "vlc_not_found",
            "message": vlc_diagnostics["message"],
        }), 400

    try:
        from anibase.utils import popen_gui_subprocess
        player_process = popen_gui_subprocess([effective_player, episode_path])

        episode_num = api.get_episode_number(os.path.basename(episode))
        api.update_watch_history(
            api.get_watch_history_key(anime_name, episode),
            episode,
            episode_num,
            media_name=anime_name,
            display_name=api.get_watch_history_display_name(anime_name, episode),
            episode_display_name=api.get_episode_display_override(anime_name, episode)
            or api.get_episode_default_display_name(os.path.basename(episode)),
        )
        rpc_owner_id = f"vlc-{secrets.token_urlsafe(16)}"
        api.start_external_discord_presence(anime_name, episode, rpc_owner_id)
        threading.Thread(
            target=api.clear_discord_rpc_when_process_exits,
            args=(player_process, rpc_owner_id),
            daemon=True,
            name="discord-rpc-player-monitor",
        ).start()

        return jsonify({"ok": True, "status": "playing"})

    except WatchStorageError as error:
        return watch_storage_error_response(error)
    except PermissionError:
        return jsonify({
            "ok": False,
            "error": "player_permission_denied",
            "status": "error",
            "message": "Player executable cannot be started due to permissions.",
        }), 500

    except OSError:
        return jsonify({
            "ok": False,
            "error": "player_launch_failed",
            "status": "error",
            "message": "Player executable could not be started.",
        }), 500


@host_only
@require_action_token
def save_screenshot():
    api = _api()
    data, error_response = get_json_body()
    if error_response:
        return error_response

    img_data = data.get("image")
    if not img_data or not isinstance(img_data, str):
        return json_error("missing_image_data", "No image data was provided.", 400)

    png_prefix = "data:image/png;base64,"
    if not img_data.startswith(png_prefix):
        return json_error("invalid_image_data", "Invalid image data.", 400)

    if len(img_data.encode("utf-8")) > api.MAX_SCREENSHOT_DATA_URL_BYTES:
        return json_error("payload_too_large", "Image data is too large.", 413)

    encoded = img_data[len(png_prefix):]
    if not encoded:
        return json_error("invalid_image_data", "Invalid image data.", 400)

    try:
        binary_data = base64.b64decode(encoded, validate=True)
    except Exception:
        return json_error("invalid_image_data", "Invalid image data.", 400)

    try:
        settings = api.load_settings()
        filename_prefix = settings.get("screenshot_filename_prefix") or "vlcsnap"
        save_path = api.normalize_library_path(settings.get("screenshot_folder"))
        if not save_path:
            save_path = os.path.join(os.path.expanduser("~"), "Pictures")

        now = datetime.now()
        ms = str(now.microsecond // 1000).zfill(3)
        filename = f"{filename_prefix}-" + now.strftime("%Y-%m-%d-%Hh%Mm%Ss") + ms + ".png"

        if not os.path.exists(save_path):
            os.makedirs(save_path)

        full_path = os.path.join(save_path, filename)
        with open(full_path, "wb") as f:
            f.write(binary_data)

        return jsonify({"ok": True, "status": "success", "path": full_path})
    except Exception as e:
        api.app_log(f"Screenshot save failed: {e}", "ERROR")
        return json_error(
            "screenshot_save_failed",
            "Unable to save screenshot.",
            500,
        )
