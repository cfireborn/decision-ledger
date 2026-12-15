const state = {
  busy: false,
};

const elements = {
  statusPill: document.querySelector("#status-pill"),
  loadButton: document.querySelector("#load-button"),
  loadStatus: document.querySelector("#load-status"),
  askForm: document.querySelector("#ask-form"),
  askButton: document.querySelector("#ask-button"),
  askStatus: document.querySelector("#ask-status"),
  freshButton: document.querySelector("#fresh-button"),
  question: document.querySelector("#question"),
  conversation: document.querySelector("#conversation"),
  evidence: document.querySelector("#evidence"),
  liveDot: document.querySelector(".live-dot"),
};

function setStatus(text, stateName = "empty") {
  elements.statusPill.textContent = text;
  elements.statusPill.dataset.state = stateName;
}

function setInlineStatus(element, text, tone = "") {
  element.textContent = text;
  element.dataset.tone = tone;
}

function setBusy(isBusy) {
  state.busy = isBusy;
  elements.loadButton.disabled = isBusy;
  elements.askButton.disabled = isBusy;
}

async function requestJson(url, options = {}) {
  const response = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    const error = payload.detail || payload;
    const failure = new Error(error.message || "The local server rejected the request.");
    failure.code = error.code;
    failure.retryable = error.retryable;
    throw failure;
  }
  return payload;
}

function selectedSourceIds() {
  return Array.from(document.querySelectorAll('input[name="source"]:checked')).map((input) => input.value);
}

function clearEmptyState() {
  const emptyState = elements.conversation.querySelector(".empty-state");
  if (emptyState) emptyState.remove();
}

function addTurn(question, answer, note = "") {
  clearEmptyState();
  const turn = document.createElement("article");
  turn.className = "turn";

  const questionBlock = document.createElement("p");
  questionBlock.className = "turn-question";
  const label = document.createElement("span");
  label.textContent = "ENGINEER QUESTION";
  questionBlock.append(label, document.createTextNode(question));

  const answerBlock = document.createElement("p");
  answerBlock.className = "turn-answer";
  answerBlock.textContent = answer || "No answer was returned.";
  turn.append(questionBlock, answerBlock);

  if (note) {
    const noteBlock = document.createElement("p");
    noteBlock.className = "answer-note";
    noteBlock.textContent = note;
    turn.append(noteBlock);
  }
  elements.conversation.prepend(turn);
}

function renderEvidence(descriptors) {
  elements.evidence.replaceChildren();
  if (!descriptors || descriptors.length === 0) {
    const empty = document.createElement("p");
    empty.className = "muted";
    empty.textContent = "Cognee returned no structured evidence descriptors for this response.";
    elements.evidence.append(empty);
    return;
  }

  descriptors.forEach((descriptor) => {
    const card = document.createElement("article");
    card.className = "evidence-card";
    const title = document.createElement("div");
    title.className = "evidence-title";
    const sourceId = document.createElement("span");
    sourceId.textContent = descriptor.source_id || descriptor.document_name || descriptor.artifact_id || "Cognee reference";
    const kind = document.createElement("span");
    kind.className = "evidence-kind";
    kind.textContent = descriptor.kind || "descriptor";
    title.append(sourceId, kind);

    const details = document.createElement("dl");
    details.className = "descriptor";
    Object.entries(descriptor).forEach(([key, value]) => {
      if (key === "source_id" || value === null || value === undefined) return;
      const term = document.createElement("dt");
      term.textContent = key.replaceAll("_", " ");
      const definition = document.createElement("dd");
      definition.textContent = String(value);
      details.append(term, definition);
    });
    card.append(title, details);
    elements.evidence.append(card);
  });
}

async function refreshStatus() {
  const payload = await requestJson("/api/status");
  const statusText = payload.state === "ready" ? "Memory ready" : payload.state === "building" ? "Building memory" : "No memory loaded";
  setStatus(statusText, payload.state);
  elements.liveDot.dataset.active = payload.state === "ready" ? "true" : "false";
  return payload;
}

elements.loadButton.addEventListener("click", async () => {
  const sourceIds = selectedSourceIds();
  if (sourceIds.length === 0) {
    setInlineStatus(elements.loadStatus, "Select at least one sample source.", "error");
    return;
  }
  setBusy(true);
  setStatus("Building memory", "building");
  setInlineStatus(elements.loadStatus, "Sending selected sources to Cognee…");
  try {
    const payload = await requestJson("/api/ingest", {
      method: "POST",
      body: JSON.stringify({ source_ids: sourceIds }),
    });
    setStatus("Memory ready", "ready");
    setInlineStatus(elements.loadStatus, `${payload.source_ids.join(" + ")} loaded.`, "success");
  } catch (error) {
    setStatus("Retry needed", "error");
    setInlineStatus(elements.loadStatus, error.message, "error");
  } finally {
    setBusy(false);
  }
});

elements.askForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const question = elements.question.value.trim();
  if (!question) {
    setInlineStatus(elements.askStatus, "Enter a question before asking.", "error");
    return;
  }
  setBusy(true);
  setInlineStatus(elements.askStatus, "Searching the graph and generating a grounded response…");
  try {
    const payload = await requestJson("/api/ask", {
      method: "POST",
      body: JSON.stringify({ question }),
    });
    if (payload.state === "no_memory" || payload.state === "no_evidence") {
      addTurn(question, payload.message, "No model answer was shown because the graph did not provide supporting evidence.");
      renderEvidence(payload.evidence);
      setInlineStatus(elements.askStatus, "The graph returned no supported answer.", "error");
    } else {
      addTurn(question, payload.answer);
      renderEvidence(payload.evidence);
      setInlineStatus(elements.askStatus, "Response returned by Cognee.", "success");
    }
  } catch (error) {
    setInlineStatus(elements.askStatus, error.message, "error");
  } finally {
    setBusy(false);
  }
});

elements.freshButton.addEventListener("click", () => {
  elements.conversation.replaceChildren();
  elements.evidence.replaceChildren();
  const empty = document.createElement("div");
  empty.className = "empty-state";
  const mark = document.createElement("span");
  mark.className = "empty-mark";
  mark.textContent = "↳";
  const message = document.createElement("p");
  message.textContent = "Fresh conversation. Ask a question to begin a new visible turn.";
  empty.append(mark, message);
  elements.conversation.append(empty);
  const evidenceMessage = document.createElement("p");
  evidenceMessage.className = "muted";
  evidenceMessage.textContent = "Evidence descriptors returned by Cognee will appear here.";
  elements.evidence.append(evidenceMessage);
  setInlineStatus(elements.askStatus, "Fresh conversation started.", "success");
});

refreshStatus().catch(() => {
  setStatus("Server unavailable", "error");
});
