// 브라우저 미리보기 전용 가짜 API (index.html?mock). 실제 앱에서는 불러오지 않는다.
(() => {
  const day = 86400000;
  const ago = (d) => new Date(Date.now() - d * day).toISOString();
  const skills = [
    { id: 1, icon: "blade", name: "정밀 칼질", category: "요리", rarity: "rare", acquired_at: ago(12), last_reviewed_at: ago(1), review_count: 3, mastery: 0.91, state: "sharp", days_until_review: 4.2,
      description: "손을 다치지 않으면서 재료를 일정한 두께로 써는 기본기.", effect: "채소 손질 시간이 절반으로 줄고 모양이 고르게 나온다.",
      overview: "칼을 안전하게 잡는 법부터 고르게 써는 리듬까지, 칼질 기본기를 다룹니다.",
      sections: [
        { title: "핀치 그립", detail: "칼날 뿌리를 엄지와 검지로 잡아야 칼끝이 흔들리지 않는다고 강조합니다.", kind: "skill", ranges: [{ start: 35, end: 92 }] },
        { title: "고양이 손", detail: "손끝을 말아 마디를 칼 옆면 가이드로 쓰는 것이 부상을 막는 핵심입니다.", kind: "skill", ranges: [{ start: 120, end: 168 }, { start: 301, end: 322 }] },
        { title: "칼은 밀어서 쓴다", detail: "내리찍지 말고 앞으로 밀면 힘이 덜 들고 단면이 깔끔하다는 원리를 설명합니다.", kind: "knowledge", ranges: [{ start: 190, end: 240 }] },
        { title: "속도보다 일정함", detail: "처음엔 느려도 같은 두께를 유지하는 습관이 결국 빨라지는 길이라고 말합니다.", kind: "mindset", ranges: [{ start: 410, end: 455 }] },
      ],
      screen_source: "vl:qwen2.5vl:7b",
      steps: ["칼 손잡이 바로 앞 칼날을 엄지와 검지로 잡는다", "재료를 잡은 손가락 끝을 안으로 말아 고양이 손을 만든다", "칼끝을 도마에 붙인 채 앞으로 밀며 썬다", "손가락 마디를 칼 옆면 가이드로 쓴다"],
      tips: ["칼을 위에서 내리찍지 않는다", "무딘 칼이 더 위험하다"], practice: "양파 하나를 3mm 두께로 썰어 보기.", video_id: "x", video_title: "칼질 기초 완벽 정리", channel: "요리하는 사람", transcript_source: "auto_captions", stability: 12, history: [], quiz_count: 5 },
    { id: 2, icon: "flame", name: "강불 웍 토스", category: "요리", rarity: "epic", acquired_at: ago(6), last_reviewed_at: ago(6), review_count: 0, mastery: 0.48, state: "rusty", days_until_review: -5, description: "웍을 흔들어 재료를 고루 볶는 기술.", effect: "불맛이 살아 있는 볶음 요리.", steps: ["웍을 충분히 달군다"], tips: [], practice: "", video_id: "x", video_title: "웍질", channel: "", transcript_source: "captions", stability: 2, history: [], quiz_count: 5 },
    { id: 3, icon: "pot", name: "계란 반숙 타이밍", category: "요리", rarity: "common", acquired_at: ago(20), last_reviewed_at: ago(2), review_count: 4, mastery: 0.88, state: "sharp", days_until_review: 6, description: "", effect: "", steps: [], tips: [], practice: "", video_id: "x", video_title: "계란", channel: "", transcript_source: "captions", stability: 20, history: [], quiz_count: 5 },
    { id: 4, icon: "terminal", name: "깃 브랜치 전략", category: "프로그래밍", rarity: "rare", acquired_at: ago(3), last_reviewed_at: ago(3), review_count: 0, mastery: 0.74, state: "fading", days_until_review: 0.4, description: "", effect: "", steps: [], tips: [], practice: "", video_id: "x", video_title: "git", channel: "", transcript_source: "whisper", stability: 9, history: [], quiz_count: 5 },
    { id: 5, icon: "code", name: "비동기 패턴 해제", category: "프로그래밍", rarity: "legendary", acquired_at: ago(1), last_reviewed_at: ago(1), review_count: 0, mastery: 0.61, state: "rusty", days_until_review: -1, description: "", effect: "", steps: [], tips: [], practice: "", video_id: "x", video_title: "async", channel: "", transcript_source: "captions", stability: 2, history: [], quiz_count: 5 },
    { id: 6, icon: "dumbbell", name: "데드리프트 힙힌지", category: "운동", rarity: "rare", acquired_at: ago(9), last_reviewed_at: ago(0.5), review_count: 2, mastery: 0.95, state: "sharp", days_until_review: 8, description: "", effect: "", steps: [], tips: [], practice: "", video_id: "x", video_title: "deadlift", channel: "", transcript_source: "captions", stability: 30, history: [], quiz_count: 5 },
    { id: 7, icon: "pen", name: "첫 문장 훅", category: "글쓰기", rarity: "common", acquired_at: ago(0), last_reviewed_at: ago(0), review_count: 0, mastery: 1, state: "sharp", days_until_review: 0.7, description: "", effect: "", steps: [], tips: [], practice: "", video_id: "x", video_title: "hook", channel: "", transcript_source: "captions", stability: 2, history: [], quiz_count: 5 },
  ];
  // 맵 미리보기용 스킬 더 만들기
  const extra = [
    ["요리", ["칼 갈기", "육수 내기", "소스 유화", "반죽 치대기", "튀김 온도"], ["blade", "pot", "flame", "cup", "flame"]],
    ["프로그래밍", ["테스트 주도 개발", "리팩터링", "SQL 조인"], ["code", "gear", "chart"]],
    ["라이프스타일", ["10분 청소 루틴", "옷장 정리", "5km 러닝", "수면 위생", "호흡 명상"], ["broom", "boxes", "run", "moon", "lotus"]],
    ["음악", ["기타 코드 전환"], ["note"]],
  ];
  const rar = ["common", "rare", "epic", "legendary"];
  let nid = 100, dayAgo = 30;
  for (const [cat, names, icons] of extra) names.forEach((name, i) => skills.push({
    id: nid++, name, icon: icons[i], category: cat, rarity: rar[(nid + i) % 4], acquired_at: ago(dayAgo -= 1.3),
    last_reviewed_at: ago(1), review_count: 1, mastery: [0.95, 0.78, 0.55][nid % 3], state: ["sharp", "fading", "rusty"][nid % 3],
    days_until_review: 2, description: "", effect: "", steps: [], tips: [], practice: "", video_id: "x", video_title: name,
    channel: "", transcript_source: "captions", stability: 3, history: [], quiz_count: 5 }));
  let layoutPositions = {};
  const presets = { 1: null, 2: null, 3: null };
  const presetList = () => [1, 2, 3].map((slot) => presets[slot]
    ? { slot, empty: false, name: presets[slot].name, saved_at: presets[slot].saved_at, count: Object.keys(presets[slot].positions).length }
    : { slot, empty: true, name: "", saved_at: null, count: 0 });

  const quiz = [
    { id: 1, question: "재료를 잡는 손 모양으로 가장 안전한 것은?", choices: ["손가락을 쭉 편다", "손끝을 안으로 말아 고양이 손을 만든다", "엄지로 재료를 누른다", "손바닥 전체로 덮는다"], answer: 1, hint: "칼날에 가장 먼저 닿는 부위가 무엇일지 떠올려 보세요.", explanation: "손끝을 말면 마디가 칼 옆면 가이드가 되어 손끝이 칼날에 닿지 않아요." },
    { id: 2, question: "칼질할 때 칼의 움직임으로 맞는 것은?", choices: ["위에서 아래로 내리찍는다", "칼끝을 도마에 붙이고 앞으로 밀며 썬다", "톱질하듯 앞뒤로 빠르게", "칼을 비스듬히 눕힌다"], answer: 1, hint: "칼끝이 어디에 붙어 있다고 했나요?", explanation: "밀어 썰면 힘이 적게 들고 단면이 깔끔해요." },
  ];
  const q = new URLSearchParams(location.search).get("setup") || "ready";
  const mockSetup = { installed: q !== "none", running: q === "model" || q === "ready", model: q === "ready" };
  const setupState = () => ({ platform: "win32", windows_supported: true, installed: mockSetup.installed || mockSetup.running,
    running: mockSetup.running, models: [], model: "qwen2.5:7b", model_ready: mockSetup.running && mockSetup.model,
    can_auto_install: true, download_page: "https://ollama.com/download",
    installer_url: "https://github.com/ollama/ollama/releases/latest/download/OllamaSetup.exe", links: {},
    recommended: [{ name: "qwen2.5:7b", size: "약 4.7GB", need: "그래픽카드 메모리 8GB 이상 권장", license: "Apache-2.0", default: true },
                  { name: "qwen2.5:14b", size: "약 9GB", need: "그래픽카드 메모리 12GB 이상 권장 (더 정확함)", license: "Apache-2.0", default: false }] });
  const ok = (data) => Promise.resolve({ ok: true, data });
  const settings = { decay_enabled: true, ollama_url: "http://localhost:11434", ollama_model: "qwen2.5:7b", output_language: "ko", use_whisper: true, whisper_model: "small", quiz_count: 5 };
  const api = {
    get_settings: () => ok(settings),
    save_settings: (v) => { Object.assign(settings, v); return ok(settings); },
    check_ai: () => ok({ models: ["qwen2.5:7b", "gemma3:12b"], model_installed: true }),
    list_skills: () => ok(skills),
    get_skill: (id) => ok(skills.find((s) => s.id === id)),
    delete_skill: () => ok(),
    open_video: () => ok(),
    acquire: () => new Promise((r) => {
      const steps = ["transcript", "notes", "skill", "quiz", "done"];
      steps.forEach((s, i) => setTimeout(() => window.onForgeProgress({ step: s, detail: s }), i * 500));
      setTimeout(() => r({ ok: true, data: { id: 7, duplicate: false, quiz_count: 5 } }), 2600);
    }),
    get_quiz: () => ok(quiz.map(({ id, question, choices }) => ({ id, question, choices }))),
    check_answer: (qid, choice, attempt) => {
      const q = quiz.find((x) => x.id === qid);
      if (choice === q.answer) return ok({ correct: true, answer_index: q.answer, explanation: q.explanation });
      return attempt >= 2 ? ok({ correct: false, answer_index: q.answer, explanation: q.explanation }) : ok({ correct: false, hint: q.hint });
    },
    finish_quiz: (id) => ok(skills.find((s) => s.id === id)),
    regenerate_quiz: () => ok({ quiz_count: 5 }),
    setup_status: () => ok(setupState()),
    setup_start_ollama: () => { mockSetup.running = true; return ok(setupState()); },
    setup_install_ollama: () => new Promise((r) => {
      let done = 0; const total = 1.2e9;
      const t = setInterval(() => { done = Math.min(total, done + 2e8); window.onSetupProgress({ stage: "installer", completed: done, total });
        if (done >= total) { clearInterval(t); r({ ok: true, data: null }); setTimeout(() => { mockSetup.running = true; }, 2000); } }, 300);
    }),
    setup_pull_model: (m) => new Promise((r) => {
      let done = 0; const total = 4.7e9;
      const t = setInterval(() => { done = Math.min(total, done + 6e8); window.onSetupProgress({ stage: "model", status: "pulling", completed: done, total });
        if (done >= total) { clearInterval(t); mockSetup.model = true; r({ ok: true, data: setupState() }); } }, 300);
    }),
    setup_cancel: () => ok(),
    open_download_page: () => ok(),
    open_uninstaller: () => ok(),
    open_link: () => ok(),
    data_summary: () => ok({ counts: { skills: skills.length, reviews: 12, quiz: 105, presets: 1, custom_layout: true, custom_settings: 3 },
      size: 2.4e6, folder: "C:\\Users\\me\\AppData\\Roaming\\SkillLearner",
      extras: [{ id: "model:qwen2.5:7b", label: "AI 모델 qwen2.5:7b", desc: "SkillLearner 설정 마법사가 받은 모델", size: 4.68 * 1024 ** 3 },
               { id: "whisper", label: "Whisper 받아쓰기 모델", desc: "small", size: 0.48 * 1024 ** 3 }] }),
    delete_all_data: (word) => { if (word !== "삭제") return Promise.resolve({ ok: false, error: "확인 문구가 맞지 않아요." }); skills.length = 0; layoutPositions = {}; return ok({ extras: [], failed: 0 }); },
    screen_text_status: () => ok({ vision_model: "qwen2.5vl:7b", vision_installed: false, windows_ocr: { available: true, reason: "" } }),
    regenerate_sections: (id) => ok(skills.find((s) => s.id === id)),
    get_layout: () => ok({ positions: layoutPositions, presets: presetList() }),
    save_layout: (p) => { layoutPositions = p; return ok(); },
    reset_layout: () => { layoutPositions = {}; return ok({ positions: {}, presets: presetList() }); },
    save_preset: (slot, name, positions) => { presets[slot] = { name, positions, saved_at: new Date().toISOString() }; return ok(presetList()); },
    load_preset: (slot) => { layoutPositions = { ...presets[slot].positions }; return ok({ positions: layoutPositions, presets: presetList() }); },
    delete_preset: (slot) => { presets[slot] = null; return ok(presetList()); },
  };
  window.pywebview = { api };
  window.dispatchEvent(new Event("pywebviewready"));
})();
