(() => {
"use strict";
const el = id => document.getElementById(id);
const storage = "sa-interview-v1";
const key = document.querySelector('meta[name="desktop-key"]').content;
let state = null;
let recorder = null;
let recordingTimer;
let generation = 0;
let activeJob;
let busy = false;
try { state = JSON.parse(localStorage.getItem(storage)); } catch { localStorage.removeItem(storage); }

async function api(path, data) {
  const options = {headers: {"X-Desktop-Key": key}};
  if (data !== undefined) {
    options.method = "POST";
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(data);
  }
  const response = await fetch(path, options);
  const value = await response.json();
  if (!response.ok) throw new Error(typeof value.detail === "string" ? value.detail : value.message || "请求未完成，请检查输入后重试。");
  return value;
}
function message(value) { el("status").textContent = value; }
function save() {
  try {
    if (state) localStorage.setItem(storage, JSON.stringify(state));
    else localStorage.removeItem(storage);
  } catch { message("浏览器无法保存练习，请先复制回答。"); }
}
function render() {
  el("practice").hidden = !state;
  el("feedback").hidden = !state?.result;
  el("interviewEmpty").hidden = Boolean(state?.result);
  el("setup").querySelector("button").disabled = busy;
  el("clear").disabled = busy;
  if (!state) return;
  const index = state.index;
  el("position").textContent = `第 ${index + 1} / ${state.questions.length} 题 · ${state.source}`;
  el("title").textContent = state.questions[index].title;
  el("answer").value = state.answers[index];
  el("prev").disabled = index === 0 || busy;
  el("next").disabled = index === state.questions.length - 1 || busy;
  el("submit").disabled = busy;
  el("answer").disabled = busy;
  el("record").disabled = busy;
  el("audio").disabled = busy;
  const container = el("reviews");
  container.replaceChildren();
  if (!state.result) return;
  for (const [index, review] of state.result.reviews.entries()) {
    const item = document.createElement("article");
    const title = document.createElement("h3");
    title.textContent = `第 ${index + 1} 题 · ${review.total} / 100`;
    item.append(title);
    for (const value of [
      Object.entries(review.scores).map(([k, v]) => `${k} ${v}`).join(" · "),
      review.summary, "亮点：" + review.strengths, "遗漏：" + review.omissions,
      "改进建议：" + review.advice, "参考回答：" + review.reference
    ]) {
      const p = document.createElement("p");
      p.textContent = value;
      item.append(p);
    }
    container.append(item);
  }
}
async function operation(task) {
  if (busy || recorder) return;
  busy = true;
  render();
  try { await task(); } catch (error) { message(error.message); }
  finally { busy = false; render(); }
}
el("setup").addEventListener("submit", event => {
  event.preventDefault();
  if (state && !confirm("开始新练习会替换当前内容，是否继续？")) return;
  operation(async () => {
    message("正在准备题目…");
    const session = await api("/api/interview/sessions", {
      count: Number(el("count").value), direction: el("direction").value,
      question: el("question").value, source: el("source").value
    });
    state = {...session, index: 0, answers: session.questions.map(() => ""), result: null};
    save();
    message("题目已就绪。");
  });
});
el("clear").onclick = () => {
  if (recorder || !state || !confirm("清除当前练习和草稿？")) return;
  state = null; save(); render(); message("");
};
el("answer").oninput = () => {
  state.answers[state.index] = el("answer").value;
  if (state.result) {
    state.result = null;
    el("feedback").hidden = true;
  }
  save();
};
for (const [id, change] of [["prev", -1], ["next", 1]]) {
  el(id).onclick = () => { if (!recorder) {state.index += change; save(); render();} };
}
el("submit").onclick = () => operation(async () => {
  const missing = state.answers.findIndex(answer => !answer.trim());
  if (missing !== -1) { state.index = missing; save(); message("请先完成当前题目。"); return; }
  message("正在评分，整场练习可能需要几分钟…");
  state.result = await api(`/api/interview/sessions/${state.id}/score`,
    {answers: state.questions.map((q, i) => ({id: q.id, text: state.answers[i]}))});
  save();
  message(`评分完成 · 平均 ${state.result.average} 分`);
});

async function wav(blob) {
  const context = new AudioContext();
  try {
    const decoded = await context.decodeAudioData(await blob.arrayBuffer());
    if (decoded.duration > 60.05) throw new Error("请选择不超过 60 秒的音频。");
    const count = Math.min(960000, Math.ceil(decoded.duration * 16000));
    const offline = new OfflineAudioContext(1, count, 16000);
    const source = offline.createBufferSource();
    source.buffer = decoded;
    source.connect(offline.destination);
    source.start();
    const samples = (await offline.startRendering()).getChannelData(0);
    const buffer = new ArrayBuffer(44 + count * 2);
    const view = new DataView(buffer);
    const tag = (offset, value) => [...value].forEach((c, i) => view.setUint8(offset + i, c.charCodeAt(0)));
    tag(0, "RIFF"); view.setUint32(4, buffer.byteLength - 8, true); tag(8, "WAVE");
    tag(12, "fmt "); view.setUint32(16, 16, true); view.setUint16(20, 1, true);
    view.setUint16(22, 1, true); view.setUint32(24, 16000, true); view.setUint32(28, 32000, true);
    view.setUint16(32, 2, true); view.setUint16(34, 16, true); tag(36, "data");
    view.setUint32(40, count * 2, true);
    samples.forEach((value, i) => view.setInt16(44 + i * 2, Math.max(-1, Math.min(1, value)) * 32767, true));
    const bytes = new Uint8Array(buffer);
    let binary = "";
    for (let i = 0; i < bytes.length; i += 8192) binary += String.fromCharCode(...bytes.subarray(i, i + 8192));
    return btoa(binary);
  } finally { await context.close(); }
}
function transcribe(blob) {
  return operation(async () => {
    if (blob.size > 16 * 1024 * 1024) throw new Error("音频文件过大。");
    if (state.answers[state.index].trim() && !confirm("使用转写替换当前回答？")) return;
    const token = ++generation;
    el("cancel").hidden = false;
    message("正在准备音频…");
    try {
      const audio = await wav(blob);
      if (token !== generation) return;
      const job = await api("/api/jobs", {audio_base64: audio, name: "interview.wav", transcription_only: true});
      activeJob = job.id;
      if (token !== generation) { await api(`/api/jobs/${job.id}/cancel`, {}); return; }
      while (token === generation) {
        const status = await api(`/api/jobs/${job.id}`);
        if (token !== generation) return;
        message(status.stage);
        if (status.status === "SUCCEEDED") {
          state.answers[state.index] = status.result.transcript.full_text;
          state.result = null; save(); return;
        }
        if (["FAILED", "CANCELLED"].includes(status.status)) throw new Error(status.error?.message || status.stage);
        await new Promise(resolve => setTimeout(resolve, 700));
      }
    } finally { activeJob = null; el("cancel").hidden = true; }
  });
}
el("cancel").onclick = async () => {
  generation++;
  message("已请求取消，原回答已保留。");
  if (activeJob) { try { await api(`/api/jobs/${activeJob}/cancel`, {}); } catch (error) { message(error.message); } }
};
el("audio").onchange = () => {
  const file = el("audio").files[0];
  if (file) transcribe(file);
  el("audio").value = "";
};
el("record").onclick = async () => {
  if (recorder) { if (recorder.state === "recording") recorder.stop(); return; }
  el("record").disabled = true;
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({audio: true});
    recorder = new MediaRecorder(stream);
    const chunks = [];
    recorder.ondataavailable = event => chunks.push(event.data);
    recorder.onstop = () => {
      clearTimeout(recordingTimer);
      stream.getTracks().forEach(track => track.stop());
      recorder = null;
      el("record").textContent = "开始录音";
      transcribe(new Blob(chunks));
    };
    recorder.start();
    recordingTimer = setTimeout(() => { if (recorder?.state === "recording") recorder.stop(); }, 60000);
    el("record").textContent = "停止录音";
    message("正在录音，最长 60 秒。");
  } catch {
    stream?.getTracks().forEach(track => track.stop());
    recorder = null;
    message("无法使用麦克风，请允许访问或导入音频。");
  } finally { el("record").disabled = false; }
};
render();

function syncMode() {
  const interview = location.hash === "#interview" || (!location.hash && location.pathname === "/interview");
  el("analysisView").hidden = interview;
  el("interviewView").hidden = !interview;
  for (const [id, selected] of [["analysisMode", !interview], ["interviewMode", interview]]) {
    if (selected) el(id).setAttribute("aria-current", "page");
    else el(id).removeAttribute("aria-current");
  }
}
window.addEventListener("hashchange", syncMode);
syncMode();

})();
