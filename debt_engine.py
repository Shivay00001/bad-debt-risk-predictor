#!/usr/bin/env python3
"""Bad Debt Risk Predictor engine — pure logic, stdlib only.

A SCORING AID, not a credit rating. It scores each debtor from the data
the user enters and the user-adjustable provision percentages.

Inputs:
  debtors: [{customer, amount, age_days, payment_history,
             credit_limit_usage_pct}]
    payment_history: "on-time" | "sometimes-late" | "often-late" | "defaulted"
  provision_pct: {low, medium, high, critical} — defaults 2/5/15/40.
    Defaults are labelled assumptions; the user can change them.

Scoring (0-100):
  age: 0-30d = 0, 31-60d = 15, 61-90d = 30, 90+d = 45
  history: on-time 0, sometimes-late 10, often-late 25, defaulted 40
  concentration (share of total receivables): >20% +10, >10% +5
  credit-limit usage: >90% +10, >75% +5
Bands: 0-19 Low, 20-39 Medium, 40-64 High, 65+ Critical.
Expected provision = amount x provision % for the debtor's band.
"""
import math

HISTORY_POINTS = {"on-time": 0, "sometimes-late": 10,
                  "often-late": 25, "defaulted": 40}
DEFAULT_PROVISION = {"low": 2.0, "medium": 5.0, "high": 15.0, "critical": 40.0}


def _num(v, name):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError("%s must be a number" % name)
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        raise ValueError("%s must be finite" % name)
    return float(v)


def _str(v, name, maxlen=200):
    if not isinstance(v, str) or not v.strip():
        raise ValueError("%s must be a non-empty string" % name)
    return v.strip()[:maxlen]


def age_bucket(age_days):
    if age_days <= 30:
        return "0-30 days"
    if age_days <= 60:
        return "31-60 days"
    if age_days <= 90:
        return "61-90 days"
    return "90+ days"


def age_points(age_days):
    if age_days <= 30:
        return 0
    if age_days <= 60:
        return 15
    if age_days <= 90:
        return 30
    return 45


def band_for(score):
    if score < 20:
        return "Low"
    if score < 40:
        return "Medium"
    if score < 65:
        return "High"
    return "Critical"


def parse_inputs(payload):
    if not isinstance(payload, dict):
        raise ValueError("input must be a JSON object")
    debtors = payload.get("debtors")
    if not isinstance(debtors, list) or not debtors:
        raise ValueError("debtors must be a non-empty list")
    if len(debtors) > 200:
        raise ValueError("debtors: at most 200 rows")
    parsed = []
    for i, row in enumerate(debtors):
        if not isinstance(row, dict):
            raise ValueError("debtors[%d] must be an object" % i)
        name = _str(row.get("customer"), "debtors[%d].customer" % i)
        amount = _num(row.get("amount"), "debtors[%d].amount" % i)
        if amount < 0:
            raise ValueError("debtors[%d].amount must be >= 0" % i)
        age = _num(row.get("age_days"), "debtors[%d].age_days" % i)
        if age < 0 or age > 3650:
            raise ValueError("debtors[%d].age_days must be 0-3650" % i)
        hist = row.get("payment_history")
        if hist not in HISTORY_POINTS:
            raise ValueError(
                "debtors[%d].payment_history must be one of: %s"
                % (i, ", ".join(HISTORY_POINTS)))
        usage = _num(row.get("credit_limit_usage_pct", 0),
                     "debtors[%d].credit_limit_usage_pct" % i)
        if not (0 <= usage <= 200):
            raise ValueError(
                "debtors[%d].credit_limit_usage_pct must be 0-200" % i)
        parsed.append({"customer": name, "amount": amount,
                       "age_days": age, "payment_history": hist,
                       "credit_limit_usage_pct": usage})
    prov = dict(DEFAULT_PROVISION)
    user_prov = payload.get("provision_pct") or {}
    if not isinstance(user_prov, dict):
        raise ValueError("provision_pct must be an object")
    for band in DEFAULT_PROVISION:
        if band in user_prov:
            v = _num(user_prov[band], "provision_pct.%s" % band)
            if not (0 <= v <= 100):
                raise ValueError("provision_pct.%s must be 0-100" % band)
            prov[band] = v
    return {"debtors": parsed, "provision_pct": prov,
            "provision_defaults_used": user_prov == {}}


def build(inp):
    total = sum(d["amount"] for d in inp["debtors"])
    rows = []
    for d in inp["debtors"]:
        score = age_points(d["age_days"]) + HISTORY_POINTS[d["payment_history"]]
        share = (d["amount"] / total * 100.0) if total > 0 else 0.0
        if share > 20:
            score += 10
        elif share > 10:
            score += 5
        if d["credit_limit_usage_pct"] > 90:
            score += 10
        elif d["credit_limit_usage_pct"] > 75:
            score += 5
        score = min(100, score)
        band = band_for(score)
        pct = inp["provision_pct"][band.lower()]
        rows.append({"customer": d["customer"], "amount": d["amount"],
                     "age_days": d["age_days"], "bucket": age_bucket(d["age_days"]),
                     "payment_history": d["payment_history"],
                     "credit_limit_usage_pct": d["credit_limit_usage_pct"],
                     "share_of_receivables_pct": round(share, 2),
                     "risk_score": score, "risk_band": band,
                     "provision_pct": pct,
                     "expected_provision": round(d["amount"] * pct / 100.0, 2)})
    rows.sort(key=lambda r: (-r["risk_score"], -r["amount"]))
    for i, r in enumerate(rows):
        r["collection_priority"] = i + 1
    by_band = {}
    for band in ("Low", "Medium", "High", "Critical"):
        members = [r for r in rows if r["risk_band"] == band]
        by_band[band] = {"count": len(members),
                         "amount": sum(r["amount"] for r in members),
                         "expected_provision": sum(r["expected_provision"] for r in members)}
    total_prov = sum(r["expected_provision"] for r in rows)
    return {
        "title": "Bad Debt Risk Predictor — %d debtors" % len(rows),
        "total_receivables": total,
        "total_expected_provision": total_prov,
        "provision_pct_used": inp["provision_pct"],
        "provision_defaults_used": inp["provision_defaults_used"],
        "debtors": rows,
        "by_band": by_band,
        "collection_priority_list": [
            {"priority": r["collection_priority"], "customer": r["customer"],
             "amount": r["amount"], "risk_band": r["risk_band"],
             "risk_score": r["risk_score"], "bucket": r["bucket"]}
            for r in rows],
        "footnotes": [
            "SCORING AID ONLY — this is not a credit rating and not financial advice. Scores come only from the age, payment history, concentration and credit-limit usage you entered.",
            "Expected provision uses YOUR provision percentages per band (defaults 2%% / 5%% / 15%% / 40%% for Low / Medium / High / Critical). Defaults are assumptions — change them to match your own policy.",
            "Collection priority is sorted by risk score first, then amount. Chase the top of the list first.",
        ],
    }


def _inr(v):
    return "Rs.%s" % format(round(v, 2), ",.2f")


def export_text(r, fmt):
    lines = [r["title"], "",
             "Total receivables: %s" % _inr(r["total_receivables"]),
             "Total expected provision: %s" % _inr(r["total_expected_provision"]),
             "Provision %% used: %s" % r["provision_pct_used"]]
    for d in r["debtors"]:
        lines.append("#%d %s — %s, score %d (%s), bucket %s, provision %s" % (
            d["collection_priority"], d["customer"], _inr(d["amount"]),
            d["risk_score"], d["risk_band"], d["bucket"],
            _inr(d["expected_provision"])))
    if fmt == "md":
        return "# " + r["title"] + "\n\n" + "\n".join("- " + l for l in lines[1:]) + "\n"
    return "\n".join(lines) + "\n"
