# StudyBudd.ai

A tutor that checks a student's handwritten or typed work on any assignment: finds the first wrong step where a tool can verify it, flags what is missing, gives hints without revealing answers, and remembers recurring mistakes. Worked example: CSCI 353 Dijkstra tables.

Capstone for TAC 376. Capabilities: tool-using agent, persistent state.

## Setup
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env        # add your own Gemini key
    streamlit run app.py        # once app.py exists

## Layout
- `studybudd/` code   - `data/` problem bank   - `tests/` unit tests
- `eval/` baseline cases and scoring   - `traces/` run logs (not committed)
- `evidence/` screenshots, chosen traces, AI working chats (for the memo)
- `memo/` engineering memo (PDF due Wed Dec 9, 6pm)   - `docs/` brief, proposal, plan, lecture notes

## Status
Setup only. Nothing is built yet. See `docs/plan.md`.
