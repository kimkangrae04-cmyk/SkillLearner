"use strict";

const $ = (sel, root = document) => root.querySelector(sel);
const RARITY = {
  common: { label: "COMMON", tier: 1, name: "일반" },
  rare: { label: "RARE", tier: 2, name: "희귀" },
  epic: { label: "EPIC", tier: 3, name: "영웅" },
  legendary: { label: "LEGENDARY", tier: 4, name: "전설" },
};
const STATE_NAME = { sharp: "선명함", fading: "흐려지는 중", rusty: "복습 필요" };
const FORGE_STEPS = ["transcript", "screen", "notes", "skill", "sections", "quiz"];
const KIND_NAME = { competency: "역량", knowledge: "지식", skill: "스킬", mindset: "태도" };
const SOURCE_NAME = { captions: "사람이 만든 자막", auto_captions: "유튜브 자동 생성 자막", whisper: "Whisper 받아쓰기" };

const state = { skills: [], settings: {}, selected: null, newId: null, quiz: null };
let api = null;

/* ---------- 유틸 ---------- */
function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function call(method, ...args) {
  const res = await api[method](...args);
  if (!res || !res.ok) throw new Error(res?.error || "알 수 없는 오류");
  return res.data;
}

function formatDate(iso) {
  const d = new Date(iso);
  const p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}.${p(d.getMonth() + 1)}.${p(d.getDate())}`;
}

function relativeDays(iso) {
  const days = Math.floor((Date.now() - new Date(iso).getTime()) / 86400000);
  if (days <= 0) return "오늘";
  if (days === 1) return "어제";
  return `${days}일 전`;
}

function glyph(name) {
  return Array.from(name.replace(/[\s'"“”‘’\[\](){}]/g, ""))[0] || "?";
}

let toastTimer = null;
function toast(message, isError = false) {
  const el = $("#toast");
  el.textContent = message;
  el.classList.toggle("error", isError);
  el.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.hidden = true; }, isError ? 6000 : 3200);
}

function decayOn() { return !!state.settings.decay_enabled; }

/* ---------- 스킬 트리 ---------- */
async function loadAll() {
  state.settings = await call("get_settings");
  state.skills = await call("list_skills");
  await loadLayout();
  renderTrees(state.newId);
  renderCounters();
  if (state.selected && state.skills.some((s) => s.id === state.selected)) {
    await selectSkill(state.selected);
  } else {
    state.selected = null;
    renderDetailEmpty();
  }
}

function renderCounters() {
  $("#count-total").textContent = state.skills.length;
  const due = decayOn() ? state.skills.filter((s) => s.state === "rusty").length : 0;
  $("#count-review").textContent = due;
  $("#counter-review").classList.toggle("is-zero", due === 0);
  $("#counter-review").hidden = !decayOn();
}

/* ---------- 스킬 맵 ---------- */
const mapState = { positions: {}, presets: [], manual: false };

async function loadLayout() {
  const data = await call("get_layout");
  mapState.positions = data.positions || {};
  mapState.presets = data.presets || [];
}

function renderTrees(focusId = null) {
  $("#empty").hidden = state.skills.length > 0;
  SkillMap.setData(state.skills, mapState.positions, { focusId });
  SkillMap.setSelected(state.selected);
  $("#map-badge").hidden = Object.keys(mapState.positions).length === 0;
}

function nodeHtml(skill) {
  const tier = RARITY[skill.rarity]?.tier ?? 1;
  const pips = [1, 2, 3, 4].map((n) => `<i class="${n <= tier ? "on" : ""}"></i>`).join("");
  const flag = decayOn() && skill.state === "rusty" ? `<span class="node-flag">복습</span>` : "";
  const classes = ["node"];
  if (skill.id === state.selected) classes.push("is-selected");
  if (skill.id === state.newId) classes.push("is-new");
  const mastery = decayOn() ? skill.mastery : 1;
  return `
    <button class="${classes.join(" ")}" data-id="${skill.id}" data-state="${skill.state}"
            data-rarity="${esc(skill.rarity)}" style="--m:${mastery}"
            aria-label="${esc(skill.name)}, ${RARITY[skill.rarity]?.name ?? ""} 등급${decayOn() ? `, 숙련도 ${Math.round(mastery * 100)}%` : ""}">
      ${flag}
      <span class="node-frame">${skillSigil(skill, { mastery })}</span>
      <span class="node-pips" aria-hidden="true">${pips}</span>
      <span class="node-name">${esc(skill.name)}</span>
    </button>`;
}

SkillMap.init($("#map"), {
  renderNode: (skill) => nodeHtml(skill),
  onSelect: (id) => selectSkill(id),
  onPositionsChanged: async (positions) => {
    mapState.positions = positions;
    $("#map-badge").hidden = false;
    try { await call("save_layout", positions); } catch (err) { toast(err.message, true); }
  },
  onViewChange: (s) => { $("#map-zoom-value").textContent = `${Math.round(s * 100)}%`; },
});
// 키보드로 노드를 고를 때 (Enter/Space)
$("#map").addEventListener("click", (e) => {
  const node = e.target.closest(".node");
  if (node && e.detail === 0) selectSkill(Number(node.dataset.id));
});

$("#map-auto").addEventListener("click", async () => {
  try {
    const data = await call("reset_layout");
    mapState.positions = data.positions || {};
    renderTrees();
    SkillMap.fit();
    toast("분야별 육각 패턴으로 자동 정리했어요");
  } catch (err) { toast(err.message, true); }
});

$("#map-manual").addEventListener("click", () => {
  mapState.manual = !mapState.manual;
  SkillMap.setManual(mapState.manual);
  $("#map-manual").setAttribute("aria-pressed", String(mapState.manual));
  $("#map-manual").classList.toggle("is-on", mapState.manual);
  $("#map-hint").hidden = !mapState.manual;
});

$("#map-zoom-in").addEventListener("click", () => SkillMap.zoomBy(1.25));
$("#map-zoom-out").addEventListener("click", () => SkillMap.zoomBy(0.8));
$("#map-fit").addEventListener("click", () => SkillMap.fit());

/* ---------- 정렬 프리셋 (슬롯 1·2·3) ---------- */
function renderPresets() {
  const pop = $("#preset-pop");
  pop.innerHTML = `
    <div class="preset-head"><b>정렬 프리셋</b><small>지금 스킬 배치를 저장해 두고 언제든 불러와요</small></div>
    ${mapState.presets.map((p) => `
      <div class="preset-row ${p.empty ? "is-empty" : ""}" data-slot="${p.slot}">
        <span class="preset-slot">${p.slot}</span>
        <span class="preset-info">
          <input class="preset-name" maxlength="30" value="${esc(p.empty ? `프리셋 ${p.slot}` : p.name)}" aria-label="슬롯 ${p.slot} 이름">
          <small>${p.empty ? "비어 있음" : `${formatDate(p.saved_at)} 저장 · 스킬 ${p.count}개`}</small>
        </span>
        <span class="preset-actions">
          <button class="btn" data-preset="save">${p.empty ? "저장" : "덮어쓰기"}</button>
          <button class="btn" data-preset="load" ${p.empty ? "disabled" : ""}>불러오기</button>
          <button class="btn btn-danger btn-icon" data-preset="delete" aria-label="슬롯 ${p.slot} 비우기" ${p.empty ? "disabled" : ""}>✕</button>
        </span>
      </div>`).join("")}`;
}

$("#map-presets").addEventListener("click", () => {
  const pop = $("#preset-pop");
  const open = pop.hidden;
  if (open) renderPresets();
  pop.hidden = !open;
  $("#map-presets").setAttribute("aria-expanded", String(open));
});

$("#preset-pop").addEventListener("click", async (e) => {
  const btn = e.target.closest("[data-preset]");
  if (!btn) return;
  const row = btn.closest(".preset-row");
  const slot = Number(row.dataset.slot);
  const act = btn.dataset.preset;
  try {
    if (act === "save") {
      if (!row.classList.contains("is-empty") && btn.dataset.confirm !== "1") {
        btn.dataset.confirm = "1";
        btn.textContent = "한 번 더";
        setTimeout(() => { btn.dataset.confirm = ""; btn.textContent = "덮어쓰기"; }, 3000);
        return;
      }
      const name = row.querySelector(".preset-name").value;
      mapState.presets = await call("save_preset", slot, name, SkillMap.allPositions());
      toast(`슬롯 ${slot}에 지금 배치를 저장했어요`);
    } else if (act === "load") {
      const data = await call("load_preset", slot);
      mapState.positions = data.positions || {};
      mapState.presets = data.presets || mapState.presets;
      renderTrees();
      SkillMap.fit();
      toast(`슬롯 ${slot} 배치를 불러왔어요`);
    } else if (act === "delete") {
      mapState.presets = await call("delete_preset", slot);
      toast(`슬롯 ${slot}을 비웠어요`);
    }
    renderPresets();
  } catch (err) { toast(err.message, true); }
});

/* ---------- 상세 패널 ---------- */
function renderDetailEmpty() {
  $("#detail").innerHTML = `<div class="detail-empty"><p>스킬 노드를 선택하면<br>상세 정보가 여기에 표시돼요.</p></div>`;
}

async function selectSkill(id) {
  state.selected = id;
  SkillMap.setSelected(id);
  try {
    renderDetail(await call("get_skill", id));
  } catch (err) {
    toast(err.message, true);
  }
}

function renderDetail(s) {
  const r = RARITY[s.rarity] ?? RARITY.rare;
  const toneVar = { sharp: "var(--cyan)", fading: "var(--amber)", rusty: "var(--rust)" }[s.state];
  let reviewText = "";
  if (decayOn()) {
    reviewText = s.days_until_review > 0
      ? `${Math.ceil(s.days_until_review)}일 뒤 복습 권장`
      : "지금 복습하면 좋아요";
  }
  const mastery = decayOn() ? `
    <div class="d-mastery" style="--tone:${toneVar}">
      <div class="d-mastery-row"><span>숙련도 · ${STATE_NAME[s.state]}</span><b>${Math.round(s.mastery * 100)}%</b></div>
      <div class="bar"><span style="--m:${s.mastery}"></span><i class="bar-ticks"></i></div>
      <div class="d-mastery-row" style="margin-top:6px"><span>${reviewText}</span></div>
    </div>` : "";

  const list = (items, cls, tag = "ul") => items.length
    ? `<${tag} class="${cls}">${items.map((t) => `<li>${esc(t)}</li>`).join("")}</${tag}>` : "<p>—</p>";

  $("#detail").innerHTML = `
    <div class="d-head" data-rarity="${esc(s.rarity)}" data-state="${s.state}">
      <div class="d-sigil">${skillSigil(s, { mastery: decayOn() ? s.mastery : 1, size: 92 })}</div>
      <div>
        <div class="d-tier">${r.label} · TIER ${r.tier}</div>
        <h2 class="d-name">${esc(s.name)}</h2>
        <div class="d-cat">${esc(s.category)}</div>
      </div>
    </div>
    ${s.effect ? `<div class="d-effect"><small>스킬 효과</small>${esc(s.effect)}</div>` : ""}
    ${mastery}
    <p>${esc(s.description)}</p>

    ${sectionsHtml(s)}
    <div class="d-section"><h3>핵심 단계</h3>${list(s.steps, "d-steps", "ol")}</div>
    <div class="d-section"><h3>요령과 주의점</h3>${list(s.tips, "d-tips")}</div>
    ${s.practice ? `<div class="d-section"><h3>오늘의 연습</h3><p>${esc(s.practice)}</p></div>` : ""}

    <div class="d-section"><h3>기록</h3>
      <dl class="d-meta">
        <dt>습득일</dt><dd>${formatDate(s.acquired_at)} (${relativeDays(s.acquired_at)})</dd>
        <dt>마지막 복습</dt><dd>${s.review_count ? `${formatDate(s.last_reviewed_at)} (${relativeDays(s.last_reviewed_at)})` : "아직 없음"}</dd>
        <dt>복습 횟수</dt><dd>${s.review_count}회</dd>
        <dt>읽은 방법</dt><dd>${esc(SOURCE_NAME[s.transcript_source] || s.transcript_source)}${s.screen_source ? ` + 화면 글자(${s.screen_source.startsWith("vl:") ? "Qwen2.5-VL" : "Windows OCR"})` : ""}</dd>
        <dt>출처</dt><dd><button class="d-link" data-act="video">${esc(s.video_title)}</button>${s.channel ? `<br><small style="color:var(--muted)">${esc(s.channel)}</small>` : ""}</dd>
      </dl>
    </div>

    <div class="d-actions">
      <button class="btn btn-accent" data-act="quiz" ${s.quiz_count ? "" : "disabled"}>
        ${s.quiz_count ? `복습 퀴즈 시작 (${s.quiz_count}문제)` : "퀴즈가 없어요"}</button>
      <button class="btn" data-act="regen">퀴즈 새로 만들기</button>
      <button class="btn btn-danger" data-act="delete">스킬 삭제</button>
    </div>`;

  $("#detail").onclick = async (e) => {
    const act = e.target.closest("[data-act]")?.dataset.act;
    if (!act) return;
    if (act === "video") call("open_video", s.video_id);
    if (act === "quiz") startQuiz(s);
    if (act === "regen") regenerateQuiz(s, e.target.closest("button"));
    if (act === "sections") regenerateSections(s, e.target.closest("button"));
    if (act === "seek") call("open_video", s.video_id, Number(e.target.closest("[data-t]").dataset.t));
    if (act === "delete") deleteSkill(s, e.target.closest("button"));
  };
}

function timeText(sec) {
  sec = Math.max(0, Math.floor(sec));
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), r = sec % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}` : `${m}:${String(r).padStart(2, "0")}`;
}

function sectionsHtml(s) {
  const sections = s.sections || [];
  if (!sections.length) {
    return `<div class="d-section"><h3>구간별 핵심</h3>
      <p class="d-muted">아직 구간별 요약이 없어요.</p>
      <button class="btn" data-act="sections" style="margin-top:10px">구간별 요약 만들기</button></div>`;
  }
  return `<div class="d-section"><h3>구간별 핵심</h3>
    ${s.overview ? `<p class="d-overview">${esc(s.overview)}</p>` : ""}
    <ul class="d-sections">
      ${sections.map((sec) => `
        <li>
          <div class="d-sec-head"><span class="d-kind" data-kind="${esc(sec.kind)}">${KIND_NAME[sec.kind] || "지식"}</span><b>${esc(sec.title)}</b></div>
          <p>${esc(sec.detail)}</p>
          ${sec.ranges.length ? `<div class="d-times">${sec.ranges.map((r) =>
            `<button class="d-time" data-act="seek" data-t="${r.start}" title="이 구간부터 영상 열기">${timeText(r.start)}–${timeText(r.end)}</button>`).join("")}</div>` : ""}
        </li>`).join("")}
    </ul>
    <button class="btn btn-ghost d-small" data-act="sections">구간별 요약 다시 만들기</button>
  </div>`;
}

async function regenerateSections(s, btn) {
  btn.disabled = true;
  btn.textContent = "만드는 중… (영상을 다시 읽어요)";
  try {
    const updated = await call("regenerate_sections", s.id);
    toast("구간별 요약을 만들었어요");
    renderDetail(updated);
  } catch (err) {
    toast(err.message, true);
    btn.disabled = false;
    btn.textContent = "구간별 요약 만들기";
  }
}

async function regenerateQuiz(s, btn) {
  btn.disabled = true;
  btn.textContent = "만드는 중…";
  try {
    const data = await call("regenerate_quiz", s.id);
    toast(`새 퀴즈 ${data.quiz_count}문제를 만들었어요`);
    await selectSkill(s.id);
  } catch (err) {
    toast(err.message, true);
    btn.disabled = false;
    btn.textContent = "퀴즈 새로 만들기";
  }
}

async function deleteSkill(s, btn) {
  if (btn.dataset.confirm !== "1") {
    btn.dataset.confirm = "1";
    btn.textContent = "한 번 더 누르면 삭제";
    setTimeout(() => { btn.dataset.confirm = ""; btn.textContent = "스킬 삭제"; }, 3000);
    return;
  }
  await call("delete_skill", s.id);
  state.selected = null;
  toast(`'${s.name}' 스킬을 삭제했어요`);
  await loadAll();
}

/* ---------- 습득 ---------- */
$("#forge-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const input = $("#forge-url");
  const url = input.value.trim();
  if (!url) return;
  openForgeOverlay();
  $("#forge-btn").disabled = true;
  try {
    const data = await call("acquire", url);
    input.value = "";
    if (data.duplicate) {
      toast("이미 습득한 영상이에요. 기존 스킬을 보여줄게요.");
    } else {
      state.newId = data.id;
      const screen = data.screen_lines ? ` 화면 글자 ${data.screen_lines}줄을 반영했어요.` : "";
      toast((data.quiz_count ? "새 스킬을 습득했어요." : "스킬을 습득했어요. 퀴즈는 상세 화면에서 다시 만들 수 있어요.") + screen);
    }
    state.selected = data.id;
    await loadAll();
    state.newId = null;
  } catch (err) {
    toast(err.message, true);
  } finally {
    $("#forge-overlay").hidden = true;
    $("#forge-btn").disabled = false;
  }
});

function openForgeOverlay() {
  document.querySelectorAll("#forge-steps li").forEach((li) => li.className = "");
  $("#forge-detail").textContent = "로컬 AI 연결 확인 중";
  $("#forge-overlay").hidden = false;
}

window.onForgeProgress = ({ step, detail }) => {
  const idx = step === "done" ? FORGE_STEPS.length : FORGE_STEPS.indexOf(step);
  document.querySelectorAll("#forge-steps li").forEach((li, i) => {
    li.className = i < idx ? "done" : i === idx ? "active" : "";
  });
  $("#forge-detail").textContent = detail || "";
};

/* ---------- 복습 퀴즈 ---------- */
async function startQuiz(skill) {
  let questions;
  try {
    questions = await call("get_quiz", skill.id);
  } catch (err) {
    toast(err.message, true);
    return;
  }
  if (!questions.length) {
    toast("퀴즈가 없어요. '퀴즈 새로 만들기'를 눌러 주세요.", true);
    return;
  }
  state.quiz = { skill, questions, index: 0, attempt: 0, score: 0, locked: false };
  $("#quiz-skill").textContent = skill.name;
  $("#quiz-overlay").hidden = false;
  renderQuestion();
}

function renderQuestion() {
  const q = state.quiz;
  const item = q.questions[q.index];
  q.attempt = 0;
  q.locked = false;
  $("#quiz-progress").textContent = `${q.index + 1} / ${q.questions.length}`;
  $("#quiz-body").innerHTML = `
    <p class="q-text">${esc(item.question)}</p>
    <div class="q-choices">
      ${item.choices.map((c, i) => `
        <button class="q-choice" data-i="${i}"><span class="q-key">${i + 1}</span><span>${esc(c)}</span></button>`).join("")}
    </div>
    <div id="q-feedback"></div>
    <div class="q-foot"><button class="btn btn-accent" id="q-next" hidden>
      ${q.index + 1 === q.questions.length ? "결과 보기" : "다음 문제"}</button></div>`;
  $("#quiz-body .q-choice")?.focus();
}

$("#quiz-body").addEventListener("click", (e) => {
  const choice = e.target.closest(".q-choice");
  if (choice && !choice.disabled) answer(Number(choice.dataset.i));
  if (e.target.closest("#q-next")) nextQuestion();
  if (e.target.closest("#q-done")) closeQuiz();
});

async function answer(choiceIndex) {
  const q = state.quiz;
  if (q.locked) return;
  q.locked = true;
  q.attempt += 1;
  const item = q.questions[q.index];
  let res;
  try {
    res = await call("check_answer", item.id, choiceIndex, q.attempt);
  } catch (err) {
    toast(err.message, true);
    q.locked = false;
    return;
  }
  const buttons = [...document.querySelectorAll(".q-choice")];
  const picked = buttons[choiceIndex];
  const feedback = $("#q-feedback");

  if (res.correct) {
    q.score += q.attempt === 1 ? 1 : 0.5;       // 힌트를 보고 맞히면 절반 점수
    picked.classList.add("right");
    buttons.forEach((b) => b.disabled = true);
    feedback.innerHTML = `<div class="q-feedback right"><small>${q.attempt === 1 ? "정답" : "힌트로 정답"}</small>${esc(res.explanation || "잘했어요!")}</div>`;
    $("#q-next").hidden = false;
    $("#q-next").focus();
  } else if (res.hint !== undefined) {
    // 첫 번째 오답: 힌트를 주고 다시 고르게 한다
    picked.classList.add("wrong", "shake");
    picked.disabled = true;
    feedback.innerHTML = `<div class="q-feedback hint"><small>힌트</small>${esc(res.hint)}</div>`;
    q.locked = false;
  } else {
    // 두 번째 오답: 정답과 해설 공개
    picked.classList.add("wrong", "shake");
    buttons[res.answer_index]?.classList.add("right");
    buttons.forEach((b) => b.disabled = true);
    feedback.innerHTML = `<div class="q-feedback reveal"><small>정답은 ${res.answer_index + 1}번</small>${esc(res.explanation || "")}</div>`;
    $("#q-next").hidden = false;
    $("#q-next").focus();
  }
}

async function nextQuestion() {
  const q = state.quiz;
  if (q.index + 1 < q.questions.length) {
    q.index += 1;
    renderQuestion();
    return;
  }
  const ratio = q.score / q.questions.length;
  let updated = null;
  try {
    updated = await call("finish_quiz", q.skill.id, ratio);
  } catch (err) {
    toast(err.message, true);
  }
  const pct = Math.round(ratio * 100);
  const message = pct >= 90 ? "완벽해요. 이 스킬은 한동안 선명하게 남을 거예요."
    : pct >= 70 ? "좋아요. 기억이 단단해졌어요."
    : pct >= 50 ? "절반 넘게 기억하고 있어요. 스킬 카드를 한 번 더 읽어 보세요."
    : "많이 흐려졌어요. 영상을 다시 보고 복습하면 금방 돌아와요.";
  const next = updated && decayOn() && updated.days_until_review > 0
    ? `<p>다음 복습 권장: ${Math.ceil(updated.days_until_review)}일 뒤</p>` : "";
  $("#quiz-progress").textContent = "";
  $("#quiz-body").innerHTML = `
    <div class="q-result">
      <p class="eyebrow">복습 완료</p>
      <div class="q-score">${pct}%</div>
      <p>${message}</p>
      ${next}
    </div>
    <div class="q-foot"><button class="btn btn-accent" id="q-done">닫기</button></div>`;
  $("#q-done").focus();
  if (updated) {
    state.skills = await call("list_skills");
    renderTrees();
    renderCounters();
    renderDetail(updated);
  }
}

function closeQuiz() {
  $("#quiz-overlay").hidden = true;
  state.quiz = null;
}
$("#quiz-close").addEventListener("click", closeQuiz);

/* ---------- 설정 ---------- */
const form = $("#settings-form");

async function openSettings() {
  state.settings = await call("get_settings");
  for (const [key, value] of Object.entries(state.settings)) {
    const el = form.elements[key];
    if (!el) continue;
    if (el.type === "checkbox") el.checked = !!value;
    else el.value = value;
  }
  $("#settings-overlay").hidden = false;
  checkAi();
  checkScreenText();
}

async function checkScreenText() {
  const box = $("#screen-status");
  box.innerHTML = `<p class="ai-status">확인 중…</p>`;
  let st;
  try { st = await call("screen_text_status"); } catch (err) { box.innerHTML = `<p class="ai-status bad">${esc(err.message)}</p>`; return; }
  const link = (key, label) => `<button type="button" class="src-link" data-link="${key}">${label}</button>`;
  const vl = st.vision_installed
    ? `<li class="ok"><b>Qwen2.5-VL</b> 설치됨 (${esc(st.vision_model)})</li>`
    : `<li><b>Qwen2.5-VL</b> 없음 · 약 6GB · Apache-2.0 · 한국어 자막·슬라이드를 가장 정확하게 읽어요
         <div class="screen-actions"><button type="button" class="btn" id="pull-vision">Qwen2.5-VL 받기</button>
         ${link("qwen_vl_library", "모델 페이지")} ${link("qwen_vl_license", "라이선스")}</div>
         <div class="setup-progress" id="vision-progress" hidden><div class="bar"><span style="--m:0"></span></div>
           <div class="setup-progress-row"><span id="vision-progress-label">준비 중</span><span id="vision-progress-num"></span></div></div></li>`;
  const win = st.windows_ocr.available
    ? `<li class="ok"><b>Windows OCR</b> 사용 가능 (한국어)</li>`
    : `<li><b>Windows OCR</b> 사용 불가 · ${esc(st.windows_ocr.reason)}
         ${st.windows_ocr.reason.includes("한국어") ? link("windows_ocr_lang", "언어 팩 안내") : ""}</li>`;
  box.innerHTML = `<ul class="screen-engines">${vl}${win}</ul>`;
}

$("#screen-status").addEventListener("click", async (e) => {
  const key = e.target.closest("[data-link]")?.dataset.link;
  if (key) { call("open_link", key).catch((err) => toast(err.message, true)); return; }
  const btn = e.target.closest("#pull-vision");
  if (!btn) return;
  btn.disabled = true;
  btn.textContent = "받는 중…";
  $("#vision-progress").hidden = false;
  try {
    await call("setup_pull_model", "qwen2.5vl:7b");
    toast("Qwen2.5-VL을 받았어요. 이제 화면 속 글자도 읽어요");
  } catch (err) {
    toast(err.message, true);
  }
  checkScreenText();
});

async function checkAi() {
  const status = $("#ai-status");
  status.className = "ai-status";
  status.textContent = "연결 확인 중…";
  // 입력 중인 주소·모델로 확인하려면 먼저 저장해야 하므로, 저장된 값 기준으로 확인한다
  try {
    const data = await call("check_ai");
    $("#model-list").innerHTML = data.models.map((m) => `<option value="${esc(m)}">`).join("");
    const model = form.elements.ollama_model.value;
    if (data.models.includes(model)) {
      status.className = "ai-status ok";
      status.textContent = `연결됨 · 모델 ${data.models.length}개 설치됨`;
    } else {
      status.className = "ai-status bad";
      status.textContent = data.models.length
        ? `'${model}' 모델이 없어요. 설치된 모델: ${data.models.join(", ")}`
        : `설치된 모델이 없어요. 터미널에서 ollama pull ${model} 을 실행해 주세요.`;
    }
  } catch (err) {
    status.className = "ai-status bad";
    status.textContent = err.message;
  }
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const values = {};
  for (const el of form.elements) {
    if (!el.name) continue;
    values[el.name] = el.type === "checkbox" ? el.checked : el.type === "number" ? Number(el.value) : el.value;
  }
  try {
    state.settings = await call("save_settings", values);
    $("#settings-overlay").hidden = true;
    toast("설정을 저장했어요");
    await loadAll();
  } catch (err) {
    toast(err.message, true);
  }
});
form.elements.ollama_url.addEventListener("change", async () => {
  await call("save_settings", { ollama_url: form.elements.ollama_url.value });
  checkAi();
});
form.elements.ollama_model.addEventListener("change", async () => {
  await call("save_settings", { ollama_model: form.elements.ollama_model.value });
  checkAi();
});

$("#open-settings").addEventListener("click", openSettings);
$("#settings-close").addEventListener("click", () => { $("#settings-overlay").hidden = true; });
$("#settings-cancel").addEventListener("click", () => { $("#settings-overlay").hidden = true; });

/* ---------- 키보드 ---------- */
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !$("#preset-pop").hidden) {
    $("#preset-pop").hidden = true;
    $("#map-presets").setAttribute("aria-expanded", "false");
    return;
  }
  if (e.key === "Escape") {
    if (!$("#wipe-overlay").hidden) { closeWipe(); return; }
    if (!$("#quiz-overlay").hidden) closeQuiz();
    else if (!$("#setup-overlay").hidden && !setup.working) closeSetup();
    else if (!$("#settings-overlay").hidden) $("#settings-overlay").hidden = true;
    return;
  }
  if (!$("#quiz-overlay").hidden && state.quiz && /^[1-6]$/.test(e.key)) {
    const btn = document.querySelectorAll(".q-choice")[Number(e.key) - 1];
    if (btn && !btn.disabled) answer(Number(e.key) - 1);
  }
});

/* ---------- 설정 마법사 ---------- */
const setup = { status: null, poll: null, working: false, chosenModel: null };

function gb(bytes) { return (bytes / 1024 ** 3).toFixed(2); }

async function openSetup() {
  $("#settings-overlay").hidden = true;
  $("#setup-overlay").hidden = false;
  await refreshSetup();
}

function closeSetup() {
  clearInterval(setup.poll);
  setup.poll = null;
  $("#setup-overlay").hidden = true;
}

async function refreshSetup() {
  try {
    setup.status = await call("setup_status");
  } catch (err) {
    toast(err.message, true);
    return;
  }
  if (!setup.working) renderSetup();
}

function setSetupStep(step) {
  const order = ["ollama", "model", "done"];
  const idx = order.indexOf(step);
  document.querySelectorAll("#setup-steps li").forEach((li, i) => {
    li.className = i < idx ? "done" : i === idx ? "active" : "";
  });
}

function progressHtml(label) {
  return `<div class="setup-progress" id="setup-progress">
    <div class="bar"><span style="--m:0"></span></div>
    <div class="setup-progress-row"><span id="setup-progress-label">${esc(label)}</span><span id="setup-progress-num"></span></div>
  </div>`;
}

function sourceBox(kind) {
  const st = setup.status;
  const link = (key, label) => `<button type="button" class="src-link" data-link="${key}">${label}</button>`;
  if (kind === "ollama") {
    return `
      <details class="src-box" open>
        <summary>Ollama가 뭔지, 어디서 받는지 먼저 확인하기</summary>
        <p>Ollama는 내 PC에서 AI 모델을 돌리는 무료 오픈소스 프로그램이에요(MIT 라이선스). SkillLearner가 만든 프로그램이 아니에요.
          설치 전에 아래 공식 페이지를 직접 열어 확인해 보세요.</p>
        <ul>
          <li>${link("ollama_site", "Ollama 공식 사이트")} <code>ollama.com</code></li>
          <li>${link("ollama_releases", "다운로드 출처: Ollama 공식 GitHub 릴리스")} <code>github.com/ollama/ollama/releases</code></li>
          <li>${link("ollama_source", "소스 코드")} · ${link("ollama_license", "라이선스(MIT)")}</li>
        </ul>
        <p class="src-url">설치 버튼이 내려받는 정확한 주소<br><code>${esc(st.installer_url)}</code></p>
        <p>직접 받고 싶다면 ${link("ollama_download", "공식 다운로드 페이지")}에서 설치한 뒤 <b>다시 확인</b>을 눌러도 돼요.</p>
      </details>`;
  }
  return `
    <details class="src-box">
      <summary>모델 출처 확인하기</summary>
      <p>모델은 Ollama 공식 모델 저장소에서 받아요. Qwen2.5는 Alibaba Cloud가 Apache-2.0 라이선스로 공개한 모델이에요.</p>
      <ul>
        <li>${link("qwen_library", "Ollama 모델 페이지: qwen2.5")} <code>ollama.com/library/qwen2.5</code></li>
        <li>${link("qwen_license", "Qwen2.5 라이선스(Apache-2.0)")}</li>
      </ul>
    </details>`;
}

function renderSetup() {
  const st = setup.status;
  const body = $("#setup-body");
  if (!st.running) {
    setSetupStep("ollama");
    const warn = st.windows_supported ? "" :
      `<p class="setup-warn">Ollama는 Windows 10 22H2 이상에서 동작해요. 먼저 Windows를 업데이트해 주세요.</p>`;
    if (st.installed) {
      body.innerHTML = `${warn}
        <p class="setup-text">Ollama가 설치돼 있지만 <b>꺼져 있어요</b>. 켜면 바로 다음 단계로 넘어가요.</p>
        <div class="setup-actions"><button class="btn btn-accent" data-setup="start">Ollama 켜기</button></div>`;
    } else {
      const install = st.can_auto_install
        ? `<button class="btn btn-accent" data-setup="install" ${st.windows_supported ? "" : "disabled"}>Ollama 설치하기</button>`
        : `<button class="btn btn-accent" data-setup="page">Ollama 다운로드 페이지 열기</button>`;
      body.innerHTML = `${warn}
        <p class="setup-text">SkillLearner는 영상을 요약할 AI를 <b>내 PC에서</b> 돌려요. 이를 위해 무료 오픈소스 프로그램
          <b>Ollama</b>(MIT 라이선스)가 필요해요. 영상 내용은 외부 서버로 보내지 않아요.</p>
        <p class="setup-text">${st.can_auto_install
          ? "아래 버튼을 누르면 Ollama 공식 설치 파일을 내려받아 설치 창을 열어 줘요. 설치 창에서 <b>Install</b>을 누르면 돼요."
          : "Ollama 홈페이지에서 설치한 뒤 <b>다시 확인</b>을 눌러 주세요."}</p>
        <div class="setup-actions">${install}<button class="btn" data-setup="recheck">다시 확인</button></div>
        ${sourceBox("ollama")}`;
    }
    return;
  }
  if (!st.model_ready) {
    setSetupStep("model");
    const chosen = setup.chosenModel || st.recommended.find((m) => m.default)?.name || st.model;
    const options = st.recommended.map((m) => `
      <label class="model-option">
        <input type="radio" name="setup-model" value="${esc(m.name)}" ${m.name === chosen ? "checked" : ""}>
        <span><b>${esc(m.name)}</b><small>${esc(m.size)} · ${esc(m.need)} · ${esc(m.license)}</small></span>
      </label>`).join("");
    const installed = st.models.length
      ? `<p class="setup-text" style="font-size:13px">이미 설치된 모델: ${st.models.map(esc).join(", ")} — 설정에서 이 모델을 골라 써도 돼요.</p>` : "";
    body.innerHTML = `
      <p class="setup-text">Ollama가 준비됐어요. 이제 요약에 쓸 <b>AI 모델</b>을 내려받아요. 처음 한 번만 받으면 돼요.</p>
      <div class="model-options">${options}</div>
      ${installed}
      <div class="setup-actions"><button class="btn btn-accent" data-setup="pull">모델 받기</button></div>
      ${sourceBox("model")}`;
    return;
  }
  setSetupStep("done");
  document.querySelectorAll("#setup-steps li").forEach((li) => li.className = "done");
  body.innerHTML = `
    <div class="setup-done">
      <div class="empty-node" aria-hidden="true"></div>
      <p class="setup-text"><b>준비 완료!</b> AI 모델 <b>${esc(st.model)}</b>을 사용해요.<br>
        이제 배우고 싶은 유튜브 영상 링크를 붙여 넣고 습득해 보세요.</p>
      <div class="setup-actions" style="justify-content:center"><button class="btn btn-accent" data-setup="finish">시작하기</button></div>
    </div>`;
}

$("#setup-body").addEventListener("click", async (e) => {
  const linkKey = e.target.closest("[data-link]")?.dataset.link;
  if (linkKey) { call("open_link", linkKey).catch((err) => toast(err.message, true)); return; }
  const act = e.target.closest("[data-setup]")?.dataset.setup;
  if (!act) return;
  const btn = e.target.closest("button");
  if (act === "recheck") { await refreshSetup(); if (!setup.status.running) toast("아직 Ollama를 찾지 못했어요"); }
  if (act === "page") call("open_download_page");
  if (act === "finish") { closeSetup(); await loadAll(); }
  if (act === "cancel") { call("setup_cancel"); btn.disabled = true; }
  if (act === "start") {
    btn.disabled = true; btn.textContent = "켜는 중…";
    try { setup.status = await call("setup_start_ollama"); renderSetup(); }
    catch (err) { toast(err.message, true); btn.disabled = false; btn.textContent = "Ollama 켜기"; }
  }
  if (act === "install") runInstall();
  if (act === "pull") {
    setup.chosenModel = document.querySelector("input[name=setup-model]:checked")?.value;
    runPull(setup.chosenModel);
  }
});

async function runInstall() {
  setup.working = true;
  $("#setup-body").innerHTML = `
    <p class="setup-text">Ollama 공식 설치 파일을 내려받는 중이에요.</p>
    ${progressHtml("내려받는 중")}
    <div class="setup-actions"><button class="btn" data-setup="cancel">취소</button></div>`;
  try {
    await call("setup_install_ollama");
    $("#setup-body").innerHTML = `
      <p class="setup-text"><b>설치 창이 열렸어요.</b> 설치 창에서 <b>Install</b>을 눌러 주세요.
        (Windows가 "이 앱이 디바이스를 변경하도록 허용하시겠어요?"라고 물으면 <b>예</b>를 누르세요.)</p>
      <p class="setup-text">설치가 끝나면 자동으로 다음 단계로 넘어가요.</p>
      <div class="setup-actions"><button class="btn" data-setup="recheck">다시 확인</button></div>`;
    setup.working = false;
    clearInterval(setup.poll);
    setup.poll = setInterval(async () => {
      if ($("#setup-overlay").hidden) return;
      const st = await call("setup_status").catch(() => null);
      if (st?.running) { clearInterval(setup.poll); setup.poll = null; setup.status = st; renderSetup(); }
    }, 3000);
  } catch (err) {
    setup.working = false;
    toast(err.message, true);
    renderSetup();
  }
}

async function runPull(model) {
  setup.working = true;
  $("#setup-body").innerHTML = `
    <p class="setup-text"><b>${esc(model)}</b> 모델을 내려받는 중이에요. 인터넷 속도에 따라 몇 분에서 수십 분 걸려요.
      중간에 멈춰도 다시 누르면 이어서 받아요.</p>
    ${progressHtml("준비 중")}
    <div class="setup-actions"><button class="btn" data-setup="cancel">취소</button></div>`;
  try {
    setup.status = await call("setup_pull_model", model);
    state.settings = await call("get_settings");
    toast("AI 모델을 받았어요");
  } catch (err) {
    toast(err.message, true);
    await refreshSetup().catch(() => {});
  }
  setup.working = false;
  renderSetup();
}

const PULL_STATUS = {
  "pulling manifest": "모델 정보 확인 중",
  "verifying sha256 digest": "파일 검증 중",
  "writing manifest": "마무리 중",
  "success": "완료",
};

window.onSetupProgress = (p) => {
  const vbar = $("#vision-progress:not([hidden]) .bar span");
  if (vbar) {
    const r = p.total ? Math.min(1, p.completed / p.total) : 0;
    vbar.style.setProperty("--m", r);
    $("#vision-progress-label").textContent = PULL_STATUS[p.status] || "모델 내려받는 중";
    $("#vision-progress-num").textContent = p.total ? `${gb(p.completed)} / ${gb(p.total)} GB · ${Math.round(r * 100)}%` : "";
  }
  const bar = $("#setup-progress .bar span");
  if (!bar) return;
  const ratio = p.total ? Math.min(1, p.completed / p.total) : 0;
  bar.style.setProperty("--m", ratio);
  let label = p.stage === "installer" ? "설치 파일 내려받는 중" : (PULL_STATUS[p.status] || "모델 내려받는 중");
  $("#setup-progress-label").textContent = label;
  $("#setup-progress-num").textContent = p.total ? `${gb(p.completed)} / ${gb(p.total)} GB · ${Math.round(ratio * 100)}%` : "";
};

$("#setup-later").addEventListener("click", closeSetup);
$("#open-setup").addEventListener("click", openSetup);
/* ---------- 내 데이터 완전히 삭제 ---------- */
function humanSize(bytes) {
  if (!bytes) return "0 B";
  const u = ["B", "KB", "MB", "GB", "TB"];
  const i = Math.min(u.length - 1, Math.floor(Math.log(bytes) / Math.log(1024)));
  return `${(bytes / 1024 ** i).toFixed(i >= 3 ? 2 : i === 0 ? 0 : 1)} ${u[i]}`;
}

async function openWipe() {
  $("#settings-overlay").hidden = true;
  $("#wipe-overlay").hidden = false;
  $("#wipe-body").innerHTML = `<p class="un-loading">확인하는 중…</p>`;
  let d;
  try { d = await call("data_summary"); } catch (err) { toast(err.message, true); $("#wipe-overlay").hidden = true; return; }
  const c = d.counts;
  $("#wipe-body").innerHTML = `
    <p class="setup-text">SkillLearner에는 서버 계정이 없어요. 아래 기록은 모두 이 PC에만 저장돼 있고, 지우면 <b>복구할 수 없어요</b>.
      지운 자리는 덮어써서 파일에서도 되살릴 수 없게 해요.</p>
    <ul class="wipe-list">
      <li><span>습득한 스킬</span><b>${c.skills}개</b></li>
      <li><span>복습 기록</span><b>${c.reviews}회</b></li>
      <li><span>복습 퀴즈 문제</span><b>${c.quiz}개</b></li>
      <li><span>스킬 맵 배치와 정렬 프리셋</span><b>${c.custom_layout ? "수동 배치 · " : ""}프리셋 ${c.presets}개</b></li>
      <li><span>설정과 앱 로그</span><b>${c.custom_settings ? "바꾼 설정 있음" : "기본값"}</b></li>
      <li class="wipe-total"><span>데이터 폴더</span><b>${humanSize(d.size)}</b></li>
    </ul>
    <p class="d-muted wipe-folder">${esc(d.folder)}</p>
    ${d.extras.length ? `
      <p class="setup-text" style="margin-top:16px"><b>함께 지울 수 있는 것</b> (선택) · 다른 프로그램도 쓸 수 있어서 기본으로는 남겨요</p>
      <ul class="un-list">${d.extras.map((it) => `
        <li class="un-item"><label>
          <input type="checkbox" class="wipe-extra" value="${esc(it.id)}">
          <span class="un-text"><b>${esc(it.label)}</b><small>${esc(it.desc)}</small></span>
          <span class="un-size">${it.size ? humanSize(it.size) : "—"}</span>
        </label></li>`).join("")}</ul>` : ""}
    <label class="wipe-confirm">
      <span>확인을 위해 <b>삭제</b>라고 입력하세요</span>
      <input id="wipe-word" autocomplete="off" spellcheck="false" placeholder="삭제">
    </label>
    <div class="settings-actions">
      <button type="button" class="btn" id="wipe-cancel">취소</button>
      <button type="button" class="btn btn-accent" id="wipe-run" disabled>모두 영구 삭제</button>
    </div>`;
  $("#wipe-word").focus();
}

function closeWipe() { $("#wipe-overlay").hidden = true; }

$("#wipe-body").addEventListener("input", (e) => {
  if (e.target.id === "wipe-word") $("#wipe-run").disabled = e.target.value.trim() !== "삭제";
});

$("#wipe-body").addEventListener("click", async (e) => {
  if (e.target.closest("#wipe-cancel")) { closeWipe(); return; }
  if (!e.target.closest("#wipe-run")) return;
  const btn = $("#wipe-run");
  btn.disabled = true;
  btn.textContent = "지우는 중…";
  const extras = [...document.querySelectorAll(".wipe-extra:checked")].map((el) => el.value);
  try {
    const res = await call("delete_all_data", $("#wipe-word").value, extras);
    closeWipe();
    state.selected = null;
    state.skills = [];
    mapState.positions = {};
    toast(res.failed ? `내 데이터를 지웠어요. 함께 고른 항목 중 ${res.failed}개는 지우지 못했어요.` : "내 데이터를 모두 지웠어요. 처음 설치한 상태예요.", !!res.failed);
    await loadAll();
    const st = await call("setup_status").catch(() => null);
    if (st && (!st.running || !st.model_ready)) { setup.status = st; $("#setup-overlay").hidden = false; renderSetup(); }
  } catch (err) {
    toast(err.message, true);
    btn.disabled = false;
    btn.textContent = "모두 영구 삭제";
  }
});

$("#open-wipe").addEventListener("click", openWipe);
$("#wipe-close").addEventListener("click", closeWipe);

$("#open-uninstall").addEventListener("click", async (e) => {
  const btn = e.currentTarget;
  if (btn.dataset.confirm !== "1") {
    btn.dataset.confirm = "1";
    btn.textContent = "앱을 닫고 열기";
    setTimeout(() => { btn.dataset.confirm = ""; btn.textContent = "삭제 마법사"; }, 3500);
    return;
  }
  try { await call("open_uninstaller"); } catch (err) { toast(err.message, true); }
});

/* ---------- 시작 ---------- */
function waitForApi() {
  return new Promise((resolve) => {
    if (window.pywebview?.api) return resolve(window.pywebview.api);
    window.addEventListener("pywebviewready", () => resolve(window.pywebview.api), { once: true });
    if (new URLSearchParams(location.search).has("mock")) {   // 브라우저 미리보기용
      const s = document.createElement("script");
      s.src = "dev-mock.js";
      document.head.appendChild(s);
    }
  });
}

waitForApi().then(async (resolved) => {
  api = resolved;
  try {
    await loadAll();
    // AI가 준비되지 않았으면 설정 마법사를 띄운다
    const st = await call("setup_status");
    if (!st.running || !st.model_ready) {
      setup.status = st;
      $("#setup-overlay").hidden = false;
      renderSetup();
    }
  } catch (err) {
    toast(err.message, true);
  }
});
