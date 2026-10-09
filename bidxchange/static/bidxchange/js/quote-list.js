(() => {
  const surface = document.querySelector("[data-quote-create-switch]");
  const primaryButton = surface?.querySelector("[data-quote-create-primary]");
  const fallbackButton = document.querySelector("[data-quote-create-fallback]");
  const topbar = document.querySelector(".workspace-topbar");

  if (!primaryButton || !fallbackButton || !("IntersectionObserver" in window)) return;

  const updateFallbackPosition = () => {
    if (topbar) {
      const top = Math.ceil(topbar.getBoundingClientRect().height + 16);
      fallbackButton.style.setProperty("--quote-create-fallback-top", `${top}px`);
    }
  };
  const observer = new IntersectionObserver(([entry]) => {
    fallbackButton.hidden = entry.isIntersecting;
  });

  updateFallbackPosition();
  window.addEventListener("resize", updateFallbackPosition, { passive: true });
  observer.observe(primaryButton);
})();