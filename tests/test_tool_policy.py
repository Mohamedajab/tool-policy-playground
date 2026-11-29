import json
import subprocess
import sys
from pathlib import Path

import pytest
from tool_policy import decide, validate_policy

POLICY = {"default": "deny", "rules": [
    {"id": "read-docs", "effect": "allow", "action": "document:read", "resource": "docs/*"},
    {"id": "protect-private", "effect": "deny", "action": "*", "resource": "docs/private/*"},
]}


def test_matching_allow_rule():
    result = decide(POLICY, {"request_id": "1", "action": "document:read", "resource": "docs/guide.txt"})
    assert result["decision"] == "allow"
    assert result["rule_id"] == "read-docs"


def test_explicit_deny_wins():
    result = decide(POLICY, {"action": "document:read", "resource": "docs/private/notes.txt"})
    assert result["decision"] == "deny"
    assert result["rule_id"] == "protect-private"


def test_unmatched_request_is_denied():
    assert decide(POLICY, {"action": "email:send", "resource": "mail/a"})["reason"] == "default deny"


def test_invalid_policy_is_rejected():
    with pytest.raises(ValueError, match="default=deny"):
        validate_policy({"default": "allow", "rules": []})


@pytest.mark.parametrize("value", [None, [], "invalid", True])
def test_non_object_policy_is_rejected(value):
    with pytest.raises(ValueError, match="policy needs"):
        validate_policy(value)


@pytest.mark.parametrize("value", [None, [], "invalid", True])
def test_non_object_rule_is_rejected(value):
    with pytest.raises(ValueError, match="rule"):
        validate_policy({"default": "deny", "rules": [value]})


def test_non_string_effect_is_rejected():
    with pytest.raises(ValueError, match="effect"):
        validate_policy({"default": "deny", "rules": [{"effect": []}]})


@pytest.mark.parametrize("value", [None, [], "invalid", True])
def test_non_object_request_is_rejected(value):
    with pytest.raises(ValueError, match="request needs"):
        decide(POLICY, value)


def test_cli_reports_invalid_request_line_without_traceback(tmp_path):
    policy = tmp_path / "policy.json"
    policy.write_text(json.dumps(POLICY), encoding="utf-8")
    requests = tmp_path / "requests.jsonl"
    requests.write_text('{"action":"read","resource":"docs/a"}\nnull\n', encoding="utf-8")
    script = Path(__file__).resolve().parents[1] / "tool_policy.py"

    result = subprocess.run(
        [sys.executable, str(script), str(policy), str(requests)],
        capture_output=True, text=True,
    )

    assert result.returncode == 1
    assert result.stderr.strip() == "line 2: request needs string action and resource"
