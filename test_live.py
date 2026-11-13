#!/usr/bin/env python3
"""Live-server tests for bad-debt-risk-predictor.

Run: python3 test_live.py
Starts app.py on a scratch port, exercises the real HTTP endpoints
(calc / save / list / open / export / delete / status / 400s),
then shuts the server down. No LLM key needed (rule mode).
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
PORT = 8953
URL = "http://127.0.0.1:%d" % PORT

PASSED = 0
FAILED = []


def check(name, cond, extra=""):
    global PASSED
    if cond:
        PASSED += 1
    else:
        FAILED.append("%s %s" % (name, extra))


def req(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    r = urllib.request.Request(URL + path, data=data, method=method,
                               headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=10) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def _get(d, path):
    cur = d
    for part in path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(part)
        else:
            return None
    return cur


def main():
    env = dict(os.environ, PORT=str(PORT))
    proc = subprocess.Popen([sys.executable, "app.py"], cwd=BASE, env=env,
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                status, _ = req("GET", "/api/status")
                if status == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            check("server boots", False, "no /api/status after 5s")
            return 1
        check("status ok", status == 200)
        status, body = req("GET", "/")
        check("index serves", status == 200 and b"Bad Debt Risk Predictor" in body and b"Scoring aid" in body)
        status, body = req("POST", "/api/calc", {"debtors": [{"customer": "OnTime Co", "amount": 100000, "age_days": 10, "payment_history": "on-time", "credit_limit_usage_pct": 40}, {"customer": "Slow Payer", "amount": 50000, "age_days": 45, "payment_history": "sometimes-late", "credit_limit_usage_pct": 80}, {"customer": "Old Debt Ltd", "amount": 80000, "age_days": 100, "payment_history": "often-late", "credit_limit_usage_pct": 95}, {"customer": "Gone Dark", "amount": 30000, "age_days": 200, "payment_history": "defaulted", "credit_limit_usage_pct": 100}]})
        check("calc 200", status == 200, str(status) + " " + body[:200].decode(errors="replace"))
        j = json.loads(body)
        val = _get(j["result"], "total_expected_provision")
        check("calc value total_expected_provision == 48500",
              val is not None and abs(val - 48500) < 0.05 if isinstance(val, (int, float)) else val == 48500,
              str(val))
        status, body = req("POST", "/api/calc", {})
        check("bad input 400s", status == 400, str(status))
        status, body = req("POST", "/api/save", {"result": j["result"]})
        check("save 200", status == 200, str(status))
        eid = json.loads(body)["id"]
        status, body = req("GET", "/api/items")
        check("list shows saved", status == 200 and eid.encode() in body)
        status, body = req("GET", "/api/item/" + eid)
        check("open saved", status == 200 and eid.encode() in body)
        status, body = req("GET", "/api/export/" + eid + "?fmt=md")
        check("export md", status == 200 and len(body) > 20)
        status, body = req("GET", "/api/export/" + eid + "?fmt=json")
        check("export json", status == 200)
        status, body = req("GET", "/api/export/" + eid + "?fmt=zzz")
        check("export bad fmt 400s", status == 400)
        status, body = req("POST", "/api/delete", {"id": eid})
        check("delete ok", status == 200)
        status, body = req("GET", "/api/item/" + eid)
        check("deleted gone", status == 404)
        status, body = req("POST", "/api/calc", "not a dict")
        check("non-dict body 400s", status == 400)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
    print("%d passed, %d failed" % (PASSED, len(FAILED)))
    for f in FAILED:
        print("FAIL:", f)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
