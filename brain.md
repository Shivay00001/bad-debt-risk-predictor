# brain.md — Bad Debt Risk Predictor

## Project requirements
Receivables in; risk score 0-100, band (Low/Medium/High/Critical), expected provision, collection priority out. Scoring aid, NOT a credit rating.

## Current architecture
- `app.py` — stdlib-only HTTP server (same pattern as the other free-ai-apps).
- Engine module — pure logic (`parse_inputs`, `build`, `export_text`); no I/O, no secrets, no external deps.
- `index.html` — fully functional standalone page: all compute in client-side JS (mirror of the engine), localStorage persistence, CSV/JSON export, no CDN.
- `storage.py` + `data/items.json` — local saved results, capped at 100.
- `test_sim.py` (engine maths) + `test_live.py` (real HTTP) + Node client-JS harness.
debt_engine.py: age points (0/15/30/45), history points (0/10/25/40), concentration (+10/+5), credit usage (+10/+5); bands 0-19/20-39/40-64/65+; provision % per band, user-adjustable, defaults 2/5/15/40 labelled assumptions.

## Current state / progress
- Built, sim-tested, live-tested, client-JS verified. Private GitHub repo + Cloudflare Pages deploy: see final batch report (coordinator's tracker).
- Score capped at 100. Priority sorts by score desc, then amount desc.

## Important decisions
- Provision defaults are assumptions — the UI labels them as such and lets the user change them.
- Security: all user-rendered output escaped; security headers on every response; 1 MB body cap; row caps on all lists; no secrets anywhere.
- Scores/thresholds are labelled as aids / rules of thumb, never as ratings or advice.
- Never break existing code: engine changes are verified by re-running test_sim.py + test_live.py in the same run.
