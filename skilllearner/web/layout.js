// 스킬 맵 배치 계산 (화면과 분리된 순수 함수, node로 테스트할 수 있다)
//
// 자동 정리 규칙
// - 분야마다 가장 먼저 배운 스킬이 그 분야의 "뿌리"가 된다.
// - 같은 분야의 이후 스킬은 뿌리를 중심으로 육각형 벌집 고리(1고리 6칸, 2고리 12칸 …)에
//   배운 순서대로 놓이고, 각 스킬은 한 고리 안쪽의 가장 곧은 방향 칸에서 가지를 뻗는다.
// - 분야(클러스터)끼리는 더 큰 육각 격자에 놓는다. 처음 배운 분야가 맵 한가운데(0,0)이고,
//   격자 간격은 가장 큰 클러스터 지름 + 여백이라 서로 다른 분야는 확연히 떨어진다.
"use strict";

(function (global) {
  const SQRT3 = Math.sqrt(3);
  const NODE_GAP = 150;        // 이웃한 스킬 노드 중심 사이 거리
  const CLUSTER_PAD = 90;      // 클러스터 외곽 여백 (노드 반지름 + 이름표)
  const CLUSTER_GAP = 200;     // 서로 다른 분야 사이 최소 간격
  const DIRS = [[1, 0], [1, -1], [0, -1], [-1, 0], [-1, 1], [0, 1]];

  function ring(k) {
    if (k === 0) return [[0, 0]];
    const cells = [];
    let q = -k, r = k;              // DIRS[4] * k 에서 출발
    for (let i = 0; i < 6; i++) {
      for (let j = 0; j < k; j++) {
        cells.push([q, r]);
        q += DIRS[i][0];
        r += DIRS[i][1];
      }
    }
    return cells;
  }

  function spiral(count) {
    const cells = [];
    for (let k = 0; cells.length < count; k++) cells.push(...ring(k));
    return cells.slice(0, count);
  }

  function hexDist(q, r) {
    return (Math.abs(q) + Math.abs(r) + Math.abs(q + r)) / 2;
  }

  function toPixel(q, r, gap) {
    const size = gap / SQRT3;
    return [size * SQRT3 * (q + r / 2), size * 1.5 * r];
  }

  // 한 고리 안쪽 이웃 중, 중심에서 본 방향이 가장 비슷한 칸 = 가지가 가장 곧게 뻗는 칸
  function parentCell(q, r) {
    const k = hexDist(q, r);
    const [px, py] = toPixel(q, r, 1);
    const angle = Math.atan2(py, px);
    let best = null, bestDiff = Infinity;
    for (const [dq, dr] of DIRS) {
      const nq = q + dq, nr = r + dr;
      if (hexDist(nq, nr) !== k - 1) continue;
      if (nq === 0 && nr === 0) return [0, 0];
      const [nx, ny] = toPixel(nq, nr, 1);
      let diff = Math.abs(Math.atan2(ny, nx) - angle);
      if (diff > Math.PI) diff = 2 * Math.PI - diff;
      if (diff < bestDiff - 1e-9) { bestDiff = diff; best = [nq, nr]; }
    }
    return best;
  }

  function byAcquired(a, b) {
    return String(a.acquired_at).localeCompare(String(b.acquired_at)) || a.id - b.id;
  }

  // skills: [{id, category, acquired_at}] → 자동 배치
  function autoLayout(skills) {
    const groups = new Map();
    for (const s of [...skills].sort(byAcquired)) {
      if (!groups.has(s.category)) groups.set(s.category, []);
      groups.get(s.category).push(s);
    }

    const clusters = [];
    for (const [category, members] of groups) {
      const cells = spiral(members.length);
      const rings = hexDist(...cells[cells.length - 1]);
      const keyOf = (c) => `${c[0]},${c[1]}`;
      const idByCell = new Map(cells.map((c, i) => [keyOf(c), members[i].id]));
      const local = members.map((m, i) => {
        const [q, r] = cells[i];
        const [x, y] = toPixel(q, r, NODE_GAP);
        const parent = i === 0 ? null : idByCell.get(keyOf(parentCell(q, r)));
        return { id: m.id, x, y, parent, ring: hexDist(q, r) };
      });
      clusters.push({ category, rootId: members[0].id, members: local,
                      radius: rings * NODE_GAP + CLUSTER_PAD });
    }

    // 격자 간격: 가운데 클러스터와 바깥 클러스터 사이, 바깥 클러스터끼리 모두 CLUSTER_GAP 이상 떨어지게
    const centerRadius = clusters.length ? clusters[0].radius : 0;
    const outerMax = Math.max(0, ...clusters.slice(1).map((c) => c.radius));
    const macroGap = Math.max(centerRadius + outerMax + CLUSTER_GAP, 2 * outerMax + CLUSTER_GAP);
    const macroCells = spiral(clusters.length);
    const nodes = {};
    clusters.forEach((cluster, i) => {
      const [cx, cy] = toPixel(macroCells[i][0], macroCells[i][1], macroGap);
      cluster.x = cx;
      cluster.y = cy;
      for (const m of cluster.members) {
        nodes[m.id] = { id: m.id, x: cx + m.x, y: cy + m.y, parent: m.parent,
                        rootId: cluster.rootId, category: cluster.category, ring: m.ring };
      }
    });
    return { nodes, clusters, macroGap };
  }

  // 수동 배치(저장된 좌표)를 자동 배치 위에 얹는다.
  // 좌표가 없는 스킬은 자기 뿌리가 옮겨진 만큼 함께 옮겨서, 나중에 배운 스킬도 제자리를 찾는다.
  function applyPositions(auto, stored) {
    const nodes = {};
    for (const [id, n] of Object.entries(auto.nodes)) {
      const own = stored && stored[id];
      if (own) {
        nodes[id] = { ...n, x: own[0], y: own[1], manual: true };
        continue;
      }
      const root = stored && stored[n.rootId];
      const rootAuto = auto.nodes[n.rootId];
      const dx = root ? root[0] - rootAuto.x : 0;
      const dy = root ? root[1] - rootAuto.y : 0;
      nodes[id] = { ...n, x: n.x + dx, y: n.y + dy, manual: false };
    }
    const clusters = auto.clusters.map((c) => {
      const root = nodes[c.rootId];
      const radius = Math.max(c.radius, ...c.members.map((m) => {
        const n = nodes[m.id];
        return Math.hypot(n.x - root.x, n.y - root.y) + CLUSTER_PAD;
      }));
      return { ...c, x: root.x, y: root.y, radius };
    });
    return { nodes, clusters };
  }

  function bounds(nodes) {
    const list = Object.values(nodes);
    if (!list.length) return { minX: -1, minY: -1, maxX: 1, maxY: 1 };
    return {
      minX: Math.min(...list.map((n) => n.x)), maxX: Math.max(...list.map((n) => n.x)),
      minY: Math.min(...list.map((n) => n.y)), maxY: Math.max(...list.map((n) => n.y)),
    };
  }

  const api = { ring, spiral, hexDist, toPixel, parentCell, autoLayout, applyPositions, bounds,
                NODE_GAP, CLUSTER_GAP, CLUSTER_PAD };
  global.SkillLayout = api;
  if (typeof module !== "undefined") module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
