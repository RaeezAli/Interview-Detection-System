'use strict';

const root = document.getElementById('main');
const $ = (id) => document.getElementById(id);
const mode = root.dataset.mode;
const maxBytes = Number(root.dataset.maxBytes);
const maxSeconds = Number(root.dataset.maxSeconds);
const consent = $('upload-consent');
const save = $('save-recording');
const remove = $('delete-recording');
const playback = $('playback');
const status = $('message');
const progress = $('upload-progress');
let selected = null;
let objectUrl = null;
let busy = false;
let hasSaved = false;
let stream = null;
let recorder = null;
let recording = false;
let opening = false;
let chunks = [];
let chunkBytes = 0;
let maxReached = false;
let failure = false;
let startedAt = 0;
let feedbackTimer = null;
let audioContext = null;
let analyser = null;
let audioData = null;
const allowedExtensions = /\.(mp4|mov|webm|mkv|avi)$/i;

function message(text, error = false) {
  status.textContent = text;
  status.classList.toggle('error', error);
}
function bytes(value) { return `${(value / 1048576).toFixed(1)} MB`; }
function clock(seconds) {
  const n = Math.max(0, Math.floor(seconds));
  return `${String(Math.floor(n / 60)).padStart(2, '0')}:${String(n % 60).padStart(2, '0')}`;
}
function validate(file) {
  if (!file || !file.size) return 'Choose a non-empty video.';
  if (!allowedExtensions.test(file.name)) return 'Choose an MP4, MOV, WebM, MKV or AVI video.';
  if (file.size > maxBytes) return `Video exceeds the ${bytes(maxBytes)} limit.`;
  return null;
}
function syncControls() {
  save.disabled = busy || recording || opening || !selected || !consent.checked || Boolean(validate(selected));
  remove.disabled = busy;
  remove.hidden = !hasSaved;
  $('analyze-recording').hidden = !hasSaved;
  consent.disabled = busy;
  if (mode === 'upload') $('video-file').disabled = busy;
  if (mode === 'live') {
    $('enable-camera').disabled = busy || opening || Boolean(stream) || recording;
    $('start-recording').disabled = busy || !stream || recording || !stream.getTracks().every(t => t.readyState === 'live');
    $('stop-recording').disabled = !recording || !recorder || recorder.state !== 'recording';
    $('disable-camera').disabled = busy || !stream || recording;
    $('discard-recording').disabled = busy || recording;
  }
}
function releasePreview() {
  playback.removeAttribute('src');
  playback.load();
  if (objectUrl) URL.revokeObjectURL(objectUrl);
  objectUrl = null;
}
function selectFile(file) {
  releasePreview();
  selected = file;
  consent.checked = false;
  if (file) {
    objectUrl = URL.createObjectURL(file);
    playback.src = objectUrl;
    playback.hidden = false;
  } else {
    playback.hidden = true;
  }
  if (mode === 'live') {
    $('recorded-preview').hidden = !file;
    if (file) {
      $('download-recording').href = objectUrl;
      $('download-recording').download = file.name;
    } else $('download-recording').removeAttribute('href');
  }
  syncControls();
}
function renderSaved(meta) {
  const host = $('saved-session');
  host.replaceChildren();
  hasSaved = Boolean(meta);
  const p = document.createElement('p');
  p.className = 'small-note';
  p.textContent = meta ? 'Validated and saved temporarily. Open the analysis workspace when ready.' : 'No recording saved in this browser session.';
  host.append(p);
  if (meta) {
    const dl = document.createElement('dl');
    dl.className = 'saved-meta';
    for (const [name, value] of [['Duration', clock(meta.duration_seconds)], ['Video size', bytes(meta.size_bytes)], ['Resolution', `${meta.width} × ${meta.height}`], ['Audio', meta.has_audio ? 'Present' : 'Not detected'], ['Source', meta.source === 'live' ? 'Live recording' : 'Uploaded video']]) {
      const box = document.createElement('div');
      const dt = document.createElement('dt'); dt.textContent = name;
      const dd = document.createElement('dd'); dd.textContent = value;
      box.append(dt, dd); dl.append(box);
    }
    host.append(dl);
  }
  syncControls();
}
async function refreshSaved() {
  try {
    const response = await fetch(root.dataset.currentUrl, { cache: 'no-store' });
    if (!response.ok) throw new Error('Unable to check saved recordings.');
    renderSaved((await response.json()).recording);
  } catch (err) {
    $('saved-session').textContent = 'Could not check the saved session. Reload to try again.';
  }
}
function uploadFile() {
  const error = validate(selected);
  if (error || !consent.checked || busy || recording) { message(error || 'Confirm consent before saving.', true); return; }
  busy = true; syncControls();
  progress.hidden = false; progress.value = 0;
  message('Uploading video…');
  const data = new FormData(); data.append('video', selected); data.append('source', mode); data.append('consent', 'yes');
  const xhr = new XMLHttpRequest();
  xhr.open('POST', root.dataset.submitUrl);
  xhr.setRequestHeader('X-CSRF-Token', root.dataset.csrf);
  xhr.responseType = 'json'; xhr.timeout = 180000;
  xhr.upload.onprogress = ({ lengthComputable, loaded, total }) => {
    if (lengthComputable) progress.value = 100 * loaded / total;
    else progress.removeAttribute('value');
  };
  xhr.upload.onload = () => { progress.removeAttribute('value'); message('Validating video on the server…'); };
  const complete = () => { busy = false; progress.hidden = true; syncControls(); };
  xhr.onload = () => {
    if (xhr.status === 201 && xhr.response && xhr.response.recording) {
      renderSaved(xhr.response.recording); consent.checked = false;
      message('Video validated and saved. You can delete it from the saved session panel.');
    } else message(xhr.response?.error || `Upload failed (HTTP ${xhr.status}). Please try again.`, true);
    complete();
  };
  xhr.onerror = xhr.ontimeout = () => { message('Could not finish the upload. Check your connection and refresh the saved session.', true); complete(); refreshSaved(); };
  xhr.send(data);
}
async function deleteSaved() {
  if (busy || !hasSaved) return;
  busy = true; syncControls();
  try {
    const response = await fetch(root.dataset.currentUrl, { method: 'DELETE', headers: {'X-CSRF-Token': root.dataset.csrf} });
    if (!response.ok) throw new Error((await response.json()).error || 'Could not delete the recording.');
    renderSaved(null); message('Saved recording deleted.');
  } catch (error) { message(error.message, true); }
  finally { busy = false; syncControls(); }
}
consent.addEventListener('change', syncControls);
save.addEventListener('click', uploadFile);
remove.addEventListener('click', deleteSaved);
playback.addEventListener('error', () => { if (selected) message('This browser cannot preview the selected format. You can still save and validate the file.', false); });

if (mode === 'upload') {
  $('video-file').addEventListener('change', (event) => {
    const file = event.target.files[0] || null;
    const error = validate(file);
    if (error) { selectFile(null); $('file-details').textContent = 'No valid file selected.'; message(error, true); return; }
    selectFile(file); $('file-details').textContent = `${file.name} · ${bytes(file.size)}`;
    message('Video selected. Confirm consent to save it.');
  });
}

function captureFeedback() {
  if (!stream) return;
  const video = $('camera');
  const cam = stream.getVideoTracks()[0]; const mic = stream.getAudioTracks()[0];
  const camLive = cam && cam.readyState === 'live' && !cam.muted && cam.enabled;
  const micLive = mic && mic.readyState === 'live' && !mic.muted && mic.enabled;
  $('camera-feedback').textContent = camLive ? 'Connected' : 'Unavailable';
  if (micLive && analyser && audioContext?.state === 'running') {
    analyser.getFloatTimeDomainData(audioData);
    const rms = Math.sqrt(audioData.reduce((sum, value) => sum + value * value, 0) / audioData.length);
    $('mic-meter').value = Math.min(1, rms * 4);
    $('mic-feedback').textContent = rms > 0.008 ? 'Signal detected' : 'Connected · quiet';
  } else {
    $('mic-meter').value = 0;
    $('mic-feedback').textContent = micLive ? 'Connected · meter unavailable' : 'Unavailable';
  }
  if (camLive && video.readyState >= 2) {
    const ctx = lightCanvas.getContext('2d', { willReadFrequently: true });
    try {
      ctx.drawImage(video, 0, 0, 32, 24);
      const pixels = ctx.getImageData(0, 0, 32, 24).data;
      let total = 0;
      for (let i = 0; i < pixels.length; i += 4) total += pixels[i] * .2126 + pixels[i + 1] * .7152 + pixels[i + 2] * .0722;
      const brightness = total / (pixels.length / 4);
      $('light-feedback').textContent = brightness < 55 ? 'Image is dim · add light' : brightness > 215 ? 'Image is very bright' : 'Image brightness is moderate';
    } catch { $('light-feedback').textContent = 'Not available'; }
  } else $('light-feedback').textContent = 'Not available';
  if (recording) {
    const elapsed = (performance.now() - startedAt) / 1000;
    $('timer').textContent = clock(elapsed);
    if (elapsed >= maxSeconds) { message('Recording reached the time limit.'); stopRecording(); }
  }
}
const lightCanvas = document.createElement('canvas'); lightCanvas.width = 32; lightCanvas.height = 24;
function releaseCamera() {
  if (feedbackTimer) clearInterval(feedbackTimer);
  feedbackTimer = null;
  if (stream) stream.getTracks().forEach(track => track.stop());
  stream = null;
  if (audioContext) audioContext.close().catch(() => {});
  audioContext = analyser = audioData = null;
  if (mode !== 'live') return;
  $('camera').srcObject = null; $('camera-placeholder').hidden = false; $('framing-guide').hidden = true;
  $('camera-feedback').textContent = 'Off'; $('mic-feedback').textContent = 'Off'; $('mic-meter').value = 0;
  $('light-feedback').textContent = 'Not available'; $('capture-status').textContent = 'Not connected';
  syncControls();
}
async function enableCamera() {
  if (opening || stream) return;
  if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
    message('Recording is not supported here. Use HTTPS or localhost in a compatible browser, or upload a video instead.', true); return;
  }
  opening = true; syncControls(); message('Requesting camera and microphone access…');
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 640 }, height: { ideal: 480 }, frameRate: { ideal: 24, max: 30 } }, audio: true });
    $('camera').srcObject = stream;
    await $('camera').play();
    $('camera-placeholder').hidden = true; $('framing-guide').hidden = false;
    $('capture-status').textContent = 'Preview only'; $('timer').textContent = '00:00';
    for (const track of stream.getTracks()) track.addEventListener('ended', () => {
      message('A capture device disconnected. Check your camera and microphone.', true);
      if (recording) { failure = true; stopRecording(); } else releaseCamera();
    });
    try {
      const AudioContextClass = window.AudioContext || window.webkitAudioContext;
      if (AudioContextClass) {
        audioContext = new AudioContextClass(); await audioContext.resume();
        analyser = audioContext.createAnalyser(); analyser.fftSize = 512;
        audioContext.createMediaStreamSource(stream).connect(analyser); audioData = new Float32Array(analyser.fftSize);
      }
    } catch { analyser = null; }
    feedbackTimer = setInterval(captureFeedback, 200);
    captureFeedback(); message('Camera and microphone enabled. Recording has not started.');
  } catch { releaseCamera(); message('Camera or microphone access failed. Check permissions, device availability and HTTPS.', true); }
  finally { opening = false; syncControls(); }
}
function startRecording() {
  if (!stream || recording || busy) return;
  if (selected && !window.confirm('Start a new recording and discard the current local preview? Download it first if needed.')) return;
  const candidates = ['video/webm;codecs=vp8,opus', 'video/webm;codecs=vp9,opus', 'video/webm', 'video/mp4'];
  const mimeType = candidates.find(type => MediaRecorder.isTypeSupported(type));
  try {
    recorder = new MediaRecorder(stream, { ...(mimeType ? { mimeType } : {}), videoBitsPerSecond: 850000, audioBitsPerSecond: 64000 });
    selectFile(null);
    chunks = []; chunkBytes = 0; maxReached = false; failure = false;
    recorder.ondataavailable = (event) => {
      if (!event.data.size) return;
      if (chunkBytes + event.data.size > maxBytes) { maxReached = true; stopRecording(); return; }
      chunks.push(event.data); chunkBytes += event.data.size;
      if (chunkBytes > maxBytes * .95 && recorder.state === 'recording') { maxReached = true; stopRecording(); }
    };
    recorder.onerror = () => { failure = true; stopRecording(); };
    recorder.onstop = () => {
      recording = false;
      const type = recorder.mimeType || chunks[0]?.type || 'video/webm';
      const ext = type.includes('mp4') ? 'mp4' : 'webm';
      const file = new File(chunks, `interview-${Date.now()}.${ext}`, { type });
      chunks = []; recorder = null;
      releaseCamera();
      if (failure || !file.size) { message('Recording could not be completed. Please try again.', true); }
      else { selectFile(file); message(maxReached ? 'Recording stopped at the size limit. Review and save the available recording.' : 'Recording complete. Review it before saving.'); }
      syncControls();
    };
    recorder.start(1000); recording = true; startedAt = performance.now();
    $('capture-status').textContent = 'Recording'; $('timer').textContent = '00:00';
    message('Recording locally. Nothing is uploaded until you choose to save.'); syncControls();
  } catch { recorder = null; recording = false; message('Unable to start recording with this browser.', true); syncControls(); }
}
function stopRecording() {
  if (recorder?.state === 'recording') { recorder.stop(); $('capture-status').textContent = 'Finishing…'; syncControls(); }
}
if (mode === 'live') {
  $('enable-camera').addEventListener('click', enableCamera);
  $('start-recording').addEventListener('click', startRecording);
  $('stop-recording').addEventListener('click', stopRecording);
  $('disable-camera').addEventListener('click', () => { releaseCamera(); message('Camera and microphone turned off.'); });
  $('discard-recording').addEventListener('click', () => { selectFile(null); message('Local recording discarded.'); });
  window.addEventListener('pagehide', () => { if (recorder?.state === 'recording') { failure = true; recorder.stop(); } releaseCamera(); releasePreview(); });
} else window.addEventListener('pagehide', releasePreview);
syncControls();
refreshSaved();
