/* Каталог мультфільмів — пошук, фільтри, обране, модальне вікно.
   Чистий Vanilla JS (ES6+), без залежностей. Дані — у data.js. */
(() => {
  "use strict";

  const META = window.CATALOG_META;
  const MOVIES = window.MOVIES;
  const THEME = Object.fromEntries(META.themes.map((t) => [t.k, t]));
  const FMT = Object.fromEntries(META.formats.map((f) => [f.k, f.label]));
  const FEATURED = ["bluey", "pisnya-morya", "dumkamy-navyvorit"];
  const order = (m) => FEATURED.includes(m.id) ? FEATURED.indexOf(m.id) : FEATURED.length;
  // версію ресурсів підставляє build.py — щоб браузер не показував стару картинку
  const V = window.ASSET_V ? `?v=${window.ASSET_V}` : "";
  const isRemote = (src) => /^https?:/.test(src);
  // свій малюнок, зовнішня адреса або кадр із фільму
  const hasArt = (m) => isRemote(m.poster) || HAS_POSTER.has(m.id) || !!STILL[m.id];
  // мова звуку вбудованого відео: підпис поруч із кнопкою «Дивитися тут»
  const LANG_TAG = { uk: " · укр", en: " · англ.", none: " · без слів" };
  const langTag = (m) => LANG_TAG[m.videoLang] ?? "";
  const posterSrc = (m) =>
    isRemote(m.poster) ? m.poster : HAS_POSTER.has(m.id) ? m.poster + V : STILL[m.id];
  const FAV_KEY = "multiky:favorites";
  // які картинки реально лежать у art/ — список підставляє build.py
  const HAS_POSTER = new Set(window.POSTERS || []);
  // якщо свого малюнка немає — беремо перший кадр із фільму
  const STILL = window.STILLS || {};

  /* ---------- стан ---------- */
  const state = {
    q: "",
    tab: "all",
    age: new Set(),
    cat: new Set(),
    fmt: new Set(),
    theme: new Set(),
    service: new Set(),
    onlyUa: false,
    onlyEn: false,
  };

  /* ---------- обране ---------- */
  const readFavs = () => {
    try {
      const raw = JSON.parse(localStorage.getItem(FAV_KEY));
      return new Set(Array.isArray(raw) ? raw.filter((x) => typeof x === "string") : []);
    } catch {
      return new Set();
    }
  };
  const favs = readFavs();
  const saveFavs = () => {
    try {
      localStorage.setItem(FAV_KEY, JSON.stringify([...favs]));
    } catch {
      /* приватний режим — обране живе лише до перезавантаження */
    }
  };

  /* ---------- дрібні помічники ---------- */
  const $ = (id) => document.getElementById(id);
  const esc = (s) =>
    String(s).replace(/[&<>"']/g, (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const norm = (s) => String(s).toLowerCase().replace(/ʼ|'|’/g, "'");
  const plural = (n, one, few, many) => {
    const a = n % 10, b = n % 100;
    if (a === 1 && b !== 11) return one;
    if (a >= 2 && a <= 4 && (b < 12 || b > 14)) return few;
    return many;
  };
  const anyFilter = () =>
    state.q || state.age.size || state.cat.size || state.fmt.size ||
    state.theme.size || state.service.size || state.onlyUa || state.onlyEn;

  /* ---------- фільтрація ---------- */
  const matchAge = (m) =>
    !state.age.size ||
    [...state.age].some((g) => (g === "Для всієї родини" ? m.family : m.age === g));

  const matchSearch = (m) => {
    if (!state.q) return true;
    const q = norm(state.q);
    return [m.title, m.originalTitle, m.description, m.value, m.country,
            ...m.categories, ...m.themes.map((k) => THEME[k].label)]
      .some((v) => norm(v).includes(q));
  };

  const filtered = () =>
    MOVIES.filter((m) => {
      if (state.tab === "fav" && !favs.has(m.id)) return false;
      if (state.tab === "play") {
        if (!m.youtubeId) return false;
        if (state.onlyUa && m.videoLang !== "uk") return false;
      }
      if (!matchAge(m)) return false;
      // англомовні не показуємо, доки не ввімкнуть окрему кнопку
      if (state.onlyEn ? m.uaAudio !== "no" : m.uaAudio === "no") return false;
      if (state.onlyUa && m.uaAudio !== "yes") return false;
      if (state.service.size && !state.service.has(META.services[m.service].g)) return false;
      // у межах однієї групи — АБО, між групами — І
      if (state.cat.size && !m.categories.some((c) => state.cat.has(c))) return false;
      if (state.fmt.size && !state.fmt.has(m.format)) return false;
      if (state.theme.size && !m.themes.some((k) => state.theme.has(k))) return false;
      return matchSearch(m);
    }).sort((a, b) => order(a) - order(b) || a.ageMin - b.ageMin || a.title.localeCompare(b.title, "uk"));

  /* ---------- побудова фільтрів ---------- */
  const chip = (label, set, value, box) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "chip";
    b.textContent = label;
    b.setAttribute("aria-pressed", "false");
    b.addEventListener("click", () => {
      set.has(value) ? set.delete(value) : set.add(value);
      render();
    });
    box.appendChild(b);
    filterButtons.push({ button: b, set, value, label });
    return b;
  };

  const filterButtons = [];
  const quickFilters = [
    { id: "f-age", set: state.age, empty: "Усі вікові групи" },
    { id: "f-fmt", set: state.fmt, empty: "Усі формати" },
    { id: "f-service", set: state.service, empty: "Усі сервіси" },
    { id: "f-cat", set: state.cat, empty: "Усі категорії" },
  ];
  META.ageGroups.forEach((g) => chip(g, state.age, g, $("f-age")));
  META.categories.forEach((c) => chip(c, state.cat, c, $("f-cat")));
  META.formats.forEach((f) => chip(f.label, state.fmt, f.k, $("f-fmt")));
  const serviceGroups = {
    ua: "sweet.tv / Megogo", nf: "Netflix", atv: "Apple TV",
    free: "YouTube", rent: "Прокат",
  };
  Object.entries(serviceGroups).forEach(([key, label]) =>
    chip(label, state.service, key, $("f-service")));
  chip("Короткі серії", state.fmt, "short", $("program-formats"));
  chip("Повнометражні фільми", state.fmt, "full", $("program-formats"));

  // порядок, у якому показуємо обрані фільтри під панеллю
  const GROUPS = [
    ["age", state.age], ["cat", state.cat],
    ["fmt", state.fmt], ["service", state.service],
  ];

  const onlyUa = $("only-ua");
  const onlyEn = $("only-en");
  onlyUa.addEventListener("click", () => {
    state.onlyUa = !state.onlyUa;
    if (state.onlyUa) state.onlyEn = false;   // взаємно виключні
    render();
  });
  onlyEn.addEventListener("click", () => {
    state.onlyEn = !state.onlyEn;
    if (state.onlyEn) state.onlyUa = false;
    render();
  });

  META.themes.forEach((theme) => {
    const label = theme.short || theme.label;
    const n = MOVIES.filter((m) => m.themes.includes(theme.k)).length;
    const tile = document.createElement("a");
    tile.className = "theme-btn theme-tile";
    tile.href = `temy/${theme.slug}/`;
    tile.style.setProperty("--c", `var(--t-${theme.k})`);

    const name = document.createElement("span");
    name.className = "theme-tile-name";
    name.textContent = label;
    const count = document.createElement("span");
    count.className = "theme-tile-count";
    count.textContent = n;
    tile.append(name, count);

    if (HAS_POSTER.has(theme.k)) {
      const art = document.createElement("img");
      art.src = `art/${theme.k}.webp${V}`;
      art.alt = "";
      art.width = 360;
      art.height = 152;
      const frame = document.createElement("span");
      frame.className = "theme-tile-art";
      frame.setAttribute("aria-hidden", "true");
      frame.append(art);
      tile.prepend(frame);
    }
    $("f-theme").append(tile);
  });

  /* ---------- картка ---------- */
  const posterHTML = (m, cls, priority = false) =>
    `<div class="poster ${cls}" style="--c:var(--t-${m.themes[0]})" ` +
    `data-letter="${esc(m.title.trim())}">` +
    (hasArt(m)
      ? `<img src="${esc(posterSrc(m))}" alt="" ` +
        `${priority ? 'fetchpriority="high"' : 'loading="lazy"'} onerror="posterFail(this)">`
      : "") +
    `</div>`;

  const cardHTML = (m, index) => {
    return (
      `<article class="card" style="--c:var(--t-${m.themes[0]})">` +
      posterHTML(m, "poster-card", index < 3) +
      `<div class="poster-badges"><span>${m.ageMin}+</span>` +
      // при фільтрі «тільки українською» не пропонуємо дивитися тут англійською
      (!m.youtubeId || (state.onlyUa && m.videoLang !== "uk")
        ? `<span class="badge-where">${esc(META.services[m.service].short || META.services[m.service].n)}` +
          `${m.uaAudio === "yes" ? ' <b class="badge-ua">укр</b>' : ""}</span>`
        : "") +
      (m.youtubeId && !(state.onlyUa && m.videoLang !== "uk") ? `<span class="badge-play"><svg viewBox="0 0 24 24" width="13" height="13" aria-hidden="true"><path d="M8 5v14l11-7z" fill="currentColor"/></svg>Дивитися тут${esc(langTag(m))}</span>` : "") + `<span><svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>${esc(m.duration)}</span></div>` +
      `<button type="button" class="fav" data-fav="${esc(m.id)}" ` +
      `aria-pressed="${favs.has(m.id)}" ` +
      `aria-label="${favs.has(m.id) ? "Прибрати з обраного" : "Зберегти в обране"}">` +
      `<svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">` +
      `<path d="M12 20.3 4.3 12.6a4.6 4.6 0 0 1 0-6.5 4.6 4.6 0 0 1 6.5 0l1.2 1.2 1.2-1.2a4.6 4.6 0 1 1 6.5 6.5z"/>` +
      `</svg></button>` +
      `<div class="card-body">` +
      `<h3 class="card-title">${esc(m.title)}</h3>` +
      `<button type="button" class="card-open" data-open="${esc(m.id)}" ` +
      `aria-label="Детальніше про «${esc(m.title)}»">Детальніше <span aria-hidden="true">→</span></button>` +
      `</div></article>`
    );
  };

  /* ---------- поведінка випадайок ---------- */
  const dropdowns = [...document.querySelectorAll(".quick-filter")];
  dropdowns.forEach((d) =>
    d.addEventListener("toggle", () => {
      if (d.open) dropdowns.forEach((other) => { if (other !== d) other.open = false; });
    }));
  document.addEventListener("click", (ev) => {
    if (!ev.target.closest(".quick-filter")) dropdowns.forEach((d) => { d.open = false; });
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key !== "Escape") return;
    const opened = dropdowns.filter((d) => d.open);
    if (!opened.length) return;
    opened.forEach((d) => { d.open = false; });
    if (!modal.open) opened[0].querySelector("summary").focus();
  });

  /* ---------- рядок «обрано зараз» ---------- */
  const activeBox = $("active-filters");

  const renderActive = () => {
    const chips = [];
    if (state.q) chips.push({ label: `Пошук: «${state.q}»`, clear: () => {
      state.q = ""; $("q").value = "";
    }});
    if (state.onlyUa) chips.push({ label: "Тільки українською",
      clear: () => { state.onlyUa = false; } });
    if (state.onlyEn) chips.push({ label: "Англійською",
      clear: () => { state.onlyEn = false; } });
    GROUPS.forEach(([, set]) => {
      set.forEach((value) => {
        const entry = filterButtons.find((x) => x.set === set && x.value === value);
        chips.push({ label: entry ? entry.label : value, clear: () => set.delete(value) });
      });
    });
    activeBox.hidden = !chips.length;
    activeBox.replaceChildren();
    chips.forEach(({ label, clear }) => {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "active-chip";
      b.innerHTML = `<span></span><span class="x" aria-hidden="true">×</span>`;
      b.firstChild.textContent = label;
      b.setAttribute("aria-label", `Прибрати фільтр: ${label}`);
      b.addEventListener("click", () => { clear(); render(); });
      activeBox.appendChild(b);
    });
  };

  /* ---------- модальне вікно ---------- */
  const modal = $("modal");
  const modalBody = $("modal-body");
  let lastFocus = null;

  const openModal = (id) => {
    const m = MOVIES.find((x) => x.id === id);
    if (!m) return;
    lastFocus = document.activeElement;
    const player = m.youtubeId
      ? `<div class="player" data-yt="${esc(m.youtubeId)}">` +
        `<img src="${esc(posterSrc(m))}" alt="" loading="lazy">` +
        `<button type="button" class="player-play" aria-label="Увімкнути відео: ${esc(m.title)}">` +
        `<svg viewBox="0 0 68 48" width="68" height="48" aria-hidden="true">` +
        `<path d="M66.5 7.7a8.6 8.6 0 0 0-6-6C55 .2 34 .2 34 .2s-21 0-26.5 1.5a8.6 8.6 0 0 0-6 6A90 90 0 0 0 0 24a90 90 0 0 0 1.5 16.3 8.6 8.6 0 0 0 6 6C13 48 34 48 34 48s21 0 26.5-1.7a8.6 8.6 0 0 0 6-6A90 90 0 0 0 68 24a90 90 0 0 0-1.5-16.3z" fill="#e8402a"/>` +
        `<path d="M27 34V14l18 10z" fill="#fff"/></svg></button>` +
        `<span class="player-note">Відео з YouTube · ${esc(m.videoLabel || m.duration)}` +
        `${esc(langTag(m)).replace(" · ", " · мова: ")}</span></div>`
      : posterHTML(m, "poster-modal");

    modalBody.innerHTML =
      player +
      `<div class="modal-main">` +
      `<p class="modal-eyebrow">${esc(m.age)} · ${esc(FMT[m.format])}</p>` +
      `<h2 id="modal-title">${esc(m.title)}</h2>` +
      (m.originalTitle !== m.title ? `<p class="orig">${esc(m.originalTitle)}</p>` : "") +
      `<p class="modal-meta">${m.year} · ${esc(m.country)} · ${esc(m.duration)}</p>` +
      `<p class="modal-desc">${esc(m.description)}</p>` +
      (m.story ? `<p class="modal-story">${esc(m.story)}</p>` : "") +
      `<section class="modal-value"><h3>Чим корисний мультфільм</h3><p>${esc(m.value)}</p></section>` +
      `<section class="modal-ask"><h3>Питання після перегляду</h3><p>${esc(m.question)}</p></section>` +
      `<div class="pills">` +
      m.categories.map((c) => `<span class="pill">${esc(c)}</span>`).join("") +
      m.themes.map((k) => `<a class="pill pill-theme" style="--tc:var(--t-${k})" ` +
        `href="temy/${THEME[k].slug}/">${esc(THEME[k].label)}</a>`).join("") +
      `</div>` +
      `<div class="modal-actions">` +
      m.watchLinks.map((l) =>
        `<a class="btn-primary" href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">` +
        `Дивитися на ${esc(l.name)}</a>`).join("") +
      `<button type="button" class="btn-ghost" data-fav="${esc(m.id)}" aria-pressed="${favs.has(m.id)}">` +
      `${favs.has(m.id) ? "✓ В обраному" : "♡ Зберегти"}</button>` +
      `<a class="btn-ghost" href="mult/${esc(m.id)}/">Повна сторінка</a>` +
      `</div>` +
      `<p class="modal-note">Посилання ведуть на пошук за назвою — каталоги сервісів ` +
      `змінюються щомісяця.</p>` +
      (m.ageMin <= 5
        ? `<a class="game-hint" href="ihry/">Подивилися мультик? Потренуйте літери й мовлення у грі «Фоксі» <span aria-hidden="true">→</span></a>`
        : `<a class="game-hint" href="ihry/">Подивилися мультик? Потренуйте увагу й памʼять у грі «Нейрончик» <span aria-hidden="true">→</span></a>`) +
      `</div>`;
    if (typeof modal.showModal === "function") modal.showModal();
    else modal.setAttribute("open", "");
    $("modal-close").focus();
  };

  const closeModal = () => {
    const frame = modalBody.querySelector(".player iframe");
    if (frame) frame.remove();          // інакше звук грає й після закриття
    if (typeof modal.close === "function") modal.close();
    else modal.removeAttribute("open");
    if (lastFocus) lastFocus.focus();
  };

  // плеєр вмикаємо лише після кліку — доти YouTube нічого не завантажує
  modalBody.addEventListener("click", (ev) => {
    const box = ev.target.closest(".player");
    if (!box || box.querySelector("iframe")) return;
    const frame = document.createElement("iframe");
    // hl — мова інтерфейсу плеєра, cc_lang_pref — мова субтитрів.
    // Звукову доріжку параметрами задати не можна: її обирає сам глядач.
    frame.src = `https://www.youtube-nocookie.com/embed/${box.dataset.yt}` +
      `?autoplay=1&rel=0&modestbranding=1&hl=uk&cc_lang_pref=uk&cc_load_policy=1`;
    frame.title = "Відеоплеєр YouTube";
    frame.allow = "accelerometer; autoplay; encrypted-media; picture-in-picture; fullscreen";
    frame.allowFullscreen = true;
    frame.loading = "lazy";
    box.replaceChildren(frame);
  });

  $("modal-close").addEventListener("click", closeModal);
  modal.addEventListener("click", (ev) => {
    if (ev.target === modal) closeModal();   // клік по тлу
  });
  modal.addEventListener("cancel", () => {   // Esc
    if (lastFocus) setTimeout(() => lastFocus.focus(), 0);
  });

  /* ---------- обране: перемикання ---------- */
  const toggleFav = (id) => {
    favs.has(id) ? favs.delete(id) : favs.add(id);
    saveFavs();
    $("fav-count").textContent = favs.size;
    render();
    if (modal.open) openModal(id);
  };

  document.addEventListener("click", (ev) => {
    const fav = ev.target.closest("[data-fav]");
    if (fav) { toggleFav(fav.dataset.fav); return; }
    const open = ev.target.closest("[data-open]");
    if (open) {
      ev.preventDefault();          // у добірці це справжнє посилання — лишаємо його для пошуковиків
      openModal(open.dataset.open);
    }
  });

  /* ---------- панель ---------- */
  $("search-form").addEventListener("submit", (event) => {
    event.preventDefault();
    $("program-title").scrollIntoView({ block: "start" });
  });
  $("q").addEventListener("input", (ev) => { state.q = ev.target.value.trim(); render(); });

  document.querySelectorAll(".tabs button").forEach((b) => {
    b.addEventListener("click", () => {
      state.tab = b.dataset.tab;
      document.querySelectorAll(".tabs button").forEach((x) =>
        x.setAttribute("aria-pressed", String(x === b)));
      render();
    });
  });

  const resetAll = () => {
    state.q = "";
    [state.age, state.cat, state.fmt, state.theme, state.service].forEach((s) => s.clear());
    state.onlyUa = false;
    state.onlyEn = false;
    $("q").value = "";
    render();
  };
  $("reset").addEventListener("click", resetAll);
  $("reset-empty").addEventListener("click", resetAll);

  $("random").addEventListener("click", () => {
    const list = filtered();
    if (!list.length) return;
    openModal(list[Math.floor(Math.random() * list.length)].id);
  });

  /* ---------- рендер ---------- */
  function render() {
    const list = filtered();
    const n = list.length;

    $("count").textContent =
      state.tab === "fav" && !n && !anyFilter()
        ? "В обраному поки порожньо — натисніть сердечко на картці"
        : `Знайдено: ${n} ${plural(n, "мультфільм", "мультфільми", "мультфільмів")}`;

    $("reset").hidden = !anyFilter();
    onlyUa.setAttribute("aria-pressed", state.onlyUa);
    onlyEn.setAttribute("aria-pressed", state.onlyEn);
    filterButtons.forEach(({ button, set, value }) =>
      button.setAttribute("aria-pressed", set.has(value)));
    quickFilters.forEach(({ id, set, empty }) => {
      const box = $(id).parentElement;
      const label = box.querySelector(".filter-value");
      const selected = filterButtons.find((entry) => entry.set === set && set.has(entry.value));
      label.textContent = set.size > 1 ? `Обрано: ${set.size}` : selected?.label || empty;
      box.classList.toggle("is-active", set.size > 0);
    });
    renderActive();
    $("empty").hidden = n > 0 || (state.tab === "fav" && !anyFilter());
    $("grid").innerHTML = list.map(cardHTML).join("");
    $("fav-count").textContent = favs.size;
    $("play-count").textContent = MOVIES.filter(
      (x) => x.youtubeId && (state.onlyEn ? x.uaAudio === "no" : x.uaAudio !== "no") &&
             !(state.onlyUa && x.videoLang !== "uk")).length;
  }

  /* заглушка для картинки, якої ще немає */
  window.posterFail = (img) => { img.remove(); };

  /* пошук у шапці: тут фільтрує на місці, з інших сторінок приходить як ?q= */
  const barForm = document.querySelector(".bar-search");
  const barInput = barForm && barForm.querySelector("input");
  const searchFor = (text) => { state.q = text.trim(); $("q").value = text; render(); };
  const showResults = () => $("program-title").scrollIntoView({ block: "start" });
  if (barForm) {
    barInput.addEventListener("input", () => searchFor(barInput.value));
    $("q").addEventListener("input", () => { barInput.value = $("q").value; });
    barForm.addEventListener("submit", (event) => {
      event.preventDefault();
      searchFor(barInput.value);
      showResults();
    });
  }

  render();
  const asked = new URLSearchParams(location.search).get("q");
  if (asked) {
    if (barInput) barInput.value = asked;
    searchFor(asked);
    showResults();
  }
})();
