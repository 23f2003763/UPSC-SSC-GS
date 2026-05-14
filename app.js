const state = {
  course: null,
  chapterIndex: 0,
  moduleIndex: 0,
  slideIndex: 0,
  cardIndex: 0,
  cardFlipped: false,
  quizIndex: 0,
  quizAnswered: false,
  testQuestions: [],
  progress: JSON.parse(localStorage.getItem("modernIndiaProgress") || "{}"),
  stats: JSON.parse(localStorage.getItem("modernIndiaStats") || '{"correct":0,"attempts":0}'),
};

const $ = (id) => document.getElementById(id);

function save() {
  localStorage.setItem("modernIndiaProgress", JSON.stringify(state.progress));
  localStorage.setItem("modernIndiaStats", JSON.stringify(state.stats));
}

function currentChapter() {
  return state.course.chapters[state.chapterIndex];
}

function currentModule() {
  return currentChapter().modules[state.moduleIndex];
}

function allModules() {
  return state.course.chapters.flatMap((chapter) => chapter.modules);
}

function playTone(kind) {
  const AudioContext = window.AudioContext || window.webkitAudioContext;
  if (!AudioContext) return;
  const ctx = new AudioContext();
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = kind === "correct" ? "sine" : "square";
  osc.frequency.value = kind === "correct" ? 620 : 170;
  gain.gain.setValueAtTime(0.0001, ctx.currentTime);
  gain.gain.exponentialRampToValueAtTime(0.12, ctx.currentTime + 0.02);
  gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.18);
  osc.connect(gain).connect(ctx.destination);
  osc.start();
  osc.stop(ctx.currentTime + 0.2);
}

function markAttempt(correct) {
  state.stats.attempts += 1;
  if (correct) state.stats.correct += 1;
  save();
  renderStats();
}

function renderStats() {
  const modules = allModules();
  const learned = modules.reduce((sum, module) => {
    const done = state.progress[module.id]?.slides?.length || 0;
    return sum + Math.min(done, module.slides.length);
  }, 0);
  const totalSlides = modules.reduce((sum, module) => sum + module.slides.length, 0);
  const progress = totalSlides ? Math.round((learned / totalSlides) * 100) : 0;
  const accuracy = state.stats.attempts ? Math.round((state.stats.correct / state.stats.attempts) * 100) : 0;
  $("stat-progress").textContent = `${progress}%`;
  $("stat-accuracy").textContent = `${accuracy}%`;
}

function renderChapters() {
  $("chapter-list").innerHTML = state.course.chapters.map((chapter, index) => {
    const open = index === state.chapterIndex;
    const modules = open ? `
      <div class="sidebar-module-list">
        ${chapter.modules.map((module, moduleIndex) => {
          const learned = state.progress[module.id]?.slides?.length || 0;
          return `
            <button class="module-btn ${moduleIndex === state.moduleIndex ? "active" : ""}" data-chapter="${index}" data-module="${moduleIndex}" type="button">
              ${module.number}. ${module.title}
              <span>page ${module.pageStart} · ${learned}/${module.slides.length} slides</span>
            </button>
          `;
        }).join("")}
      </div>
    ` : "";
    return `
      <div class="chapter-group">
        <button class="chapter-btn ${open ? "active" : ""}" data-chapter="${index}" type="button">
          ${chapter.number}. ${chapter.title}
          <span>${chapter.modules.length} subchapters · pages ${chapter.pageStart}-${chapter.pageEnd}</span>
        </button>
        ${modules}
      </div>
    `;
  }).join("");
}

function renderModules() {
  renderChapters();
}

function renderHero() {
  const chapter = currentChapter();
  const totals = state.course.metadata.totals;
  $("chapter-image").src = chapter.image;
  $("course-counts").textContent = `${totals.modules} subchapters · ${totals.slides.toLocaleString()} slides · ${totals.mcqs.toLocaleString()} MCQs · ${totals.flashcards.toLocaleString()} flashcards`;
  $("chapter-title").textContent = chapter.title;
  $("chapter-summary").textContent = chapter.summary;
}

function renderModuleHead() {
  const chapter = currentChapter();
  const module = currentModule();
  $("module-kicker").textContent = `Chapter ${chapter.number} · Source page ${module.pageStart}`;
  $("module-title").textContent = module.title;
  $("module-summary").textContent = module.summary;
}

function renderSlide() {
  const module = currentModule();
  const slide = module.slides[state.slideIndex] || module.slides[0];
  $("module-image").src = module.image;
  $("source-page").textContent = `PDF page ${slide.sourcePage || module.pageStart}`;
  $("slide-type").textContent = (slide.type || "learning").toUpperCase();
  $("slide-title").textContent = slide.title || "Learning Point";
  $("slide-body").textContent = slide.body || "";
  $("slide-tags").innerHTML = (slide.tags || []).slice(0, 5).map((tag) => `<span>${tag}</span>`).join("");
  $("slide-count").textContent = `${state.slideIndex + 1} / ${module.slides.length}`;
  $("slide-progress").value = ((state.slideIndex + 1) / module.slides.length) * 100;
  $("prev-slide").disabled = state.slideIndex === 0;
  $("next-slide").disabled = state.slideIndex >= module.slides.length - 1;
}

function renderFlashcard() {
  const module = currentModule();
  const card = module.flashcards[state.cardIndex] || module.flashcards[0];
  $("card-side").textContent = state.cardFlipped ? "Back" : "Front";
  $("card-front").textContent = state.cardFlipped ? card.back : card.front;
  $("card-back").textContent = state.cardFlipped ? card.front : `Card ${state.cardIndex + 1} / ${module.flashcards.length}`;
}

function quizItems(module) {
  return [...module.mcqs, ...module.trueFalse.map((item) => ({
    ...item,
    question: item.statement,
    options: ["True", "False"],
    answer: item.answer ? "True" : "False",
  }))];
}

function renderQuiz() {
  const module = currentModule();
  const items = quizItems(module);
  const item = items[state.quizIndex % items.length];
  state.quizAnswered = false;
  $("quiz-box").innerHTML = `
    <div class="question-title">${item.question}</div>
    <div class="option-grid">
      ${item.options.map((option) => `<button type="button" data-answer="${escapeHtml(option)}">${option}</button>`).join("")}
    </div>
    <div class="feedback" hidden></div>
  `;
}

function renderRevision() {
  const module = currentModule();
  $("revision-table").innerHTML = module.revisionTable.map((row) => `
    <tr>
      <td>${row.topic || ""}</td>
      <td>${row.detail || ""}</td>
      <td>${row.remember || ""}</td>
    </tr>
  `).join("");
}

function renderSearchResults(query = $("search-input").value.trim()) {
  const box = $("search-results");
  if (!query) {
    box.innerHTML = '<div class="empty">Search results will appear here.</div>';
    return;
  }
  const needle = query.toLowerCase();
  const results = [];
  state.course.chapters.forEach((chapter, chapterIndex) => {
    chapter.modules.forEach((module, moduleIndex) => {
      const hay = [
        chapter.title,
        module.title,
        module.summary,
        ...(module.keyTerms || []),
        ...module.mcqs.map((q) => `${q.question} ${q.answer} ${q.explanation}`),
        ...module.trueFalse.map((q) => `${q.statement} ${q.explanation}`),
      ].join(" ").toLowerCase();
      if (hay.includes(needle)) results.push({ chapter, chapterIndex, module, moduleIndex });
    });
  });
  box.innerHTML = results.slice(0, 80).map((result) => `
    <button class="search-card" type="button" data-chapter="${result.chapterIndex}" data-module="${result.moduleIndex}">
      <strong>${result.chapter.title}</strong>
      <span>${result.module.title}</span>
      <small>page ${result.module.pageStart} · ${result.module.mcqs.length} MCQs</small>
    </button>
  `).join("") || '<div class="empty">No matching item found.</div>';
}

function renderTestIntro() {
  $("test-box").innerHTML = '<div class="empty">Select scope and start a test.</div>';
}

function collectQuestions(scope) {
  const chapter = currentChapter();
  const module = currentModule();
  const modules = scope === "course" ? allModules() : scope === "chapter" ? chapter.modules : [module];
  return modules.flatMap((m) => m.mcqs.map((q) => ({ ...q, moduleTitle: m.title })));
}

function startTest() {
  const scope = $("test-scope").value;
  const size = Number($("test-size").value);
  const pool = shuffle(collectQuestions(scope));
  state.testQuestions = pool.slice(0, Math.min(size, pool.length)).map((q) => ({ ...q, chosen: "" }));
  renderTest();
}

function renderTest() {
  if (!state.testQuestions.length) {
    renderTestIntro();
    return;
  }
  $("test-box").innerHTML = `
    ${state.testQuestions.map((q, index) => `
      <div class="test-question">
        <div class="question-title">${index + 1}. ${q.question}</div>
        <div class="option-grid">
          ${q.options.map((option) => `
            <label>
              <input type="radio" name="test-${index}" value="${escapeHtml(option)}" ${q.chosen === option ? "checked" : ""} />
              ${option}
            </label>
          `).join("")}
        </div>
      </div>
    `).join("")}
    <div class="control-row">
      <button id="grade-test" class="primary" type="button">Grade Test</button>
    </div>
  `;
}

function gradeTest() {
  state.testQuestions.forEach((q, index) => {
    const selected = document.querySelector(`input[name="test-${index}"]:checked`);
    q.chosen = selected ? selected.value : "";
  });
  const correct = state.testQuestions.filter((q) => q.chosen === q.answer).length;
  state.stats.attempts += state.testQuestions.length;
  state.stats.correct += correct;
  save();
  renderStats();
  $("test-box").innerHTML = `
    <div class="summary-band">
      <strong>${correct} / ${state.testQuestions.length}</strong>
      <p>Score: ${Math.round((correct / state.testQuestions.length) * 100)}%</p>
    </div>
    ${state.testQuestions.map((q, index) => `
      <div class="test-question">
        <div class="question-title">${index + 1}. ${q.question}</div>
        <p><strong>Your answer:</strong> ${q.chosen || "Not answered"}</p>
        <p><strong>Correct:</strong> ${q.answer}</p>
        <p>${q.explanation || ""}</p>
      </div>
    `).join("")}
  `;
  playTone(correct / state.testQuestions.length >= 0.6 ? "correct" : "wrong");
}

function renderAll() {
  renderStats();
  renderChapters();
  renderHero();
  renderModuleHead();
  renderSlide();
  renderFlashcard();
  renderQuiz();
  renderRevision();
  renderSearchResults();
  renderTestIntro();
  renderSidebarToggle();
}

function chooseChapter(index) {
  state.chapterIndex = index;
  state.moduleIndex = 0;
  resetModulePosition();
  renderAll();
}

function chooseModule(index) {
  state.moduleIndex = index;
  resetModulePosition();
  renderAll();
}

function resetModulePosition() {
  state.slideIndex = 0;
  state.cardIndex = 0;
  state.cardFlipped = false;
  state.quizIndex = 0;
  state.testQuestions = [];
}

function markSlideLearned() {
  const module = currentModule();
  const slide = module.slides[state.slideIndex];
  state.progress[module.id] ||= { slides: [] };
  if (!state.progress[module.id].slides.includes(slide.id)) {
    state.progress[module.id].slides.push(slide.id);
    playTone("correct");
  }
  save();
  renderStats();
  renderModules();
}

function setTab(tab) {
  document.querySelectorAll(".tab").forEach((button) => button.classList.toggle("active", button.dataset.tab === tab));
  document.querySelectorAll(".view").forEach((view) => view.classList.toggle("active", view.id === `${tab}-view`));
}

function renderSidebarToggle() {
  const collapsed = $("app").classList.contains("nav-collapsed");
  $("sidebar-toggle").textContent = collapsed ? "Show Nav" : "Hide Nav";
}

function shuffle(items) {
  const copy = [...items];
  for (let i = copy.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1));
    [copy[i], copy[j]] = [copy[j], copy[i]];
  }
  return copy;
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[char]));
}

document.addEventListener("click", (event) => {
  const chapterButton = event.target.closest("[data-chapter]");
  const moduleButton = event.target.closest("[data-module]");
  const tab = event.target.closest(".tab");
  const quizOption = event.target.closest("#quiz-box [data-answer]");
  const searchCard = event.target.closest("#search-results [data-module]");

  if (searchCard) {
    state.chapterIndex = Number(searchCard.dataset.chapter);
    state.moduleIndex = Number(searchCard.dataset.module);
    resetModulePosition();
    setTab("learn");
    renderAll();
    return;
  }
  if (chapterButton && chapterButton.classList.contains("chapter-btn")) chooseChapter(Number(chapterButton.dataset.chapter));
  if (moduleButton && moduleButton.classList.contains("module-btn")) chooseModule(Number(moduleButton.dataset.module));
  if (tab) setTab(tab.dataset.tab);
  if (quizOption && !state.quizAnswered) {
    const item = quizItems(currentModule())[state.quizIndex % quizItems(currentModule()).length];
    const chosen = quizOption.dataset.answer;
    const correct = chosen === item.answer;
    state.quizAnswered = true;
    quizOption.classList.add(correct ? "correct" : "wrong");
    document.querySelectorAll("#quiz-box [data-answer]").forEach((button) => {
      if (button.dataset.answer === item.answer) button.classList.add("correct");
      button.disabled = true;
    });
    const feedback = document.querySelector("#quiz-box .feedback");
    feedback.hidden = false;
    feedback.textContent = item.explanation || (correct ? "Correct." : `Correct answer: ${item.answer}`);
    markAttempt(correct);
    playTone(correct ? "correct" : "wrong");
  }
  if (event.target.id === "grade-test") gradeTest();
});

$("prev-slide").addEventListener("click", () => {
  state.slideIndex = Math.max(0, state.slideIndex - 1);
  renderSlide();
});

$("next-slide").addEventListener("click", () => {
  state.slideIndex = Math.min(currentModule().slides.length - 1, state.slideIndex + 1);
  renderSlide();
});

$("mark-slide").addEventListener("click", markSlideLearned);

$("prev-card").addEventListener("click", () => {
  state.cardIndex = Math.max(0, state.cardIndex - 1);
  state.cardFlipped = false;
  renderFlashcard();
});

$("next-card").addEventListener("click", () => {
  state.cardIndex = Math.min(currentModule().flashcards.length - 1, state.cardIndex + 1);
  state.cardFlipped = false;
  renderFlashcard();
});

$("flip-card").addEventListener("click", () => {
  state.cardFlipped = !state.cardFlipped;
  renderFlashcard();
});

$("flashcard").addEventListener("click", () => {
  state.cardFlipped = !state.cardFlipped;
  renderFlashcard();
});

$("next-quiz").addEventListener("click", () => {
  state.quizIndex += 1;
  renderQuiz();
});

$("start-test").addEventListener("click", startTest);
$("full-test-btn").addEventListener("click", () => {
  setTab("test");
  $("test-scope").value = "course";
  startTest();
});

$("sidebar-toggle").addEventListener("click", () => {
  $("app").classList.toggle("nav-collapsed");
  renderSidebarToggle();
});

$("reset-progress-btn").addEventListener("click", () => {
  if (!confirm("Reset saved progress and accuracy?")) return;
  state.progress = {};
  state.stats = { correct: 0, attempts: 0 };
  save();
  renderAll();
});

$("search-input").addEventListener("input", () => {
  setTab("search");
  renderSearchResults();
});

fetch("data/course.json")
  .then((response) => response.json())
  .then((course) => {
    state.course = course;
    renderAll();
  })
  .catch((error) => {
    $("chapter-title").textContent = "Course data could not load";
    $("chapter-summary").textContent = String(error);
  });
