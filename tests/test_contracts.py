import unittest

from app.detectors.contracts import DetectionState, Observation


class ObservationTests(unittest.TestCase):
    def test_observation_can_measure_zero(self):
        result = Observation("gaze", 0.5, DetectionState.OBSERVED, {"camera_facing": False})
        self.assertEqual(result.measurements["camera_facing"], False)

    def test_unavailable_is_distinct(self):
        result = Observation("pose", 1.0, DetectionState.UNAVAILABLE, reason="not visible")
        self.assertEqual(result.measurements, {})

    def test_unavailable_cannot_have_measurements(self):
        with self.assertRaises(ValueError):
            Observation("pose", 1.0, DetectionState.UNAVAILABLE, {"score": 0}, "not visible")

    def test_invalid_timestamp(self):
        for value in (-1, float("inf"), float("nan")):
            with self.subTest(value=value), self.assertRaises(ValueError):
                Observation("gaze", value, DetectionState.OBSERVED, {"angle": 0})
