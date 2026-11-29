"""화면(JavaScript)에서 호출하는 API. pywebview가 window.pywebview.api로 노출한다."""

from __future__ import annotations

import json
import shutil
import threading
import traceback
import webbrowser
from typing import Any

from . import forge, setup, visual
from .db import Store
from .llm import LLMError, OllamaClient
from .transcript import TranscriptError, get_video_text, parse_video_id


def _ok(data: Any = None) -> dict:
    return {"ok": True, "data": data}


def _fail(message: str) -> dict:
    return {"ok": False, "error": message}


class Api:
    def __init__(self, store: Store):
        self._store = store
        self._window = None
        self._busy = threading.Lock()
        self._setup_busy = threading.Lock()
        self._setup_cancel = threading.Event()

    def attach_window(self, window) -> None:
        self._window = window

    # pywebview는 밑줄로 시작하는 속성을 JS에 노출하지 않는다
    def _client(self) -> OllamaClient:
        s = self._store.get_settings()
        return OllamaClient(s["ollama_url"], s["ollama_model"])

    def _progress(self, step: str, detail: str = "") -> None:
        if self._window is not None:
            payload = json.dumps({"step": step, "detail": detail}, ensure_ascii=False)
            self._window.evaluate_js(f"window.onForgeProgress && window.onForgeProgress({payload})")

    def _setup_progress(self, stage: str, data: dict) -> None:
        if self._window is not None:
            payload = json.dumps({"stage": stage, **data}, ensure_ascii=False)
            self._window.evaluate_js(f"window.onSetupProgress && window.onSetupProgress({payload})")

    # ---------- 설정 마법사 ----------
    def setup_status(self) -> dict:
        s = self._store.get_settings()
        return _ok(setup.status(s["ollama_url"], s["ollama_model"]))

    def setup_start_ollama(self) -> dict:
        s = self._store.get_settings()
        if setup.start_ollama(s["ollama_url"]):
            return self.setup_status()
        return _fail("Ollama를 켜지 못했어요. 시작 메뉴에서 Ollama를 직접 실행해 주세요.")

    def setup_install_ollama(self) -> dict:
        if not self._setup_busy.acquire(blocking=False):
            return _fail("이미 진행 중인 작업이 있어요.")
        self._setup_cancel.clear()
        try:
            setup.install_ollama(lambda d: self._setup_progress("installer", d), self._setup_cancel)
            return _ok()
        except setup.SetupError as exc:
            return _fail(str(exc))
        finally:
            self._setup_busy.release()

    def setup_pull_model(self, model: str) -> dict:
        model = str(model).strip()
        vision = {m["name"] for m in setup.VISION_MODELS}
        allowed = {m["name"] for m in setup.RECOMMENDED_MODELS} | vision | {self._store.get_settings()["ollama_model"]}
        if model not in allowed:
            return _fail("목록에 있는 모델만 받을 수 있어요.")
        if not self._setup_busy.acquire(blocking=False):
            return _fail("이미 진행 중인 작업이 있어요.")
        self._setup_cancel.clear()
        try:
            url = self._store.get_settings()["ollama_url"]
            setup.pull_model(url, model, lambda d: self._setup_progress("model", d), self._setup_cancel)
            # 비전 모델은 화면 글자용, 나머지는 요약용 모델로 설정한다
            self._store.save_settings({"vision_model": model} if model in vision else {"ollama_model": model})
            return self.setup_status()
        except setup.SetupError as exc:
            return _fail(str(exc))
        finally:
            self._setup_busy.release()

    def setup_cancel(self) -> dict:
        self._setup_cancel.set()
        return _ok()

    # ---------- 내 데이터 완전히 삭제 ("계정 삭제") ----------
    # SkillLearner에는 서버 계정이 없다. 모든 기록은 이 PC에만 있으므로 여기서 지우면 완전히 사라진다.
    EXTRA_WIPE_PREFIXES = ("model:", "whisper")

    def data_summary(self) -> dict:
        from . import uninstall
        from .paths import data_dir

        s = self._store.get_settings()
        recommended = {m["name"] for m in setup.RECOMMENDED_MODELS + setup.VISION_MODELS}
        items = uninstall.collect_items(s["ollama_url"], recommended)["items"]
        extras = [dict(it, checked=False) for it in items if it["id"].startswith(self.EXTRA_WIPE_PREFIXES)]
        return _ok({"counts": self._store.data_counts(),
                    "size": uninstall.folder_size(data_dir()),
                    "folder": str(data_dir()),
                    "extras": extras})

    def delete_all_data(self, confirm: str, extra_ids: list | None = None) -> dict:
        """스킬·복습 기록·퀴즈·정렬 프리셋·설정·로그를 지운다. extra_ids로 AI 모델·Whisper 모델도."""
        from . import uninstall
        from .paths import data_dir

        if str(confirm).strip() != "삭제":
            return _fail("확인 문구가 맞지 않아요. '삭제'를 입력해 주세요.")
        if not self._busy.acquire(blocking=False):
            return _fail("스킬을 습득하는 중에는 지울 수 없어요. 끝난 뒤 다시 시도해 주세요.")
        try:
            base_url = self._store.get_settings()["ollama_url"]   # 설정을 지우기 전에 읽어 둔다
            self._store.wipe_all()
            folder = data_dir()
            db_names = {"skilllearner.db", "skilllearner.db-journal", "skilllearner.db-wal", "skilllearner.db-shm"}
            for item in folder.iterdir():
                if item.name in db_names:
                    continue
                if item.name == "skilllearner.log":
                    open(item, "w").close()          # 앱이 쓰는 중이라 지우는 대신 내용을 비운다
                elif item.is_dir():
                    shutil.rmtree(item, ignore_errors=True)
                else:
                    try:
                        item.unlink()
                    except OSError:
                        pass
            extras = [str(i) for i in (extra_ids or []) if str(i).startswith(self.EXTRA_WIPE_PREFIXES)]
            results = uninstall.perform(extras, base_url, lambda *a: None) if extras else []
            failed = [r for r in results if not r["ok"]]
            return _ok({"extras": results, "failed": len(failed)})
        finally:
            self._busy.release()

    def open_uninstaller(self) -> dict:
        """설치판이면 Windows 제거 프로그램을, 휴대용이면 삭제 마법사만 띄우고 앱을 닫는다."""
        import subprocess
        import sys

        from . import uninstall

        folder = uninstall.app_dir()
        uninstallers = sorted(folder.glob("unins*.exe")) if folder else []
        if uninstallers:
            cmd = [str(uninstallers[0])]
        elif getattr(sys, "frozen", False):
            cmd = [sys.executable, "--uninstall"]
        else:
            cmd = [sys.executable, "-m", "skilllearner", "--uninstall"]
        try:
            subprocess.Popen(cmd, close_fds=True)
        except OSError as exc:
            return _fail(f"삭제 마법사를 열지 못했어요: {exc}")
        self._store.close()
        if self._window is not None:
            self._window.destroy()
        return _ok()

    def open_link(self, key: str) -> dict:
        """공식 출처 링크를 기본 브라우저로 연다. 정해진 목록의 링크만 열 수 있다."""
        url = setup.OFFICIAL_LINKS.get(str(key))
        if not url:
            return _fail("열 수 없는 링크예요.")
        webbrowser.open(url)
        return _ok()

    def open_download_page(self) -> dict:
        webbrowser.open(setup.OLLAMA_DOWNLOAD_PAGE)
        return _ok()

    # ---------- 상태 ----------
    def get_settings(self) -> dict:
        return _ok(self._store.get_settings())

    def save_settings(self, values: dict) -> dict:
        try:
            return _ok(self._store.save_settings(values or {}))
        except (TypeError, ValueError) as exc:
            return _fail(f"설정 값이 올바르지 않아요: {exc}")

    def check_ai(self) -> dict:
        """Ollama 연결 상태와 설치된 모델 목록."""
        client = self._client()
        try:
            models = client.list_models()
        except LLMError as exc:
            return _fail(str(exc))
        return _ok({"models": models, "model_installed": client.model in models})

    def list_skills(self) -> dict:
        decay = self._store.get_settings()["decay_enabled"]
        return _ok(self._store.list_skills(decay))

    def get_skill(self, skill_id: int) -> dict:
        decay = self._store.get_settings()["decay_enabled"]
        skill = self._store.get_skill(int(skill_id), decay)
        return _ok(skill) if skill else _fail("스킬을 찾지 못했어요.")

    def delete_skill(self, skill_id: int) -> dict:
        self._store.delete_skill(int(skill_id))
        return _ok()

    def open_video(self, video_id: str, seconds: int = 0) -> dict:
        video_id = parse_video_id(str(video_id))
        suffix = f"&t={int(seconds)}s" if seconds else ""
        webbrowser.open(f"https://www.youtube.com/watch?v={video_id}{suffix}")
        return _ok()

    # ---------- 스킬 습득 ----------
    def acquire(self, url: str) -> dict:
        if not self._busy.acquire(blocking=False):
            return _fail("이미 다른 스킬을 습득하는 중이에요. 끝난 뒤 다시 시도해 주세요.")
        try:
            return self._acquire(url)
        except (TranscriptError, LLMError) as exc:
            return _fail(str(exc))
        except Exception as exc:  # 예상 못 한 오류도 화면에 이유를 보여준다
            traceback.print_exc()
            return _fail(f"예상하지 못한 오류가 났어요: {type(exc).__name__}: {exc}")
        finally:
            self._busy.release()

    def _read_screen(self, video, settings: dict, step: str) -> tuple[list, str, str]:
        """화면 글자 읽기. (글자 목록, 사용한 엔진, 건너뛴 이유)."""
        if not (video.speech_may_have_typos or settings["screen_text_always"]):
            return [], "", "사람이 만든 정확한 자막이 있어 화면 읽기를 건너뛰었어요"
        engine, reason = visual.pick_engine(settings["screen_text"], settings["ollama_url"],
                                            settings["vision_model"], "ko")
        if engine is None:
            return [], "", reason
        try:
            texts = visual.read_screen_text(
                video.video_id, engine, settings["ollama_url"], settings["vision_model"],
                video.duration, "ko", on_progress=lambda d: self._progress(step, d))
        except visual.ScreenTextError as exc:
            return [], "", str(exc)
        source = f"vl:{settings['vision_model']}" if engine == "vl" else "winocr"
        return texts, source, ""

    def _acquire(self, url: str) -> dict:
        settings = self._store.get_settings()
        lang = settings["output_language"]
        video_id = parse_video_id(url)
        existing = self._store.find_by_video(video_id)
        if existing:
            return _ok({"id": existing, "duplicate": True})

        client = self._client()
        client.list_models()  # 자막을 받기 전에 AI 연결부터 확인

        self._progress("transcript", "영상 자막과 정보 가져오는 중")
        video = get_video_text(
            url, languages=[lang, "ko", "en"], whisper_model=settings["whisper_model"],
            use_whisper=settings["use_whisper"],
            on_progress=lambda d: self._progress("transcript", d))

        self._progress("screen", "화면 속 글자 읽기 준비 중")
        screen, screen_source, skipped = self._read_screen(video, settings, "screen")
        if skipped:
            self._progress("screen", skipped)
        context = forge.build_context(video)
        timeline = forge.build_timeline(video.segments, screen)

        self._progress("notes", "핵심 내용 정리하는 중")
        notes = forge.make_notes(client, timeline, lang, context=context,
                                 on_progress=lambda d: self._progress("notes", d))

        self._progress("skill", "스킬 카드 만드는 중")
        skill = forge.forge_skill(client, notes, video.title, lang, context=context)

        self._progress("sections", "구간별 핵심 정리하는 중")
        try:
            summary = forge.forge_sections(client, timeline, context, lang, video.duration,
                                           on_progress=lambda d: self._progress("sections", d))
        except LLMError:
            summary = {"overview": "", "sections": []}   # 실패해도 나중에 다시 만들 수 있다

        self._progress("quiz", "복습 퀴즈 만드는 중")
        try:
            quiz = forge.forge_quiz(client, notes, skill, lang, settings["quiz_count"])
        except LLMError:
            quiz = []  # 퀴즈가 실패해도 스킬은 저장하고, 나중에 다시 만들 수 있다

        skill_id = self._store.add_skill(
            skill,
            {"video_id": video.video_id, "title": video.title,
             "channel": video.channel, "source": video.source},
            notes, quiz, extras={"summary": summary, "screen_source": screen_source})
        self._progress("done", "습득 완료")
        return _ok({"id": skill_id, "duplicate": False, "quiz_count": len(quiz),
                    "screen_lines": len(screen), "screen_note": skipped})

    def regenerate_sections(self, skill_id: int) -> dict:
        """구간별 핵심을 (다시) 만든다. 예전 스킬은 시간 정보가 없어서 영상을 다시 읽는다."""
        if not self._busy.acquire(blocking=False):
            return _fail("다른 스킬을 습득하는 중이에요. 끝난 뒤 다시 시도해 주세요.")
        try:
            settings = self._store.get_settings()
            skill = self._store.get_skill(int(skill_id), settings["decay_enabled"])
            if not skill:
                return _fail("스킬을 찾지 못했어요.")
            lang = settings["output_language"]
            client = self._client()
            client.list_models()
            self._progress("transcript", "영상 자막 다시 읽는 중")
            video = get_video_text(skill["video_id"], languages=[lang, "ko", "en"],
                                   whisper_model=settings["whisper_model"], use_whisper=settings["use_whisper"],
                                   on_progress=lambda d: self._progress("transcript", d))
            screen, screen_source, _ = self._read_screen(video, settings, "screen")
            self._progress("sections", "구간별 핵심 정리하는 중")
            summary = forge.forge_sections(client, forge.build_timeline(video.segments, screen),
                                           forge.build_context(video), lang, video.duration,
                                           on_progress=lambda d: self._progress("sections", d))
            self._store.set_summary(int(skill_id), summary, screen_source or None)
            self._progress("done", "완료")
            return self.get_skill(skill_id)
        except (TranscriptError, LLMError) as exc:
            return _fail(str(exc))
        finally:
            self._busy.release()

    def screen_text_status(self) -> dict:
        s = self._store.get_settings()
        return _ok({
            "vision_model": s["vision_model"],
            "vision_installed": visual.vision_model_installed(s["ollama_url"], s["vision_model"]),
            "windows_ocr": visual.windows_ocr_status("ko"),
        })

    # ---------- 스킬 맵 배치 ----------
    def get_layout(self) -> dict:
        current = self._store.get_layout(0)
        return _ok({"positions": current["positions"] if current else {},
                    "presets": self._store.list_presets()})

    def save_layout(self, positions: dict) -> dict:
        """수동 정리한 지금 배치를 저장한다 (드래그가 끝날 때마다)."""
        self._store.set_layout(0, positions or {})
        return _ok()

    def reset_layout(self) -> dict:
        """자동 정리: 수동 좌표를 모두 지우고 기하학 배치로 되돌린다."""
        self._store.delete_layout(0)
        return self.get_layout()

    def save_preset(self, slot: int, name: str, positions: dict) -> dict:
        try:
            self._store.set_layout(int(slot), positions or {}, name)
        except (TypeError, ValueError) as exc:
            return _fail(str(exc))
        return _ok(self._store.list_presets())

    def load_preset(self, slot: int) -> dict:
        layout = self._store.get_layout(int(slot)) if int(slot) in self._store.PRESET_SLOTS else None
        if layout is None:
            return _fail("비어 있는 슬롯이에요.")
        self._store.set_layout(0, layout["positions"])
        return self.get_layout()

    def delete_preset(self, slot: int) -> dict:
        if int(slot) not in self._store.PRESET_SLOTS:
            return _fail("프리셋 슬롯은 1, 2, 3번만 있어요.")
        self._store.delete_layout(int(slot))
        return _ok(self._store.list_presets())

    # ---------- 복습 퀴즈 ----------
    def get_quiz(self, skill_id: int) -> dict:
        return _ok(self._store.get_quiz(int(skill_id)))

    def check_answer(self, question_id: int, choice: int, attempt: int) -> dict:
        try:
            return _ok(self._store.check_answer(int(question_id), int(choice), int(attempt)))
        except ValueError as exc:
            return _fail(str(exc))

    def finish_quiz(self, skill_id: int, score: float) -> dict:
        try:
            self._store.record_review(int(skill_id), float(score))
        except ValueError as exc:
            return _fail(str(exc))
        return self.get_skill(skill_id)

    def regenerate_quiz(self, skill_id: int) -> dict:
        skill_id = int(skill_id)
        settings = self._store.get_settings()
        skill = self._store.get_skill(skill_id, settings["decay_enabled"])
        if not skill:
            return _fail("스킬을 찾지 못했어요.")
        try:
            quiz = forge.forge_quiz(self._client(), self._store.get_notes(skill_id), skill,
                                    settings["output_language"], settings["quiz_count"])
        except LLMError as exc:
            return _fail(str(exc))
        if not quiz:
            return _fail("쓸 만한 문제를 만들지 못했어요. 다시 시도하거나 더 큰 모델을 써 보세요.")
        self._store.replace_quiz(skill_id, quiz)
        return _ok({"quiz_count": len(quiz)})
