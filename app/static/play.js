(function () {
  const root = document.getElementById("play-root");
  const scoreEl = document.getElementById("play-score");
  const restartBtn = document.getElementById("play-restart");
  const template = root.dataset.template;
  const payload = JSON.parse(document.getElementById("game-data").textContent || "{}");

  function shuffle(arr) {
    const a = arr.slice();
    for (let i = a.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  }

  function showScore(text) {
    scoreEl.hidden = false;
    scoreEl.textContent = text;
    restartBtn.hidden = false;
  }

  function playQuiz() {
    const items = payload.items || [];
    let index = 0;
    let correct = 0;

    function render() {
      scoreEl.hidden = true;
      restartBtn.hidden = true;
      if (index >= items.length) {
        root.innerHTML = "<p>Готово.</p>";
        showScore(`Результат: ${correct} из ${items.length}`);
        return;
      }
      const item = items[index];
      const options = shuffle(item.options || []);
      root.innerHTML = `
        <p class="meta">Вопрос ${index + 1} / ${items.length}</p>
        <h2>${escapeHtml(item.question)}</h2>
        <div class="options"></div>
        <p class="feedback meta" hidden></p>
        <button type="button" class="next" hidden>Дальше</button>
      `;
      const box = root.querySelector(".options");
      const feedback = root.querySelector(".feedback");
      const next = root.querySelector(".next");
      options.forEach((opt) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "option";
        btn.textContent = opt.text;
        btn.addEventListener("click", () => {
          box.querySelectorAll("button").forEach((b) => (b.disabled = true));
          if (opt.is_correct) {
            btn.classList.add("good");
            correct += 1;
            feedback.textContent = item.explanation || "Верно";
          } else {
            btn.classList.add("bad");
            const right = (item.options || []).find((o) => o.is_correct);
            feedback.textContent = right
              ? `Неверно. Правильный ответ: ${right.text}`
              : "Неверно";
          }
          feedback.hidden = false;
          next.hidden = false;
        });
        box.appendChild(btn);
      });
      next.addEventListener("click", () => {
        index += 1;
        render();
      });
    }
    render();
  }

  function playMatching() {
    const pairs = payload.pairs || [];
    const terms = shuffle(pairs.map((p, i) => ({ i, text: p.term })));
    const defs = shuffle(pairs.map((p, i) => ({ i, text: p.definition })));
    let selectedTerm = null;
    let matched = 0;

    root.innerHTML = `
      <p class="meta">Соедините термин с определением</p>
      <div class="match-grid">
        <div class="match-col terms"></div>
        <div class="match-col defs"></div>
      </div>
    `;
    const termCol = root.querySelector(".terms");
    const defCol = root.querySelector(".defs");

    function paint() {
      termCol.querySelectorAll("button").forEach((b) => {
        b.classList.toggle("selected", selectedTerm === Number(b.dataset.i));
      });
    }

    terms.forEach((t) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "option";
      btn.textContent = t.text;
      btn.dataset.i = String(t.i);
      btn.addEventListener("click", () => {
        if (btn.disabled) return;
        selectedTerm = t.i;
        paint();
      });
      termCol.appendChild(btn);
    });

    defs.forEach((d) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "option";
      btn.textContent = d.text;
      btn.dataset.i = String(d.i);
      btn.addEventListener("click", () => {
        if (btn.disabled || selectedTerm === null) return;
        const termBtn = termCol.querySelector(`button[data-i="${selectedTerm}"]`);
        if (selectedTerm === d.i) {
          btn.disabled = true;
          termBtn.disabled = true;
          btn.classList.add("good");
          termBtn.classList.add("good");
          matched += 1;
          selectedTerm = null;
          paint();
          if (matched >= pairs.length) {
            showScore(`Все пары собраны: ${matched} из ${pairs.length}`);
          }
        } else {
          btn.classList.add("bad");
          setTimeout(() => btn.classList.remove("bad"), 450);
          selectedTerm = null;
          paint();
        }
      });
      defCol.appendChild(btn);
    });
  }

  function playFlashcards() {
    const cards = shuffle(payload.cards || []);
    let index = 0;
    let known = 0;

    function render() {
      scoreEl.hidden = true;
      restartBtn.hidden = true;
      if (index >= cards.length) {
        root.innerHTML = "<p>Колода пройдена.</p>";
        showScore(`Отмечено «знаю»: ${known} из ${cards.length}`);
        return;
      }
      const card = cards[index];
      root.innerHTML = `
        <p class="meta">Карточка ${index + 1} / ${cards.length}</p>
        <button type="button" class="flashcard" aria-label="Перевернуть">
          <span class="flash-front">${escapeHtml(card.front)}</span>
          <span class="flash-back" hidden>${escapeHtml(card.back)}</span>
        </button>
        <div class="flash-actions">
          <button type="button" class="ghost again">Ещё раз</button>
          <button type="button" class="know">Знаю</button>
        </div>
      `;
      const flash = root.querySelector(".flashcard");
      const front = root.querySelector(".flash-front");
      const back = root.querySelector(".flash-back");
      flash.addEventListener("click", () => {
        const showBack = back.hidden;
        front.hidden = showBack;
        back.hidden = !showBack;
      });
      root.querySelector(".again").addEventListener("click", () => {
        index += 1;
        render();
      });
      root.querySelector(".know").addEventListener("click", () => {
        known += 1;
        index += 1;
        render();
      });
    }
    render();
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function start() {
    root.innerHTML = "";
    scoreEl.hidden = true;
    restartBtn.hidden = true;
    if (template === "quiz") playQuiz();
    else if (template === "matching") playMatching();
    else if (template === "flashcards") playFlashcards();
    else root.innerHTML = "<p>Неизвестный шаблон игры.</p>";
  }

  restartBtn.addEventListener("click", start);
  start();
})();
