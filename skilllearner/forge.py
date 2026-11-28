"""자막 텍스트 → 게임 스킬 카드 + 복습 퀴즈.

긴 영상은 구간별로 핵심 노트를 만든 뒤, 노트를 모아 스킬 카드와 퀴즈를 만든다.
"""

from __future__ import annotations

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


def make_notes(client: OllamaClient, text: str, language: str,
               on_progress: Callable[[str], None] | None = None) -> str:
    chunks = chunk_text(text)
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
                    "주어진 자막 구간에서 배울 수 있는 기술, 절차, 수치, 주의점만 "
                    "글머리표로 간결하게 정리한다. 인사말·광고·잡담은 버린다."),
            user=chunk,
        ))
    return "\n".join(notes)


def forge_skill(client: OllamaClient, notes: str, title: str, language: str) -> dict:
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
            "영상에 없는 내용을 지어내지 않는다."
        ),
        user=f"영상 제목: {title}\n\n내용:\n{notes}",
        schema=SKILL_SCHEMA,
    )
    return normalize_skill(data, title)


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
