"use strict";
    const menuButton = document.querySelector('.menu-toggle');
    const navigation = document.querySelector('.navigation');
    const closeNavigation = () => {
      navigation.classList.remove('open');
      document.body.classList.remove('menu-open');
      menuButton.setAttribute('aria-expanded', 'false');
      menuButton.textContent = '☰';
    };
    menuButton.addEventListener('click', () => {
      const open = navigation.classList.toggle('open');
      document.body.classList.toggle('menu-open', open);
      menuButton.setAttribute('aria-expanded', String(open));
      menuButton.textContent = open ? '×' : '☰';
    });
    navigation.addEventListener('click', (event) => {
      if (!event.target.closest('a')) return;
      closeNavigation();
    });
    window.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') closeNavigation();
    });
    window.matchMedia('(min-width: 621px)').addEventListener('change', (event) => {
      if (event.matches) closeNavigation();
    });

    const paperScene = document.querySelector('.paper-scene');
    const papers = [...document.querySelectorAll('.paper')];
    const paperZones = [papers[0], papers[2], papers[1]];
    const hoverDelay = 85;
    const leaveDelay = 150;
    let hoverCandidate = null;
    let hoverTimer = null;
    let leaveTimer = null;

    const clearHoveredPaper = () => papers.forEach((paper) => paper.classList.remove('is-hovered'));
    const schedulePaper = (paper) => {
      if (paper === hoverCandidate || paper.classList.contains('is-hovered')) return;
      window.clearTimeout(hoverTimer);
      hoverCandidate = paper;
      hoverTimer = window.setTimeout(() => {
        clearHoveredPaper();
        papers.forEach((item) => item.classList.remove('is-active'));
        paper.classList.add('is-hovered');
        hoverTimer = null;
      }, hoverDelay);
    };

    paperScene.addEventListener('pointermove', (event) => {
      if (event.pointerType === 'touch') return;
      window.clearTimeout(leaveTimer);
      const bounds = paperScene.getBoundingClientRect();
      const position = Math.max(0, Math.min(1, (event.clientX - bounds.left) / bounds.width));
      const zone = position < .34 ? 0 : position > .66 ? 2 : 1;
      schedulePaper(paperZones[zone]);
    });
    paperScene.addEventListener('pointerleave', () => {
      window.clearTimeout(hoverTimer);
      hoverCandidate = null;
      leaveTimer = window.setTimeout(clearHoveredPaper, leaveDelay);
    });

    papers.forEach((paper) => paper.addEventListener('click', (event) => {
      event.stopPropagation();
      const activate = !paper.classList.contains('is-active');
      clearHoveredPaper();
      papers.forEach((item) => item.classList.remove('is-active'));
      if (activate) paper.classList.add('is-active');
    }));
    document.addEventListener('click', () => {
      clearHoveredPaper();
      papers.forEach((paper) => paper.classList.remove('is-active'));
    });

    const observer = new IntersectionObserver((entries) => entries.forEach((entry) => {
      if (entry.isIntersecting) entry.target.classList.add('in-view');
    }), { threshold: .14 });
    document.querySelectorAll('[data-reveal]').forEach((element) => observer.observe(element));
