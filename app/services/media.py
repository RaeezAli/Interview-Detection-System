"""Private temporary media storage and bounded FFprobe validation."""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import time
from pathlib import Path
from uuid import UUID, uuid4

from werkzeug.datastructures import FileStorage

FORMATS = {
    ".mp4": {"mov", "mp4"}, ".mov": {"mov"}, ".webm": {"webm"},
    ".mkv": {"matroska"}, ".avi": {"avi"},
}


class MediaError(Exception):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


def probe_media(path: Path, max_seconds: int) -> dict:
    if not shutil.which("ffprobe"):
        raise MediaError("Video validation requires FFprobe. Install FFmpeg and restart the application.", 503)
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-protocol_whitelist", "file", "-format_whitelist",
             "mov,matroska,webm,avi", "-show_entries",
             "format=format_name,duration:stream=codec_type,width,height,duration:stream_disposition=attached_pic",
             "-of", "json", str(path.resolve())],
            capture_output=True, text=True, timeout=15, check=True,
        )
        data = json.loads(result.stdout)
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError, json.JSONDecodeError) as exc:
        raise MediaError("The file could not be read as a supported video.") from exc
    except OSError as exc:
        raise MediaError("Video validation is temporarily unavailable.", 503) from exc
    fmt = data.get("format", {})
    if not FORMATS[path.suffix].intersection(fmt.get("format_name", "").split(",")):
        raise MediaError("The file content does not match its video extension.")
    streams = data.get("streams", [])
    videos = [x for x in streams if x.get("codec_type") == "video" and not x.get("disposition", {}).get("attached_pic") and x.get("width", 0) > 0 and x.get("height", 0) > 0]
    if not videos:
        raise MediaError("The file must contain a video stream.")
    video = videos[0]
    if video["width"] > 7680 or video["height"] > 4320:
        raise MediaError("Video resolution exceeds the supported limit.")
    durations = []
    for value in [fmt.get("duration"), *(x.get("duration") for x in streams)]:
        try:
            duration = float(value)
            if math.isfinite(duration) and duration > 0:
                durations.append(duration)
        except (TypeError, ValueError):
            pass
    # MediaRecorder WebM often omits duration metadata. Inspect packet timestamps
    # only when necessary; keep the same timeout and a bounded output format.
    if not durations:
        try:
            result = subprocess.run(["ffprobe", "-v", "error", "-protocol_whitelist", "file",
                "-format_whitelist", "mov,matroska,webm,avi", "-select_streams", "v:0",
                "-show_packets", "-show_entries", "packet=pts_time,duration_time", "-of", "csv=p=0", str(path.resolve())],
                capture_output=True, text=True, timeout=15, check=True)
            for line in result.stdout.splitlines():
                parts = line.split(",")
                try:
                    pts = float(parts[0]); delta = float(parts[1]) if len(parts) > 1 and parts[1] != "N/A" else 0
                    if math.isfinite(pts + delta) and pts + delta > 0:
                        durations.append(pts + delta)
                except ValueError:
                    continue
        except (subprocess.TimeoutExpired, subprocess.CalledProcessError, OSError):
            raise MediaError("The video duration could not be verified.")
    if not durations:
        raise MediaError("The video has no verifiable duration.")
    duration = max(durations)
    if duration > max_seconds:
        raise MediaError(f"Video duration must not exceed {max_seconds:g} seconds.")
    return {"duration_seconds": round(duration, 2), "width": video["width"], "height": video["height"],
            "has_audio": any(x.get("codec_type") == "audio" for x in streams), "size_bytes": path.stat().st_size}


def recording_dir(root: Path, recording_id: str) -> Path:
    # IDs are server-generated and stored in a signed session; reject path syntax anyway.
    return root / UUID(recording_id).hex


def delete_recording(root: Path, recording_id: str | None) -> None:
    if recording_id:
        try:
            path = recording_dir(root, recording_id)
        except (ValueError, TypeError):
            return
        if path.is_dir():
            shutil.rmtree(path)


def save_recording(root: Path, file: FileStorage, source: str, max_seconds: int) -> tuple[str, dict]:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in FORMATS:
        raise MediaError("Choose an MP4, MOV, WebM, MKV or AVI video.")
    recording_id = uuid4().hex
    folder = recording_dir(root, recording_id)
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    folder.mkdir(mode=0o700)
    path = folder / ("recording" + suffix)
    try:
        file.save(path)
        path.chmod(0o600)
        if not path.stat().st_size:
            raise MediaError("The selected video is empty.")
        meta = probe_media(path, max_seconds)
        meta.update(source=source, status="ready_for_future_analysis", created_at=time.time())
        (folder / "metadata.json").write_text(json.dumps(meta), encoding="utf-8")
        (folder / "metadata.json").chmod(0o600)
        return recording_id, meta
    except Exception:
        delete_recording(root, recording_id)
        raise


def current_recording(root: Path, recording_id: str | None, retention_hours: int, *, preserve=False) -> dict | None:
    if not recording_id:
        return None
    try:
        folder = recording_dir(root, recording_id)
        meta = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
        if not preserve and time.time() - meta["created_at"] >= retention_hours * 3600:
            delete_recording(root, recording_id)
            return None
        return meta
    except (ValueError, TypeError, FileNotFoundError, KeyError):
        return None


def cleanup_expired(root: Path, retention_hours: int, *, excluded=()) -> int:
    cutoff = time.time() - retention_hours * 3600
    removed = 0
    if root.is_dir():
        for folder in root.iterdir():
            try:
                if folder.name in excluded or UUID(folder.name).hex != folder.name or not folder.is_dir() or folder.is_symlink():
                    continue
                if folder.stat().st_mtime < cutoff:
                    delete_recording(root, folder.name)
                    removed += 1
            except (ValueError, FileNotFoundError):
                continue
    return removed
