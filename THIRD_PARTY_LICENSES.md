# 서드파티 라이선스 (Third-party licenses)

SkillLearner는 아래 오픈소스 소프트웨어와 모델을 사용합니다.
Windows 실행 파일에 함께 묶인 패키지의 라이선스 전문은 앱 폴더의 `licenses/` 폴더에 들어 있습니다.

## 실행 파일에 포함된 패키지

| 패키지 | 라이선스 | 저장소 |
| --- | --- | --- |
| pywebview | BSD-3-Clause | https://github.com/r0x0r/pywebview |
| youtube-transcript-api | MIT | https://github.com/jdepoix/youtube-transcript-api |
| yt-dlp | Unlicense | https://github.com/yt-dlp/yt-dlp |
| faster-whisper | MIT | https://github.com/SYSTRAN/faster-whisper |
| CTranslate2 | MIT | https://github.com/OpenNMT/CTranslate2 |
| PyAV | BSD-3-Clause | https://github.com/PyAV-Org/PyAV |
| FFmpeg (PyAV에 포함된 별도 DLL) | LGPL-2.1 이상 | https://ffmpeg.org/legal.html |
| Pillow | MIT-CMU (HPND) | https://github.com/python-pillow/Pillow |
| pywinrt (winrt-*, Windows만) | MIT | https://github.com/pywinrt/pywinrt |
| Python | PSF License | https://docs.python.org/3/license.html |

그 밖에 위 패키지가 의존하는 패키지의 라이선스도 `licenses/` 폴더에 함께 들어 있습니다.
FFmpeg 라이브러리는 실행 파일 폴더 안에 별도 DLL 파일로 들어 있어, LGPL에 따라 사용자가 다른 버전으로 바꿔 쓸 수 있습니다.

## 포함하지 않고, 사용자가 공식 배포처에서 직접 받는 것

| 이름 | 라이선스 | 받는 곳 |
| --- | --- | --- |
| Ollama | MIT | 설정 마법사가 https://github.com/ollama/ollama/releases 의 공식 설치 파일을 받아 실행합니다. |
| Qwen2.5 7B / 14B (© Alibaba Cloud) | Apache-2.0 | 설정 마법사가 Ollama를 통해 https://ollama.com/library/qwen2.5 에서 받습니다. |
| Qwen2.5-VL 7B (© Alibaba Cloud, 선택) | Apache-2.0 | 화면 글자 읽기를 원할 때 설정 화면에서 Ollama로 받습니다 (https://ollama.com/library/qwen2.5vl). 3B·72B는 라이선스가 달라 제공하지 않습니다. |
| Windows 내장 OCR (Windows.Media.Ocr) | Windows 구성 요소 | 사용자의 Windows에 들어 있는 기능을 그대로 사용합니다. |
| Whisper 모델 (© OpenAI, CTranslate2 변환본 © SYSTRAN) | MIT | 자막 없는 영상을 처음 받아쓸 때 Hugging Face에서 받습니다. |

## SkillLearner 자체

SkillLearner 소스 코드의 라이선스는 저장소 루트의 `LICENSE` 파일을 따릅니다 (없으면 저작권자에게 모든 권리가 있습니다).
