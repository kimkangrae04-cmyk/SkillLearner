"use strict";

const $ = (sel, root = document) => root.querySelector(sel);
const RARITY = {
  common: { label: "COMMON", tier: 1, name: "일반" },
  rare: { label: "RARE", tier: 2, name: "희귀" },
  epic: { label: "EPIC", tier: 3, name: "영웅" },
  legendary: { label: "LEGENDARY", tier: 4, name: "전설" },
};
const STATE_NAME = { sharp: "선명함", fading: "흐려지는 중", rusty: "복습 필요" };
const FORGE_STEPS = ["transcript", "notes", "skill", "quiz"];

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
  renderTrees();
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

function renderTrees() {
  const root = $("#trees");
  root.querySelectorAll(".tree").forEach((el) => el.remove());
  $("#empty").hidden = state.skills.length > 0;

  const groups = new Map();
  for (const skill of state.skills) {
    if (!groups.has(skill.category)) groups.set(skill.category, []);
    groups.get(skill.category).push(skill);
  }
  const ordered = [...groups.entries()].sort((a, b) => b[1].length - a[1].length);

  for (const [category, skills] of ordered) {
    // 높은 등급이 트리 위쪽에 오도록
    skills.sort((a, b) => (RARITY[b.rarity]?.tier ?? 0) - (RARITY[a.rarity]?.tier ?? 0)
      || a.acquired_at.localeCompare(b.acquired_at));
    const tree = document.createElement("div");
    tree.className = "tree";
    tree.innerHTML = `
      <div class="tree-head">
        <span class="tree-name" title="${esc(category)}">${esc(category)}</span>
        <span class="tree-level">${skills.length}</span>
      </div>
      <div class="tree-nodes">${skills.map(nodeHtml).join("")}</div>`;
    root.appendChild(tree);
  }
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
      <span class="node-frame"><span class="node-inner"><span class="node-fill"></span></span>
        <span class="node-glyph">${esc(glyph(skill.name))}</span></span>
      <span class="node-pips" aria-hidden="true">${pips}</span>
      <span class="node-name">${esc(skill.name)}</span>
    </button>`;
}

$("#trees").addEventListener("click", (e) => {
  const node = e.target.closest(".node");
  if (node) selectSkill(Number(node.dataset.id));
});

/* ---------- 상세 패널 ---------- */
function renderDetailEmpty() {
  $("#detail").innerHTML = `<div class="detail-empty"><p>스킬 노드를 선택하면<br>상세 정보가 여기에 표시돼요.</p></div>`;
}

async function selectSkill(id) {
  state.selected = id;
  document.querySelectorAll(".node").forEach((n) => n.classList.toggle("is-selected", Number(n.dataset.id) === id));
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
    <div data-rarity="${esc(s.rarity)}">
      <div class="d-tier">${r.label} · TIER ${r.tier}</div>
      <h2 class="d-name">${esc(s.name)}</h2>
      <div class="d-cat">${esc(s.category)}</div>
    </div>
    ${s.effect ? `<div class="d-effect"><small>스킬 효과</small>${esc(s.effect)}</div>` : ""}
    ${mastery}
    <p>${esc(s.description)}</p>

    <div class="d-section"><h3>핵심 단계</h3>${list(s.steps, "d-steps", "ol")}</div>
    <div class="d-section"><h3>요령과 주의점</h3>${list(s.tips, "d-tips")}</div>
    ${s.practice ? `<div class="d-section"><h3>오늘의 연습</h3><p>${esc(s.practice)}</p></div>` : ""}

    <div class="d-section"><h3>기록</h3>
      <dl class="d-meta">
        <dt>습득일</dt><dd>${formatDate(s.acquired_at)} (${relativeDays(s.acquired_at)})</dd>
        <dt>마지막 복습</dt><dd>${s.review_count ? `${formatDate(s.last_reviewed_at)} (${relativeDays(s.last_reviewed_at)})` : "아직 없음"}</dd>
        <dt>복습 횟수</dt><dd>${s.review_count}회</dd>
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
    if (act === "delete") deleteSkill(s, e.target.closest("button"));
  };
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
      toast(data.quiz_count ? "새 스킬을 습득했어요" : "스킬을 습득했어요. 퀴즈는 상세 화면에서 다시 만들 수 있어요.");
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
}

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
  if (e.key === "Escape") {
    if (!$("#quiz-overlay").hidden) closeQuiz();
    else if (!$("#settings-overlay").hidden) $("#settings-overlay").hidden = true;
    return;
  }
  if (!$("#quiz-overlay").hidden && state.quiz && /^[1-6]$/.test(e.key)) {
    const btn = document.querySelectorAll(".q-choice")[Number(e.key) - 1];
    if (btn && !btn.disabled) answer(Number(e.key) - 1);
  }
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
  } catch (err) {
    toast(err.message, true);
  }
});
