#!/usr/bin/env python3
"""Sim tests for bad-debt-risk-predictor (no server). Run: python3 test_sim.py"""
import sys

import debt_engine as E

PASSED = 0
FAILED = []


def check(name, cond, extra=""):
    global PASSED
    if cond:
        PASSED += 1
    else:
        FAILED.append("%s %s" % (name, extra))


def base(**kw):
    d = {"debtors": [
        {"customer": "OnTime Co", "amount": 100000, "age_days": 10,
         "payment_history": "on-time", "credit_limit_usage_pct": 40},
        {"customer": "Slow Payer", "amount": 50000, "age_days": 45,
         "payment_history": "sometimes-late", "credit_limit_usage_pct": 80},
        {"customer": "Old Debt Ltd", "amount": 80000, "age_days": 100,
         "payment_history": "often-late", "credit_limit_usage_pct": 95},
        {"customer": "Gone Dark", "amount": 30000, "age_days": 200,
         "payment_history": "defaulted", "credit_limit_usage_pct": 100},
    ]}
    d.update(kw)
    return d


def main():
    r = E.build(E.parse_inputs(base()))
    by = {d["customer"]: d for d in r["debtors"]}
    # OnTime: age 0 + hist 0 + share 100000/260000=38.5% -> +10 = 10 -> Low
    check("OnTime score 10", by["OnTime Co"]["risk_score"] == 10, str(by["OnTime Co"]["risk_score"]))
    check("OnTime Low", by["OnTime Co"]["risk_band"] == "Low")
    check("OnTime bucket 0-30", by["OnTime Co"]["bucket"] == "0-30 days")
    check("OnTime provision 2%", by["OnTime Co"]["expected_provision"] == 2000.0)
    # Slow: age 15 + hist 10 + share 19.2% -> +5 + usage 80 -> +5 = 35 -> Medium
    check("Slow score 35", by["Slow Payer"]["risk_score"] == 35, str(by["Slow Payer"]["risk_score"]))
    check("Slow Medium", by["Slow Payer"]["risk_band"] == "Medium")
    check("Slow bucket 31-60", by["Slow Payer"]["bucket"] == "31-60 days")
    check("Slow provision 5%", by["Slow Payer"]["expected_provision"] == 2500.0)
    # Old: age 45 + hist 25 + share 30.8% -> +10 + usage 95 -> +10 = 90 -> Critical
    check("Old score 90", by["Old Debt Ltd"]["risk_score"] == 90, str(by["Old Debt Ltd"]["risk_score"]))
    check("Old Critical", by["Old Debt Ltd"]["risk_band"] == "Critical")
    check("Old bucket 90+", by["Old Debt Ltd"]["bucket"] == "90+ days")
    check("Old provision 40%", by["Old Debt Ltd"]["expected_provision"] == 32000.0)
    # Gone Dark: 45+40+ share 11.5% -> +5 + usage 100 -> +10 = 100 capped
    check("Gone Dark score 100", by["Gone Dark"]["risk_score"] == 100, str(by["Gone Dark"]["risk_score"]))
    check("Gone Dark Critical", by["Gone Dark"]["risk_band"] == "Critical")
    check("priority 1 is Gone Dark", r["debtors"][0]["customer"] == "Gone Dark")
    check("priority order", [d["collection_priority"] for d in r["debtors"]] == [1, 2, 3, 4])
    check("total receivables 260000", r["total_receivables"] == 260000.0)
    check("total provision 48500", r["total_expected_provision"] == 2000 + 2500 + 32000 + 12000.0, str(r["total_expected_provision"]))
    check("Critical band amount 110000", r["by_band"]["Critical"]["amount"] == 110000.0)
    check("Low band count 1", r["by_band"]["Low"]["count"] == 1)
    check("defaults used flag", r["provision_defaults_used"] is True)
    # custom provision %
    r2 = E.build(E.parse_inputs(base(provision_pct={"critical": 50, "low": 0})))
    by2 = {d["customer"]: d for d in r2["debtors"]}
    check("custom critical 50%", by2["Old Debt Ltd"]["expected_provision"] == 40000.0)
    check("custom low 0%", by2["OnTime Co"]["expected_provision"] == 0.0)
    check("defaults flag false", r2["provision_defaults_used"] is False)
    # age bucket boundaries
    for age, bucket in [(30, "0-30 days"), (31, "31-60 days"), (60, "31-60 days"),
                        (61, "61-90 days"), (90, "61-90 days"), (91, "90+ days")]:
        check("bucket %d -> %s" % (age, bucket), E.age_bucket(age) == bucket)
    # band boundaries
    for score, band in [(0, "Low"), (19, "Low"), (20, "Medium"), (39, "Medium"),
                        (40, "High"), (64, "High"), (65, "Critical"), (100, "Critical")]:
        check("band %d -> %s" % (score, band), E.band_for(score) == band)
    # validation
    for bad, why in [
        (base(debtors=[]), "empty debtors"),
        (base(debtors=[{"customer": "A", "amount": -1, "age_days": 1, "payment_history": "on-time"}]), "negative amount"),
        (base(debtors=[{"customer": "A", "amount": 1, "age_days": -1, "payment_history": "on-time"}]), "negative age"),
        (base(debtors=[{"customer": "A", "amount": 1, "age_days": 1, "payment_history": "never"}]), "bad history"),
        (base(debtors=[{"customer": "A", "amount": 1, "age_days": 1, "payment_history": "on-time", "credit_limit_usage_pct": 201}]), "usage > 200"),
        (base(provision_pct={"low": 101}), "provision > 100"),
        ("nope", "non-dict"),
    ]:
        try:
            E.parse_inputs(bad)
            check("reject: " + why, False, "no ValueError")
        except ValueError:
            check("reject: " + why, True)
    md = E.export_text(r, "md")
    check("export has Gone Dark", "Gone Dark" in md)
    check("export txt has 260,000", "260,000" in E.export_text(r, "txt"))
    print("%d passed, %d failed" % (PASSED, len(FAILED)))
    for f in FAILED:
        print("FAIL:", f)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
