import io
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import create_app
from app.services.media import cleanup_expired


class MediaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'recordings'
        self.app = create_app({'APP_ENV': 'testing', 'SECRET_KEY': 'test-only', 'UPLOAD_DIRECTORY': str(self.root)})
        self.client = self.app.test_client()
        self.token = self.token_for(self.client)

    def token_for(self, client):
        response = client.get('/upload')
        self.assertEqual(response.status_code, 200)
        return re.search(r'data-csrf="([^"]+)"', response.get_data(as_text=True)).group(1)

    def post(self, payload, filename='clip.mp4', source='upload', consent='yes', token=None):
        return self.client.post('/api/v1/recordings', data={'video': (io.BytesIO(payload), filename), 'source': source, 'consent': consent}, headers={'X-CSRF-Token': self.token if token is None else token})

    def fixture(self, kind='mp4', audio=True, live=False):
        if not shutil.which('ffmpeg') or not shutil.which('ffprobe'):
            self.skipTest('FFmpeg and FFprobe are required for integration tests')
        output = Path(self.temp.name) / ('fixture.' + kind)
        cmd = ['ffmpeg', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=gray:s=160x120:r=10:d=1']
        if audio:
            cmd += ['-f', 'lavfi', '-i', 'sine=frequency=500:duration=1']
        cmd += ['-c:v', 'libx264' if kind == 'mp4' else 'libvpx', '-pix_fmt', 'yuv420p']
        if audio:
            cmd += ['-c:a', 'aac' if kind == 'mp4' else 'libopus', '-shortest']
        if live:
            cmd += ['-live', '1']
        cmd += [str(output)]
        subprocess.run(cmd, check=True, timeout=15, capture_output=True)
        return output.read_bytes()

    def test_capture_pages(self):
        live = self.client.get('/live')
        self.assertIn(b'id="start-recording"', live.data)
        self.assertIn(b'Live capture feedback', live.data)
        self.assertIn(b'id="video-file"', self.client.get('/upload').data)
        for asset in ('/static/js/capture.js', '/static/css/capture.css'):
            response = self.client.get(asset); self.assertEqual(response.status_code, 200); response.close()

    def test_csrf_and_consent(self):
        self.assertEqual(self.post(b'x', token='invalid').status_code, 403)
        self.assertEqual(self.post(b'x', consent='no').status_code, 400)
        self.assertEqual(self.post(b'x', source='invalid').status_code, 400)
        self.assertFalse(self.root.exists())

    def test_invalid_extension_and_corrupt_media(self):
        self.assertEqual(self.post(b'not video', 'document.txt').status_code, 400)
        if shutil.which('ffprobe'):
            self.assertEqual(self.post(b'not video').status_code, 400)
            self.assertEqual(list(self.root.iterdir()), [])

    def test_missing_ffprobe(self):
        with patch('app.services.media.shutil.which', return_value=None):
            self.assertEqual(self.post(b'not video').status_code, 503)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_upload_size_limit(self):
        self.app.config['MAX_CONTENT_LENGTH'] = 1024
        self.assertEqual(self.post(b'x' * 2048).status_code, 413)

    def test_valid_mp4_and_session_deletion(self):
        data = self.fixture()
        response = self.post(data)
        self.assertEqual(response.status_code, 201, response.get_json())
        meta = response.json['recording']
        self.assertTrue(meta['has_audio'])
        self.assertEqual(meta['width'], 160)
        self.assertEqual(meta['status'], 'ready_for_future_analysis')
        self.assertAlmostEqual(meta['duration_seconds'], 1, delta=.2)
        self.assertEqual(len(list(self.root.iterdir())), 1)
        self.assertEqual(self.client.get('/api/v1/recordings/current').json['recording'], meta)
        other = self.app.test_client()
        self.assertIsNone(other.get('/api/v1/recordings/current').json['recording'])
        self.assertEqual(other.delete('/api/v1/recordings/current', headers={'X-CSRF-Token': self.token}).status_code, 403)
        self.assertEqual(self.client.delete('/api/v1/recordings/current', headers={'X-CSRF-Token': self.token}).status_code, 200)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_webm_replaces_previous_and_reports_missing_audio(self):
        first = self.fixture(audio=False)
        self.assertEqual(self.post(first).status_code, 201)
        self.assertFalse(self.client.get('/api/v1/recordings/current').json['recording']['has_audio'])
        webm = self.fixture('webm')
        response = self.post(webm, 'recording.webm', source='live')
        self.assertEqual(response.status_code, 201, response.get_json())
        self.assertEqual(response.json['recording']['source'], 'live')
        self.assertEqual(len(list(self.root.iterdir())), 1)

    def test_browser_style_webm_without_duration_metadata(self):
        data = self.fixture('webm', live=True)
        response = self.post(data, 'recording.webm', source='live')
        self.assertEqual(response.status_code, 201, response.get_json())
        self.assertAlmostEqual(response.json['recording']['duration_seconds'], 1, delta=.2)

    def test_duration_limit(self):
        data = self.fixture()
        self.app.config['MAX_VIDEO_SECONDS'] = .5
        self.assertEqual(self.post(data).status_code, 400)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_expiry_cleanup(self):
        import os
        import time
        data = self.fixture()
        self.assertEqual(self.post(data).status_code, 201)
        folder = next(self.root.iterdir())
        old = time.time() - 7200
        os.utime(folder, (old, old))
        self.assertEqual(cleanup_expired(self.root, 1), 1)
        self.assertIsNone(self.client.get('/api/v1/recordings/current').json['recording'])
