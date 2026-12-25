"""Deterministic geometry and speech contracts; no claims of measured model accuracy."""
from types import SimpleNamespace as S
import unittest

from app.detectors.aggregate import summarize_vision
from app.detectors.contracts import DetectionState
from app.detectors.speech import summarize_speech
from app.detectors.vision import HandTracker, facial_movement, gaze, iris_ratio, posture


def pts(n):
    return [S(x=.5, y=.5, visibility=1) for _ in range(n)]


def put(points, i, x, y, visibility=1):
    points[i] = S(x=x, y=y, visibility=visibility)


class DetectorTests(unittest.TestCase):
    def test_gaze_projection_and_missing(self):
        self.assertAlmostEqual(iris_ratio((0, 0), (2, 2), (1, 1)), .5)
        self.assertIsNone(iris_ratio((0, 0), (0, 0), (1, 1)))
        self.assertEqual(gaze(None, 0).state, DetectionState.UNAVAILABLE)
        f = pts(478)
        for i, x, y in [(234,.2,.5),(454,.8,.5),(1,.5,.5),(33,.3,.4),(133,.4,.4),(468,.35,.4),(362,.6,.4),(263,.7,.4),(473,.65,.4),(159,.35,.39),(145,.35,.41),(386,.65,.39),(374,.65,.41)]:
            put(f,i,x,y)
        self.assertTrue(gaze(f, 1).measurements['iris_centered'])
        put(f,468,.32,.4);put(f,473,.62,.4)
        self.assertFalse(gaze(f, 2).measurements['iris_centered'])
        put(f,1,.8,.5)
        self.assertEqual(gaze(f,3).state, DetectionState.UNAVAILABLE)

    def test_facial_movement_scale(self):
        f=pts(478)
        put(f,234,.2,.5);put(f,454,.8,.5);put(f,13,.5,.51);put(f,14,.5,.57)
        self.assertAlmostEqual(facial_movement(f,0).measurements['mouth_opening_ratio'],.1)

    def test_posture_partial_visibility(self):
        p=pts(33);put(p,11,.3,.5);put(p,12,.7,.5);put(p,23,.3,.9,0);put(p,24,.7,.9,0)
        posture_result=posture(p,0)
        self.assertEqual(posture_result.measurements['shoulder_tilt_degrees'],0)
        self.assertNotIn('torso_tilt_degrees',posture_result.measurements)
        put(p,12,.7,.5,.2)
        self.assertEqual(posture(p,1).state,DetectionState.UNAVAILABLE)

    def test_hand_motion_relative_to_body_and_missing(self):
        p=pts(33);put(p,11,.3,.5);put(p,12,.7,.5)
        tracker=HandTracker()
        first=tracker.measure(pts(21),None,p,0)
        self.assertNotIn('movement_detected',first.measurements)
        hand=[S(x=.6,y=.5) for _ in range(21)]
        second=tracker.measure(hand,None,p,.5)
        self.assertTrue(second.measurements['movement_detected'])
        self.assertEqual(tracker.measure(None,None,p,1).state,DetectionState.UNAVAILABLE)
        self.assertNotIn('movement_detected',tracker.measure(hand,None,p,1.5).measurements)

    def test_summary_excludes_unavailable(self):
        p=pts(33);put(p,11,.3,.5);put(p,12,.7,.5)
        summary=summarize_vision({'posture':[posture(p,0),posture(None,1)]},2)['posture']
        self.assertEqual(summary['coverage'],.5)
        self.assertEqual(summary['metrics']['shoulder_tilt_degrees']['samples'],1)
        self.assertEqual(summary['timeline'][1]['state'],'unavailable')

    def test_speech_overlap_filler_and_language(self):
        words=[S(word='Um,',start=0,end=.5),S(word='hello',start=.5,end=1)]
        seg=[S(text='Um, hello',start=0,end=2,words=words),S(text='world',start=1,end=3,words=[S(word='world',start=2,end=3)])]
        report=summarize_speech(seg,'en',4)
        self.assertEqual(report['word_count'],3)
        self.assertEqual(report['speaking_seconds_estimate'],3)
        self.assertEqual(report['words_per_speaking_minute'],60)
        self.assertEqual(report['fillers']['count'],1)
        self.assertEqual(summarize_speech(seg,'ur',4)['fillers']['status'],'unavailable')
        self.assertEqual(summarize_speech([],'en',4)['status'],'unavailable')
