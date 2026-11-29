# SkillLearner

<img src="skilllearner/assets/app-icon-256.png" width="112" alt="SkillLearner 아이콘: 마법 지식의 두루마리">

> For ones who easily forget what they learned — 배운 걸 쉽게 잊어버리는 사람을 위한 앱

SkillLearner는 배우고 싶은 기술이 담긴 유튜브 영상 링크를 넣으면, 내 PC에서 돌아가는 AI가 영상을 요약해 **게임 스킬(어빌리티)** 카드로 만들어 주는 데스크톱 앱이에요. 습득한 스킬은 넓은 스킬 맵에서 분야별 가지로 자라나고, 습득일과 복습 기록이 남아요.

## 기능

- **링크 하나로 스킬 습득**: 유튜브 자막을 읽어 스킬 이름, 등급(일반·희귀·영웅·전설), 스킬 효과, 핵심 단계, 요령, 오늘의 연습 과제를 만들어요.
- **화면 속 글자까지 읽기**: 음성 인식은 소리가 비슷한 고유명사를 자주 틀려요(예: 마포대교 → 마포대기). 영상에 입힌 자막·슬라이드 글자와 영상 제목·설명·챕터를 함께 보고 오타를 바로잡아요.
  - **Qwen2.5-VL 7B** (선택, Ollama로 약 6GB, Apache-2.0): 가장 정확. 설정 화면에서 버튼 하나로 받아요.
  - **Windows 내장 OCR**: 추가 다운로드 없이 빠르게. Windows 한국어 언어 팩이 있으면 바로 써요.
  - 사람이 직접 만든 자막이 있는 영상은 이미 정확해서 화면 읽기를 건너뛰어요 (설정에서 항상 읽기 가능).
- **구간별 핵심**: 화자가 말하는 필요한 역량·지식·스킬·태도를 영상 구간별로 정리하고, 시간(예: 2:16–3:34)을 누르면 그 장면부터 영상이 열려요.
- **고유 스킬 아이콘 (HUD Sigil)**: AI가 스킬 내용에 맞는 아이콘 모티프를 고르고, 등급별 프레임(일반 각진 사각 · 희귀 육각 · 영웅 문장 · 전설 이중 팔각)과 스킬마다 다른 별자리 배경으로 세상에 하나뿐인 아이콘을 만들어요. 숙련도만큼 아이콘이 차올라요.
- **스킬 맵**: 끌어서 이동하고 휠로 확대·축소하는 넓은 맵이에요. 첫 스킬은 맵 한가운데에 생기고, 분야마다 처음 배운 스킬이 뿌리가 되어 같은 분야 스킬이 육각 벌집 패턴으로 가지를 뻗어요. 분야끼리는 확연히 떨어져 배치돼요.
  - **자동 정리**: 언제든 기하학 패턴으로 다시 정리
  - **수동 정리**: 스킬을 끌어 옮기기 (분야의 첫 스킬을 끌면 가지 전체가 함께 이동)
  - **정렬 프리셋**: 지금 배치를 슬롯 1·2·3에 저장·불러오기·이름 바꾸기·비우기
- **습득일·복습 기록**: 언제 배웠고, 마지막으로 언제 복습했는지 보여줘요.
- **망각 곡선 (켜고 끌 수 있음)**: 시간이 지나면 숙련도가 떨어지고, 복습 퀴즈를 잘 풀수록 다음에 더 천천히 잊혀요. 설정에서 끄면 모든 스킬이 항상 100%로 표시돼요.
- **힌트가 있는 복습 퀴즈**: 처음 틀리면 정답 대신 **힌트**를 보여주고 다시 고를 수 있어요. 한 번 더 틀리면 정답과 해설을 알려줘요. 힌트를 보고 맞히면 절반 점수예요.
- **완전 로컬**: 요약은 [Ollama](https://ollama.com)로 내 PC에서 돌려요. 자막이 없는 영상은 [faster-whisper](https://github.com/SYSTRAN/faster-whisper)로 직접 받아써요.

## Windows에서 바로 쓰기

[Releases](https://github.com/kimkangrae04-cmyk/SkillLearner/releases)에서 **`SkillLearner-Setup-*.exe`**(설치판, 추천)를 받아 설치하세요. 설치 없이 쓰려면 `SkillLearner-windows-*.zip`(휴대용)을 풀고 `SkillLearner.exe`를 실행하면 돼요.

- **Ollama 출처 확인**: 설정 마법사에서 Ollama 공식 사이트(ollama.com), 다운로드 출처(Ollama 공식 GitHub 릴리스), 소스 코드와 라이선스 링크를 바로 열어 확인할 수 있어요.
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

## 내 데이터와 개인정보

SkillLearner는 **계정을 만들지 않고 서버도 없어요.** 스킬, 복습 기록, 설정은 모두 아래 폴더의 파일 하나에만 저장돼요.

- **내 데이터 완전히 삭제**: 설정 → 내 데이터와 삭제 → 데이터 삭제. 확인 문구 `삭제`를 입력하면 스킬, 복습 기록, 퀴즈, 스킬 맵 배치와 정렬 프리셋, 설정, 앱 로그를 모두 지우고 처음 설치한 상태로 돌아가요. 지운 자리는 덮어써서 파일에서도 복구할 수 없어요. 원하면 받아 둔 AI 모델과 Whisper 모델도 함께 지울 수 있어요.
- 앱 자체까지 지우려면 **삭제 마법사**를 쓰세요.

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
  visual.py     화면 속 글자 읽기 (장면 추출, Qwen2.5-VL / Windows OCR)
  assets/       앱 아이콘 (두루마리)
  web/          화면 (HTML·CSS·JS)
    icons.js    아이콘 그리기 (v0.2.1의 41종은 고정, 새 모티프는 뒤에만 추가)
    layout.js   스킬 맵 자동 정리 계산
    map.js      스킬 맵 이동·확대·끌기
installer/      Windows 설치 파일 (Inno Setup)
tests/          pytest
```

화면만 브라우저로 미리 보려면 `skilllearner/web/index.html?mock`을 열면 돼요 (가짜 데이터로 동작).

## 테스트

```bash
pip install pytest
python -m pytest
```
