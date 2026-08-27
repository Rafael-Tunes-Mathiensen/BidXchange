"use strict";

(() => {
  const root = document.documentElement;
  const motionQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  let reducedMotion = motionQuery.matches;

  root.classList.add("home-js-enhanced");

  const listenToMediaQuery = (query, listener) => {
    if (typeof query.addEventListener === "function") {
      query.addEventListener("change", listener);
    } else {
      query.addListener(listener);
    }
  };

  const paperScene = document.querySelector(".paper-scene");
  const papers = [...document.querySelectorAll(".paper")];
  const paperZones = [
    papers[0],
    papers[2] ?? papers[0],
    papers[1] ?? papers.at(-1),
  ];
  const hoverDelay = 85;
  const leaveDelay = 150;
  let hoverCandidate = null;
  let hoverTimer = null;
  let leaveTimer = null;

  const clearHoveredPaper = () => {
    papers.forEach((paper) => paper.classList.remove("is-hovered"));
  };

  const setActivePaper = (target, active) => {
    clearHoveredPaper();
    papers.forEach((paper) => {
      const selected = paper === target && active;
      paper.classList.toggle("is-active", selected);
      paper.setAttribute("aria-pressed", String(selected));
    });
  };

  const schedulePaper = (paper) => {
    if (!paper || paper === hoverCandidate || paper.classList.contains("is-hovered")) {
      return;
    }
    window.clearTimeout(hoverTimer);
    hoverCandidate = paper;
    hoverTimer = window.setTimeout(
      () => {
        clearHoveredPaper();
        papers.forEach((item) => item.classList.remove("is-active"));
        papers.forEach((item) => item.setAttribute("aria-pressed", "false"));
        paper.classList.add("is-hovered");
        hoverTimer = null;
      },
      reducedMotion ? 0 : hoverDelay,
    );
  };

  paperScene?.addEventListener("pointermove", (event) => {
    if (event.pointerType === "touch") return;
    window.clearTimeout(leaveTimer);
    const bounds = paperScene.getBoundingClientRect();
    if (bounds.width === 0) return;
    const position = Math.max(
      0,
      Math.min(1, (event.clientX - bounds.left) / bounds.width),
    );
    const zone = position < 0.34 ? 0 : position > 0.66 ? 2 : 1;
    schedulePaper(paperZones[zone]);
  });

  paperScene?.addEventListener("pointerleave", () => {
    window.clearTimeout(hoverTimer);
    hoverCandidate = null;
    leaveTimer = window.setTimeout(
      clearHoveredPaper,
      reducedMotion ? 0 : leaveDelay,
    );
  });

  papers.forEach((paper) => {
    const togglePaper = () => {
      setActivePaper(paper, !paper.classList.contains("is-active"));
    };
    paper.addEventListener("click", (event) => {
      event.stopPropagation();
      togglePaper();
    });
    paper.addEventListener("keydown", (event) => {
      if (!["Enter", " "].includes(event.key)) return;
      event.preventDefault();
      event.stopPropagation();
      togglePaper();
    });
  });

  document.addEventListener("click", () => setActivePaper(null, false));

  const revealElements = [...document.querySelectorAll("[data-reveal]")];
  let revealObserver = null;
  const revealAll = () => {
    revealObserver?.disconnect();
    revealElements.forEach((element) => element.classList.add("in-view"));
  };

  const setupReveals = () => {
    if (reducedMotion || !("IntersectionObserver" in window)) {
      revealAll();
      return;
    }

    revealObserver = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("in-view");
          revealObserver?.unobserve(entry.target);
        });
      },
      { threshold: 0.14 },
    );
    revealElements.forEach((element) => revealObserver.observe(element));
  };

  listenToMediaQuery(motionQuery, (event) => {
    reducedMotion = event.matches;
    if (reducedMotion) revealAll();
  });

  try {
    setupReveals();
  } catch (error) {
    revealAll();
    root.classList.remove("home-js-enhanced");
    console.error("Falha ao iniciar as animações da página inicial:", error);
  }
})();
