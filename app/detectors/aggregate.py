"""Summarize only available observations; preserve timeline and coverage."""
from collections import defaultdict
from statistics import mean, pstdev

from .contracts import DetectionState


def summarize_vision(observations, total_samples):
    result = {}
    for detector, values in observations.items():
        valid = [o for o in values if o.state == DetectionState.OBSERVED]
        metrics = defaultdict(list)
        for item in valid:
            for key, val in item.measurements.items():
                if isinstance(val, (int, float)):
                    metrics[key].append(val)
        summaries = {key: {"mean": round(mean(samples), 4), "samples": len(samples)} for key, samples in metrics.items()}
        if detector == "facial_movement" and len(metrics.get("mouth_opening_ratio", [])) >= 2:
            vals = metrics["mouth_opening_ratio"]
            summaries["mouth_opening_variability"] = {"mean": round(pstdev(vals), 4), "samples": len(vals)}
        result[detector] = {"status": "observed" if valid else "unavailable", "observed_samples": len(valid),
            "total_samples": total_samples, "coverage": round(len(valid) / total_samples, 4) if total_samples else 0,
            "metrics": summaries,
            "timeline": [{"t": o.timestamp_seconds, "state": o.state.value, "measurements": o.measurements, "reason": o.reason} for o in values]}
    return result
