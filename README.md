# Decision Ledger

Decision Ledger helps engineers recover why a team made a technical decision and what would justify reopening it. This is a **Codebase Brain** submission for Agentic AI Hackathon 2.0.

The sample team moved Atlas report exports to a background queue. The design note explains the choice. A separate support issue records the timeout and the condition for reconsidering synchronous delivery. The agent connects them in a fresh conversation and cites the recalled passage behind each claim.

## Project Demo

[Watch the narrated demo (1:25, MP4)](media/videos/project-demo.mp4) · [English captions (SRT)](media/videos/project-demo.srt)

[![A fresh conversation recalls the Atlas export decision and opens operational evidence](media/videos/project-demo.gif)](media/videos/project-demo.mp4)

*The walkthrough asks the same question in an empty workspace and after an app restart with two indexed sources. It opens the published Entire checkpoint and then asks Decision Ledger to recall that decision. Real browser footage includes open captions and a voiceover generated locally with [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M).*

In the recorded restart run, one question surfaced both source records in 14.7 seconds from clicking **Ask memory** to displaying the verified citations. The demo uses bundled sample data. The same run verified that the ingest API rejects an unlisted source ID with HTTP 422.

At **0:00** the app has an empty graph. At **0:26** it recalls the saved records after a restart. At **0:56** we open the Entire checkpoint, and at **1:13** the app recalls it from Cognee.

For live judging, ask the prefilled question in an empty workspace. Then open a restarted workspace with `DEC-014` and `OPS-208` indexed, choose **New conversation**, and ask again. Open `OPS-208` beside the seven-day reconsideration condition. Finish by opening the [Entire checkpoint](#entire-checkpoint) and asking the app why its citation workflow changed.

## Technologies Used

- Python 3.13, FastAPI, Uvicorn, and a browser UI built with HTML, CSS, and JavaScript.
- Cognee 1.6.13 with embedded Ladybug, LanceDB, and SQLite for persistent graph, vectors, and metadata.
- Ollama running Qwen3 8B and EmbeddingGemma locally.
- Entire for coding-session checkpoints. Playwright and FFmpeg for the README recordings.

## Setup Instructions

Install Python 3.13 and [Ollama](https://ollama.com/). Start Ollama if it is stopped, then download both models.

```bash
ollama pull qwen3:8b
ollama pull embeddinggemma:latest
```

```bash
git clone https://github.com/cfireborn/decision-ledger.git
cd decision-ledger
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn decision_ledger.app:app --host 127.0.0.1 --port 8765
```

Open [Decision Ledger on localhost](http://127.0.0.1:8765). Choose **Index selected sources** to load the two preselected Atlas records. The first local extraction can take a couple of minutes. Select **New conversation**, then **Ask memory**. Click `OPS-208` beside the answer to open the passage. Stop and restart Uvicorn with the same settings to demonstrate persistence across processes.

The app serves a single local user. Its default state directory is `.decision_ledger/`. To rehearse with an empty graph, start Uvicorn with `DECISION_LEDGER_HOME="$(mktemp -d)"`. Your existing data stays in its original directory.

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

Indexing calls `cognee.remember` on the selected files in the `decision_ledger` dataset. Each question calls graph-only `cognee.recall` for passages from that dataset. Ollama selects verbatim quotes from those passages. The app checks every source ID and quote against the retrieved text before displaying it. The ask route derives its evidence from Cognee at runtime. Starting a new conversation clears the visible turn and sends only the new question.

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

To reproduce the judge-focused edit, run `npm run capture -- empty-memory` in an empty workspace. In a second workspace with only `DEC-014` indexed, run `npm run capture -- add-support` to record indexing `OPS-208`. Restart that workspace with the same state directory and run `npm run capture -- after-restart` to time recall and check the ingest allowlist. Set `DEMO_URL` for each workspace if it runs on a different port. Capture `03-build-memory` with `BUILD-001` indexed, then run `node scripts/capture-checkpoint.mjs` with Entire on your PATH to capture the published checkpoint excerpt.

The [narration and shot list](docs/demo/narration.json) drive the edit. Generate the MP4 and SRT with Python 3.12 and an FFmpeg build with `drawtext` and H.264 support.

```bash
python3.12 -m venv .capture/voice-venv
.capture/voice-venv/bin/pip install 'kokoro==0.9.4' soundfile
.capture/voice-venv/bin/python scripts/narrate-demo.py
```
