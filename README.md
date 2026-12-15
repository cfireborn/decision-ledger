# Decision Ledger

Decision Ledger helps engineers recover why a team made a technical decision and what would justify reopening it. This is a **Track 1 · Codebase Brain** submission for Agentic AI Hackathon 2.0, based on the Decision Ledger brief.

## Snyk Security Results

![Authenticated Snyk rescan. Application source and 356 resolved dependencies had zero findings. App Security Score 10 out of 10.](media/snyk-scan.png)

The native Cognee migration eliminated the remaining 17 Python dependency findings. Authenticated Snyk Code reported zero findings in the application and local Rust patch. Snyk Open Source found zero across 14 Python and two npm dependencies. The native SBOM from the locked macOS arm64 build had zero findings across 340 Cargo dependencies. The **10/10 App Security Score** uses the pinned scorecard functions across those four scan results. [Scan summary](docs/demo/security-results.json) · [Scoring implementation](https://github.com/javiergarza-snyk/app-security-score/blob/6e1f27605fe278eed347b10dab6f39b3501f1486/docker/lib.mjs)

The scan scope covers the project source, local Cognee changes, and resolved application dependencies. PostgreSQL and Ollama are separately provisioned services. An independent OSV check of the native inventory returned five informational RustSec maintenance notices. The build emits the exact Cargo inventory at `.native-build/native.cdx.json` for `snyk sbom test`.

## Project Demo

[Open the hosted baseline prototype](https://cfireborn.github.io/agentichackathon/). The walkthrough below shows the native PostgreSQL branch.

Atlas is a fictional reporting tool whose users download reports as CSV files. The Atlas team moved exports to a background queue after a slow download hit a timeout. Its sample design note explains the choice. A separate sample support ticket records the timeout and the condition for reconsidering. Both records are bundled as Markdown files. Select them in the source library and choose **Index selected sources** to build Cognee’s local graph. The agent connects the records in a fresh conversation and cites the recalled passage behind each claim.

[Watch the narrated demo (2:09, MP4)](media/videos/project-demo.mp4) · [English captions (SRT)](media/videos/project-demo.srt)

[![The populated project shows the Atlas export decision and both source citations](media/videos/project-demo.gif)](media/videos/project-demo.mp4)

*The walkthrough opens with the Track 1 Decision Ledger brief and a successful answer from both indexed Atlas records. A setup replay shows the support ticket being added to Cognee. After a restart, a new chat retrieves both records and opens the original ticket. A one-source run shows how the app handles a missing fact, and the walkthrough closes on the real Entire checkpoint and the app’s recall of its own build decision. The video includes open captions and a locally generated [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) voiceover.*

| Time | On-screen rubric section | What the video shows |
| --- | --- | --- |
| 0:00 | Demo and storytelling | The Codebase Brain brief appears beside the working Atlas answer. |
| 0:23 | Cognee integration | The support ticket is indexed alongside the design note. Both return in a fresh chat after restart. |
| 0:51 | Real-world impact | An on-call engineer gets the decision and both records from one question. |
| 1:06 | Technical execution | A citation opens the original ticket. A separate one-source run flags the unknown condition. |
| 1:20 | Security | The authenticated Snyk rescan shows zero findings after the native migration. |
| 1:43 | Use of Entire | A published checkpoint shows why citations changed. The app retrieves the same decision from memory. |

### Live judging sequence

1. Before presenting, index `DEC-014` and `OPS-208` and ask the prefilled question. Open with the finished answer and its two citations already on screen.
2. Restart the app in the same workspace, select **New conversation**, and click **Ask memory** with the same question. Open `OPS-208` beside the seven-day reconsideration condition to show the original wording.
3. Open the [Entire checkpoint](#entire-checkpoint). Show the first version’s incorrect ticket number and the change to match each displayed quote to its source. With `BUILD-001` preloaded, choose **Ask how Decision Ledger was built** to show the app finding that same checkpoint.

An engineer investigating the decision would normally have to find and cross-check two separate records. In the recorded restart run, one question brought both records together in **5.8 seconds**, measured from the click to the visible citations on the demo machine.

The demo uses bundled sample data. The ingest API rejected an unlisted source ID with HTTP 422, and tests checked exact quote and source matching.

## Technologies Used

- Python 3.13, FastAPI, Uvicorn, and a browser UI built with HTML, CSS, and JavaScript.
- Native Cognee built from pinned Rust source, with PostgreSQL and pgvector for persistent graph, vectors, and metadata.
- Ollama running Qwen3 8B and EmbeddingGemma locally.
- Entire for coding-session checkpoints. Playwright and FFmpeg for the README recordings.

## Setup Instructions

Install Python 3.13, [Rustup](https://rustup.rs/), [Ollama](https://ollama.com/), and PostgreSQL with [pgvector](https://github.com/pgvector/pgvector). Start Ollama and download both models.

```bash
ollama pull qwen3:8b
ollama pull embeddinggemma:latest
```

```bash
git clone --branch codex/native-security https://github.com/cfireborn/decision-ledger.git
cd decision-ledger
rustup toolchain install 1.100.1 --profile minimal
scripts/build-native.sh
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

# Use the connection URL of your dedicated application database.
export DECISION_LEDGER_DATABASE_URL="postgresql://decision_ledger@127.0.0.1:5432/decision_ledger"
python -m uvicorn decision_ledger.app:app --host 127.0.0.1 --port 8765
```

Provision a dedicated PostgreSQL database owned by the application role. Connect to that database as its administrator and run `CREATE EXTENSION IF NOT EXISTS vector;`. The application can use a non-superuser role with permission to create tables in its schema. If the server requires credentials, use an authenticated database URL stored privately in the app environment. The migration was tested with PostgreSQL 17.12 and pgvector 1.0.0.

Open [Decision Ledger on localhost](http://127.0.0.1:8765). Choose **Index selected sources** to load the two preselected Atlas records. The first local extraction can take a couple of minutes. Select **New conversation**, then **Ask memory**. Click `OPS-208` beside the answer to open the passage. Stop and restart Uvicorn with the same settings to demonstrate persistence across processes.

The app serves a single user. Native storage uses PostgreSQL and app state defaults to `.decision_ledger/`. For an empty rehearsal, configure a new database and a fresh state directory. If you restore or reset a database at the same URL, use a fresh state directory and reindex to match the restored graph. To migrate an earlier installation, create a fresh Python environment, point the app at its new PostgreSQL database, and reindex the bundled sources. Keep the earlier graph available for rollback.

For a Pages deployment, copy `index.html` from `decision_ledger/static/` to the demo subpage and place `app.js` and `style.css` in its `static/` directory. Set the `decision-ledger-api` meta tag to the HTTPS API origin. Start a dedicated sample workspace with `DECISION_LEDGER_PUBLIC_ORIGIN` set to the Pages origin, such as `https://cfireborn.github.io`, and route the `/api/` endpoints to that runtime.

Run the evidence regression tests with the virtual environment activated.

```bash
python -m unittest discover -s tests -v
```

## How Memory Works

| Source | What it contributes |
| --- | --- |
| [DEC-014](data/DEC-014-export-design.md) | The queue decision, the rejected synchronous approach, and the design rationale |
| [OPS-208](data/OPS-208-export-timeout.md) | The 37-second test, the 10-second gateway timeout, and the condition for reconsidering |
| [BUILD-001](data/BUILD-001-entire-checkpoint.md) | The actual Entire decision checkpoint and an excerpt about why the citation workflow changed |

The native bridge calls Cognee `remember` on the selected files in the `decision_ledger` dataset. Each question calls graph-only, context-only Cognee `recall` for exact source passages from that dataset. Ollama selects verbatim quotes from those passages. The app checks every source ID and quote against the retrieved text before displaying it. The ask route derives its evidence from Cognee at runtime. Starting a new conversation clears the visible turn and sends only the new question.

## Entire Checkpoint

**Decision checkpoint** `01M9XJ35XNDA9AAZGXQCGT6EWV` covers commit `afd0cb8`. The baseline generated a correct performance threshold but cited `OPS-028` in its prose, even though its references identified `OPS-208`. The next milestone made citations verifiable against recalled passages. [Entire mirror](https://entire.com/gh/cfireborn/decision-ledger) · [Decision record](docs/adr/0001-verify-recalled-evidence.md)

```bash
entire checkpoint explain 01M9XJ35XNDA9AAZGXQCGT6EWV --repo gh/cfireborn/decision-ledger
```

For the development-memory demo, select and index **Decision Ledger citation checkpoint**. Start a new conversation and choose **Ask how Decision Ledger was built**. The app recalls the checkpoint ID and the evidence behind the citation change.

## Development Progress

### Phase 1 · Persistent graph recall

![Initial Decision Ledger interface indexing two sources and recalling in a fresh conversation](media/videos/01-baseline-recall.gif)

*The first working build loads the two real sample fixtures into Cognee and returns a graph answer. Its raw output exposes the mismatch between the generated issue ID and the retrieved reference.* [Source checkpoint](https://github.com/cfireborn/decision-ledger/tree/demo-01-baseline)

### Phase 2 · Verified evidence

![The second milestone opens the verified OPS-208 passage](media/videos/02-verified-evidence.gif)

*The app opens a fresh conversation after a process restart, verifies each returned quote against the persisted graph, and opens the correct issue.* [Source checkpoint](https://github.com/cfireborn/decision-ledger/tree/demo-02-evidence)

### Phase 3 · The app recalls its own build

![Decision Ledger recalls the Entire checkpoint that documents its citation change](media/videos/03-build-memory.gif)

*The agent recalls why citation verification was added and identifies the Entire checkpoint behind the change.* [Source checkpoint](https://github.com/cfireborn/decision-ledger/tree/demo-03-build-memory)

The GIFs show real browser interactions. The early recordings trim idle time during indexing and generation. To reproduce the final two flows with Node.js and FFmpeg installed, start the app on port 8765 and index all three sources.

```bash
npm ci
npx playwright install chromium
npm run capture
npm run capture -- 03-build-memory
```

To reproduce the judge-focused edit, start with only `DEC-014` indexed and run `npm run capture -- design-only`. Run `npm run capture -- add-support` to record indexing the support ticket and asking with both sources. Restart the app in the same workspace, then run `npm run capture -- after-restart` to record and time recall and check the ingest allowlist. Set `DEMO_URL` if the workspace runs on a different port. Capture `03-build-memory` with `BUILD-001` indexed, then run `node scripts/capture-checkpoint.mjs` with Entire on your PATH to capture the published checkpoint excerpt. Update the shot-list ranges to match the new recordings, since indexing and recall times vary.

Run `node scripts/capture-security.mjs` to render the Security clip from the checked-in [authenticated Snyk scan summary](docs/demo/security-results.json).

The [narration and shot list](docs/demo/narration.json) drive the edit. Generate the MP4 and SRT with Python 3.12 and an FFmpeg build with `drawtext` and H.264 support.

```bash
python3.12 -m venv .capture/voice-venv
.capture/voice-venv/bin/pip install 'kokoro==0.9.4' soundfile
.capture/voice-venv/bin/python scripts/narrate-demo.py
```
