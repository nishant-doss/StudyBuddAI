# StudyBudd.ai

A tutor that checks a student's handwritten or typed work on any assignment: finds the first wrong step where a tool can verify it, flags what is missing, gives hints without revealing answers, and remembers recurring mistakes. Worked example: CSCI 353 Dijkstra tables.

Capstone for TAC 376. Capabilities: tool-using agent, persistent state.

## Setup
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env        # add your own Gemini key (never commit it)
    streamlit run app.py        # restart it after any code change

## What it does
Paste or photograph a Dijkstra table (or any assignment). A Gemini function-calling agent routes the work to tools: a deterministic Dijkstra/forwarding-table checker and an arithmetic checker. Verified findings are labelled "verified by tool"; everything else is "model review, not verified" or "cannot verify". Hints are Socratic, leak-checked, and can cite the student's own uploaded lecture slides (BM25 retrieval, verifiable citations). A per-student SQLite log turns repeated mistakes into practice recommendations. If Gemini fails, the app retries, then falls back to a fixed pipeline.

## Safeguards
Verdicts come from code; the assignment text is what gets checked (bank problems are read-only, results say which graph was used). Hints are leak-checked, unlock with attempts, and repeated checks are capped per hour (`STUDYBUDD_NO_LIMITS=1` turns that off for evaluation runs only). Inputs are length-capped, tool arguments are validated, class materials that contain the answer to the student's own graph are withheld. Known limit: there are no accounts, so anyone who types a student name sees that name's weak spots.

## Demo and tests
    python -m scripts.seed_demo          # student "demo" with 3 past sessions (memory demo); --reset removes it
    python -m pytest -q tests            # unit tests
    python -m eval.retest                # baseline retest harness (cases 5 and 6 need the live model)
    python -m eval.retrieval_eval        # retrieval scorer
Manual test sheet: `docs/manual-test-sheet.md`. Lecture PDFs go in `docs/lectures/` (not committed) or upload them in the app.

## Layout
- `studybudd/` code (agent, tools, dijkstra checker, hints, docs/RAG, review, store)   - `app.py` Streamlit UI   - `data/` problem bank
- `eval/` cases, experiments log, retest harness, tool cases   - `evidence/` baseline log, traces, screenshots   - `traces/` run logs (not committed)
- `docs/` diagnosis, metrics and DVF, test sheet, pivot note   - `memo/` memo outline (PDF due Wed Dec 9, 6pm)
