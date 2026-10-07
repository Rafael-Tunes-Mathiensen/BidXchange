"use strict";

(() => {
  const dataElement = document.querySelector("#proposal-comparison-data");
  if (!dataElement) return;

  const proposals = JSON.parse(dataElement.textContent);
  const preferencesElement = document.querySelector("#proposal-decision-preferences");
  const criteriaSection = document.querySelector("[data-criteria-url]");
  const canEditCriteria = Boolean(criteriaSection?.hasAttribute("data-can-edit-criteria"));
  const defaults = {
    version: 2,
    weights: { invoice: 3, price: 2, delivery: 1 },
    constraints: { invoice_required: true, max_amount: null, delivery_by: null },
  };
  const criterionLabels = {
    invoice: "Documento fiscal",
    price: "Preço",
    delivery: "Prazo de entrega",
  };
  const requirementLabels = {
    invoice: "não emite nota fiscal",
    price_limit: "valor acima do teto",
    delivery_limit: "entrega após a data limite",
  };
  const weightLabels = { 0: "ignorado", 1: "médio", 2: "alto", 3: "máximo" };
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const timeFormatter = new Intl.DateTimeFormat("pt-BR", {
    hour: "2-digit",
    minute: "2-digit",
  });
  let latestDecisionContext = null;
  let latestLeaderId = null;

  const controls = {
    weights: Object.fromEntries(
      [...document.querySelectorAll("[data-criterion-weight]")].map((element) => [
        element.dataset.criterionWeight,
        element,
      ]),
    ),
    invoiceRequired: document.querySelector("[data-constraint-invoice]"),
    maxAmount: document.querySelector("[data-constraint-max-amount]"),
    deliveryBy: document.querySelector("[data-constraint-delivery-by]"),
  };

  const optionalNumber = (value) => {
    if (!String(value).trim()) return null;
    const parsed = Number(value);
    return Number.isFinite(parsed) && parsed > 0 ? parsed : null;
  };
  const readPreferences = () => ({
    version: 2,
    weights: Object.fromEntries(
      Object.entries(controls.weights).map(([criterion, element]) => [
        criterion,
        Number(element.value),
      ]),
    ),
    constraints: {
      invoice_required: Boolean(controls.invoiceRequired?.checked),
      max_amount: optionalNumber(controls.maxAmount?.value ?? ""),
      delivery_by: controls.deliveryBy?.value || null,
    },
  });
  const applyPreferences = (preferences) => {
    Object.entries(controls.weights).forEach(([criterion, element]) => {
      element.value = String(
        preferences.weights?.[criterion] ?? defaults.weights[criterion],
      );
    });
    if (controls.invoiceRequired) {
      controls.invoiceRequired.checked =
        preferences.constraints?.invoice_required ?? true;
    }
    if (controls.maxAmount) {
      controls.maxAmount.value = preferences.constraints?.max_amount ?? "";
    }
    if (controls.deliveryBy) {
      controls.deliveryBy.value = preferences.constraints?.delivery_by ?? "";
    }
  };
  const loadPreferences = () => {
    try {
      const stored = JSON.parse(preferencesElement?.textContent ?? "null");
      if (stored?.version !== 2) return defaults;
      return {
        version: 2,
        weights: { ...defaults.weights, ...stored.weights },
        constraints: { ...defaults.constraints, ...stored.constraints },
      };
    } catch {
      return defaults;
    }
  };
  let saveSequence = 0;
  let saveQueue = Promise.resolve();
  const savePreferences = (preferences) => {
    if (!canEditCriteria || !criteriaSection) return saveQueue;
    const sequence = ++saveSequence;
    // Envios em fila evitam que uma resposta antiga sobrescreva critérios novos.
    saveQueue = saveQueue.then(() => sendPreferences(preferences, sequence));
    return saveQueue;
  };
  const sendPreferences = async (preferences, sequence) => {
    setPreferenceStatus("Salvando critérios…", "Aplicando à melhor proposta da cotação.", false);
    try {
      const response = await fetch(criteriaSection.dataset.criteriaUrl, {
        method: "POST",
        body: JSON.stringify(preferences),
        headers: {
          Accept: "application/json",
          "Content-Type": "application/json",
          "X-CSRFToken": criteriaSection.dataset.csrfToken ?? "",
        },
        credentials: "same-origin",
      });
      const payload = await response.json().catch(() => ({}));
      if (sequence !== saveSequence) return;
      if (!response.ok || !payload.ok) {
        setPreferenceStatus(
          "Critérios não salvos",
          payload.error ??
            "Não foi possível salvar agora. Revise os critérios e tente novamente.",
          false,
        );
        return;
      }
      setPreferenceStatus(
        `Critérios salvos às ${timeFormatter.format(new Date())}`,
        "Valem para a melhor proposta nas telas da instituição e dos fornecedores.",
      );
    } catch {
      if (sequence !== saveSequence) return;
      setPreferenceStatus(
        "Critérios não salvos",
        "Verifique a conexão e altere um critério para tentar novamente.",
        false,
      );
    }
  };

  const updateConstraintStates = (preferences) => {
    const states = {
      invoice: preferences.constraints.invoice_required
        ? "Exigência ativa"
        : "Nota fiscal opcional",
      price:
        preferences.constraints.max_amount === null ? "Sem teto" : "Teto ativo",
      delivery: preferences.constraints.delivery_by
        ? "Data limite ativa"
        : "Sem data limite",
    };
    Object.entries(states).forEach(([criterion, text]) => {
      const state = document.querySelector(
        `[data-constraint-state="${criterion}"]`,
      );
      const card = document.querySelector(`[data-criterion="${criterion}"]`);
      if (state) state.textContent = text;
      card?.classList.toggle(
        "has-active-constraint",
        !["Nota fiscal opcional", "Sem teto", "Sem data limite"].includes(text),
      );
    });
  };

  function setPreferenceStatus(labelText, detailText, confirmed = true) {
    const status = document.querySelector("[data-preference-status]");
    const label = status?.querySelector("[data-preference-status-label]");
    const detail = status?.querySelector("[data-preference-status-detail]");
    if (!status || !label || !detail) return;
    label.textContent = labelText;
    detail.textContent = detailText;
    status.classList.remove("is-confirmed");
    if (confirmed) {
      window.requestAnimationFrame(() => status.classList.add("is-confirmed"));
    }
  }

  const animateReordering = (positions) => {
    if (!positions || reducedMotion.matches) return;
    document.querySelectorAll("[data-proposal-card]").forEach((card) => {
      const previous = positions.get(card.dataset.proposalCard);
      if (!previous) return;
      const current = card.getBoundingClientRect();
      const horizontalChange = previous.left - current.left;
      const verticalChange = previous.top - current.top;
      if (Math.abs(horizontalChange) < 1 && Math.abs(verticalChange) < 1) return;
      card.animate(
        [
          {
            translate: `${horizontalChange}px ${verticalChange}px`,
            filter: "blur(1.5px)",
          },
          { translate: "0 0", filter: "blur(0)" },
        ],
        {
          duration: 460,
          easing: "cubic-bezier(0.16, 1, 0.3, 1)",
        },
      );
    });
  };

  const currencyFormatter = new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
  });
  const dateFormatter = new Intl.DateTimeFormat("pt-BR", { timeZone: "UTC" });
  const nearlyEqual = (left, right) => Math.abs(left - right) < 0.005;
  const values = proposals.map((proposal, originalIndex) => ({
    ...proposal,
    originalIndex,
    amount: Number(proposal.amount),
    deliveryTimestamp: Date.parse(`${proposal.delivery_date}T12:00:00`),
  }));
  const minimumPrice = Math.min(...values.map((proposal) => proposal.amount));
  const deliveryTimestamps = values.map((proposal) => proposal.deliveryTimestamp);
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
          ((proposal.deliveryTimestamp - earliestDelivery) / deliveryRange) * 100,
  });
  const getFailures = (proposal, constraints) => {
    const failed = [];
    if (constraints.invoice_required && !proposal.issues_tax_document) {
      failed.push("invoice");
    }
    if (constraints.max_amount !== null && proposal.amount > constraints.max_amount) {
      failed.push("price_limit");
    }
    if (
      constraints.delivery_by &&
      proposal.deliveryTimestamp > Date.parse(`${constraints.delivery_by}T23:59:59`)
    ) {
      failed.push("delivery_limit");
    }
    return failed;
  };
  const contribution = (score, weight, total) =>
    total === 0 ? 0 : (score * weight) / total;
  const proposalCountLabel = (count) =>
    `${count} ${count === 1 ? "proposta" : "propostas"}`;

  const renderBreakdown = (target, scores, preferences, weightTotal) => {
    if (!target) return;
    target.replaceChildren();
    Object.entries(preferences.weights)
      .filter(([, weight]) => weight > 0)
      .forEach(([criterion, weight]) => {
        const row = document.createElement("div");
        const term = document.createElement("dt");
        const value = document.createElement("dd");
        const earned = contribution(scores[criterion], weight, weightTotal);
        const maximum = contribution(100, weight, weightTotal);
        term.textContent = criterionLabels[criterion];
        value.textContent = `${Math.round(earned)} de ${Math.round(maximum)} pts`;
        value.title = `${Math.round(scores[criterion])}% de desempenho com peso ${weightLabels[weight]}`;
        row.append(term, value);
        target.append(row);
      });
  };

  const criteriaSentence = (preferences) => {
    const parts = Object.entries(preferences.weights)
      .filter(([, weight]) => weight > 0)
      .map(
        ([criterion, weight]) =>
          `${criterionLabels[criterion]}: peso ${weightLabels[weight]}`,
      );
    if (preferences.constraints.invoice_required) parts.push("nota fiscal exigida");
    if (preferences.constraints.max_amount !== null) {
      parts.push(`valor até ${currencyFormatter.format(preferences.constraints.max_amount)}`);
    }
    if (preferences.constraints.delivery_by) {
      parts.push(
        `entrega até ${dateFormatter.format(new Date(`${preferences.constraints.delivery_by}T12:00:00Z`))}`,
      );
    }
    return parts.join(" · ");
  };

  const badgeMarkup = (proposal, activeCriteria) => {
    const badges = [];
    if (activeCriteria.includes("price") && nearlyEqual(proposal.amount, minimumPrice)) {
      badges.push('<span class="badge decision-badge decision-badge--price">Melhor preço</span>');
    }
    if (
      activeCriteria.includes("delivery") &&
      proposal.deliveryTimestamp === earliestDelivery
    ) {
      badges.push('<span class="badge decision-badge decision-badge--delivery">Entrega mais rápida</span>');
    }
    if (activeCriteria.includes("invoice") && proposal.issues_tax_document) {
      badges.push('<span class="badge decision-badge decision-badge--invoice">Emite nota fiscal</span>');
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
    const hasWeights = Object.values(preferences.weights).some((weight) => weight > 0);
    document
      .querySelectorAll(".compare-table [data-proposal-column]")
      .forEach((cell) => cell.classList.remove("is-best-value", "is-required-failure"));
    ranking.forEach(({ proposal, eligible, position }) => {
      document
        .querySelectorAll(`.compare-table [data-proposal-column="${proposal.id}"]`)
        .forEach((cell) => cell.classList.toggle("is-required-failure", !eligible));
      const heading = document.querySelector(
        `.compare-table thead [data-proposal-column="${proposal.id}"]`,
      );
      const rankLabel = heading?.querySelector("[data-column-rank]");
      if (rankLabel) {
        rankLabel.textContent = !eligible
          ? "Fora dos limites"
          : hasWeights
            ? `#${position}`
            : "Sem pontuação";
      }
    });
    const bestByCriterion = {
      price: (proposal) => nearlyEqual(proposal.amount, minimumPrice),
      delivery: (proposal) => proposal.deliveryTimestamp === earliestDelivery,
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

  const updateRanking = ({ userAction = false, animate = false } = {}) => {
    const previousPositions =
      animate && !reducedMotion.matches
        ? new Map(
            [...document.querySelectorAll("[data-proposal-card]")].map((card) => [
              card.dataset.proposalCard,
              card.getBoundingClientRect(),
            ]),
          )
        : null;
    const preferences = readPreferences();
    updateConstraintStates(preferences);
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
        const failedRequirements = getFailures(proposal, preferences.constraints);
        const score =
          weightTotal === 0
            ? 0
            : activeCriteria.reduce(
                (total, criterion) =>
                  total + scores[criterion] * preferences.weights[criterion],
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
      .sort(
        (left, right) =>
          Number(right.eligible) - Number(left.eligible) ||
          (weightTotal > 0 ? right.score - left.score : 0) ||
          left.proposal.originalIndex - right.proposal.originalIndex,
      );

    const list = document.querySelector("[data-ranking-list]");
    const hasWeights = activeCriteria.length > 0;
    let eligiblePosition = 0;
    ranking.forEach((entry) => {
      const { proposal, eligible, failedRequirements, score, scores } = entry;
      const card = document.querySelector(`[data-proposal-card="${proposal.id}"]`);
      if (!card) return;
      if (eligible) eligiblePosition += 1;
      entry.position = eligible ? eligiblePosition : null;
      card.classList.toggle(
        "is-recommended",
        hasWeights && eligible && eligiblePosition === 1,
      );
      card.classList.toggle("is-ineligible", !eligible);
      card.querySelector("[data-rank-position]").textContent =
        hasWeights && eligible ? `#${eligiblePosition}` : "—";
      card.querySelector("[data-rank-score]").textContent = !eligible
        ? "Fora dos limites"
        : hasWeights
          ? `${Math.round(score)} pontos`
          : "Sem critérios ativos";
      card.querySelector("[data-proposal-highlights]").innerHTML = badgeMarkup(
        proposal,
        activeCriteria,
      );
      const amount = card.querySelector("[data-proposal-amount]");
      if (amount) amount.textContent = proposal.amount_display;
      renderBreakdown(
        card.querySelector("[data-score-breakdown]"),
        scores,
        preferences,
        weightTotal,
      );
      const status = card.querySelector("[data-requirement-status]");
      status.textContent = !eligible
        ? `Não atende: ${failedRequirements.map((item) => requirementLabels[item]).join(", ")}.`
        : !hasWeights
          ? "Atende aos limites; ative um critério para calcular a recomendação."
          : eligiblePosition === 1
            ? "Melhor aderência aos pesos e limites definidos."
            : "Atende aos limites definidos.";
      list.append(card);
    });

    const eligibleCount = ranking.filter(({ eligible }) => eligible).length;
    const eligibleAgreement = eligibleCount === 1 ? "atende" : "atendem";
    document.querySelector("[data-ranking-summary]").textContent =
      `${proposalCountLabel(eligibleCount)} de ${proposalCountLabel(ranking.length)} ${eligibleAgreement} aos limites da sua análise.`;
    const firstEligible = ranking.find(({ eligible }) => eligible);
    const announcement = document.querySelector("[data-ranking-announcement]");
    if (announcement) {
      announcement.textContent = !firstEligible
        ? "Análise atualizada. Nenhuma proposta atende aos limites definidos."
        : hasWeights
          ? `Análise atualizada. Primeiro colocado: ${firstEligible.proposal.supplier}.`
          : `Limites atualizados. ${proposalCountLabel(eligibleCount)} ${eligibleCount === 1 ? "permanece elegível" : "permanecem elegíveis"}.`;
    }

    const anatomy = document.querySelector("[data-decision-anatomy]");
    const anatomyTitle = anatomy?.querySelector("[data-decision-title]");
    const anatomyScore = anatomy?.querySelector("[data-decision-score]");
    const anatomyReason = anatomy?.querySelector("[data-decision-reason]");
    const anatomyBreakdown = anatomy?.querySelector("[data-decision-breakdown]");
    if (!firstEligible) {
      if (anatomyTitle) anatomyTitle.textContent = "Nenhuma proposta atende aos limites";
      if (anatomyScore) anatomyScore.textContent = "Revisão necessária";
      if (anatomyReason) {
        anatomyReason.textContent =
          "Revise o teto de valor, a data de entrega ou a exigência de nota fiscal antes de decidir.";
      }
      anatomyBreakdown?.replaceChildren();
    } else if (!hasWeights) {
      if (anatomyTitle) anatomyTitle.textContent = "Ative um critério para gerar a leitura";
      if (anatomyScore) anatomyScore.textContent = "Sem pontuação";
      if (anatomyReason) {
        anatomyReason.textContent =
          "Os limites continuam válidos, mas nenhum peso participa do cálculo.";
      }
      anatomyBreakdown?.replaceChildren();
    } else {
      const strongest = activeCriteria
        .map((criterion) => ({
          criterion,
          value: contribution(
            firstEligible.scores[criterion],
            preferences.weights[criterion],
            weightTotal,
          ),
        }))
        .sort((left, right) => right.value - left.value)[0];
      if (anatomyTitle) anatomyTitle.textContent = `${firstEligible.proposal.supplier} lidera a análise`;
      if (anatomyScore) anatomyScore.textContent = `${Math.round(firstEligible.score)} pontos`;
      if (anatomyReason) {
        anatomyReason.textContent = `A maior contribuição vem de ${criterionLabels[
          strongest.criterion
        ].toLowerCase()}. A composição mostra quanto cada critério acrescentou ao resultado.`;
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
    animateReordering(previousPositions);
    if (userAction) savePreferences(preferences);
    const leaderId = hasWeights && firstEligible ? firstEligible.proposal.id : null;
    if (
      userAction &&
      leaderId &&
      latestLeaderId &&
      leaderId !== latestLeaderId &&
      !reducedMotion.matches
    ) {
      const newLeader = document.querySelector(
        `[data-proposal-card="${leaderId}"]`,
      );
      newLeader?.classList.remove("is-new-leader");
      window.requestAnimationFrame(() => newLeader?.classList.add("is-new-leader"));
    }
    latestLeaderId = leaderId;
  };

  applyPreferences(loadPreferences());
  Object.values(controls.weights).forEach((element) =>
    element.addEventListener("change", () =>
      updateRanking({ userAction: true, animate: true }),
    ),
  );
  [controls.invoiceRequired, controls.maxAmount, controls.deliveryBy]
    .filter(Boolean)
    .forEach((element) =>
      element.addEventListener("change", () =>
        updateRanking({ userAction: true, animate: true }),
      ),
    );
  controls.maxAmount?.addEventListener("input", () => updateRanking());
  document.querySelector("[data-reset-ranking]")?.addEventListener("click", () => {
    applyPreferences(defaults);
    updateRanking({ userAction: true, animate: true });
  });
  updateRanking();

  const disclosure = document.querySelector("[data-comparison-disclosure]");
  const disclosureAction = disclosure?.querySelector("[data-disclosure-action]");
  const updateDisclosureLabel = () => {
    if (disclosureAction) {
      disclosureAction.textContent = disclosure.open
        ? "Fechar conferência"
        : "Abrir conferência";
    }
  };
  disclosure?.addEventListener("toggle", updateDisclosureLabel);
  updateDisclosureLabel();

  const dialog = document.querySelector("[data-selection-dialog]");
  const confirmForm = dialog?.querySelector("[data-confirm-form]");
  const proposalById = new Map(values.map((proposal) => [proposal.id, proposal]));
  document.querySelectorAll("[data-select-proposal]").forEach((button) => {
    button.addEventListener("click", () => {
      const proposal = proposalById.get(button.dataset.selectProposal);
      if (!proposal || !dialog || !confirmForm) return;
      dialog.querySelector("[data-confirm-supplier]").textContent = proposal.supplier;
      dialog.querySelector("[data-confirm-amount]").textContent = proposal.amount_display;
      dialog.querySelector("[data-confirm-delivery]").textContent =
        `${proposal.delivery_display} (${proposal.delivery_days} ${
          proposal.delivery_days === 1 ? "dia" : "dias"
        })`;
      dialog.querySelector("[data-confirm-invoice]").textContent =
        proposal.issues_tax_document ? "Emite nota fiscal" : "Não emite nota fiscal";
      const criteria = latestDecisionContext?.preferences ?? defaults;
      const criteriaText = dialog.querySelector("[data-confirm-criteria]");
      if (criteriaText) {
        const sentence = criteriaSentence(criteria) || "Nenhum peso ou limite definido";
        criteriaText.textContent = `${sentence}. Os critérios da cotação, o ranking recalculado no servidor, seu usuário e o horário serão registrados no histórico.`;
      }
      const decisionContext = confirmForm.querySelector("[data-decision-context]");
      if (decisionContext) decisionContext.value = JSON.stringify(criteria);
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
