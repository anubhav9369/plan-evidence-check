#!/usr/bin/env python3
"""Check that claims in an inspectable plan are backed by evidence.

A plan a human is asked to approve usually rests on claims: "this address
is current", "the balance covers the refund", "the policy allows this".
This tool checks each claim actually cites evidence, and that the evidence
is sourced, dated, fresh enough, and confident enough for the step's risk.

Input JSON:
{
  "plan_id": "refund-batch-12",
  "reference_date": "2026-12-19",
  "steps": [
    {"id": "s1", "title": "Issue refunds", "risk": "high",
     "irreversible": true,
     "claims": [
       {"text": "Balance covers the batch",
        "evidence": [{"source": "bank statement", "date": "2026-12-18",
                      "confidence": 0.95}]}
     ]}
  ]
}

Rules:
- A step with no claims is unverifiable (warning).
- A claim with no evidence is a blocker on a high-risk or irreversible
  step, a warning otherwise.
- Evidence needs a named source and a valid, non-future date; a broken
  citation does not count as support.
- Evidence older than --max-age-days (default 90) is stale: warning, and
  a blocker past twice that age on a high-risk/irreversible step.
- The best usable evidence must clear a confidence bar: 0.8 for
  high-risk/irreversible steps, 0.6 otherwise.

Verdict: SUPPORTED (exit 0), REVIEW (warnings only, exit 1),
UNSUPPORTED (any blocker, exit 2). Usage / bad input exits 3.
"""
import argparse
import json
import sys
from datetime import date

HIGH_BAR = 0.8
LOW_BAR = 0.6


def parse_date(value):
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def is_strict(step):
    return bool(step.get("irreversible")) or str(step.get("risk", "")).lower() == "high"


def check(plan, max_age_days=90):
    """Return (verdict, findings). Findings: dicts with level/step/claim/message."""
    findings = []

    def add(level, step_id, claim, message):
        findings.append({"level": level, "step": step_id,
                         "claim": claim, "message": message})

    if not isinstance(plan, dict) or not isinstance(plan.get("steps"), list):
        raise ValueError("plan must be an object with a 'steps' list")
    ref = parse_date(plan.get("reference_date")) or date.today()

    for step in plan["steps"]:
        if not isinstance(step, dict):
            raise ValueError("each step must be an object")
        sid = str(step.get("id") or "?")
        strict = is_strict(step)
        claims = step.get("claims") or []
        if not claims:
            add("warning", sid, None,
                "step makes no claims, so nothing about it can be verified")
            continue
        for claim in claims:
            text = str((claim or {}).get("text") or "(unnamed claim)")
            evidence = (claim or {}).get("evidence") or []
            if not evidence:
                add("blocker" if strict else "warning", sid, text,
                    "claim has no evidence")
                continue
            usable = []
            for ev in evidence:
                ev = ev or {}
                source = str(ev.get("source") or "").strip()
                when = parse_date(ev.get("date"))
                if not source:
                    add("warning", sid, text, "evidence has no named source")
                    continue
                if when is None:
                    add("warning", sid, text,
                        f"evidence from {source!r} has no valid date")
                    continue
                if when > ref:
                    add("warning", sid, text,
                        f"evidence from {source!r} is dated in the future "
                        f"({when.isoformat()} after {ref.isoformat()})")
                    continue
                age = (ref - when).days
                if age > max_age_days:
                    level = "blocker" if (strict and age > 2 * max_age_days) else "warning"
                    add(level, sid, text,
                        f"evidence from {source!r} is {age} days old "
                        f"(limit {max_age_days})")
                try:
                    conf = float(ev.get("confidence"))
                except (TypeError, ValueError):
                    conf = None
                usable.append((source, age, conf))
            if not usable:
                add("blocker" if strict else "warning", sid, text,
                    "no usable evidence (every citation was broken)")
                continue
            bar = HIGH_BAR if strict else LOW_BAR
            best = max((c for _, _, c in usable if c is not None), default=None)
            if best is None:
                add("warning", sid, text, "evidence carries no confidence score")
            elif best < bar:
                add("blocker" if strict else "warning", sid, text,
                    f"best evidence confidence {best:.2f} is below the "
                    f"{bar:.2f} bar for this step")

    if any(f["level"] == "blocker" for f in findings):
        verdict = "UNSUPPORTED"
    elif findings:
        verdict = "REVIEW"
    else:
        verdict = "SUPPORTED"
    return verdict, findings


def render(plan, verdict, findings):
    lines = [f"Plan: {plan.get('plan_id') or '(unnamed)'}",
             f"Verdict: {verdict}"]
    if not findings:
        lines.append("Every claim is backed by fresh, sourced evidence.")
    for f in findings:
        where = f"step {f['step']}"
        if f["claim"]:
            where += f", claim {f['claim']!r}"
        lines.append(f"- [{f['level']}] {where}: {f['message']}")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("plan", help="path to plan JSON, or - for stdin")
    parser.add_argument("--max-age-days", type=int, default=90)
    parser.add_argument("--json", action="store_true", dest="as_json")
    args = parser.parse_args(argv)
    try:
        raw = sys.stdin.read() if args.plan == "-" else open(args.plan).read()
        plan = json.loads(raw)
        verdict, findings = check(plan, max_age_days=args.max_age_days)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 3
    if args.as_json:
        print(json.dumps({"plan_id": plan.get("plan_id"), "verdict": verdict,
                          "findings": findings}, indent=2))
    else:
        print(render(plan, verdict, findings))
    return {"SUPPORTED": 0, "REVIEW": 1, "UNSUPPORTED": 2}[verdict]


if __name__ == "__main__":
    raise SystemExit(main())
