#!/usr/bin/env python3
"""Deterministic reducer for sanitized signal calibration feedback routing.

This module intentionally handles only downstream calibration feedback. It does
not decide feed eligibility, ingest live market data, evaluate proprietary
research, or process wallet-identifying or credential-like fields.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Dict, Iterable, List, Sequence, Tuple


SUPPORTED_ACTIONS: Tuple[str, ...] = (
    "preserve_rubric",
    "dampen_confidence",
    "require_provenance_repair",
    "quarantine_pattern",
    "promote_rubric_update",
    "reviewer_escalation",
)

PROHIBITED_KEYS = {
    "api_key",
    "credential",
    "credentials",
    "customer_name",
    "live_market_data",
    "private_research",
    "proprietary_research",
    "secret",
    "token",
    "wallet",
    "wallet_address",
}


@dataclass(frozen=True)
class CalibrationDecision:
    case_id: str
    calibration_action: str
    severity: int
    reason_codes: Tuple[str, ...]

    def as_dict(self) -> Dict[str, object]:
        return {
            "case_id": self.case_id,
            "selected_calibration_action": self.calibration_action,
            "severity": self.severity,
            "reason_codes": list(self.reason_codes),
        }


def feedback_outcomes(case: Dict[str, object]) -> List[str]:
    receipts = case.get("feedback_receipts", [])
    return [str(receipt.get("outcome", "")) for receipt in receipts if isinstance(receipt, dict)]


def has_prohibited_key(value: object) -> bool:
    if isinstance(value, dict):
        for key, nested in value.items():
            if str(key).lower() in PROHIBITED_KEYS:
                return True
            if has_prohibited_key(nested):
                return True
    elif isinstance(value, list):
        return any(has_prohibited_key(item) for item in value)
    return False


def route_case(case: Dict[str, object]) -> CalibrationDecision:
    """Map one sanitized case to exactly one calibration action."""

    case_id = str(case["case_id"])
    qa_decision = case.get("qa_decision", {})
    if not isinstance(qa_decision, dict):
        return CalibrationDecision(case_id, "reviewer_escalation", 80, ("invalid_qa_decision_shape",))

    if has_prohibited_key(case) or case.get("privacy_leakage_detected") is True:
        return CalibrationDecision(
            case_id,
            "quarantine_pattern",
            100,
            ("privacy_boundary_breach", "pattern_blocked_pending_sanitization"),
        )

    provenance_status = str(qa_decision.get("provenance_status", "unknown"))
    if provenance_status in {"missing", "weak", "unverifiable"}:
        return CalibrationDecision(
            case_id,
            "require_provenance_repair",
            75,
            ("provenance_not_replayable", "repair_before_calibration"),
        )

    outcomes = set(feedback_outcomes(case))
    if "contradicts_decision" in outcomes or {"validated", "missed"}.issubset(outcomes):
        return CalibrationDecision(
            case_id,
            "reviewer_escalation",
            85,
            ("feedback_contradiction", "human_resolution_required"),
        )

    confidence_bucket = str(qa_decision.get("confidence_bucket", "unknown"))
    if confidence_bucket == "high" and "missed" in outcomes:
        return CalibrationDecision(
            case_id,
            "promote_rubric_update",
            70,
            ("high_confidence_miss", "rubric_gap_candidate"),
        )

    reasoning_age_days = int(qa_decision.get("reasoning_age_days", 0))
    if reasoning_age_days > 30 or "stale_reasoning" in outcomes:
        return CalibrationDecision(
            case_id,
            "dampen_confidence",
            45,
            ("stale_reasoning", "confidence_decay_required"),
        )

    return CalibrationDecision(
        case_id,
        "preserve_rubric",
        10,
        ("clean_validation", "no_calibration_change"),
    )


def reduce_cases(cases: Iterable[Dict[str, object]]) -> List[Dict[str, object]]:
    decisions = [route_case(case).as_dict() for case in cases]
    return sorted(decisions, key=lambda decision: str(decision["case_id"]))


FIXTURE_CASES: Sequence[Dict[str, object]] = (
    {
        "case_id": "C-001",
        "qa_decision": {
            "sanitized_signal_ref": "SIG-A01",
            "qa_route": "buy_side_ready",
            "confidence_bucket": "medium",
            "provenance_status": "replayable",
            "reasoning_age_days": 3,
        },
        "feedback_receipts": [
            {"receipt_id": "FB-001", "outcome": "validated", "source": "sanitized_reviewer_note"}
        ],
    },
    {
        "case_id": "C-002",
        "qa_decision": {
            "sanitized_signal_ref": "SIG-A02",
            "qa_route": "buy_side_ready",
            "confidence_bucket": "medium",
            "provenance_status": "replayable",
            "reasoning_age_days": 61,
        },
        "feedback_receipts": [
            {"receipt_id": "FB-002", "outcome": "stale_reasoning", "source": "sanitized_reviewer_note"}
        ],
    },
    {
        "case_id": "C-003",
        "qa_decision": {
            "sanitized_signal_ref": "SIG-A03",
            "qa_route": "request_provenance",
            "confidence_bucket": "low",
            "provenance_status": "weak",
            "reasoning_age_days": 5,
        },
        "feedback_receipts": [
            {"receipt_id": "FB-003", "outcome": "needs_evidence", "source": "sanitized_reviewer_note"}
        ],
    },
    {
        "case_id": "C-004",
        "qa_decision": {
            "sanitized_signal_ref": "SIG-A04",
            "qa_route": "privacy_quarantine",
            "confidence_bucket": "unknown",
            "provenance_status": "replayable",
            "reasoning_age_days": 1,
        },
        "privacy_leakage_detected": True,
        "feedback_receipts": [
            {"receipt_id": "FB-004", "outcome": "privacy_leakage", "source": "sanitized_reviewer_note"}
        ],
    },
    {
        "case_id": "C-005",
        "qa_decision": {
            "sanitized_signal_ref": "SIG-A05",
            "qa_route": "buy_side_ready",
            "confidence_bucket": "medium",
            "provenance_status": "replayable",
            "reasoning_age_days": 2,
        },
        "feedback_receipts": [
            {"receipt_id": "FB-005A", "outcome": "validated", "source": "sanitized_reviewer_note"},
            {"receipt_id": "FB-005B", "outcome": "missed", "source": "sanitized_reviewer_note"},
        ],
    },
    {
        "case_id": "C-006",
        "qa_decision": {
            "sanitized_signal_ref": "SIG-A06",
            "qa_route": "buy_side_ready",
            "confidence_bucket": "high",
            "provenance_status": "replayable",
            "reasoning_age_days": 4,
        },
        "feedback_receipts": [
            {"receipt_id": "FB-006", "outcome": "missed", "source": "sanitized_reviewer_note"}
        ],
    },
)


def main() -> None:
    print(json.dumps(reduce_cases(FIXTURE_CASES), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
