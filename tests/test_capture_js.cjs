// Exercise capture state transitions with mocked DOM and media APIs, no webcam needed.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const { File } = require('node:buffer');
const path = require('node:path');
const script = fs.readFileSync(path.join(__dirname, '../app/static/js/capture.js'), 'utf8');

function setup(mode) {
  const elements = new Map();
  let uploads = 0;
  class Element {
    constructor() { this.listeners = {}; this.classList = { toggle() {} }; this.checked = false; this.readyState = 0; this.hidden = true; this.value = 0; }
    addEventListener(name, fn) { this.listeners[name] = fn; }
    click() { return this.listeners.click?.(); }
    removeAttribute(name) { delete this[name]; }
    load() {}
    async play() {}
    append() {}
    replaceChildren() {}
  }
  const el = id => { if (!elements.has(id)) elements.set(id, new Element()); return elements.get(id); };
  el('main').dataset = { mode, csrf: 'token', maxBytes: '100000', maxSeconds: '300', submitUrl: '/api/v1/recordings', currentUrl: '/api/v1/recordings/current' };
  const tracks = ['video','audio'].map(kind => ({kind, readyState: 'live', enabled: true, muted: false, addEventListener() {}, stop() { this.readyState = 'ended'; }}));
  const stream = { getTracks: () => tracks, getVideoTracks: () => [tracks[0]], getAudioTracks: () => [tracks[1]] };
  class Recorder {
    static isTypeSupported() { return true; }
    constructor() { this.state = 'inactive'; this.mimeType = 'video/webm'; }
    start() { this.state = 'recording'; }
    stop() { this.state = 'inactive'; this.ondataavailable({ data: new Blob(['test-video'], {type:'video/webm'}) }); this.onstop(); }
  }
  class XHR {
    constructor() { this.upload = {}; }
    open() {}
    setRequestHeader(name, value) { assert.equal(name, 'X-CSRF-Token'); assert.equal(value, 'token'); }
    send(data) { uploads++; assert.equal(data.get('consent'), 'yes'); assert.equal(data.get('source'), mode); assert.ok(data.get('video').size > 0); this.status=201;this.response={recording:{duration_seconds:1,width:160,height:120,has_audio:true,source:mode,size_bytes:10}};this.onload(); }
  }
  const context = { document: {getElementById: el, createElement: () => new Element()}, window: {addEventListener(){}, confirm:()=>true}, navigator: {mediaDevices: {getUserMedia: async () => stream}}, MediaRecorder: Recorder, File, Blob, FormData, XMLHttpRequest: XHR, performance: {now:()=>1000}, setInterval:()=>1, clearInterval(){}, URL:{createObjectURL:()=> 'blob:mock', revokeObjectURL(){}}, fetch:async () => ({ok:true,json:async()=>({recording:null})}) };
  vm.runInNewContext(script, context);
  return { el, tracks, uploads:()=>uploads };
}

test('upload selection requires consent and submits only after save', async () => {
  const { el, uploads } = setup('upload');
  await new Promise(setImmediate);
  assert.equal(el('save-recording').disabled, true);
  el('video-file').listeners.change({target:{files:[new File(['video'],'test.mp4',{type:'video/mp4'})]}});
  assert.equal(el('save-recording').disabled, true);
  assert.equal(uploads(), 0);
  el('upload-consent').checked = true; el('upload-consent').listeners.change();
  assert.equal(el('save-recording').disabled,false);
  el('save-recording').click(); assert.equal(uploads(),1);
  assert.equal(el('save-recording').disabled,true);
});

test('live preview, recording, stop, release devices and consent', async () => {
  const {el,tracks,uploads} = setup('live');
  await new Promise(setImmediate);
  assert.equal(el('start-recording').disabled,true);
  await el('enable-camera').click();
  assert.equal(el('start-recording').disabled,false);
  assert.equal(el('camera-feedback').textContent,'Connected');
  el('start-recording').click();
  assert.equal(el('capture-status').textContent,'Recording');
  assert.equal(el('stop-recording').disabled,false);
  el('stop-recording').click();
  assert.ok(tracks.every(track=>track.readyState==='ended'));
  assert.equal(el('recorded-preview').hidden,false);
  assert.equal(uploads(),0);
  el('upload-consent').checked=true;el('upload-consent').listeners.change();
  el('save-recording').click();assert.equal(uploads(),1);
});
