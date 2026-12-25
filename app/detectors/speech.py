"""Locally run ASR; transcript estimates are not speaking ability judgments."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

FILLERS = {"um", "uh", "erm", "er", "umm", "uhh", "hmm", "ah"}


def summarize_speech(segments, language, duration, language_probability=None):
    words = []
    intervals = []
    text = []
    for seg in segments:
        text.append(str(seg.text).strip())
        start, end = max(0, float(seg.start)), min(duration, float(seg.end))
        if end > start:
            intervals.append((start, end))
        for word in seg.words or []:
            if word.start is not None and word.end is not None and word.end >= word.start:
                token = str(word.word).strip()
                if token and any(ch.isalnum() for ch in token):
                    words.append({"text": token, "start": round(float(word.start), 2), "end": round(float(word.end), 2)})
    merged = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(end, merged[-1][1])
        else:
            merged.append([start, end])
    speaking_seconds = sum(end - start for start, end in merged)
    if not words or speaking_seconds <= 0:
        return {"status": "unavailable", "reason": "No transcribed speech with word timestamps", "language": language}
    fillers = []
    if language == "en":
        for word in words:
            normalized = re.sub(r"[^a-z]", "", word["text"].lower())
            if normalized in FILLERS:
                fillers.append({"word": normalized, "timestamp_seconds": word["start"]})
    pauses = [{"start_seconds": round(left[1], 2), "duration_seconds": round(right[0] - left[1], 2)}
              for left, right in zip(merged, merged[1:]) if right[0] - left[1] >= 1]
    return {"status": "observed", "language": language, "language_probability": language_probability,
            "transcript": " ".join(text), "word_count": len(words), "speaking_seconds_estimate": round(speaking_seconds, 2),
            "words_per_speaking_minute": round(len(words) * 60 / speaking_seconds, 1), "pauses_between_asr_segments": pauses,
            "fillers": {"status": "observed", "count": len(fillers), "per_speaking_minute": round(len(fillers) * 60 / speaking_seconds, 2), "events": fillers} if language == "en" else {"status": "unavailable", "reason": "Filler vocabulary is currently English-only"}}


def transcribe(path: Path, model_dir: Path, duration: float, has_audio: bool):
    if not has_audio:
        return {"status": "unavailable", "reason": "Recording has no audio stream"}
    if not (model_dir / "model.bin").is_file():
        return {"status": "unavailable", "reason": "Local Faster-Whisper model missing; run the model setup command"}
    try:
        import numpy as np
        from faster_whisper import WhisperModel
        decoded = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file",
            "-format_whitelist", "mov,matroska,webm,avi,wav", "-i", str(path.resolve()), "-map", "0:a:0",
            "-t", str(duration), "-ac", "1", "-ar", "16000", "-f", "f32le", "pipe:1"],
            capture_output=True, check=True, timeout=120)
        samples = np.frombuffer(decoded.stdout, dtype="<f4").copy()
        if not samples.size:
            return {"status": "unavailable", "reason": "No decodable audio samples"}
        model = WhisperModel(str(model_dir.resolve()), device="cpu", compute_type="int8", local_files_only=True, cpu_threads=2)
        segments, info = model.transcribe(samples, beam_size=3, word_timestamps=True, vad_filter=True, condition_on_previous_text=False)
        return summarize_speech(segments, info.language, duration, round(info.language_probability, 3))
    except Exception:
        return {"status": "error", "reason": "Speech inference failed; verify dependencies and model files"}
