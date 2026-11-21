# Bad Debt Risk Predictor

Built by [VisionQuantech](https://visionquantech.com) — AI agents, apps & tools for small businesses.

Receivables in — a risk score, risk band, expected provision and collection priority per debtor out. A scoring aid, not a credit rating.

> No secrets, no external requests, no paid service. Stdlib-only Python server for local runs; the page itself computes everything in the browser, so it also works as a static page.

## Quick start

```bash
python3 app.py            # serves on http://localhost:8000
PORT=9001 python3 app.py  # custom port
```

Open http://localhost:8000, fill in your numbers, and calculate. Or open `index.html` directly from any static host — all compute runs in client-side JavaScript, inputs persist in `localStorage`, and CSV/JSON export downloads locally. Nothing you enter is sent anywhere.

## Inputs

| Field | Format | Notes |
|---|---|---|
| `debtors` | `[{customer, amount, age_days, payment_history, credit_limit_usage_pct}]` | Required, non-empty, max 200 rows. `payment_history` must be `on-time`, `sometimes-late`, `often-late` or `defaulted` |
| `provision_pct` | `{low, medium, high, critical}` | Optional. Defaults 2 / 5 / 15 / 40 — labelled assumptions, change them to match your policy |

## Outputs

Per debtor: age bucket (0–30 / 31–60 / 61–90 / 90+ days), risk score 0–100, risk band (Low / Medium / High / Critical), provision % applied, expected provision in rupees, share of total receivables, collection priority (risk score first, then amount). Totals per band and overall.

## Rules used

- Score: age 0–30d = 0, 31–60d = 15, 61–90d = 30, 90+d = 45; history on-time 0, sometimes-late 10, often-late 25, defaulted 40; share of receivables over 20% adds 10, over 10% adds 5; credit-limit usage over 90% adds 10, over 75% adds 5. Capped at 100.
- Bands: 0–19 Low, 20–39 Medium, 40–64 High, 65+ Critical.
- Expected provision = amount × provision % for the debtor's band, using your percentages.

## Design generations

Applied the Main Researcher System method (Divergence → Convergence → Validation; Sourced track where tests exist, Heilmeier gate where no benchmark exists). Three generations, no gut-feel picks:

- **Generation 1 — age buckets only (Design Thinking prototype).** Debtors grouped by age bucket with totals. Sourced-track verdict: correct but not actionable — two debtors in the same bucket can be very different risks. Failed the Stage-Gate.
- **Generation 2 — score + band (First Principles: rebuild from the four risk drivers).** Added the 0–100 score from age, history, concentration and credit-limit usage, plus bands and collection priority. Sourced-track verdict: 47 sim checks cover score arithmetic, band boundaries, bucket boundaries and custom provision %.
- **Generation 3 — provision + standalone (Stage-Gate + production-readiness audit).** User-adjustable provision % per band (defaults labelled assumptions), client-side JS mirror, localStorage, CSV/JSON export, security headers, escaping. Heilmeier gate: the tool passes only because it states plainly what it is not — a scoring aid, not a credit rating and not financial advice.

## Architecture

```mermaid
flowchart LR
    subgraph Browser["Browser (static page)"]
        UI["index.html form + band badges"]
        JS["Client JS scoring"]
        LS["localStorage inputs"]
    end
    subgraph Local["Local run (optional)"]
        PY["app.py stdlib server"]
        EN["debt_engine.py"]
        ST["storage.py → data/items.json"]
    end
    UI --> JS
    JS --> LS
    UI -. "POST /api/calc (local only)" .-> PY
    PY --> EN
    PY --> ST
```

## Production-readiness snapshot

| Domain | Status | Evidence |
|---|---|---|
| Functionality | PASS | sim + live tests (see below); client JS verified against the engine in Node |
| Security | PASS | No secrets; no external deps/CDN; all user-rendered output escaped; security headers on every response (`_headers` for the static deploy too); 1 MB body cap; row caps |
| Validation | PASS | Strict input validation in engine and client; bad input returns 400, never a crash |
| Data integrity | PASS | Pure functions over user inputs; saved results capped at 100, newest last |
| Testing | PASS | `test_sim.py` (real maths) + `test_live.py` (real HTTP) + Node client-JS harness |
| Deployment | PASS | Static `index.html` deploys to Cloudflare Pages; `app.py` is the optional local server |
| Cost | PASS | ₹0 — stdlib only, no paid service |

## Files

- `app.py` — stdlib-only HTTP server (`GET /`, `/api/status`, `/api/items`, `/api/item/<id>`, `/api/export/<id>`, `POST /api/calc`, `/api/save`, `/api/delete`)
- `debt_engine.py` — pure logic: `parse_inputs`, `build`, `export_text`
- `index.html` — fully functional standalone page (client-side compute, localStorage, CSV/JSON export)
- `storage.py` — local JSON storage under `data/`
- `test_sim.py`, `test_live.py` — tests (see below)
- `brain.md` — project memory (requirements, architecture, decisions)

## Tests

```bash
python3 test_sim.py   # engine maths, no server
python3 test_live.py  # boots app.py, exercises the real HTTP endpoints
node /tmp/verify_client.js  # client-side JS vs engine (batch harness, run from the batch root)
```

All figures come only from the numbers you enter. Scores and thresholds are labelled as aids / rules of thumb, never as ratings or advice.