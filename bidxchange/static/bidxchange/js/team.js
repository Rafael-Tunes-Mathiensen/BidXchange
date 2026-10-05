"use strict";

(() => {
  const guide = document.getElementById("team-role-guide");
  const summary = document.getElementById("team-role-guide-title");
  if (!guide || !summary) return;

  document.querySelectorAll("[data-team-guide-link]").forEach((link) => {
    link.addEventListener("click", (event) => {
      event.preventDefault();
      guide.open = true;
      summary.focus();
      summary.scrollIntoView({ block: "nearest" });
    });
  });

  const panels = [...document.querySelectorAll(".team-member__manage")];
  panels.forEach((panel) => {
    panel.addEventListener("toggle", () => {
      if (!panel.open) return;
      panels.forEach((other) => {
        if (other !== panel) other.open = false;
      });
    });
    panel.addEventListener("keydown", (event) => {
      if (event.key !== "Escape" || !panel.open) return;
      panel.open = false;
      panel.querySelector("summary").focus();
    });
  });
})();
