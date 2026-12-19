# plan-evidence-check

Check that every claim in an inspectable plan is backed by fresh, sourced,
confident evidence — before a human is asked to approve it.

Part of a series of small tools for trustworthy, human-in-the-loop agents:
a plan should not just *state* that the balance covers the refund or the
address is current; it should cite evidence a reviewer can inspect.

## What it checks

- A step with **no claims** is unverifiable (warning).
- A claim with **no evidence** is a blocker on a high-risk or irreversible
  step, a warning otherwise.
- Evidence needs a **named source** and a valid, non-future **date**;
  a broken citation does not count as support.
- Evidence older than `--max-age-days` (default 90) is **stale** — a
  warning, and a blocker past twice that age on a strict step.
- The best usable evidence must clear a **confidence bar**: 0.8 for
  high-risk/irreversible steps, 0.6 otherwise.

## Usage

```bash
python3 plan_evidence_check.py examples/supported-plan.json
python3 plan_evidence_check.py examples/unsupported-plan.json --json
python3 plan_evidence_check.py plan.json --max-age-days 30
```

Exit codes: `0` SUPPORTED, `1` REVIEW (warnings only),
`2` UNSUPPORTED (a blocker exists), `3` bad input.

## Input format

```json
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
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```

Standard library only.
