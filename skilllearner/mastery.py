"""망각 곡선 기반 숙련도 계산.

기억 유지율 R = exp(-경과일 / 안정도). 복습을 잘할수록 안정도가 커져서
다음번에는 더 천천히 잊힌다. 설정에서 망각 곡선을 끄면 숙련도는 항상 100%다.
"""

from __future__ import annotations

import math
from datetime import datetime, timezone

INITIAL_STABILITY = 2.0   # 처음 습득한 스킬은 약 2일 뒤 37%까지 떨어진다
MIN_STABILITY = 1.0
MAX_STABILITY = 365.0
REVIEW_THRESHOLD = 0.7    # 이 아래로 떨어지면 "복습 필요"


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def parse_time(value: str | datetime) -> datetime:
    if isinstance(value, datetime):
        dt = value
    else:
        dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def retention(last_reviewed_at: str | datetime, stability: float,
              now: datetime | None = None) -> float:
    """0.0~1.0 사이의 기억 유지율."""
    now = now or now_utc()
    days = max(0.0, (now - parse_time(last_reviewed_at)).total_seconds() / 86400)
    return math.exp(-days / max(stability, MIN_STABILITY))


def days_until_review(last_reviewed_at: str | datetime, stability: float,
                      now: datetime | None = None) -> float:
    """유지율이 REVIEW_THRESHOLD까지 떨어지기까지 남은 일수 (음수면 이미 지남)."""
    now = now or now_utc()
    elapsed = (now - parse_time(last_reviewed_at)).total_seconds() / 86400
    due = -stability * math.log(REVIEW_THRESHOLD)
    return due - elapsed


def next_stability(stability: float, score: float) -> float:
    """복습 점수(0.0~1.0)에 따라 새 안정도를 계산한다."""
    if score >= 0.9:
        factor = 2.5
    elif score >= 0.7:
        factor = 1.8
    elif score >= 0.5:
        factor = 1.2
    else:
        factor = 0.6
    return min(MAX_STABILITY, max(MIN_STABILITY, stability * factor))


def state_label(value: float) -> str:
    if value >= 0.85:
        return "sharp"      # 선명함
    if value >= REVIEW_THRESHOLD:
        return "fading"     # 흐려지는 중
    return "rusty"          # 복습 필요
