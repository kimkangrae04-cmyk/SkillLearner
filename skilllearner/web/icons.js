// HUD Sigil: SkillLearner 스킬 아이콘.
// - 등급별 프레임 (일반 각진 사각 · 희귀 육각 · 영웅 문장형 방패 · 전설 이중 팔각 + 왕관 눈금)
// - 스킬마다 다른 별자리 배경 (이름으로 정해지는 고정 난수)
// - 설계도식 눈금, 숙련도만큼 차오르는 채움
// - 단색 라인 모티프 + 높은 등급일수록 강한 색수차(글리치) 잔상
// 모티프는 24×24 격자의 선 그림이며 모두 이 프로젝트에서 새로 그렸다.
"use strict";

const SIGIL_MOTIFS = {
  blade: "M3 21L13 11l2.5 2.5C12 18 7 21 3 21z M14 12.5l5.8-5.8a1.4 1.4 0 0 1 2 2L16 14.5 M18.6 9.4h.01",
  sword: "M20 4L9 15 M20 4h-4 M20 4v4 M6 12l6 6 M8 16l-4 4",
  flame: "M12 3c1 3 5 5 5 10a5 5 0 0 1-10 0c0-3 2-4 2-6 1 1 2 2 2 4 1-2 1-5 1-8z",
  pot: "M4 10h16v5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5z M2 12h2 M20 12h2 M9 7c0-1 1-1.5 1-3 M14 7c0-1 1-1.5 1-3",
  cup: "M5 9h12v5a5 5 0 0 1-5 5h-2a5 5 0 0 1-5-5z M17 11h1.5a2 2 0 0 1 0 4H17 M8 3.5v3 M12 3v3.5",
  code: "M8 7l-5 5 5 5 M16 7l5 5-5 5 M14 4l-4 16",
  terminal: "M3 5h18v14H3z M7 10l3 2-3 2 M12 15h5",
  gear: "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z M12 6a6 6 0 1 0 0 12 6 6 0 0 0 0-12z M12 2v4 M12 18v4 M2 12h4 M18 12h4 M4.9 4.9l2.8 2.8 M16.3 16.3l2.8 2.8 M4.9 19.1l2.8-2.8 M16.3 7.7l2.8-2.8",
  wrench: "M21 7a5 5 0 0 1-7 4l-8 8-3-3 8-8a5 5 0 0 1 4-7l-3 3 1 2 2 1z",
  hammer: "M13 4l7 7-2.5 2.5-7-7z M12 8L3.5 16.5l3 3L15 11",
  dumbbell: "M6 7v10 M3 9.5v5 M18 7v10 M21 9.5v5 M6 12h12",
  bolt: "M13 2L5 14h6l-1 8 8-12h-6z",
  heart: "M12 20s-8-5-8-11a4 4 0 0 1 8-1 4 4 0 0 1 8 1c0 6-8 11-8 11z",
  brush: "M20 3l-8.5 8.5 M11.5 11.5c-2 0-4 1-4 4 0 1.5-1 2.5-3.5 2.5 3 2.5 9 2 10-2z",
  palette: "M12 3a9 9 0 1 0 0 18c1.5 0 2-1 2-2s-1-1.5-1-2.5 1-1.5 2-1.5h2a4 4 0 0 0 4-4c0-4.5-4-8-9-8z M7.5 11h.01 M10 7h.01 M15 7.5h.01",
  pen: "M4 20l1-5L16 4l4 4L9 19z M14 6l4 4",
  book: "M3 5c3-1 6.5-1 9 1v14c-2.5-2-6-2-9-1z M21 5c-3-1-6.5-1-9 1v14c2.5-2 6-2 9-1z",
  chat: "M4 5h16v11H9l-5 4z M8 9h8 M8 12h5",
  mic: "M9 5a3 3 0 0 1 6 0v6a3 3 0 0 1-6 0z M5 11a7 7 0 0 0 14 0 M12 18v3 M8 21h8",
  note: "M9 18V5l11-2v13 M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0z M20 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0z",
  camera: "M3 7h4l2-3h6l2 3h4v12H3z M12 9.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7z",
  eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6z",
  bulb: "M9 18h6 M10 21h4 M12 3a6 6 0 0 0-4 10.5c1 1 1 2 1 3h6c0-1 0-2 1-3A6 6 0 0 0 12 3z",
  chart: "M3 20h18 M6 16v-4 M11 16V8 M16 16V5 M4 9l5-4 4 3 7-5",
  coin: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M15 9.5c-1-1.5-5-1.5-5 .5s5 1.5 5 4-4 2.5-5.5 1 M12 6v2 M12 16v2",
  target: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M12 7.5a4.5 4.5 0 1 0 0 9 4.5 4.5 0 0 0 0-9z M12 12h.01 M12 1v4 M12 19v4 M1 12h4 M19 12h4",
  shield: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z M9 12l2 2 4-4",
  lock: "M6 11h12v9H6z M8 11V8a4 4 0 0 1 8 0v3 M12 14v3",
  key: "M7.5 10.5a4 4 0 1 0 0 0.01 M10.5 13.5L20 20 M16 17l2-2.5 M18.5 18.8l1.6-2",
  globe: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M3 12h18 M12 3c3 3 3 15 0 18 M12 3c-3 3-3 15 0 18",
  compass: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M15.5 8.5l-2 5-5 2 2-5z",
  mountain: "M2 20l7-12 4 6 3-4 6 10z M7.5 10.5l1.5 1.5 1.5-1.5",
  wave: "M2 9c3-3 5 3 8 0s5 3 8 0 4 0 4 0 M2 15c3-3 5 3 8 0s5 3 8 0 4 0 4 0",
  leaf: "M5 19C5 10 10 5 20 4c-1 10-6 15-15 15z M5 19l8-8",
  clock: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18z M12 7v5l3 2",
  people: "M9 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6z M3 20c0-4 3-6 6-6s6 2 6 6 M16 5a3 3 0 0 1 0 6 M18 14c2 1 3 3 3 6",
  controller: "M6 8h12a4 4 0 0 1 4 4l-1 4.5a2 2 0 0 1-3.5 1L15 15H9l-2.5 2.5A2 2 0 0 1 3 16.5L2 12a4 4 0 0 1 4-4z M7 10.5v4 M5 12.5h4 M16 11.5h.01 M18 13.5h.01",
  dice: "M4 4h16v16H4z M8.5 8.5h.01 M15.5 8.5h.01 M12 12h.01 M8.5 15.5h.01 M15.5 15.5h.01",
  scissors: "M6 4.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z M6 14.5a2.5 2.5 0 1 0 0 5 2.5 2.5 0 0 0 0-5z M8 8.5L20 18 M8 15.5L20 6",
  rocket: "M12 2c4 3 5 8 3 13H9C7 10 8 5 12 2z M9 15l-3 3v-4l3-2.5 M15 15l3 3v-4l-3-2.5 M12 7.5a1.5 1.5 0 1 0 0 3 1.5 1.5 0 0 0 0-3z M10 18.5l2 3 2-3",
  star: "M12 3l2 6 6 2-6 2-2 6-2-6-6-2 6-2z M19 3v3 M17.5 4.5h3",
  // ---- v0.2.2 라이프스타일 (위 41종은 고정, 새 모티프는 이 아래에만 추가) ----
  broom: "M12.5 2v9 M8.5 11h8v2.5h-8z M8.5 13.5L5 21h15l-3.5-7.5 M9 21l1.5-7.5 M12.5 21v-7.5 M16 21l-1.5-7.5",
  boxes: "M3 21h18 M4 21v-7h7v7 M13 21v-7h7v7 M8.5 14V7h7v7 M10.5 10h3 M6 17h3 M15 17h3",
  run: "M15.5 3a1.8 1.8 0 1 0 0 3.6 1.8 1.8 0 0 0 0-3.6z M13 8l-2 5 M13 8l3 2.5 3-1 M13 8l-3 1-2.5 2.5 M11 13l3 3-1 5 M11 13l-2 4H5 M2 9h3 M1 12.5h3",
  moon: "M19 14.5A7.5 7.5 0 1 1 9.5 5a6 6 0 0 0 9.5 9.5z M15 3h4l-4 4h4",
  lotus: "M12 20c-4 0-8-2-9-6 3 0 6 1 9 4 3-3 6-4 9-4-1 4-5 6-9 6z M12 18c-2-2-3-5-2-9 1 .7 1.6 1.5 2 2.5.4-1 1-1.8 2-2.5 1 4 0 7-2 9z",
};

const SIGIL_FRAMES = {
  common: "10,4 54,4 60,10 60,54 54,60 10,60 4,54 4,10",
  rare: "32,3 57,17.5 57,46.5 32,61 7,46.5 7,17.5",
  epic: "32,2 58,13 58,40 32,62 6,40 6,13",
  legendary: "21,2 43,2 62,21 62,43 43,62 21,62 2,43 2,21",
};

// 이름에서 정해지는 고정 난수: 같은 스킬은 항상 같은 별자리
function sigilRandom(seedText) {
  let h = 2166136261;
  for (const ch of seedText) { h ^= ch.codePointAt(0); h = Math.imul(h, 16777619); }
  return () => {
    h ^= h << 13; h ^= h >>> 17; h ^= h << 5;
    return ((h >>> 0) % 10000) / 10000;
  };
}

let sigilCounter = 0;

function skillSigil(skill, { mastery = 1, size = 68 } = {}) {
  const rarity = SIGIL_FRAMES[skill.rarity] ? skill.rarity : "rare";
  const motif = SIGIL_MOTIFS[skill.icon] || SIGIL_MOTIFS.star;
  const rand = sigilRandom(`${skill.name}|${skill.category}`);
  const uid = `sg${++sigilCounter}`;
  const tier = { common: 1, rare: 2, epic: 3, legendary: 4 }[rarity];

  // 별자리: 가장자리 고리 위에 4~6개의 별, 순서대로 잇는다
  const count = 4 + Math.floor(rand() * 3);
  const start = rand() * Math.PI * 2;
  const stars = Array.from({ length: count }, (_, i) => {
    const a = start + (i / count) * Math.PI * 2 + (rand() - 0.5) * 0.7;
    const r = 19 + rand() * 6;
    return [32 + Math.cos(a) * r, 32 + Math.sin(a) * r];
  });
  const constellation = `<polyline class="sig-const" points="${stars.map((p) => p.map((v) => v.toFixed(1)).join(",")).join(" ")}"/>`
    + stars.map(([x, y], i) => `<circle class="sig-star" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${i % 2 ? 1 : 1.5}"/>`).join("");

  // 설계도 눈금: 왼쪽 또는 오른쪽 가장자리
  const side = rand() > 0.5 ? 1 : -1;
  const tx = side > 0 ? 50 : 14;
  const ticks = Array.from({ length: 5 }, (_, i) => {
    const y = 22 + i * 5;
    const len = i === 2 ? 4 : 2.5;
    return `<line x1="${tx}" y1="${y}" x2="${tx - side * len}" y2="${y}"/>`;
  }).join("");

  const extra = rarity === "legendary"
    ? `<polygon class="sig-inner" points="23,7 41,7 57,23 57,41 41,57 23,57 7,41 7,23"/>
       <path class="sig-crown" d="M26 0v4 M32 0v5 M38 0v4"/>`
    : rarity === "epic" ? `<path class="sig-crown" d="M27 7l5-3 5 3"/>` : "";

  const glitch = 0.18 + tier * 0.1;
  const m = Math.max(0, Math.min(1, mastery));

  return `
  <svg class="sigil" data-rarity="${rarity}" viewBox="0 0 64 64" width="${size}" height="${size}" aria-hidden="true">
    <defs><clipPath id="${uid}"><polygon points="${SIGIL_FRAMES[rarity]}"/></clipPath></defs>
    <polygon class="sig-bg" points="${SIGIL_FRAMES[rarity]}"/>
    <g clip-path="url(#${uid})">
      <rect class="sig-fill" x="0" y="${(64 * (1 - m)).toFixed(1)}" width="64" height="${(64 * m).toFixed(1)}"/>
      ${constellation}
    </g>
    <g class="sig-ticks">${ticks}</g>
    <polygon class="sig-frame" points="${SIGIL_FRAMES[rarity]}"/>
    ${extra}
    <g transform="translate(17 17) scale(1.25)">
      <path class="sig-glitch" d="${motif}" transform="translate(1.3 -0.6)" style="opacity:${glitch.toFixed(2)}"/>
      <path class="sig-motif" d="${motif}"/>
    </g>
  </svg>`;
}
