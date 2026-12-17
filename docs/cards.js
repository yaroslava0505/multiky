(() => {
  "use strict";
  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const SETS = Object.fromEntries(CARD_SETS.map((s) => [s.slug, s]));
  const ROOT = "../";

  const viewer = $("cards-viewer");
  const cardBox = $("cv-card");
  const prevBtn = $("cv-prev");
  const nextBtn = $("cv-next");
  const sayBtn = $("cv-say");
  let set = null;
  let i = 0;
  let audio = null;
  let lastFocus = null;

  const art = (c, cls) => c.image
    ? `<img class="${cls}" src="${esc(ROOT + c.image)}" alt="">`
    : `<span class="${cls}" aria-hidden="true">${esc(c.emoji)}</span>`;

  // українського голосу в браузері може не бути — тоді кнопку ховаємо,
  // щоб слово не прочитало англійське озвучення
  const ukVoice = () => ("speechSynthesis" in window)
    ? speechSynthesis.getVoices().find((v) => /^uk/i.test(v.lang)) : null;

  const stopSound = () => {
    if (audio) { audio.pause(); audio = null; }
    if ("speechSynthesis" in window) speechSynthesis.cancel();
  };

  const updateSay = () => {
    const c = set && set.cards[i];
    sayBtn.hidden = !(c && (c.audio || ukVoice()));
  };

  const speak = () => {
    const c = set.cards[i];
    stopSound();
    if (c.audio) {
      audio = new Audio(ROOT + c.audio);
      audio.play().catch(() => {});
      return;
    }
    const voice = ukVoice();
    if (!voice) return;
    const u = new SpeechSynthesisUtterance(c.word);
    u.lang = "uk-UA";
    u.voice = voice;
    u.rate = 0.85;
    speechSynthesis.speak(u);
  };

  const show = () => {
    const c = set.cards[i];
    const last = i === set.cards.length - 1;
    stopSound();
    cardBox.innerHTML =
      art(c, "cv-art") +
      `<figcaption class="cv-word">${esc(c.word)}</figcaption>` +
      (c.hint ? `<p class="cv-hint"><b>Для батьків.</b> ${esc(c.hint)}</p>` : "");
    $("cv-count").textContent = `${i + 1} з ${set.cards.length}`;
    prevBtn.disabled = i === 0;
    nextBtn.textContent = last ? "Спочатку ↺" : "Далі →";
    updateSay();
  };

  const go = (step) => {
    const n = set.cards.length;
    if (step < 0 && i === 0) return;
    i = step > 0 && i === n - 1 ? 0 : i + step;
    show();
  };

  const open = (slug) => {
    set = SETS[slug];
    if (!set) return;
    i = 0;
    lastFocus = document.activeElement;
    $("cv-title").textContent = set.title;
    show();
    if (typeof viewer.showModal === "function") viewer.showModal();
    else viewer.setAttribute("open", "");
    nextBtn.focus();
  };

  const close = () => {
    stopSound();
    if (typeof viewer.close === "function") viewer.close();
    else viewer.removeAttribute("open");
  };

  const printSet = (slug) => {
    const s = SETS[slug];
    if (!s) return;
    $("print-area").innerHTML =
      `<h1>${esc(s.title)}</h1>` +
      `<div class="print-grid">` +
      s.cards.map((c) =>
        `<div class="print-card">${art(c, "print-art")}` +
        `<span class="print-word">${esc(c.word)}</span></div>`).join("") +
      `</div><p class="print-foot">multyky.com.ua/kartky/</p>`;
    document.body.classList.add("printing");
    // картинкам потрібна мить, щоб завантажитися, інакше на папері будуть порожні рамки
    setTimeout(() => window.print(), 150);
  };

  window.addEventListener("afterprint", () => {
    document.body.classList.remove("printing");
    $("print-area").innerHTML = "";
  });

  document.addEventListener("click", (ev) => {
    const o = ev.target.closest("[data-set-open]");
    if (o) { open(o.dataset.setOpen); return; }
    const p = ev.target.closest("[data-set-print]");
    if (p) printSet(p.dataset.setPrint);
  });

  prevBtn.addEventListener("click", () => go(-1));
  nextBtn.addEventListener("click", () => go(1));
  sayBtn.addEventListener("click", speak);
  cardBox.addEventListener("click", () => { if (!sayBtn.hidden) speak(); });
  $("cv-close").addEventListener("click", close);
  viewer.addEventListener("close", () => {
    stopSound();
    if (lastFocus) lastFocus.focus();
  });

  viewer.addEventListener("keydown", (ev) => {
    if (ev.key === "ArrowRight") { ev.preventDefault(); go(1); }
    else if (ev.key === "ArrowLeft") { ev.preventDefault(); go(-1); }
  });

  let startX = null;
  let startY = null;
  const stage = $("cv-stage");
  stage.addEventListener("touchstart", (ev) => {
    startX = ev.touches[0].clientX;
    startY = ev.touches[0].clientY;
  }, { passive: true });
  stage.addEventListener("touchend", (ev) => {
    if (startX === null) return;
    const dx = ev.changedTouches[0].clientX - startX;
    const dy = ev.changedTouches[0].clientY - startY;
    startX = null;
    if (Math.abs(dx) > 50 && Math.abs(dx) > Math.abs(dy)) go(dx < 0 ? 1 : -1);
  });

  if ("speechSynthesis" in window) {
    speechSynthesis.addEventListener("voiceschanged", updateSay);
  }

  const fromHash = location.hash.slice(1);
  if (SETS[fromHash]) open(fromHash);
})();
