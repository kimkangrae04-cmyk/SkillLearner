# SkillLearner

> For ones who easily forget what they learned — 배운 걸 쉽게 잊어버리는 사람을 위한 앱

SkillLearner은 배우고 싶은 기술이 담긴 유튜브 영상 링크를 넣으면, 내 PC에서 돌아가는 AI가 영상을 요약해 **게임 스킬(어빌리티)** 카드로 만들어 주는 데스크톱 앱이에요. 습득한 스킬은 분야별 스킬 트리에 쌓이고, 습득일과 복습 기록이 남아요.

## 기능

- **링크 하나로 스킬 습득**: 유튜브 자막을 읽어 스킬 이름, 등급(일반·희귀·영웅·전설), 스킬 효과, 핵심 단계, 요령, 오늘의 연습 과제를 만들어요.
- **고유 스킬 아이콘 (HUD Sigil)**: AI가 스킬 내용에 맞는 아이콘 모티프를 고르고, 등급별 프레임(일반 각진 사각 · 희귀 육각 · 영웅 문장 · 전설 이중 팔각)과 스킬마다 다른 별자리 배경으로 세상에 하나뿐인 아이콘을 만들어요. 숙련도만큼 아이콘이 차올라요.
- **분야별 스킬 트리**: 요리, 프로그래밍, 운동처럼 분야마다 트리가 생기고, 높은 등급 스킬일수록 트리 위쪽에 놓여요.
- **습득일·복습 기록**: 언제 배웠고, 마지막으로 언제 복습했는지 보여줘요.
- **망각 곡선 (켜고 끌 수 있음)**: 시간이 지나면 숙련도가 떨어지고, 복습 퀴즈를 잘 풀수록 다음에 더 천천히 잊혀요. 설정에서 끄면 모든 스킬이 항상 100%로 표시돼요.
- **힌트가 있는 복습 퀴즈**: 처음 틀리면 정답 대신 **힌트**를 보여주고 다시 고를 수 있어요. 한 번 더 틀리면 정답과 해설을 알려줘요. 힌트를 보고 맞히면 절반 점수예요.
- **완전 로컬**: 요약은 [Ollama](https://ollama.com)로 내 PC에서 돌려요. 자막이 없는 영상은 [faster-whisper](https://github.com/SYSTRAN/faster-whisper)로 직접 받아써요.

## Windows에서 바로 쓰기

[Releases](https://github.com/kimkangrae04-cmyk/SkillLearner/releases)에서 **`SkillLearner-Setup-*.exe`**(설치판, 추천)를 받아 설치하세요. 설치 없이 쓰려면 `SkillLearner-windows-*.zip`(휴대용)을 풀고 `SkillLearner.exe`를 실행하면 돼요.

- **Python 설치는 필요 없어요.** 실행 파일 안에 포함돼 있어요.
- **처음 실행하면 설정 마법사**가 떠요. 버튼을 누르면 Ollama 공식 설치 파일을 받아 설치 창을 열어 주고, 설치가 끝나면 AI 모델(qwen2.5:7b, 약 4.7GB)을 앱 안에서 바로 받아요. 터미널을 열 필요가 없어요.
- 마법사는 설정 화면에서 언제든 다시 열 수 있어요.
- **삭제 마법사**: Windows 설정 → 앱에서 SkillLearner를 제거하면(또는 앱 설정 → 삭제 마법사) AI 모델, Ollama, Whisper 모델, 스킬 기록을 함께 지울지 **용량을 보며 하나씩** 고를 수 있어요. 아무것도 고르지 않으면 앱만 지워요.
- 사용한 오픈소스의 라이선스는 [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md)에 정리돼 있어요.

## 준비 (소스로 실행할 때)

1. **Python 3.10 이상**
2. **Ollama** 설치 후 모델 받기
   ```bash
   ollama pull qwen2.5:7b
   ```
   한국어 요약이 잘 되는 모델이면 무엇이든 괜찮아요. 설정 화면에서 바꿀 수 있어요. 7~8B 모델은 그래픽카드 메모리 8GB 정도면 무난하게 돌아가요.

## 실행

```bash
git clone https://github.com/kimkangrae04-cmyk/SkillLearner.git
cd SkillLearner
python -m venv .venv
# Windows: .venv\Scripts\activate   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m skilllearner
```

자막 없는 영상까지 쓰지 않는다면 `faster-whisper`는 빼고 설치해도 돼요 (설정에서 Whisper 받아쓰기를 끄세요).

## 설치 파일 만들기

```bash
pip install pyinstaller
python scripts/build.py
```

`dist/SkillLearner/` 폴더에 실행 파일이 생겨요.

## 데이터 위치

스킬과 복습 기록은 SQLite 파일 하나에 저장돼요.

| OS | 위치 |
| --- | --- |
| Windows | `%APPDATA%\SkillLearner\skilllearner.db` |
| macOS | `~/Library/Application Support/SkillLearner/skilllearner.db` |
| Linux | `~/.local/share/skilllearner/skilllearner.db` |

## 망각 곡선은 이렇게 계산해요

기억 유지율 `R = e^(-경과일 / 안정도)`. 처음 습득한 스킬의 안정도는 2일이라 이틀 뒤에는 약 37%까지 떨어져요. 유지율이 70% 아래로 내려가면 "복습 필요"로 표시돼요. 복습 점수가 90% 이상이면 안정도가 2.5배로 늘어나서, 복습할수록 점점 덜 잊혀요.

## 구조

```
skilllearner/
  __main__.py   창 띄우기 (pywebview)
  api.py        화면에서 부르는 기능 모음
  transcript.py 유튜브 링크 → 자막 (없으면 Whisper)
  llm.py        Ollama 통신
  forge.py      자막 → 스킬 카드·퀴즈
  mastery.py    망각 곡선 계산
  db.py         SQLite 저장
  icons.py      스킬 아이콘 모티프 목록
  setup.py      설정 마법사 (Ollama 설치, 모델 받기)
  uninstall.py  삭제 마법사
  web/          화면 (HTML·CSS·JS, icons.js = 아이콘 그리기)
installer/      Windows 설치 파일 (Inno Setup)
tests/          pytest
```

화면만 브라우저로 미리 보려면 `skilllearner/web/index.html?mock`을 열면 돼요 (가짜 데이터로 동작).

## 테스트

```bash
pip install pytest
python -m pytest
```
