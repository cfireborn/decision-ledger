const byId = (id) => document.getElementById(id);
const memory = byId('memory');
const library = byId('library');
const sourceCount = byId('source-count');
const askStatus = byId('ask-status');
const ingestStatus = byId('ingest-status');
const answer = byId('answer');
const evidence = byId('evidence');
const controls = ['load', 'fresh', 'ask', 'build-question'].map(byId);
const initialQuestion = byId('question').value;
const buildQuestion = 'Why did Decision Ledger change how it cites sources, and which Entire checkpoint records that decision?';
const apiOrigin = document.querySelector('meta[name="decision-ledger-api"]').content;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

async function jsonRequest(path, body) {
  const options = body ? {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  } : undefined;
  const response = await fetch(apiOrigin + '/api/' + path, options);
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    const validationMessage = payload?.detail?.[0]?.msg;
    throw new Error(payload?.detail?.message || validationMessage || 'The demo server could not complete the request. Try again.');
  }
  if (!payload) throw new Error('The demo server sent an unexpected response. Try again.');
  return payload;
}

function busy(active) {
  controls.forEach((control) => { control.disabled = active; });
  library.querySelectorAll('input').forEach((input) => { input.disabled = active; });
}

async function refreshLibrary() {
  const {sources, source_ids: indexed} = await jsonRequest('status');
  memory.textContent = indexed.length ? 'Cognee memory ready' : 'Cognee memory empty';
  memory.dataset.ready = String(Boolean(indexed.length));
  sourceCount.textContent = indexed.length + ' indexed';
  library.replaceChildren();
  for (const source of sources) {
    const row = element('label', '', 'source');
    const checkbox = element('input');
    checkbox.type = 'checkbox';
    checkbox.value = source.id;
    checkbox.checked = !indexed.includes(source.id) && source.id !== 'BUILD-001';
    const label = element('span');
    label.append(element('strong', source.title), element('small', source.id));
    const state = element('small', indexed.includes(source.id) ? 'Indexed' : 'Available', 'source-state');
    row.append(checkbox, label, state);
    library.append(row);
  }
}

function renderAnswer(payload, question) {
  answer.replaceChildren();
  evidence.replaceChildren();
  if (!payload.claims.length) {
    answer.append(element('p', payload.message, 'empty'));
    evidence.append(element('p', 'No supporting sources were returned.', 'empty'));
    return;
  }
  for (const claim of payload.claims) {
    const block = element('article', '', 'claim');
    const heading = element('h3', claim.section);
    const cite = element('button', claim.source_id, 'citation');
    cite.type = 'button';
    cite.setAttribute('aria-controls', 'source-' + claim.source_id);
    cite.addEventListener('click', () => {
      const card = byId('source-' + claim.source_id);
      card.open = true;
      card.querySelector('summary').focus();
      card.scrollIntoView({block: 'nearest'});
    });
    block.append(heading, element('blockquote', claim.quote), cite);
    answer.append(block);
  }
  if (/reconsider|reopen|revisit/i.test(question) && !payload.reconsideration_known) {
    answer.append(element('p', 'Reconsideration condition unknown in the recalled sources.', 'unknown'));
  }
  for (const source of payload.sources) {
    const card = element('details', '', 'evidence-card');
    card.id = 'source-' + source.id;
    const summary = element('summary');
    summary.append(element('small', source.id), element('strong', source.title));
    card.append(summary);
    for (const passage of source.passages) {
      card.append(element('p', passage, 'passage'));
    }
    evidence.append(card);
  }
}

byId('load').addEventListener('click', async () => {
  const ids = Array.from(library.querySelectorAll('input:checked'), (input) => input.value);
  if (!ids.length) {
    ingestStatus.textContent = 'Select a source to index.';
    return;
  }
  busy(true);
  ingestStatus.textContent = 'Building the Cognee graph…';
  try {
    await jsonRequest('ingest', {source_ids: ids});
    await refreshLibrary();
    ingestStatus.textContent = 'Sources indexed.';
  } catch (error) {
    ingestStatus.textContent = error.message;
  } finally {
    busy(false);
  }
});

byId('question-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const question = byId('question').value.trim();
  if (!question) return;
  busy(true);
  askStatus.textContent = 'Recalling decision evidence…';
  try {
    const result = await jsonRequest('ask', {question});
    renderAnswer(result, question);
    askStatus.textContent = result.claims.length ? 'Evidence checked against Cognee.' : '';
  } catch (error) {
    askStatus.textContent = error.message;
  } finally {
    busy(false);
  }
});

byId('fresh').addEventListener('click', () => {
  answer.replaceChildren(element('p', 'Start with a question. This conversation starts with an empty history.', 'empty'));
  evidence.replaceChildren(element('p', 'Citations for this conversation will appear here.', 'empty'));
  askStatus.textContent = 'Fresh conversation started.';
  byId('question').value = initialQuestion;
  byId('question').focus();
});

byId('build-question').addEventListener('click', () => {
  byId('question').value = buildQuestion;
  byId('question').focus();
});

refreshLibrary().catch((error) => { memory.textContent = error.message; });
