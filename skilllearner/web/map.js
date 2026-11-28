// 스킬 맵: 끝없이 넓어지는 그래픽 맵. 끌어서 이동, 휠로 확대·축소, 수동 정리 모드에서 노드 끌기.
"use strict";

const SkillMap = (() => {
  const SVG_NS = "http://www.w3.org/2000/svg";
  const MIN_SCALE = 0.15;
  const MAX_SCALE = 2;
  const SNAP = 10;

  let el, world, svg, nodesLayer, labelsLayer;
  let opts = {};
  let skills = [];
  let auto = null;
  let layout = { nodes: {}, clusters: [] };
  let stored = {};
  let manual = false;
  let selected = null;
  const view = { x: 0, y: 0, s: 1 };
  let fitted = false;

  function init(viewport, options) {
    el = viewport;
    opts = options;
    el.insertAdjacentHTML("afterbegin", `
      <div class="map-world">
        <svg class="map-svg" width="1" height="1" aria-hidden="true"></svg>
        <div class="map-labels"></div>
        <div class="map-nodes"></div>
      </div>`);
    world = el.querySelector(".map-world");
    svg = el.querySelector(".map-svg");
    labelsLayer = el.querySelector(".map-labels");
    nodesLayer = el.querySelector(".map-nodes");
    el.addEventListener("wheel", onWheel, { passive: false });
    el.addEventListener("pointerdown", onPointerDown);
    new ResizeObserver(() => applyView()).observe(el);
  }

  // ---------- 데이터 ----------
  function setData(list, positions, { focusId = null } = {}) {
    skills = list;
    stored = { ...(positions || {}) };
    auto = SkillLayout.autoLayout(skills);
    layout = SkillLayout.applyPositions(auto, stored);
    draw();
    if (!fitted && skills.length) { fit(false); fitted = true; }
    if (!skills.length) { view.x = el.clientWidth / 2; view.y = el.clientHeight / 2; view.s = 1; applyView(); }
    if (focusId && layout.nodes[focusId]) centerOn(focusId);
  }

  function setSelected(id) {
    selected = id;
    nodesLayer.querySelectorAll(".node").forEach((n) => n.classList.toggle("is-selected", Number(n.dataset.id) === id));
    drawEdges();
  }

  function setManual(on) {
    manual = on;
    el.classList.toggle("is-manual", on);
  }

  function hasManual() { return Object.keys(stored).length > 0; }

  function allPositions() {
    const out = {};
    for (const [id, n] of Object.entries(layout.nodes)) out[id] = [Math.round(n.x), Math.round(n.y)];
    return out;
  }

  // ---------- 그리기 ----------
  function draw() {
    nodesLayer.innerHTML = skills.map((s) => {
      const n = layout.nodes[s.id];
      return `<div class="map-node" data-id="${s.id}" style="left:${n.x}px;top:${n.y}px">${opts.renderNode(s)}</div>`;
    }).join("");
    drawEdges();
  }

  function hexPoints(cx, cy, r) {
    return Array.from({ length: 6 }, (_, i) => {
      const a = (Math.PI / 3) * i;
      return `${(cx + r * Math.cos(a)).toFixed(1)},${(cy + r * Math.sin(a)).toFixed(1)}`;
    }).join(" ");
  }

  function hotChain() {
    const hot = new Set();
    let id = selected;
    while (id && layout.nodes[id]) {
      const parent = layout.nodes[id].parent;
      if (!parent) break;
      hot.add(`${parent}-${id}`);
      id = parent;
    }
    return hot;
  }

  function drawEdges() {
    layout = SkillLayout.applyPositions(auto, stored);
    const hot = hotChain();
    const parts = [
      // 맵 한가운데 표시 (레이더 고리)
      `<g class="map-origin"><circle r="60"/><circle r="140"/><path d="M-16 0H16M0-16V16"/></g>`,
    ];
    for (const c of layout.clusters) {
      parts.push(`<polygon class="map-cluster" points="${hexPoints(c.x, c.y, c.radius)}"/>`);
    }
    for (const n of Object.values(layout.nodes)) {
      if (!n.parent) continue;
      const p = layout.nodes[n.parent];
      const cls = ["map-edge", n.ring === 1 ? "trunk" : "", hot.has(`${n.parent}-${n.id}`) ? "hot" : ""].join(" ");
      // 가지 중간에 작은 마름모 마디
      const mx = (p.x + n.x) / 2, my = (p.y + n.y) / 2;
      parts.push(`<line class="${cls}" x1="${p.x}" y1="${p.y}" x2="${n.x}" y2="${n.y}"/>`
        + `<rect class="map-joint ${hot.has(`${n.parent}-${n.id}`) ? "hot" : ""}" x="${mx - 3}" y="${my - 3}" width="6" height="6" transform="rotate(45 ${mx} ${my})"/>`);
    }
    svg.innerHTML = parts.join("");

    labelsLayer.innerHTML = layout.clusters.map((c) => {
      const top = c.y - c.radius * Math.sin(Math.PI / 3);
      return `<div class="map-cluster-label" style="left:${c.x}px;top:${top}px">
        <span>${escapeHtml(c.category)}</span><b>${c.members.length}</b></div>`;
    }).join("");

    for (const node of nodesLayer.children) {
      const n = layout.nodes[node.dataset.id];
      if (n) { node.style.left = `${n.x}px`; node.style.top = `${n.y}px`; }
    }
  }

  function escapeHtml(v) {
    return String(v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }

  // ---------- 보기 (이동·확대) ----------
  function applyView() {
    if (!world) return;
    world.style.transform = `translate(${view.x}px, ${view.y}px) scale(${view.s})`;
    const minor = 40 * view.s, major = 200 * view.s;
    el.style.backgroundSize = `${major}px ${major}px, ${major}px ${major}px, ${minor}px ${minor}px`;
    el.style.backgroundPosition = `${view.x}px ${view.y}px, ${view.x}px ${view.y}px, ${view.x}px ${view.y}px`;
    el.style.setProperty("--zoom", view.s);
    opts.onViewChange && opts.onViewChange(view.s);
  }

  function zoomAt(factor, sx, sy) {
    const s = Math.min(MAX_SCALE, Math.max(MIN_SCALE, view.s * factor));
    const wx = (sx - view.x) / view.s, wy = (sy - view.y) / view.s;
    view.s = s;
    view.x = sx - wx * s;
    view.y = sy - wy * s;
    applyView();
  }

  function zoomBy(factor) { zoomAt(factor, el.clientWidth / 2, el.clientHeight / 2); }

  function fit(animate = true) {
    const list = Object.values(layout.nodes);
    if (!list.length) return;
    const b = SkillLayout.bounds(layout.nodes);
    const pad = 180;
    const w = b.maxX - b.minX + pad * 2, h = b.maxY - b.minY + pad * 2;
    const top = 70;   // 위쪽 도구 막대 높이만큼 비워 둔다
    const s = Math.min(1.1, Math.max(MIN_SCALE, Math.min(el.clientWidth / w, (el.clientHeight - top) / h)));
    moveTo((b.minX + b.maxX) / 2, (b.minY + b.maxY) / 2 - top / 2 / s, s, animate);
  }

  function centerOn(id) {
    const n = layout.nodes[id];
    if (n) moveTo(n.x, n.y, Math.max(view.s, 0.8), true);
  }

  function moveTo(wx, wy, s, animate) {
    const target = { x: el.clientWidth / 2 - wx * s, y: el.clientHeight / 2 - wy * s, s };
    if (!animate || matchMedia("(prefers-reduced-motion: reduce)").matches) {
      Object.assign(view, target);
      applyView();
      return;
    }
    const from = { ...view };
    const start = performance.now();
    const step = (t) => {
      const k = Math.min(1, (t - start) / 320);
      const e = 1 - Math.pow(1 - k, 3);
      view.x = from.x + (target.x - from.x) * e;
      view.y = from.y + (target.y - from.y) * e;
      view.s = from.s + (target.s - from.s) * e;
      applyView();
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  function onWheel(e) {
    e.preventDefault();
    const rect = el.getBoundingClientRect();
    zoomAt(Math.exp(-e.deltaY * 0.0015), e.clientX - rect.left, e.clientY - rect.top);
  }

  // ---------- 끌기: 배경 = 이동, 노드 = 선택 (수동 정리 중이면 옮기기) ----------
  function onPointerDown(e) {
    if (e.button !== 0 || e.target.closest(".map-ui")) return;
    const nodeEl = e.target.closest(".map-node");
    const startX = e.clientX, startY = e.clientY;
    const startView = { ...view };
    let moved = false;
    let dragIds = null, origin = null;

    if (nodeEl && manual) {
      const id = Number(nodeEl.dataset.id);
      const n = layout.nodes[id];
      // 분야의 첫 스킬(뿌리)을 끌면 가지 전체가 함께 움직인다
      dragIds = n.rootId === id
        ? Object.values(layout.nodes).filter((m) => m.rootId === id).map((m) => m.id)
        : [id];
      origin = Object.fromEntries(dragIds.map((d) => [d, [layout.nodes[d].x, layout.nodes[d].y]]));
    }
    el.setPointerCapture(e.pointerId);

    const move = (ev) => {
      const dx = ev.clientX - startX, dy = ev.clientY - startY;
      if (!moved && Math.hypot(dx, dy) < 4) return;
      moved = true;
      if (dragIds) {
        el.classList.add("is-dragging");
        for (const d of dragIds) {
          stored[d] = [origin[d][0] + dx / view.s, origin[d][1] + dy / view.s];
        }
        drawEdges();
      } else {
        el.classList.add("is-panning");
        view.x = startView.x + dx;
        view.y = startView.y + dy;
        applyView();
      }
    };
    const up = () => {
      el.removeEventListener("pointermove", move);
      el.removeEventListener("pointerup", up);
      el.removeEventListener("pointercancel", up);
      el.classList.remove("is-dragging", "is-panning");
      if (dragIds && moved) {
        for (const d of dragIds) {
          stored[d] = stored[d].map((v) => Math.round(v / SNAP) * SNAP);
        }
        drawEdges();
        opts.onPositionsChanged && opts.onPositionsChanged({ ...stored });
      } else if (!moved && nodeEl) {
        opts.onSelect && opts.onSelect(Number(nodeEl.dataset.id));
      }
    };
    el.addEventListener("pointermove", move);
    el.addEventListener("pointerup", up);
    el.addEventListener("pointercancel", up);
  }

  return { init, setData, setSelected, setManual, hasManual, allPositions, zoomBy, fit, centerOn };
})();
