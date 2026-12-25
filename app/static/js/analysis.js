'use strict';
const root = document.getElementById('main');
const $ = id => document.getElementById(id);
const button = $('analyze');
const progress = $('analysis-progress');
const message = $('analysis-message');
let timer;
let pending = false;
const labels = {
  gaze: ['Gaze direction estimate', {iris_centered: ['Centered iris samples', '%'], iris_ratio: ['Mean horizontal iris ratio', ''], head_offset: ['Mean horizontal head offset ratio', '']}],
  facial_movement: ['Facial movement', {mouth_opening_ratio:['Mean mouth opening / face width',''], mouth_width_ratio:['Mean mouth width / face width',''], mouth_opening_variability:['Mouth opening variability (std. dev.)',''], brow_eye_ratio:['Mean brow–eye distance / face width','']}],
  posture: ['Posture signals', {shoulder_tilt_degrees:['Mean shoulder tilt','°'], head_lateral_offset_ratio:['Mean lateral head offset / shoulder span',''], torso_tilt_degrees:['Mean torso tilt','°']}],
  gestures: ['Hand gesture activity', {visible_hands:['Mean visible hands',''], movement_detected:['Moving hand samples','%'], movement_body_spans_per_second:['Peak-hand mean movement / shoulder spans per second','']}]
};
function element(tag, text, className) { const el = document.createElement(tag); if (text != null) el.textContent = text; if (className) el.className = className; return el; }
function list(items) { const dl=element('dl',null,'metric-list'); for (const [key,val] of items) { const row=element('div'); row.append(element('dt',key),element('dd',val)); dl.append(row); } return dl; }
function render(report) {
  $('results').hidden=false;
  $('results-meta').textContent=`${report.sample_count} sampled frames · ${report.sample_hz} samples/sec · ${report.processing_seconds} sec processing time`;
  $('warnings').replaceChildren(...report.warnings.map(w=>element('p',w)));
  const cards=$('vision-cards'); cards.replaceChildren();
  for (const [key,[title,names]] of Object.entries(labels)) {
    const item=report.vision[key]; const card=element('article',null,'capture-panel');
    card.append(element('h3',title));
    const coverage=element('div',null,'coverage'); const meter=element('meter'); meter.min=0;meter.max=1;meter.value=item.coverage;meter.setAttribute('aria-label',`${title} detection coverage`);
    coverage.append(meter,element('span',`${Math.round(item.coverage*100)}% coverage`));card.append(coverage);
    const values=[];
    for (const [metric,[label,unit]] of Object.entries(names)) {const reading=item.metrics[metric]; if(!reading) continue; const value=unit==='%' ? (reading.mean*100).toFixed(1) : Number(reading.mean).toFixed(2); values.push([`${label} (${reading.samples} samples)`,`${value}${unit}`]);}
    card.append(values.length ? list(values) : element('p','No reliable observations available.','small-note'));cards.append(card);
  }
  const speech=report.speech; const speechHost=$('speech-metrics'); speechHost.replaceChildren();
  $('transcript-panel').hidden=speech.status!=='observed';
  if(speech.status==='observed') {
    const values=[['Detected language',speech.language],['Transcribed words',String(speech.word_count)],['Estimated words / speaking minute',String(speech.words_per_speaking_minute)],['Pauses between ASR segments',String(speech.pauses_between_asr_segments.length)],['English fillers',speech.fillers.status==='observed'?String(speech.fillers.count):'Unavailable for this language']];
    if(speech.fillers.status==='observed') values.push(['Fillers / speaking minute',String(speech.fillers.per_speaking_minute)]);
    speechHost.append(list(values)); $('transcript').textContent=speech.transcript;
  } else { speechHost.append(element('p',speech.reason || 'Speech measurements unavailable.')); $('transcript').textContent=''; }
}
async function check(start=false) {
  if(pending) return; pending=true;button.disabled=true;clearTimeout(timer);
  try {
    const response = await fetch(root.dataset.analysisUrl, start?{method:'POST',headers:{'X-CSRF-Token':root.dataset.csrf}}:{cache:'no-store'});
    const data=await response.json();
    if(!response.ok){ message.textContent=data.error || 'Unable to load analysis.'; button.disabled=response.status===404;return; }
    message.textContent=data.message;progress.value=data.progress;
    if(data.status==='running'){ $('results').hidden=true;timer=setTimeout(()=>check(),1500); }
    else {button.disabled=false;button.textContent=data.status==='complete'?'Run analysis again':'Analyze saved video';if(data.status==='complete') render(data.report);}
  } catch {message.textContent='Connection interrupted. Reload or retry to check the session.';button.disabled=false;}
  finally{pending=false;}
}
button.addEventListener('click',()=>check(true));
window.addEventListener('pagehide',()=>clearTimeout(timer));
check();
