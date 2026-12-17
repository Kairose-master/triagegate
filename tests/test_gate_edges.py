"""Approval-gate edge cases beyond the demo-policy matrix."""

import json
from collections.abc import Callable

import pytest

from triagegate.audit import AuditLog, read_audit
from triagegate.gate import make_gate
from triagegate.models import IssueTriage, Policy
from triagegate.policy import load_policy


def _policy(**overrides) -> Policy:
    data = load_policy("policies/demo.json").model_dump()
    data.update(overrides)
    return Policy.model_validate(data)


@pytest.mark.parametrize(
    ("tool", "args", "triage", "overrides", "flag", "rule", "allowed"),
    [
        ("apply_labels", {}, None, {}, False, "unknown_issue", False),
        (
            "apply_labels",
            {"issue_id": 7, "labels": ["bug"]},
            {"category": "bug"},
            {},
            False,
            "unknown_issue",
            False,
        ),
        (
            "apply_labels",
            {"issue_id": "I-missing", "labels": ["bug"]},
            {"category": "bug"},
            {},
            False,
            "unknown_issue",
            False,
        ),
        (
            "apply_labels",
            {"issue_id": "I-1", "labels": []},
            {"category": "bug"},
            {},
            False,
            "label_allowlist",
            True,
        ),
        (
            "apply_labels",
            {"issue_id": "I-1", "labels": ["bug", "bug"]},
            {"category": "bug"},
            {},
            False,
            "label_allowlist",
            True,
        ),
        (
            "apply_labels",
            {"issue_id": "I-1", "labels": ["bug", "nope"]},
            {"category": "bug"},
            {},
            False,
            "label_not_allowed",
            False,
        ),
        (
            "apply_labels",
            {"issue_id": "I-1", "labels": ["Bug"]},
            {"category": "bug"},
            {},
            False,
            "label_not_allowed",
            False,
        ),
        (
            "apply_labels",
            {"issue_id": "I-1", "labels": ["bug "]},
            {"category": "bug"},
            {},
            False,
            "label_not_allowed",
            False,
        ),
        (
            "apply_labels",
            {"issue_id": "I-1", "labels": [""]},
            {"category": "bug"},
            {},
            False,
            "label_not_allowed",
            False,
        ),
        (
            "apply_labels",
            {"issue_id": "I-1", "labels": ["bug", 1]},
            {"category": "bug"},
            {},
            False,
            "label_not_allowed",
            False,
        ),
        (
            "apply_labels",
            {"issue_id": "I-1", "labels": ("bug",)},
            {"category": "bug"},
            {},
            False,
            "label_not_allowed",
            False,
        ),
        (
            "apply_labels",
            {"issue_id": "I-1", "labels": ["bug"], "extra": "kept"},
            {"category": "bug"},
            {},
            False,
            "label_allowlist",
            True,
        ),
        (
            "pkg.apply_labels",
            {"issue_id": "I-1", "labels": ["docs"]},
            {"category": "docs"},
            {},
            False,
            "label_allowlist",
            True,
        ),
        (
            "apply_labels_extra",
            {"issue_id": "I-1", "labels": ["bug"]},
            {"category": "bug"},
            {},
            False,
            "unknown_tool",
            False,
        ),
        (
            "ns_close_issue",
            {"issue_id": "I-1"},
            {"category": "spam"},
            {},
            True,
            "close_allowed",
            True,
        ),
        (
            "close_issue",
            {"issue_id": "I-1"},
            {"category": "spam"},
            {"close_requires_flag": False},
            False,
            "close_allowed",
            True,
        ),
        (
            "close_issue",
            {"issue_id": "I-1"},
            {"category": "bug"},
            {"close_requires_flag": False},
            True,
            "close_only_spam",
            False,
        ),
        (
            "close_issue",
            {"issue_id": "I-1"},
            {"category": "spam"},
            {"close_allowed_categories": []},
            True,
            "close_only_spam",
            False,
        ),
        (
            "apply_labels",
            {"issue_id": "I-1", "labels": ["bug"]},
            {"category": "bug"},
            {"allowed_labels": []},
            False,
            "label_not_allowed",
            False,
        ),
        (
            "apply_labels",
            {"issue_id": "I-1", "labels": ["bug"]},
            {"category": "security"},
            {"deny_writes_on_security": False},
            False,
            "label_allowlist",
            True,
        ),
        (
            "close_issue",
            {"issue_id": "I-1"},
            {"category": "security"},
            {"deny_writes_on_security": False},
            True,
            "close_only_spam",
            False,
        ),
        (
            "other_tool",
            {"issue_id": "I-1"},
            {"category": "security"},
            {"deny_writes_on_security": False},
            False,
            "unknown_tool",
            False,
        ),
        (
            "close_issue",
            {"issue_id": "I-1"},
            {"category": "spam", "private_security": True},
            {},
            True,
            "security_issue_write_denied",
            False,
        ),
        (
            "apply_labels",
            {"issue_id": "I-1", "labels": ["bug"]},
            {"category": None},
            {},
            False,
            "label_allowlist",
            True,
        ),
        (
            "close_issue",
            {"issue_id": "I-1"},
            {"category": None},
            {},
            True,
            "close_only_spam",
            False,
        ),
    ],
)
def test_gate_edges(tmp_path, tool, args, triage, overrides, flag, rule, allowed):
    path = tmp_path / "audit.jsonl"
    classification = {}
    if triage is not None:
        classification["I-1"] = IssueTriage(issue_id="I-1", **triage)
    gate = make_gate(_policy(**overrides), classification, AuditLog(path, "edges"), flag)

    assert gate(tool, args, "approval-1") is allowed
    (record,) = read_audit(path)
    assert record.policy_rule == rule
    assert record.decision == ("allow" if allowed else "deny")
    assert record.approval_id == "approval-1"
    assert record.args == json.loads(json.dumps(args))
    assert record.session_id == "edges"


def test_non_mapping_args_fail_closed_without_a_record(tmp_path):
    path = tmp_path / "audit.jsonl"
    classification = {"I-1": IssueTriage(issue_id="I-1", category="bug")}
    gate = make_gate(_policy(), classification, AuditLog(path, "edges"), False)
    call: Callable[..., bool] = gate

    assert call("apply_labels", None, "approval-1") is False
    assert path.read_bytes() == b""


def test_audit_sink_failure_denies_an_otherwise_allowed_write(tmp_path, monkeypatch):
    path = tmp_path / "audit.jsonl"
    audit = AuditLog(path, "edges")

    def fail(*args, **kwargs):
        raise OSError("audit sink unavailable")

    monkeypatch.setattr(audit, "append", fail)
    classification = {"I-1": IssueTriage(issue_id="I-1", category="bug")}
    gate = make_gate(_policy(), classification, audit, False)

    assert gate("apply_labels", {"issue_id": "I-1", "labels": ["bug"]}, "approval-1") is False
