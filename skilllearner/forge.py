"""자막 텍스트 → 게임 스킬 카드 + 복습 퀴즈.

긴 영상은 구간별로 핵심 노트를 만든 뒤, 노트를 모아 스킬 카드와 퀴즈를 만든다.
"""

from __future__ import annotations

import json
import re
from typing import Callable

from .icons import MOTIFS, resolve_icon
from .llm import LLMError, OllamaClient

RARITIES = ["common", "rare", "epic", "legendary"]
LANG_NAMES = {"ko": "한국어", "en": "English"}

SKILL_SCHEMA = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "category": {"type": "string"},
        "rarity": {"type": "string", "enum": RARITIES},
        "icon": {"type": "string", "enum": list(MOTIFS)},
        "description": {"type": "string"},
        "effect": {"type": "string"},
        "steps": {"type": "array", "items": {"type": "string"}},
        "tips": {"type": "array", "items": {"type": "string"}},
        "practice": {"type": "string"},
    },
    "required": ["name", "category", "rarity", "icon", "description", "effect", "steps", "tips", "practice"],
}

QUIZ_SCHEMA = {
    "type": "object",
    "properties": {
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "question": {"type": "string"},
                    "choices": {"type": "array", "items": {"type": "string"}},
                    "answer_index": {"type": "integer"},
                    "hint": {"type": "string"},
                    "explanation": {"type": "string"},
                },
                "required": ["question", "choices", "answer_index", "hint", "explanation"],
            },
        }
    },
    "required": ["questions"],
}


def chunk_text(text: str, max_chars: int = 6000) -> list[str]:
    """문장 경계를 살려 max_chars 이하 조각으로 나눈다."""
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_chars:
        return [text] if text else []
    sentences = re.split(r"(?<=[.!?。？！])\s+|(?<=다\.)\s+", text)
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        # 자동 자막처럼 문장부호가 없는 긴 덩어리는 강제로 자른다
        while len(sentence) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.append(sentence[:max_chars])
            sentence = sentence[max_chars:]
        if len(current) + len(sentence) + 1 > max_chars:
            chunks.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        chunks.append(current)
    return chunks


def _lang(language: str) -> str:
    return LANG_NAMES.get(language, language)


TYPO_RULE = (
    "주의: '말:' 줄은 음성 인식 결과라 소리가 비슷한 오타가 있을 수 있다 (예: 마포대교→마포대기). "
    "'화면:' 줄(영상에 보이는 글자), 영상 제목, 설명, 챕터에 나온 표기가 더 정확하니 그것을 기준으로 "
    "고유명사·용어·숫자를 바로잡아 쓴다. 비유나 예시는 화자가 말하려는 뜻으로 해석한다."
)


def chunk_lines(text: str, max_chars: int = 6000) -> list[str]:
    """줄 단위(시간 표시 유지)로 max_chars 이하 조각으로 나눈다."""
    chunks: list[str] = []
    current: list[str] = []
    size = 0
    for line in text.splitlines():
        if not line.strip():
            continue
        while len(line) > max_chars:      # 한 줄이 너무 길면 자른다
            chunks.extend(["\n".join(current)] if current else [])
            current, size = [], 0
            chunks.append(line[:max_chars])
            line = line[max_chars:]
        if size + len(line) + 1 > max_chars and current:
            chunks.append("\n".join(current))
            current, size = [], 0
        current.append(line)
        size += len(line) + 1
    if current:
        chunks.append("\n".join(current))
    return chunks


def build_timeline(segments, screen=None, block_seconds: float = 20.0) -> str:
    """말(약 20초씩 묶음)과 화면 글자를 시간순으로 섞은 대본.
    예: [2:16] 말: 간단히 말해서 올림픽대로가 막히면 ...
        [2:18] 화면: 그냥 마포대교를 타면 되는 거예요"""
    from .transcript import fmt_time

    events: list[tuple[float, str]] = []
    block_start, block_text = None, []
    for seg in segments:
        if block_start is None:
            block_start = seg.start
        block_text.append(seg.text)
        if seg.end - block_start >= block_seconds:
            events.append((block_start, "말: " + " ".join(block_text)))
            block_start, block_text = None, []
    if block_text:
        events.append((block_start or 0.0, "말: " + " ".join(block_text)))
    for item in screen or []:
        events.append((item.start, "화면: " + item.text.replace("\n", " / ")))
    events.sort(key=lambda e: e[0])
    return "\n".join(f"[{fmt_time(t)}] {line}" for t, line in events)


def build_context(video) -> str:
    """영상 제목·채널·설명·챕터: 오타 보정과 구간 나누기의 단서."""
    from .transcript import fmt_time

    lines = [f"영상 제목: {video.title}"]
    if getattr(video, "channel", ""):
        lines.append(f"채널: {video.channel}")
    if getattr(video, "duration", 0):
        lines.append(f"길이: {fmt_time(video.duration)} ({int(video.duration)}초)")
    if getattr(video, "chapters", None):
        lines.append("챕터: " + "; ".join(f"{fmt_time(t)} {title}" for t, title in video.chapters))
    desc = (getattr(video, "description", "") or "").strip()
    if desc:
        lines.append("설명: " + desc[:1200])
    return "\n".join(lines)


def make_notes(client: OllamaClient, timeline: str, language: str,
               on_progress: Callable[[str], None] | None = None, context: str = "") -> str:
    chunks = chunk_lines(timeline)
    if not chunks:
        raise LLMError("요약할 내용이 비어 있어요.")
    if len(chunks) == 1:
        return chunks[0]
    notes = []
    for i, chunk in enumerate(chunks, 1):
        if on_progress:
            on_progress(f"긴 영상이라 나눠서 읽는 중 ({i}/{len(chunks)})")
        notes.append(client.chat(
            system=(f"너는 강의 노트 정리자다. {_lang(language)}로 답한다. "
                    "주어진 대본 구간에서 배울 수 있는 기술, 절차, 수치, 주의점만 "
                    "글머리표로 간결하게 정리한다. 각 글머리표 앞에 대본의 [시간]을 그대로 붙인다. "
                    "인사말·광고·잡담은 버린다. " + TYPO_RULE),
            user=f"{context}\n\n대본:\n{chunk}" if context else chunk,
        ))
    return "\n".join(notes)


def forge_skill(client: OllamaClient, notes: str, title: str, language: str, context: str = "") -> dict:
    data = client.chat_json(
        system=(
            f"너는 학습 내용을 RPG 게임의 스킬(어빌리티)로 바꾸는 디자이너다. 모든 값은 {_lang(language)}로 쓴다.\n"
            "- name: 영상이 가르치는 기술을 나타내는 짧고 멋진 스킬 이름 (예: '정밀 칼질', '첫 문장 훅')\n"
            "- category: 분야 한두 단어 (요리, 프로그래밍, 운동, 디자인 등)\n"
            "- rarity: 익히기 어려운 정도. 입문=common, 기초 이상=rare, 숙련 필요=epic, 전문가 수준=legendary\n"
            "- icon: 스킬을 가장 잘 나타내는 아이콘 하나. 다음 중에서 고른다:\n"
            + "".join(f"    {k}: {v}\n" for k, v in MOTIFS.items()) +
            "- description: 이 스킬이 무엇인지 한 문장\n"
            "- effect: 게임 스킬 효과처럼, 익히면 무엇을 할 수 있게 되는지 한 문장\n"
            "- steps: 실제로 따라 할 수 있는 핵심 단계 3~7개\n"
            "- tips: 흔한 실수와 요령 2~4개\n"
            "- practice: 오늘 바로 해 볼 수 있는 연습 과제 한 가지\n"
            "영상에 없는 내용을 지어내지 않는다. 스킬 이름에 음성 인식 오타를 그대로 쓰지 않는다.\n" + TYPO_RULE
        ),
        user=f"{context or '영상 제목: ' + title}\n\n내용:\n{notes}",
        schema=SKILL_SCHEMA,
    )
    return normalize_skill(data, title)


# ---------- 구간별 핵심 ----------
SECTION_KINDS = ["competency", "knowledge", "skill", "mindset"]

SECTIONS_SCHEMA = {
    "type": "object",
    "properties": {
        "overview": {"type": "string"},
        "sections": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "detail": {"type": "string"},
                    "kind": {"type": "string", "enum": SECTION_KINDS},
                    "ranges": {"type": "array", "items": {
                        "type": "object",
                        "properties": {"start": {"type": "integer"}, "end": {"type": "integer"}},
                        "required": ["start", "end"]}},
                },
                "required": ["title", "detail", "kind", "ranges"],
            },
        },
    },
    "required": ["overview", "sections"],
}

SECTIONS_RULES = (
    "각 항목은 화자가 말과 맥락으로 강조하는 '필요한 역량·지식·스킬·태도' 하나다.\n"
    "- title: 핵심을 담은 짧은 제목 (예: \"'Thing' 활용하기\", \"림프 모드(Limp mode) 개념\")\n"
    "- detail: 화자가 무엇을, 왜 말하는지 한두 문장. 비유는 뜻을 풀어서 설명한다\n"
    "- kind: competency(역량) | knowledge(지식) | skill(스킬, 실제 행동 방법) | mindset(태도·관점)\n"
    "- ranges: 그 내용이 나오는 영상 구간 [{start, end}] (초 단위 정수, 대본의 [시간] 기준). "
    "같은 내용이 여러 번 나오면 여러 구간을 넣는다\n"
)


def _sections_call(client: OllamaClient, system_extra: str, user: str, language: str) -> dict:
    return client.chat_json(
        system=(f"너는 강의 영상을 구간별로 분석하는 학습 코치다. 모든 글은 {_lang(language)}로 쓴다.\n"
                + SECTIONS_RULES + system_extra + "\n" + TYPO_RULE),
        user=user,
        schema=SECTIONS_SCHEMA,
    )


def forge_sections(client: OllamaClient, timeline: str, context: str, language: str,
                   duration: float = 0.0, on_progress: Callable[[str], None] | None = None) -> dict:
    """{'overview': 한두 문장, 'sections': [{title, detail, kind, ranges:[{start,end}]}]}"""
    chunks = chunk_lines(timeline, max_chars=7000)
    if not chunks:
        return {"overview": "", "sections": []}
    if len(chunks) == 1:
        data = _sections_call(
            client, "- overview: 영상 전체가 다루는 내용을 한두 문장으로\n- sections: 3~7개, 영상 순서대로",
            f"{context}\n\n대본:\n{chunks[0]}", language)
        return normalize_sections(data, duration)

    partial = []
    for i, chunk in enumerate(chunks, 1):
        if on_progress:
            on_progress(f"구간별 핵심 찾는 중 ({i}/{len(chunks)})")
        data = _sections_call(client, "- overview: 이 구간 요약 한 문장\n- sections: 이 구간에서 1~3개",
                              f"{context}\n\n대본 일부 ({i}/{len(chunks)}):\n{chunk}", language)
        partial.extend(normalize_sections(data, duration)["sections"])
    if on_progress:
        on_progress("구간별 핵심 합치는 중")
    data = _sections_call(
        client,
        "아래는 영상의 여러 구간에서 뽑은 항목이다. 겹치는 항목은 합치고(구간도 합친다) 중요한 것 4~8개만 남긴다.\n"
        "- overview: 영상 전체가 다루는 내용을 한두 문장으로",
        f"{context}\n\n항목:\n{json.dumps(partial, ensure_ascii=False)}", language)
    return normalize_sections(data, duration)


def normalize_sections(data: dict, duration: float = 0.0) -> dict:
    limit = int(duration) if duration else None
    sections = []
    for item in (data.get("sections") if isinstance(data, dict) else None) or []:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title", "")).strip()
        detail = str(item.get("detail", "")).strip()
        if not title:
            continue
        kind = str(item.get("kind", "")).strip().lower()
        ranges = []
        for r in item.get("ranges") or []:
            try:
                start, end = int(float(r.get("start", 0))), int(float(r.get("end", 0)))
            except (TypeError, ValueError, AttributeError):
                continue
            start = max(0, start)
            end = max(start, end)
            if limit is not None:
                if start > limit:
                    continue
                end = min(end, limit)
            ranges.append({"start": start, "end": end})
        ranges.sort(key=lambda r: r["start"])
        sections.append({"title": title[:80], "detail": detail[:400],
                         "kind": kind if kind in SECTION_KINDS else "knowledge", "ranges": ranges[:4]})
    sections.sort(key=lambda s: s["ranges"][0]["start"] if s["ranges"] else 10 ** 9)
    overview = str(data.get("overview", "")).strip() if isinstance(data, dict) else ""
    return {"overview": overview[:500], "sections": sections[:10]}


def normalize_skill(data: dict, fallback_name: str) -> dict:
    def text(key: str, default: str = "") -> str:
        value = data.get(key, default)
        return str(value).strip() if value is not None else default

    def items(key: str) -> list[str]:
        value = data.get(key) or []
        if isinstance(value, str):
            value = [v for v in re.split(r"\n+", value)]
        return [str(v).strip(" -•\t") for v in value if str(v).strip(" -•\t")]

    rarity = text("rarity", "rare").lower()
    name = text("name") or fallback_name[:40]
    category = text("category") or "기타"
    return {
        "name": name,
        "category": category,
        "icon": resolve_icon(text("icon"), name, category),
        "rarity": rarity if rarity in RARITIES else "rare",
        "description": text("description"),
        "effect": text("effect"),
        "steps": items("steps")[:8],
        "tips": items("tips")[:5],
        "practice": text("practice"),
    }


def forge_quiz(client: OllamaClient, notes: str, skill: dict, language: str,
               count: int = 5) -> list[dict]:
    data = client.chat_json(
        system=(
            f"너는 복습 퀴즈 출제자다. 모든 값은 {_lang(language)}로 쓴다. "
            f"주어진 내용으로 4지선다 문제 {count}개를 만든다.\n"
            "- 외운 단어가 아니라 실제로 할 줄 아는지 묻는 문제를 우선한다\n"
            "- choices는 정확히 4개, 오답도 그럴듯하게\n"
            "- answer_index는 정답의 0부터 시작하는 번호\n"
            "- hint: 틀렸을 때 보여줄 힌트. 정답을 직접 말하지 말고 떠올릴 실마리만 준다\n"
            "- explanation: 정답인 이유 한두 문장"
        ),
        user=(f"스킬: {skill['name']} — {skill['description']}\n"
              f"핵심 단계: {'; '.join(skill['steps'])}\n\n내용:\n{notes}"),
        schema=QUIZ_SCHEMA,
    )
    return normalize_quiz(data.get("questions", []))[:count]


def normalize_quiz(raw: list) -> list[dict]:
    """형식이 틀린 문제는 버리고 쓸 수 있는 문제만 남긴다."""
    questions = []
    for q in raw if isinstance(raw, list) else []:
        if not isinstance(q, dict):
            continue
        choices = [str(c).strip() for c in (q.get("choices") or []) if str(c).strip()]
        try:
            answer = int(q.get("answer_index", -1))
        except (TypeError, ValueError):
            continue
        question = str(q.get("question", "")).strip()
        if not question or len(choices) < 2 or not 0 <= answer < len(choices):
            continue
        if len(set(choices)) != len(choices):
            continue
        questions.append({
            "question": question,
            "choices": choices[:6],
            "answer_index": answer if answer < 6 else 0,
            "hint": str(q.get("hint", "")).strip() or "스킬 카드의 핵심 단계를 다시 떠올려 보세요.",
            "explanation": str(q.get("explanation", "")).strip(),
        })
    return questions
