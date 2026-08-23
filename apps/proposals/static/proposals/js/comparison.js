"use strict";

(() => {
  const dataElement = document.querySelector("#proposal-comparison-data");
  if (!dataElement) return;

  const proposals = JSON.parse(dataElement.textContent);
  const quoteId = window.location.pathname.split("/").filter(Boolean).at(-1);
  const storageKey = `bidxchange:comparison:${quoteId}`;
  const defaults = {
    weights: { invoice: 3, price: 2, delivery: 1 },
    required: { invoice: true, price: false, delivery: false },
  };
  const criterionLabels = {
    invoice: "Documento fiscal",
    price: "Preço",
    delivery: "Prazo de entrega",
  };
  const weightLabels = { 0: "ignorado", 1: "médio", 2: "alto", 3: "máximo" };
  let latestDecisionContext = null;

  const controls = {
    weights: Object.fromEntries(
      [...document.querySelectorAll("[data-criterion-weight]")].map((element) => [
        element.dataset.criterionWeight,
        element,
      ]),
    ),
    required: Object.fromEntries(
      [...document.querySelectorAll("[data-criterion-required]")].map((element) => [
        element.dataset.criterionRequired,
        element,
      ]),
    ),
  };

  const readPreferences = () => ({
    weights: Object.fromEntries(
      Object.entries(controls.weights).map(([criterion, element]) => [
        criterion,
        Number(element.value),
      ]),
    ),
    required: Object.fromEntries(
      Object.entries(controls.required).map(([criterion, element]) => [
        criterion,
        element.checked && !element.disabled,
      ]),
    ),
  });

  const syncRequiredControl = (criterion) => {
    const weightControl = controls.weights[criterion];
    const requiredControl = controls.required[criterion];
    if (!weightControl || !requiredControl) return;
    const ignored = Number(weightControl.value) === 0;
    requiredControl.disabled = ignored;
    requiredControl.setAttribute("aria-disabled", String(ignored));
    if (ignored) requiredControl.checked = false;
  };

  const applyPreferences = (preferences) => {
    Object.entries(controls.weights).forEach(([criterion, element]) => {
      element.value = String(
        preferences.weights?.[criterion] ?? defaults.weights[criterion],
      );
    });
    Object.entries(controls.required).forEach(([criterion, element]) => {
      element.checked =
        preferences.required?.[criterion] ?? defaults.required[criterion];
    });
    Object.keys(controls.weights).forEach(syncRequiredControl);
  };

  const loadPreferences = () => {
    try {
      const stored = JSON.parse(localStorage.getItem(storageKey));
      return {
        weights: { ...defaults.weights, ...stored?.weights },
        required: { ...defaults.required, ...stored?.required },
      };
    } catch {
      return defaults;
    }
  };

  const savePreferences = (preferences) => {
    try {
      localStorage.setItem(storageKey, JSON.stringify(preferences));
    } catch {
      // O ranking continua funcional quando o armazenamento não está disponível.
    }
  };

  const nearlyEqual = (left, right) => Math.abs(left - right) < 0.005;
  const values = proposals.map((proposal, originalIndex) => ({
    ...proposal,
    originalIndex,
    amount: Number(proposal.amount),
    deliveryTimestamp: Date.parse(`${proposal.delivery_date}T12:00:00`),
  }));
  const minimumPrice = Math.min(...values.map((proposal) => proposal.amount));
  const deliveryTimestamps = values.map(
    (proposal) => proposal.deliveryTimestamp,
  );
  const earliestDelivery = Math.min(...deliveryTimestamps);
  const latestDelivery = Math.max(...deliveryTimestamps);
  const deliveryRange = latestDelivery - earliestDelivery;

  const criterionScores = (proposal) => ({
    invoice: proposal.issues_tax_document ? 100 : 0,
    price: (minimumPrice / proposal.amount) * 100,
    delivery:
      deliveryRange === 0
        ? 100
        : 100 -
          ((proposal.deliveryTimestamp - earliestDelivery) / deliveryRange) *
            100,
  });

  const scoreContribution = (score, weight, weightTotal) =>
    weightTotal === 0 ? 0 : (score * weight) / weightTotal;

  const renderBreakdown = (target, scores, preferences, weightTotal) => {
    if (!target) return;
    target.replaceChildren();
    Object.entries(preferences.weights)
      .filter(([, weight]) => weight > 0)
      .forEach(([criterion, weight]) => {
        const row = document.createElement("div");
        const term = document.createElement("dt");
        const value = document.createElement("dd");
        const contribution = scoreContribution(
          scores[criterion],
          weight,
          weightTotal,
        );
        const maximum = scoreContribution(100, weight, weightTotal);
        term.textContent = criterionLabels[criterion];
        value.textContent = `${Math.round(contribution)} de ${Math.round(maximum)} pts`;
        value.title = `${Math.round(scores[criterion])}% de desempenho com peso ${weightLabels[weight]}`;
        row.append(term, value);
        target.append(row);
      });
  };

  const criteriaSentence = (preferences) =>
    Object.entries(preferences.weights)
      .filter(([, weight]) => weight > 0)
      .map(([criterion, weight]) => {
        const required = preferences.required[criterion]
          ? ", obrigatório"
          : "";
        return `${criterionLabels[criterion]}: peso ${weightLabels[weight]}${required}`;
      })
      .join(" · ");

  const meetsRequired = (proposal, criterion) => {
    if (criterion === "invoice") return proposal.issues_tax_document;
    if (criterion === "price")
      return nearlyEqual(proposal.amount, minimumPrice);
    return proposal.deliveryTimestamp === earliestDelivery;
  };

  const badgeMarkup = (proposal, activeCriteria) => {
    const badges = [];
    if (
      activeCriteria.includes("price") &&
      nearlyEqual(proposal.amount, minimumPrice)
    ) {
      badges.push(
        '<span class="decision-badge decision-badge--price">Melhor preço</span>',
      );
    }
    if (
      activeCriteria.includes("delivery") &&
      proposal.deliveryTimestamp === earliestDelivery
    ) {
      badges.push(
        '<span class="decision-badge decision-badge--delivery">Entrega mais rápida</span>',
      );
    }
    if (activeCriteria.includes("invoice") && proposal.issues_tax_document) {
      badges.push(
        '<span class="decision-badge decision-badge--invoice">Emite nota fiscal</span>',
      );
    }
    return badges.join("");
  };

  const reorderColumns = (ranking) => {
    const order = ranking.map(({ proposal }) => proposal.id);
    document.querySelectorAll(".compare-table tr").forEach((row) => {
      const cells = new Map(
        [...row.querySelectorAll("[data-proposal-column]")].map((cell) => [
          cell.dataset.proposalColumn,
          cell,
        ]),
      );
      order.forEach((id) => cells.get(id) && row.append(cells.get(id)));
    });
  };

  const highlightMatrix = (ranking, preferences) => {
    const hasActiveCriteria = Object.values(preferences.weights).some(
      (weight) => weight > 0,
    );
    document
      .querySelectorAll(".compare-table [data-proposal-column]")
      .forEach((cell) => {
        cell.classList.remove("is-best-value", "is-required-failure");
      });
    ranking.forEach(({ proposal, eligible }, index) => {
      document
        .querySelectorAll(
          `.compare-table [data-proposal-column="${proposal.id}"]`,
        )
        .forEach((cell) =>
          cell.classList.toggle("is-required-failure", !eligible),
        );
      const heading = document.querySelector(
        `.compare-table thead [data-proposal-column="${proposal.id}"]`,
      );
      const rankLabel = heading?.querySelector("[data-column-rank]");
      if (rankLabel) {
        rankLabel.textContent = !hasActiveCriteria
          ? "Ordem original"
          : eligible
            ? `#${index + 1}`
            : "Fora dos requisitos";
      }
    });

    const bestByCriterion = {
      price: (proposal) => nearlyEqual(proposal.amount, minimumPrice),
      delivery: (proposal) =>
        proposal.deliveryTimestamp === earliestDelivery,
      invoice: (proposal) => proposal.issues_tax_document,
    };
    Object.entries(bestByCriterion).forEach(([criterion, predicate]) => {
      if (preferences.weights[criterion] === 0) return;
      ranking
        .filter(({ proposal }) => predicate(proposal))
        .forEach(({ proposal }) => {
          document
            .querySelector(
              `[data-criterion-row="${criterion}"] [data-proposal-column="${proposal.id}"]`,
            )
            ?.classList.add("is-best-value");
        });
    });
  };

  const updateRanking = () => {
    Object.keys(controls.weights).forEach(syncRequiredControl);
    const preferences = readPreferences();
    savePreferences(preferences);
    const activeCriteria = Object.keys(preferences.weights).filter(
      (criterion) => preferences.weights[criterion] > 0,
    );
    const weightTotal = activeCriteria.reduce(
      (total, criterion) => total + preferences.weights[criterion],
      0,
    );

    const ranking = values
      .map((proposal) => {
        const scores = criterionScores(proposal);
        const failedRequirements = activeCriteria.filter(
          (criterion) =>
            preferences.required[criterion] &&
            !meetsRequired(proposal, criterion),
        );
        const score =
          weightTotal === 0
            ? 0
            : activeCriteria.reduce(
                (total, criterion) =>
                  total +
                  scores[criterion] * preferences.weights[criterion],
                0,
              ) / weightTotal;
        return {
          proposal,
          scores,
          score,
          eligible: failedRequirements.length === 0,
          failedRequirements,
        };
      })
      .sort((left, right) => {
        if (weightTotal === 0) {
          return left.proposal.originalIndex - right.proposal.originalIndex;
        }
        return (
          Number(right.eligible) - Number(left.eligible) ||
          right.score - left.score ||
          left.proposal.originalIndex - right.proposal.originalIndex
        );
      });

    const list = document.querySelector("[data-ranking-list]");
    const hasActiveCriteria = activeCriteria.length > 0;
    let eligiblePosition = 0;
    ranking.forEach(
      ({ proposal, eligible, failedRequirements, score, scores }) => {
        const card = document.querySelector(
          `[data-proposal-card="${proposal.id}"]`,
        );
        if (!card) return;
        if (eligible) eligiblePosition += 1;
        card.classList.toggle(
          "is-recommended",
          hasActiveCriteria && eligible && eligiblePosition === 1,
        );
        card.classList.toggle("is-ineligible", !eligible);
        card.querySelector("[data-rank-position]").textContent =
          hasActiveCriteria && eligible ? `#${eligiblePosition}` : "—";
        card.querySelector("[data-rank-score]").textContent = !hasActiveCriteria
          ? "Sem critérios ativos"
          : eligible
            ? `${Math.round(score)} pontos`
            : "Fora dos requisitos";
        card.querySelector("[data-proposal-highlights]").innerHTML =
          badgeMarkup(proposal, activeCriteria);
        const amount = card.querySelector("[data-proposal-amount]");
        if (amount) amount.textContent = proposal.amount_display;
        renderBreakdown(
          card.querySelector("[data-score-breakdown]"),
          scores,
          preferences,
          weightTotal,
        );
        const requirementStatus = card.querySelector(
          "[data-requirement-status]",
        );
        requirementStatus.textContent = !hasActiveCriteria
          ? "Ative ao menos um critério para gerar uma recomendação."
          : eligible
            ? eligiblePosition === 1
              ? "Melhor aderência aos critérios definidos."
              : "Atende aos requisitos obrigatórios."
            : `Não atende: ${failedRequirements
                .map(
                  (criterion) =>
                    ({
                      invoice: "nota fiscal",
                      price: "melhor preço",
                      delivery: "menor prazo",
                    })[criterion],
                )
                .join(", ")}.`;
        list.append(card);
      },
    );

    const eligibleCount = ranking.filter(({ eligible }) => eligible).length;
    const rankingSummary = document.querySelector("[data-ranking-summary]");
    rankingSummary.textContent = hasActiveCriteria
      ? `${eligibleCount} de ${ranking.length} proposta(s) atendem aos requisitos obrigatórios.`
      : "Nenhum critério ativo; ordem original preservada.";

    const rankingAnnouncement = document.querySelector(
      "[data-ranking-announcement]",
    );
    if (rankingAnnouncement) {
      const order = ranking.map(({ proposal }) => proposal.supplier).join(", ");
      const firstEligible = ranking.find(({ eligible }) => eligible)?.proposal;
      rankingAnnouncement.textContent = !hasActiveCriteria
        ? `Nenhum critério ativo. Ordem original preservada: ${order}.`
        : firstEligible
          ? `Ranking atualizado. Primeiro colocado: ${firstEligible.supplier}. Ordem: ${order}.`
          : `Ranking atualizado. Nenhuma proposta atende aos requisitos. Ordem: ${order}.`;
    }
    const firstEligible = ranking.find(({ eligible }) => eligible);
    const anatomy = document.querySelector("[data-decision-anatomy]");
    const anatomyTitle = anatomy?.querySelector("[data-decision-title]");
    const anatomyScore = anatomy?.querySelector("[data-decision-score]");
    const anatomyReason = anatomy?.querySelector("[data-decision-reason]");
    const anatomyBreakdown = anatomy?.querySelector(
      "[data-decision-breakdown]",
    );
    if (!hasActiveCriteria) {
      if (anatomyTitle) anatomyTitle.textContent = "Ative um critério para gerar a leitura";
      if (anatomyScore) anatomyScore.textContent = "Sem pontuação";
      if (anatomyReason) {
        anatomyReason.textContent =
          "A ordem original foi preservada porque nenhum critério participa do cálculo.";
      }
      anatomyBreakdown?.replaceChildren();
    } else if (!firstEligible) {
      if (anatomyTitle) anatomyTitle.textContent = "Nenhuma proposta atende a todos os requisitos";
      if (anatomyScore) anatomyScore.textContent = "Revisão necessária";
      if (anatomyReason) {
        anatomyReason.textContent =
          "Revise os critérios obrigatórios ou confira as propostas fora dos requisitos antes de decidir.";
      }
      anatomyBreakdown?.replaceChildren();
    } else {
      const strongestCriterion = activeCriteria
        .map((criterion) => ({
          criterion,
          contribution: scoreContribution(
            firstEligible.scores[criterion],
            preferences.weights[criterion],
            weightTotal,
          ),
        }))
        .sort((left, right) => right.contribution - left.contribution)[0];
      if (anatomyTitle) {
        anatomyTitle.textContent = `${firstEligible.proposal.supplier} lidera a análise`;
      }
      if (anatomyScore) {
        anatomyScore.textContent = `${Math.round(firstEligible.score)} pontos`;
      }
      if (anatomyReason) {
        anatomyReason.textContent = `A maior contribuição vem de ${criterionLabels[
          strongestCriterion.criterion
        ].toLowerCase()}. A composição abaixo mostra quanto cada critério acrescentou ao resultado.`;
      }
      renderBreakdown(
        anatomyBreakdown,
        firstEligible.scores,
        preferences,
        weightTotal,
      );
    }
    latestDecisionContext = { preferences, ranking };
    reorderColumns(ranking);
    highlightMatrix(ranking, preferences);
  };

  applyPreferences(loadPreferences());
  Object.entries(controls.weights).forEach(([criterion, element]) =>
    element.addEventListener("change", () => {
      syncRequiredControl(criterion);
      updateRanking();
    }),
  );
  Object.values(controls.required).forEach((element) =>
    element.addEventListener("change", updateRanking),
  );
  document.querySelector("[data-reset-ranking]")?.addEventListener("click", () => {
    applyPreferences(defaults);
    updateRanking();
  });
  updateRanking();

  const dialog = document.querySelector("[data-selection-dialog]");
  const confirmForm = dialog?.querySelector("[data-confirm-form]");
  const proposalById = new Map(
    values.map((proposal) => [proposal.id, proposal]),
  );
  document.querySelectorAll("[data-select-proposal]").forEach((button) => {
    button.addEventListener("click", () => {
      const proposal = proposalById.get(button.dataset.selectProposal);
      if (!proposal || !dialog || !confirmForm) return;
      dialog.querySelector("[data-confirm-supplier]").textContent =
        proposal.supplier;
      dialog.querySelector("[data-confirm-amount]").textContent =
        proposal.amount_display;
      dialog.querySelector("[data-confirm-delivery]").textContent =
        `${proposal.delivery_display} (${proposal.delivery_days} ${
          proposal.delivery_days === 1 ? "dia" : "dias"
        })`;
      dialog.querySelector("[data-confirm-invoice]").textContent =
        proposal.issues_tax_document
          ? "Emite nota fiscal"
          : "Não emite nota fiscal";
      const criteria = latestDecisionContext?.preferences ?? defaults;
      const criteriaText = dialog.querySelector("[data-confirm-criteria]");
      if (criteriaText) {
        criteriaText.textContent = `${criteriaSentence(criteria)}. Os critérios, o ranking recalculado no servidor, seu usuário e o horário serão registrados no histórico.`;
      }
      const decisionContext = confirmForm.querySelector(
        "[data-decision-context]",
      );
      if (decisionContext) {
        decisionContext.value = JSON.stringify({
          version: 1,
          weights: criteria.weights,
          required: criteria.required,
        });
      }
      confirmForm.action = button.dataset.selectUrl;
      dialog.showModal();
    });
  });
  dialog
    ?.querySelector("[data-cancel-selection]")
    ?.addEventListener("click", () => dialog.close());
  dialog?.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
})();
