// Ігри-розвивашки. Кожна гра — <div class="play" data-game="..."> на сторінці віку.
// Нічого не зберігає й нікуди не надсилає.
(() => {
  const rnd = (n) => Math.floor(Math.random() * n);
  const pick = (a) => a[rnd(a.length)];
  const mix = (a) => {
    const r = [...a];
    for (let i = r.length - 1; i > 0; i--) { const j = rnd(i + 1); [r[i], r[j]] = [r[j], r[i]]; }
    return r;
  };
  const some = (a, n) => mix(a).slice(0, n);
  const ROUNDS = 5;

  const COLORS = [["червоний", "#e0352b"], ["синій", "#2563c9"], ["жовтий", "#ffd21f"],
    ["зелений", "#2e9b4b"], ["помаранчевий", "#f57c1f"], ["фіолетовий", "#7c4bc0"]];
  const SOUNDS = [["🐮", "корова", "му"], ["🐱", "кіт", "няв"], ["🐶", "пес", "гав"],
    ["🐸", "жаба", "ква"], ["🐑", "вівця", "беее"], ["🐷", "свинка", "хрю"],
    ["🦆", "качка", "кря"], ["🐝", "бджілка", "жжж"]];
  const THINGS = [["🐘", "слона"], ["🍎", "яблуко"], ["⚽", "мʼяч"], ["🌻", "квітку"], ["🚗", "машинку"], ["🐻", "ведмедика"]];
  const SHAPES = [["круг", "круг", '<circle cx="50" cy="50" r="42"/>'],
    ["квадрат", "квадрат", '<rect x="12" y="12" width="76" height="76"/>'],
    ["трикутник", "трикутник", '<path d="M50 8 94 88H6Z"/>'],
    ["зірку", "зірка", '<path d="m50 6 12 28 31 3-23 21 7 31-27-16-27 16 7-31L7 37l31-3Z"/>'],
    ["серце", "серце", '<path d="M50 90C-14 48 14-4 50 26 86-4 114 48 50 90Z"/>']];
  const GROUPS = [
    [["🐶", "пес"], ["🐱", "кіт"], ["🐰", "кролик"], ["🐻", "ведмідь"], ["🦊", "лисиця"]],
    [["🍎", "яблуко"], ["🍌", "банан"], ["🍐", "груша"], ["🍇", "виноград"], ["🍓", "полуниця"]],
    [["🚗", "машина"], ["🚌", "автобус"], ["🚲", "велосипед"], ["🚂", "потяг"], ["✈️", "літак"]],
    [["👕", "футболка"], ["👖", "штани"], ["🧦", "шкарпетки"], ["🧢", "кепка"], ["🧤", "рукавички"]]];
  const WORDS = [["🐱", "кіт"], ["🦁", "лев"], ["🐟", "риба"], ["🐸", "жаба"], ["🐻", "ведмідь"],
    ["🍌", "банан"], ["🏠", "дім"], ["☀️", "сонце"], ["🍎", "яблуко"], ["🚗", "машина"], ["🐧", "пінгвін"], ["🌳", "дерево"]];
  const PAIRS = ["🐱", "🐶", "🦊", "🐸", "🐼", "🦁", "🐙", "🦋"];

  const swatch = (c) => `<span class="swatch" style="background:${c}"></span>`;
  const shape = (s, c) => `<svg viewBox="0 0 100 100" fill="${c}" aria-hidden="true">${s}</svg>`;
  const emoji = (x, cls = "") => `<span class="emo ${cls}">${x}</span>`;
  const numbers = (right, max) => mix([right, ...some([...Array(max)].map((_, i) => i + 1).filter((n) => n !== right), 2)]);
  const num = (n, right) => ({ html: `<span class="big">${n}</span>`, label: String(n), ok: n === right });

  // Кожна гра повертає одне запитання: ask — текст, show — картинка, options — відповіді.
  const GAMES = {
    color() {
      const set = some(COLORS, 3), t = pick(set);
      return { ask: `Знайди ${t[0]} кружечок`, options: set.map((c) => ({ html: swatch(c[1]), label: c[0], ok: c === t })) };
    },
    sound() {
      const set = some(SOUNDS, 3), t = pick(set);
      return { ask: `Хто каже «${t[2]}»?`, options: set.map((a) => ({ html: emoji(a[0]), label: a[1], ok: a === t })) };
    },
    size() {
      const t = pick(THINGS), big = Math.random() < 0.5;
      return { ask: `Торкнися: де ${big ? "великий" : "маленький"} малюнок? Знайди ${t[1]}`,
        options: mix([true, false]).map((b) => ({ html: emoji(t[0], b ? "xl" : "xs"), label: b ? "великий" : "маленький", ok: b === big })) };
    },
    shape() {
      const set = some(SHAPES, 3), t = pick(set), c = pick(COLORS)[1];
      return { ask: `Знайди ${t[0]}`, options: set.map((s) => ({ html: shape(s[2], c), label: s[1], ok: s === t })) };
    },
    count5() { return counting(5); },
    count10() { return counting(10); },
    odd() {
      const [a, b] = some(GROUPS, 2), odd = pick(b);
      return { ask: "Що тут зайве?", options: mix([...some(a, 3), odd]).map((x) => ({ html: emoji(x[0]), label: x[1], ok: x === odd })) };
    },
    pattern() {
      const [a, b, c] = some(["🔴", "🔵", "🟡", "🟢", "⭐", "🍎"], 3);
      const unit = pick([[a, b], [a, a, b], [a, b, c]]);
      const row = [...Array(7)].map((_, i) => unit[i % unit.length]);
      const right = unit[7 % unit.length];
      return { ask: "Що буде далі?", show: `<span class="row">${row.join(" ")} <b>?</b></span>`,
        options: [a, b, c].map((x) => ({ html: emoji(x), label: x, ok: x === right })) };
    },
    letter() {
      const t = pick(WORDS), first = t[1][0].toUpperCase();
      const others = some([...new Set(WORDS.map((w) => w[1][0].toUpperCase()))].filter((l) => l !== first), 2);
      return { ask: `З якої літери починається слово «${t[1]}»?`,
        show: `${emoji(t[0], "xl")}<span class="word">_${t[1].slice(1)}</span>`,
        options: mix([first, ...others]).map((l) => ({ html: `<span class="big">${l}</span>`, label: l, ok: l === first })) };
    },
    sum() {
      const a = 1 + rnd(5), b = 1 + rnd(5), f = pick(["🍎", "🍓", "⭐", "🐟"]);
      return { ask: `Скільки буде ${a} плюс ${b}?`,
        show: `<span class="row">${f.repeat(a)} <b>+</b> ${f.repeat(b)}</span><span class="word">${a} + ${b} = ?</span>`,
        options: numbers(a + b, 10).map((n) => num(n, a + b)) };
    }
  };
  function counting(max) {
    const n = 1 + rnd(max), f = pick(["🐞", "🌸", "🍪", "🎈", "🐥"]);
    return { ask: "Скільки тут? Порахуй", show: `<span class="row count">${Array(n).fill(f).join(" ")}</span>`,
      options: numbers(n, max).map((x) => num(x, n)) };
  }

  // Озвучення, якщо в пристрої є український голос.
  const synth = window.speechSynthesis;
  const voice = () => synth && synth.getVoices().find((v) => v.lang.toLowerCase().startsWith("uk"));
  const say = (text) => {
    const v = voice();
    if (!v) return;
    synth.cancel();
    const u = new SpeechSynthesisUtterance(text);
    u.voice = v; u.lang = v.lang; u.rate = 0.9;
    synth.speak(u);
  };

  function done(box, again) {
    const stage = box.querySelector(".play-stage");
    stage.innerHTML = '<p class="play-ask">Молодець! Усе вийшло 🌟</p><button type="button" class="btn-primary">Ще раз</button>';
    stage.querySelector("button").onclick = again;
    say("Молодець! Усе вийшло");
  }

  function quiz(box, make, aloud) {
    const stage = box.querySelector(".play-stage");
    let round = 0, last = "";
    const next = (speak) => {
      if (round === ROUNDS) return done(box, () => { round = 0; next(true); });
      let q, key;
      do { q = make(); key = q.ask + (q.show || "") + q.options.map((o) => o.label).sort(); } while (key === last);
      last = key;
      stage.innerHTML =
        `<p class="play-ask">${q.ask} <button type="button" class="play-say" aria-label="Прочитати вголос"${voice() ? "" : " hidden"}>🔊</button></p>` +
        (q.show ? `<div class="play-show">${q.show}</div>` : "") +
        '<div class="play-options"></div>' +
        `<p class="play-note" aria-live="polite">${round + 1} з ${ROUNDS}</p>`;
      stage.querySelector(".play-say").onclick = () => say(q.ask);
      const wrap = stage.querySelector(".play-options");
      let solved = false;
      q.options.forEach((o) => {
        const b = document.createElement("button");
        b.type = "button"; b.className = "play-option";
        b.setAttribute("aria-label", o.label); b.innerHTML = o.html;
        b.onclick = () => {
          if (solved) return;
          if (o.ok) {
            solved = true; b.classList.add("is-right");
            stage.querySelector(".play-note").textContent = "Правильно!";
            say("Правильно!");
            round++; setTimeout(() => next(true), 1100);
          } else {
            b.classList.add("is-wrong"); b.disabled = true;
            stage.querySelector(".play-note").textContent = "Спробуй ще раз";
            say("Спробуй ще раз");
          }
        };
        wrap.appendChild(b);
      });
      if (speak && aloud) say(q.ask);
    };
    next(false);
  }

  function memory(box, pairs) {
    const stage = box.querySelector(".play-stage");
    const cards = mix(some(PAIRS, pairs).flatMap((x) => [x, x]));
    let open = [], found = 0, lock = false;
    stage.innerHTML = '<p class="play-ask">Знайди однакові пари</p><div class="play-memory"></div><p class="play-note" aria-live="polite"></p>';
    const grid = stage.querySelector(".play-memory");
    grid.style.setProperty("--cols", pairs > 3 ? 4 : 3);
    cards.forEach((x, i) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = "play-option";
      const hide = () => { b.textContent = "❔"; b.setAttribute("aria-label", `Закрита картка ${i + 1}`); };
      hide();
      b.onclick = () => {
        if (lock || open.some((o) => o.b === b) || b.classList.contains("is-right")) return;
        b.textContent = x; b.setAttribute("aria-label", x);
        open.push({ b, x, hide });
        if (open.length < 2) return;
        const [p, q] = open;
        if (p.x === q.x) {
          p.b.classList.add("is-right"); q.b.classList.add("is-right"); open = [];
          if (++found === pairs) setTimeout(() => done(box, () => memory(box, pairs)), 800);
        } else {
          lock = true;
          setTimeout(() => { p.hide(); q.hide(); open = []; lock = false; }, 900);
        }
      };
      grid.appendChild(b);
    });
  }

  document.querySelectorAll(".play").forEach((box) => {
    const id = box.dataset.game;
    if (id.startsWith("memory")) memory(box, Number(id.slice(6)));
    else quiz(box, GAMES[id], box.dataset.aloud === "1");
  });
  if (synth) synth.onvoiceschanged = () => {
    if (voice()) document.querySelectorAll(".play-say").forEach((b) => (b.hidden = false));
  };
})();
