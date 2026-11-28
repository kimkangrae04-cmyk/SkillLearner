import json
import shutil
import subprocess
from pathlib import Path

import pytest

from skilllearner.api import Api
from skilllearner.db import Store

LAYOUT_JS = Path(__file__).resolve().parent.parent / "skilllearner" / "web" / "layout.js"
NODE = shutil.which("node")


def run_layout(script: str):
    code = f"const L = require({json.dumps(str(LAYOUT_JS))});\n{script}"
    out = subprocess.run([NODE, "-e", code], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


@pytest.mark.skipif(NODE is None, reason="node가 없으면 건너뜀")
def test_auto_layout_geometry():
    data = run_layout("""
      const sk = []; let t = 0;
      const add = (cat, n) => { for (let i = 0; i < n; i++) sk.push({id: sk.length + 1, category: cat, acquired_at: String(1000 + t++)}); };
      add("요리", 1); add("코딩", 3); add("요리", 9); add("운동", 1);
      const a = L.autoLayout(sk);
      console.log(JSON.stringify({nodes: a.nodes, clusters: a.clusters.map(c => ({category: c.category, rootId: c.rootId, x: c.x, y: c.y, radius: c.radius}))}));
    """)
    nodes, clusters = data["nodes"], data["clusters"]
    # 처음 배운 스킬이 맵 한가운데
    assert nodes["1"]["x"] == 0 and nodes["1"]["y"] == 0
    # 분야별 뿌리 = 그 분야에서 처음 배운 스킬
    assert {c["category"]: c["rootId"] for c in clusters} == {"요리": 1, "코딩": 2, "운동": 14}
    # 모든 가지는 같은 분야의 한 고리 안쪽 이웃(거리 150)에서 뻗는다
    for n in nodes.values():
        if n["parent"] is None:
            assert n["id"] in (1, 2, 14)
            continue
        p = nodes[str(n["parent"])]
        assert p["rootId"] == n["rootId"] and p["ring"] == n["ring"] - 1
        assert abs(((p["x"] - n["x"]) ** 2 + (p["y"] - n["y"]) ** 2) ** 0.5 - 150) < 1
    # 서로 다른 분야는 겹치지 않고 최소 간격 이상 떨어진다
    for i, a in enumerate(clusters):
        for b in clusters[i + 1:]:
            gap = ((a["x"] - b["x"]) ** 2 + (a["y"] - b["y"]) ** 2) ** 0.5 - a["radius"] - b["radius"]
            assert gap >= 199


@pytest.mark.skipif(NODE is None, reason="node가 없으면 건너뜀")
def test_manual_root_move_carries_unpositioned_branch():
    data = run_layout("""
      const sk = [1,2,3].map(i => ({id: i, category: "요리", acquired_at: String(i)}));
      const a = L.autoLayout(sk);
      const moved = L.applyPositions(a, {"1": [1000, 500]});
      console.log(JSON.stringify({auto: a.nodes, moved: moved.nodes}));
    """)
    for i in ("2", "3"):
        assert data["moved"][i]["x"] - data["auto"][i]["x"] == 1000
        assert data["moved"][i]["y"] - data["auto"][i]["y"] == 500


def test_presets_roundtrip(tmp_path):
    store = Store(tmp_path / "t.db")
    api = Api(store)
    assert api.get_layout()["data"] == {"positions": {}, "presets": [
        {"slot": s, "empty": True, "name": "", "saved_at": None, "count": 0} for s in (1, 2, 3)]}

    api.save_layout({"1": [10, 20], "bad": "x"})
    assert api.get_layout()["data"]["positions"] == {"1": [10.0, 20.0]}

    presets = api.save_preset(2, "  공부 모드 ", {"1": [5, 5], "2": [7.26, 8]})["data"]
    assert presets[1]["name"] == "공부 모드" and presets[1]["count"] == 2
    assert api.save_preset(4, "x", {})["ok"] is False          # 슬롯은 1~3만
    assert api.load_preset(1)["ok"] is False                   # 빈 슬롯

    loaded = api.load_preset(2)["data"]
    assert loaded["positions"] == {"1": [5.0, 5.0], "2": [7.3, 8.0]}

    api.reset_layout()                                         # 자동 정리
    assert api.get_layout()["data"]["positions"] == {}
    assert api.get_layout()["data"]["presets"][1]["empty"] is False   # 프리셋은 남는다

    api.delete_preset(2)
    assert api.get_layout()["data"]["presets"][1]["empty"] is True
