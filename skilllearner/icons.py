"""스킬 아이콘 모티프 목록과, AI가 고르지 못했을 때 쓰는 키워드 매칭.

실제 그림(SVG 경로)은 web/icons.js에 있다. 여기 키 목록과 반드시 같아야 한다.
"""

from __future__ import annotations

# 키: AI에게 보여줄 설명
MOTIFS: dict[str, str] = {
    "blade": "칼, 칼질, 손질, 절단",
    "sword": "검술, 전투, 무술",
    "flame": "불, 요리 화력, 열정, 굽기",
    "pot": "요리, 냄비, 국, 조리",
    "cup": "커피, 음료, 바리스타, 차",
    "code": "프로그래밍, 코딩, 개발",
    "terminal": "명령줄, 서버, 리눅스, 터미널, 깃",
    "gear": "설정, 기계, 자동화, 엔지니어링",
    "wrench": "수리, 정비, DIY, 공구",
    "hammer": "목공, 제작, 건축",
    "dumbbell": "근력 운동, 헬스, 웨이트",
    "bolt": "속도, 에너지, 효율, 생산성",
    "heart": "건강, 관계, 감정, 심폐",
    "brush": "그림, 미술, 일러스트",
    "palette": "색, 디자인, 색채",
    "pen": "글쓰기, 필기, 카피라이팅",
    "book": "공부, 독서, 이론, 언어 학습",
    "chat": "대화, 말하기, 협상, 외국어 회화",
    "mic": "발표, 노래, 목소리, 팟캐스트",
    "note": "음악, 악기, 작곡",
    "camera": "사진, 영상 촬영",
    "eye": "관찰, 시각, 분석, 디자인 감각",
    "bulb": "아이디어, 창의력, 문제 해결",
    "chart": "데이터, 통계, 성장, 마케팅",
    "coin": "돈, 투자, 재테크, 경제",
    "target": "목표, 정확도, 집중, 사격",
    "shield": "보안, 방어, 안전",
    "lock": "보안, 암호, 개인정보",
    "key": "핵심 원리, 해결의 열쇠, 접근",
    "globe": "여행, 세계, 웹, 지리",
    "compass": "방향, 길 찾기, 기획, 전략",
    "mountain": "등산, 아웃도어, 도전",
    "wave": "수영, 서핑, 흐름, 소리",
    "leaf": "식물, 원예, 자연, 환경",
    "clock": "시간 관리, 습관, 루틴",
    "people": "팀워크, 리더십, 사람 관리",
    "controller": "게임, 게임 플레이",
    "dice": "보드게임, 확률, 전략 게임",
    "scissors": "재단, 편집, 미용, 공예",
    "rocket": "창업, 출시, 빠른 성장",
    "star": "그 밖의 모든 것",
    # v0.2.2 라이프스타일
    "broom": "청소, 집안일, 위생",
    "boxes": "정리정돈, 수납, 미니멀리즘, 이사",
    "run": "러닝, 달리기, 마라톤, 조깅",
    "moon": "수면, 숙면, 잠, 휴식",
    "lotus": "명상, 마음챙김, 요가, 스트레스 관리",
}

# AI가 아이콘을 정하지 못했을 때 이름·분야로 추측
KEYWORDS: list[tuple[tuple[str, ...], str]] = [
    (("청소", "빨래", "설거지", "집안일", "clean", "laundry"), "broom"),
    (("정리", "수납", "미니멀", "이사", "organiz", "declutter", "tidy"), "boxes"),
    (("러닝", "달리기", "마라톤", "조깅", "running", "marathon", "jog"), "run"),
    (("수면", "숙면", "잠 ", "불면", "sleep", "insomnia"), "moon"),
    (("명상", "마음챙김", "요가", "호흡", "meditat", "mindful", "yoga"), "lotus"),
    (("칼", "썰", "손질", "knife", "cut"), "blade"),
    (("검술", "무술", "격투", "sword", "martial"), "sword"),
    (("불맛", "화력", "굽", "볶", "웍", "fire", "grill"), "flame"),
    (("요리", "레시피", "찌개", "cook", "recipe", "계란"), "pot"),
    (("커피", "음료", "차 ", "coffee", "tea", "barista"), "cup"),
    (("깃", "git", "터미널", "리눅스", "서버", "terminal", "linux", "shell"), "terminal"),
    (("코드", "코딩", "프로그래", "개발", "파이썬", "자바", "비동기", "code", "program", "python", "javascript", "async"), "code"),
    (("자동화", "기계", "엔지니", "automation", "engine"), "gear"),
    (("수리", "정비", "diy", "repair", "fix"), "wrench"),
    (("목공", "제작", "건축", "wood", "build"), "hammer"),
    (("근력", "헬스", "웨이트", "스쿼트", "데드리프트", "운동", "gym", "workout", "lift"), "dumbbell"),
    (("생산성", "효율", "속도", "productiv", "speed"), "bolt"),
    (("건강", "심폐", "health", "cardio"), "heart"),
    (("그림", "드로잉", "일러스트", "drawing", "paint", "sketch"), "brush"),
    (("색감", "색채", "컬러", "디자인", "design", "color"), "palette"),
    (("글쓰기", "작문", "카피", "문장", "훅", "writing", "copy"), "pen"),
    (("공부", "독서", "학습", "study", "read"), "book"),
    (("대화", "회화", "협상", "말하기", "conversation", "negotia"), "chat"),
    (("발표", "노래", "보컬", "스피치", "speech", "sing", "present"), "mic"),
    (("음악", "악기", "기타 연주", "피아노", "작곡", "music", "guitar", "piano"), "note"),
    (("사진", "촬영", "카메라", "photo", "camera", "film"), "camera"),
    (("관찰", "분석", "observ", "analy"), "eye"),
    (("아이디어", "창의", "idea", "creativ"), "bulb"),
    (("데이터", "통계", "마케팅", "data", "stat", "marketing"), "chart"),
    (("투자", "재테크", "돈", "경제", "invest", "money", "finance"), "coin"),
    (("목표", "집중", "정확", "goal", "focus", "aim"), "target"),
    (("보안", "방어", "security", "defen"), "shield"),
    (("여행", "세계", "travel", "world"), "globe"),
    (("기획", "전략", "plan", "strateg"), "compass"),
    (("등산", "캠핑", "hiking", "climb"), "mountain"),
    (("수영", "서핑", "swim", "surf"), "wave"),
    (("식물", "원예", "가드닝", "plant", "garden"), "leaf"),
    (("시간", "습관", "루틴", "time", "habit", "routine"), "clock"),
    (("리더", "팀", "관리", "lead", "team", "manage"), "people"),
    (("게임", "game"), "controller"),
    (("편집", "재단", "공예", "edit", "craft"), "scissors"),
    (("창업", "스타트업", "startup", "launch"), "rocket"),
]


def guess_icon(name: str, category: str) -> str:
    text = f"{name} {category}".lower()
    for words, icon in KEYWORDS:
        if any(w in text for w in words):
            return icon
    return "star"


def resolve_icon(icon: str | None, name: str, category: str) -> str:
    icon = (icon or "").strip().lower()
    return icon if icon in MOTIFS else guess_icon(name, category)
