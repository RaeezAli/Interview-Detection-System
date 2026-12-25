import importlib.util
import io
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from threading import Event

from app import create_app
from app.services.media import probe_media
from app.services.inference import run_analysis
from app.detectors.speech import transcribe


@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg required')
class InferenceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.clip=self.root/'clip.mp4'
        image=Path(__file__).resolve().parents[1]/'app/static/images/interview-practice.webp'
        subprocess.run(['ffmpeg','-loglevel','error','-y','-loop','1','-i',str(image),'-vf','scale=480:-2','-t','1','-c:v','libx264','-pix_fmt','yuv420p',str(self.clip)],capture_output=True,check=True,timeout=20)
        self.app=create_app({'APP_ENV':'testing','SECRET_KEY':'test','UPLOAD_DIRECTORY':str(self.root/'recordings'),'WHISPER_MODEL_DIR':str(self.root/'missing')})
        self.client=self.app.test_client()
        self.token=re.search(r'data-csrf="([^"]+)"',self.client.get('/upload').get_data(as_text=True)).group(1)
        self.headers={'X-CSRF-Token':self.token}

    def upload(self):
        result=self.client.post('/api/v1/recordings',data={'video':(io.BytesIO(self.clip.read_bytes()),'clip.mp4'),'source':'upload','consent':'yes'},headers=self.headers)
        self.assertEqual(result.status_code,201)

    def test_analysis_api_job_isolation_and_deletion(self):
        self.assertEqual(self.client.get('/api/v1/analysis/current').status_code,404)
        self.upload();self.assertEqual(self.client.post('/api/v1/analysis/current').status_code,403)
        gate=Event();self.addCleanup(gate.set)
        def fake_analysis(path,meta,config,update):
            update(50,'Testing');gate.wait(5);return {'test_result':True}
        with patch('app.services.analysis_jobs.run_analysis',side_effect=fake_analysis):
            response=self.client.post('/api/v1/analysis/current',headers=self.headers)
            self.assertEqual(response.status_code,202)
            self.assertEqual(self.client.delete('/api/v1/recordings/current',headers=self.headers).status_code,409)
            self.assertEqual(self.app.test_client().get('/api/v1/analysis/current').status_code,404)
            gate.set()
            for _ in range(100):
                state=self.client.get('/api/v1/analysis/current').json
                if state['status']=='complete':break
                time.sleep(.02)
            self.assertEqual(state['report'],{'test_result':True})
            self.assertEqual(self.client.delete('/api/v1/recordings/current',headers=self.headers).status_code,200)
            self.assertEqual(self.client.get('/api/v1/analysis/current').status_code,404)
            self.assertEqual(list((self.root/'recordings').iterdir()),[])

    @unittest.skipUnless(importlib.util.find_spec('mediapipe'), 'Install requirements-ml for real vision smoke test')
    def test_actual_mediapipe_pipeline(self):
        meta=probe_media(self.clip,900)
        result=run_analysis(self.clip,meta,self.app.config,lambda *_:None)
        self.assertEqual(result['sample_count'],2)
        self.assertTrue(result['models']['mediapipe_holistic_version'])
        self.assertEqual(result['vision']['facial_movement']['status'],'observed')
        self.assertEqual(result['speech']['status'],'unavailable')
        self.assertEqual([x['t'] for x in result['vision']['gaze']['timeline']],[0,.5])

    @unittest.skipUnless(importlib.util.find_spec('faster_whisper'), 'Install requirements-ml for real ASR smoke test')
    def test_actual_whisper_when_model_available(self):
        model_dir=Path(__file__).resolve().parents[1]/'models'/'whisper-base'
        if not (model_dir/'model.bin').is_file():
            self.skipTest('Run scripts/setup_models.py to enable speech smoke test')
        filters=subprocess.check_output(['ffmpeg','-filters'],text=True,stderr=subprocess.DEVNULL)
        if 'flite' not in filters:
            self.skipTest('FFmpeg build lacks synthetic speech filter')
        audio=self.root/'speech.wav'
        subprocess.run(['ffmpeg','-loglevel','error','-y','-f','lavfi','-i',"flite=text='Hello, my name is Alex. I enjoy software development and working with a team.':voice=slt",str(audio)],check=True,timeout=15)
        report=transcribe(audio,model_dir,10,True)
        self.assertEqual(report['status'],'observed',report)
        self.assertGreater(report['word_count'],3)
