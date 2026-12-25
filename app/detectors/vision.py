"""Geometry measured from MediaPipe landmarks, without inferring mental states."""
from __future__ import annotations

import math
from dataclasses import dataclass
from statistics import mean

from .contracts import DetectionState, Observation


def unavailable(name, timestamp, reason):
    return Observation(name, timestamp, DetectionState.UNAVAILABLE, reason=reason)


def observed(name, timestamp, **values):
    return Observation(name, timestamp, DetectionState.OBSERVED, values)


def point(landmarks, index):
    p = landmarks[index]
    return (float(p.x), float(p.y))


def distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def midpoint(a, b):
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)


def visible(landmarks, *indices):
    return landmarks is not None and all(getattr(landmarks[i], "visibility", 0) >= .6 for i in indices)


def iris_ratio(a, b, iris):
    dx, dy = b[0] - a[0], b[1] - a[1]
    denom = dx * dx + dy * dy
    return ((iris[0] - a[0]) * dx + (iris[1] - a[1]) * dy) / denom if denom > 1e-6 else None


def gaze(face, t):
    if face is None or len(face) < 478:
        return unavailable("gaze", t, "Refined iris landmarks unavailable")
    left = iris_ratio(point(face, 33), point(face, 133), point(face, 468))
    right = iris_ratio(point(face, 362), point(face, 263), point(face, 473))
    width = distance(point(face, 234), point(face, 454))
    left_width = distance(point(face, 33), point(face, 133))
    right_width = distance(point(face, 362), point(face, 263))
    if left is None or right is None or width < .06 or min(left_width, right_width) < .01:
        return unavailable("gaze", t, "Face or eye regions too small")
    if min(distance(point(face, 159), point(face, 145)) / left_width,
           distance(point(face, 386), point(face, 374)) / right_width) < .10:
        return unavailable("gaze", t, "Eyes closed or eye opening too small")
    # Compare nose displacement to face midline to reject strong head turns.
    axis = midpoint(point(face, 234), point(face, 454))
    offset = (point(face, 1)[0] - axis[0]) / width
    if not all(math.isfinite(v) for v in (left, right, offset)) or abs(offset) > .23 or abs(left - right) > .22:
        return unavailable("gaze", t, "Head angle or iris measurements unreliable")
    centered = .35 <= left <= .65 and .35 <= right <= .65
    return observed("gaze", t, iris_centered=bool(centered), iris_ratio=round(mean([left, right]), 3), head_offset=round(offset, 3))


def facial_movement(face, t):
    if face is None or len(face) < 455:
        return unavailable("facial_movement", t, "Face landmarks unavailable")
    width = distance(point(face, 234), point(face, 454))
    if width < .06:
        return unavailable("facial_movement", t, "Face region too small")
    return observed("facial_movement", t,
                    mouth_opening_ratio=round(distance(point(face, 13), point(face, 14)) / width, 4),
                    mouth_width_ratio=round(distance(point(face, 61), point(face, 291)) / width, 4),
                    brow_eye_ratio=round(mean([distance(point(face, 105), point(face, 159)), distance(point(face, 334), point(face, 386))]) / width, 4))


def posture(pose, t):
    if not visible(pose, 11, 12):
        return unavailable("posture", t, "Shoulders not sufficiently visible")
    left, right = point(pose, 11), point(pose, 12)
    span = distance(left, right)
    if span < .05:
        return unavailable("posture", t, "Shoulder span too small")
    shoulder_tilt = math.degrees(math.atan2(abs(left[1] - right[1]), abs(left[0] - right[0])))
    values = {"shoulder_tilt_degrees": round(shoulder_tilt, 2)}
    center = midpoint(left, right)
    if visible(pose, 7, 8):
        head = midpoint(point(pose, 7), point(pose, 8))
        values["head_lateral_offset_ratio"] = round((head[0] - center[0]) / span, 3)
    if visible(pose, 23, 24):
        hips = midpoint(point(pose, 23), point(pose, 24))
        if distance(center, hips) > .06:
            values["torso_tilt_degrees"] = round(math.degrees(math.atan2(abs(center[0] - hips[0]), abs(center[1] - hips[1]))), 2)
    return observed("posture", t, **values)


@dataclass
class HandTracker:
    """Motion relative to shoulder center/scale; no movement is inferred when hands disappear."""
    previous: dict | None = None
    threshold: float = .10

    def measure(self, left_hand, right_hand, pose, t):
        if not visible(pose, 11, 12):
            self.previous = None
            return unavailable("gestures", t, "Body reference landmarks unavailable")
        a, b = point(pose, 11), point(pose, 12)
        scale = distance(a, b)
        if scale < .05:
            self.previous = None
            return unavailable("gestures", t, "Body reference too small")
        origin = midpoint(a, b)
        centers = {}
        for name, hand in (("left", left_hand), ("right", right_hand)):
            if hand is not None and len(hand) >= 21:
                center = tuple(mean([point(hand, i)[axis] for i in (0, 5, 9, 13, 17)]) for axis in (0, 1))
                centers[name] = ((center[0] - origin[0]) / scale, (center[1] - origin[1]) / scale)
        if not centers:
            self.previous = None
            return unavailable("gestures", t, "No hands visible")
        scores = []
        if self.previous:
            before_t, previous = self.previous
            dt = t - before_t
            if 0 < dt <= 1.5:
                scores = [distance(center, previous[name]) / dt for name, center in centers.items() if name in previous]
        self.previous = (t, centers)
        values = {"visible_hands": len(centers)}
        if scores:
            values["movement_body_spans_per_second"] = round(max(scores), 3)
            values["movement_detected"] = bool(max(scores) >= self.threshold)
        return observed("gestures", t, **values)


class VisionEngine:
    def __init__(self):
        import mediapipe as mp
        self.version = mp.__version__
        self.model = mp.solutions.holistic.Holistic(static_image_mode=False, model_complexity=1,
            smooth_landmarks=True, refine_face_landmarks=True, min_detection_confidence=.6, min_tracking_confidence=.6)
        self.hands = HandTracker()

    def analyze(self, frame, timestamp):
        result = self.model.process(frame)
        unpack = lambda group: group.landmark if group is not None else None
        face, pose = unpack(result.face_landmarks), unpack(result.pose_landmarks)
        return [gaze(face, timestamp), facial_movement(face, timestamp), posture(pose, timestamp),
                self.hands.measure(unpack(result.left_hand_landmarks), unpack(result.right_hand_landmarks), pose, timestamp)]

    def close(self):
        self.model.close()
