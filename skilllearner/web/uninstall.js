"use strict";

const $ = (sel) => document.querySelector(sel);
const un = { api: null, items: [], installed: false, phase: "choose" };

function esc(v) {
  return String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function human(bytes) {
  if (!bytes) return "0 B";
  const units = ["B", "KB", "MB", "GB", "TB"];
  const i = Math.min(units.length - 1, Math.floor(Math.log(bytes) / Math.log(1024)));
  return `${(bytes / 1024 ** i).toFixed(i >= 3 ? 2 : i === 0 ? 0 : 1)} ${units[i]}`;
}

function selected() {
  return un.items.filter((it) => it.checked);
}

function renderChoose() {
  $("#un-body").innerHTML = `
    <ul class="un-list">
      ${un.items.map((it, i) => `
        <li class="un-item ${it.locked ? "locked" : ""}">
          <label>
            <input type="checkbox" data-i="${i}" ${it.checked ? "checked" : ""} ${it.locked ? "disabled" : ""}>
            <span class="un-text"><b>${esc(it.label)}</b><small>${esc(it.desc)}</small></span>
            <span class="un-size">${it.size ? human(it.size) : "—"}</span>
          </label>
        </li>`).join("")}
    </ul>
    <p class="un-warn">선택한 항목은 <b>영구히 삭제</b>되고 되돌릴 수 없어요.</p>`;
  $("#un-foot").hidden = false;
  updateTotal();
}

function updateTotal() {
  $("#un-total").textContent = human(selected().reduce((sum, it) => sum + (it.size || 0), 0));
}

$("#un-body").addEventListener("change", (e) => {
  const i = e.target.dataset.i;
  if (i === undefined) return;
  un.items[Number(i)].checked = e.target.checked;
  updateTotal();
});

$("#un-cancel").addEventListener("click", () => {
  if (un.phase === "choose") un.api.finish(false);
});

$("#un-run").addEventListener("click", async () => {
  if (un.phase === "done") { un.api.finish(true); return; }
  const btn = $("#un-run");
  if (btn.dataset.confirm !== "1") {
    btn.dataset.confirm = "1";
    btn.textContent = "한 번 더 누르면 삭제";
    setTimeout(() => { if (un.phase === "choose") { btn.dataset.confirm = ""; btn.textContent = "삭제"; } }, 3500);
    return;
  }
  un.phase = "running";
  $("#un-cancel").disabled = true;
  btn.disabled = true;
  btn.textContent = "삭제하는 중…";
  $("#un-lead").textContent = "선택한 항목을 지우는 중이에요. 창을 닫지 말아 주세요.";
  const chosen = selected();
  $("#un-body").innerHTML = `<ul class="un-list">${chosen.map((it) => `
    <li class="un-item" data-id="${esc(it.id)}"><label>
      <span class="un-state" data-state="${it.id === "app" ? "wait" : "pending"}"></span>
      <span class="un-text"><b>${esc(it.label)}</b><small>${it.id === "app" ? (un.installed ? "창을 닫으면 지워져요" : "앱 폴더를 직접 지워 주세요") : "대기 중"}</small></span>
      <span class="un-size">${it.size ? human(it.size) : ""}</span>
    </label></li>`).join("")}</ul>`;
  const res = await un.api.run(chosen.map((it) => it.id));
  const failed = (res.data || []).filter((r) => !r.ok);
  un.phase = "done";
  $("#un-lead").textContent = failed.length
    ? `${failed.length}개 항목을 지우지 못했어요. 아래 내용을 확인해 주세요. 나머지는 지웠어요.`
    : (un.installed ? "선택한 항목을 지웠어요. 닫기를 누르면 SkillLearner 프로그램 파일을 지워요."
                    : "선택한 항목을 지웠어요. 이제 SkillLearner 폴더를 지우면 삭제가 끝나요.");
  $("#un-cancel").hidden = true;
  btn.disabled = false;
  btn.textContent = "닫기";
});

window.onUninstallProgress = ({ id, state, message }) => {
  const row = document.querySelector(`.un-item[data-id="${CSS.escape(id)}"]`);
  if (!row) return;
  row.querySelector(".un-state").dataset.state = state;
  row.querySelector("small").textContent =
    state === "running" ? "지우는 중…" : state === "done" ? "삭제됨" : `실패: ${message}`;
};

function start(api) {
  un.api = api;
  api.get_items().then((res) => {
    un.items = res.data.items;
    un.installed = res.data.installed;
    renderChoose();
  });
}

if (window.pywebview?.api) start(window.pywebview.api);
else window.addEventListener("pywebviewready", () => start(window.pywebview.api), { once: true });

if (new URLSearchParams(location.search).has("mock")) {   // 브라우저 미리보기용
  const GB = 1024 ** 3;
  const items = [
    { id: "app", label: "SkillLearner 프로그램", desc: "앱 파일", size: 0.31 * GB, checked: true, locked: true },
    { id: "model:qwen2.5:7b", label: "AI 모델 qwen2.5:7b", desc: "SkillLearner 설정 마법사가 받은 모델", size: 4.68 * GB, checked: false },
    { id: "model:llama3.2:latest", label: "AI 모델 llama3.2:latest", desc: "다른 프로그램에서도 쓸 수 있는 모델이에요", size: 2.02 * GB, checked: false },
    { id: "ollama", label: "Ollama 프로그램", desc: "다른 AI 앱도 Ollama를 쓸 수 있어요. 쓰지 않는다면 함께 지우세요", size: 1.71 * GB, checked: false },
    { id: "whisper", label: "Whisper 받아쓰기 모델", desc: "small", size: 0.48 * GB, checked: true },
    { id: "userdata", label: "내 스킬 기록과 설정", desc: "습득한 스킬, 복습 기록, 설정. 다시 설치했을 때 이어서 쓰려면 남겨 두세요", size: 1.2e6, checked: false },
  ];
  start({
    get_items: () => Promise.resolve({ ok: true, data: { items, installed: true } }),
    run: (ids) => new Promise((r) => {
      ids.filter((i) => i !== "app").forEach((id, k) => {
        setTimeout(() => window.onUninstallProgress({ id, state: "running", message: "" }), k * 400);
        setTimeout(() => window.onUninstallProgress({ id, state: "done", message: "" }), k * 400 + 350);
      });
      setTimeout(() => r({ ok: true, data: ids.map((id) => ({ id, ok: true })) }), ids.length * 400 + 100);
    }),
    finish: () => Promise.resolve({ ok: true }),
  });
}
