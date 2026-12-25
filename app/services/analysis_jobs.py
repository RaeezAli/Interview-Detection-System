"""Single-process, single-job inference queue for local development.

Results live beside their source recording and are deleted with it. No global
report identifiers or public paths are exposed; production queue is a later phase.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from uuid import uuid4

from .inference import run_analysis
from .media import recording_dir


class BusyError(Exception):
    pass


class AnalysisManager:
    def __init__(self):
        self.lock = threading.RLock()
        self.active = None
        self.progress = 0
        self.message = ""

    def is_active(self, rid):
        with self.lock:
            return bool(rid and self.active == rid)

    def _load(self, folder):
        try:
            return json.loads((folder / "analysis.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def status(self, root, rid):
        with self.lock:
            if self.active == rid:
                return {"status": "running", "progress": self.progress, "message": self.message}
            folder = recording_dir(root, rid)
            return self._load(folder) or {"status": "idle", "progress": 0, "message": "Ready to analyze"}

    def start(self, root, rid, meta, config):
        with self.lock:
            if self.active == rid:
                return self.status(root, rid)
            if self.active is not None:
                raise BusyError("Another analysis is running. Please try again shortly.")
            folder = recording_dir(root, rid)
            paths = list(folder.glob("recording.*"))
            if len(paths) != 1 or not paths[0].is_file():
                raise FileNotFoundError("Recording unavailable")
            self.active = rid; self.progress = 0; self.message = "Preparing analysis"
            worker = threading.Thread(target=self._run, args=(rid, folder, paths[0], meta, config), daemon=True)
            worker.start()
            return self.status(root, rid)

    def _run(self, rid, folder, path, meta, config):
        def update(progress, message):
            with self.lock:
                if self.active == rid:
                    self.progress = max(self.progress, progress); self.message = message
        try:
            report = run_analysis(path, meta, config, update)
            payload = {"status": "complete", "progress": 100, "message": "Analysis complete", "report": report}
        except Exception:
            payload = {"status": "failed", "progress": 0, "message": "Analysis failed. Check the local inference setup and try again."}
        temp = folder / f"analysis-{uuid4().hex}.tmp"
        try:
            if folder.is_dir():
                temp.write_text(json.dumps(payload, allow_nan=False), encoding="utf-8")
                temp.chmod(0o600)
                temp.replace(folder / "analysis.json")
        except (OSError, ValueError):
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
        finally:
            with self.lock:
                if self.active == rid:
                    self.active = None
