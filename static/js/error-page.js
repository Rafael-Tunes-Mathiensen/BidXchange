"use strict";

(() => {
  document.documentElement.classList.add("error-404-enhanced");

  document.addEventListener("DOMContentLoaded", () => {
    const page = document.querySelector("[data-error-page]");
    const map = document.querySelector("[data-error-map]");
    if (!page || !map) return;

    const reducedMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;

    document.querySelectorAll("[data-error-digit]").forEach((digit, index) => {
      digit.style.setProperty("--digit-delay", `${index * 90}ms`);
      window.requestAnimationFrame(() => digit.classList.add("is-visible"));
    });

    const backLink = document.querySelector("[data-error-back]");
    backLink?.addEventListener("click", (event) => {
      if (!document.referrer || window.history.length <= 1) return;
      const previous = new URL(document.referrer);
      if (previous.origin !== window.location.origin) return;
      event.preventDefault();
      window.history.back();
    });

    if (reducedMotion || !window.matchMedia("(pointer: fine)").matches) return;

    let frame = null;
    let lastParticleAt = 0;
    map.addEventListener("pointermove", (event) => {
      const bounds = map.getBoundingClientRect();
      const x = (event.clientX - bounds.left) / bounds.width;
      const y = (event.clientY - bounds.top) / bounds.height;

      if (frame) window.cancelAnimationFrame(frame);
      frame = window.requestAnimationFrame(() => {
        map.style.setProperty("--map-rotate-x", `${(0.5 - y) * 5}deg`);
        map.style.setProperty("--map-rotate-y", `${(x - 0.5) * 7}deg`);
        map.style.setProperty("--map-pointer-x", `${x * 100}%`);
        map.style.setProperty("--map-pointer-y", `${y * 100}%`);
      });

      const now = performance.now();
      if (now - lastParticleAt < 85) return;
      lastParticleAt = now;
      const particle = document.createElement("i");
      particle.className = "error-map__particle";
      particle.style.left = `${event.clientX - bounds.left}px`;
      particle.style.top = `${event.clientY - bounds.top}px`;
      map.appendChild(particle);
      particle.addEventListener("animationend", () => particle.remove(), {
        once: true,
      });
      window.setTimeout(() => particle.remove(), 1000);
    });

    map.addEventListener("pointerleave", () => {
      map.style.setProperty("--map-rotate-x", "0deg");
      map.style.setProperty("--map-rotate-y", "0deg");
    });

    const status = document.querySelector("[data-error-status]");
    const messages = [
      "Recalculando o caminho...",
      "Conferindo o último destino...",
      "Uma rota segura está disponível.",
    ];
    let messageIndex = 0;
    window.setInterval(() => {
      messageIndex = (messageIndex + 1) % messages.length;
      if (status) status.textContent = messages[messageIndex];
    }, 2600);
  });
})();
