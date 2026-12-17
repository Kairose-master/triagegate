"""Malformed policy files are rejected before any agent run."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from triagegate.cli import main
from triagegate.policy import load_policy

ROOT = Path(__file__).resolve().parents[1]


def write_policy(tmp_path: Path, payload: str) -> Path:
    path = tmp_path / "policy.json"
    path.write_text(payload, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("payload", "location", "error_type"),
    [
        ("", (), "json_invalid"),
        ("{", (), "json_invalid"),
        ("[]", (), "model_type"),
        ("null", (), "model_type"),
        ("{}", ("allowed_labels",), "missing"),
        ('{"allowed_labels": "bug"}', ("allowed_labels",), "list_type"),
        ('{"allowed_labels": [1]}', ("allowed_labels", 0), "string_type"),
        (
            '{"allowed_labels": ["bug"], "close_allowed_categories": ["nope"]}',
            ("close_allowed_categories", 0),
            "literal_error",
        ),
        (
            '{"allowed_labels": ["bug"], "close_allowed_categories": "spam"}',
            ("close_allowed_categories",),
            "list_type",
        ),
        (
            '{"allowed_labels": ["bug"], "deny_writes_on_security": null}',
            ("deny_writes_on_security",),
            "bool_type",
        ),
    ],
)
def test_load_policy_rejects_malformed_files(tmp_path, payload, location, error_type):
    path = write_policy(tmp_path, payload)
    with pytest.raises(ValidationError) as caught:
        load_policy(path)
    assert any(
        err["loc"] == location and err["type"] == error_type for err in caught.value.errors()
    )


def test_load_policy_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_policy(tmp_path / "missing.json")


def test_load_policy_directory(tmp_path):
    with pytest.raises(OSError):
        load_policy(tmp_path)


def test_minimal_policy_still_loads(tmp_path):
    path = write_policy(tmp_path, json.dumps({"allowed_labels": []}))
    policy = load_policy(path)
    assert policy.allowed_labels == []
    assert policy.close_requires_flag is True
    assert policy.close_allowed_categories == ["spam"]
    assert policy.deny_writes_on_security is True


def test_cli_run_rejects_malformed_policy_before_agent(tmp_path, monkeypatch, capsys):
    def refuse(*args, **kwargs):
        raise AssertionError("agent constructed")

    monkeypatch.setattr("triagegate.agent_factory.Agent", refuse)
    policy = write_policy(tmp_path, "{")
    out = tmp_path / "out"

    code = main(
        [
            "run",
            "--issues",
            str(ROOT / "fixtures" / "issues.json"),
            "--policy",
            str(policy),
            "--patterns",
            str(ROOT / "policies" / "secret_patterns.json"),
            "--session",
            "malformed-policy",
            "--out",
            str(out),
        ]
    )

    assert code == 1
    assert not out.exists()
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith("triagegate:")
