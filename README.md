# Signal Calibration Feedback Router

Self-contained deterministic Python reducer for downstream signal calibration feedback routing. It consumes sanitized signal QA decisions plus sanitized feedback receipts and emits one calibration action per case.

## Scope

This repository focuses only on downstream calibration feedback routing after feed eligibility and signal decision-log QA have already happened. It does not ingest live market data, proprietary research, wallet-identifying data, credentials, private task artifacts, or external services.

## Actions

The reducer emits exactly one `selected_calibration_action` for each case:

- `preserve_rubric`
- `dampen_confidence`
- `require_provenance_repair`
- `quarantine_pattern`
- `promote_rubric_update`
- `reviewer_escalation`

## Input Shape

Each fixture case is embedded in `signal_calibration_feedback_router.py` and uses only sanitized fields:

- `case_id`
- `qa_decision.sanitized_signal_ref`
- `qa_decision.qa_route`
- `qa_decision.confidence_bucket`
- `qa_decision.provenance_status`
- `qa_decision.reasoning_age_days`
- `feedback_receipts[].receipt_id`
- `feedback_receipts[].outcome`
- `feedback_receipts[].source`
- optional `privacy_leakage_detected`

The code also guards against prohibited key names such as credential, token, wallet, live market data, and proprietary research markers.

## Routing Precedence

Rules are deterministic and evaluated in this order:

1. Privacy leakage or prohibited input keys -> `quarantine_pattern`
2. Missing, weak, or unverifiable provenance -> `require_provenance_repair`
3. Contradictory feedback -> `reviewer_escalation`
4. High-confidence miss -> `promote_rubric_update`
5. Stale reasoning -> `dampen_confidence`
6. Otherwise clean validation -> `preserve_rubric`

## Output Contract

Running the script prints stable JSON sorted by `case_id`. Each decision contains:

- `case_id`
- `selected_calibration_action`
- `severity`
- `reason_codes`

## Usage

```bash
python signal_calibration_feedback_router.py
```

No third-party packages, credentials, network access, data files, or environment variables are required.

## Fixtures

The embedded sanitized fixtures cover:

- clean validation
- stale reasoning
- weak provenance
- privacy leakage
- contradictory feedback
- high-confidence miss

## Sanitization Posture

All examples use generic IDs and reviewer-note placeholders. The repository intentionally excludes live market data, wallet identifiers, customer data, proprietary research, credentials, private server paths, and private task artifacts.
