/* Слайдшоу кадрів на сторінці мультфільму: кадри змінюються один за одним. */
(() => {
  "use strict";
  document.querySelectorAll(".film-shots").forEach((box) => {
    const imgs = [...box.querySelectorAll(".shots img")];
    const dots = [...box.querySelectorAll(".shot-dots button")];
    if (imgs.length < 2) return;

    let i = 0;
    let timer = null;
    const calm = window.matchMedia("(prefers-reduced-motion: reduce)");

    const show = (n) => {
      i = (n + imgs.length) % imgs.length;
      imgs.forEach((im, k) => im.classList.toggle("is-active", k === i));
      dots.forEach((d, k) => d.setAttribute("aria-current", String(k === i)));
    };
    const stop = () => { clearInterval(timer); timer = null; };
    const start = () => {
      if (timer || calm.matches) return;
      timer = setInterval(() => show(i + 1), 5000);
    };

    dots.forEach((d, k) => d.addEventListener("click", () => { show(k); stop(); }));
    box.addEventListener("mouseenter", stop);
    box.addEventListener("mouseleave", start);
    box.addEventListener("focusin", stop);
    box.addEventListener("focusout", start);
    document.addEventListener("visibilitychange", () => document.hidden ? stop() : start());
    calm.addEventListener("change", () => calm.matches ? stop() : start());
    start();
  });
})();
