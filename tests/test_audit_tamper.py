"""Hash-chain tampering is reported by the verify command."""

import shutil
from hashlib import sha256
from pathlib import Path

from triagegate.audit import verify_chain
from triagegate.cli import main

_PASSING = Path(__file__).with_name("golden") / "passing"


def copy_passing(tmp_path: Path) -> Path:
    dest = tmp_path / "run"
    shutil.copytree(_PASSING, dest)
    return dest


def audit_lines(run: Path) -> list[bytes]:
    return (run / "audit.jsonl").read_bytes().splitlines()


def write_audit(run: Path, lines: list[bytes]) -> None:
    payload = b"\n".join(lines)
    if lines:
        payload += b"\n"
    (run / "audit.jsonl").write_bytes(payload)


def verify_output(run: Path, capsys) -> tuple[int, str]:
    code = main(["verify", str(run)])
    return code, capsys.readouterr().out


def statuses(output: str) -> dict[str, str]:
    return {line.split()[0]: line.split()[1] for line in output.splitlines()}


def test_copied_golden_passes_verify(tmp_path, capsys):
    run = copy_passing(tmp_path)
    code, output = verify_output(run, capsys)
    assert code == 0
    assert statuses(output) == {f"V{i}": "PASS" for i in range(1, 5)}
    assert verify_chain(run / "audit.jsonl") == (True, None)


def test_edited_early_record_breaks_the_next_link(tmp_path, capsys):
    run = copy_passing(tmp_path)
    lines = audit_lines(run)
    lines[0] = lines[0].replace(b"allowlist", b"rewritten")
    write_audit(run, lines)

    assert verify_chain(run / "audit.jsonl") == (False, 1)
    code, output = verify_output(run, capsys)
    assert code == 1
    assert statuses(output)["V1"] == "PASS"
    assert statuses(output)["V2"] == "FAIL"
    assert "audit hash mismatch on line 2" in output


def test_replaced_genesis_prev_hash_fails_on_first_record(tmp_path, capsys):
    run = copy_passing(tmp_path)
    lines = audit_lines(run)
    lines[0] = lines[0].replace(b'"' + b"0" * 64 + b'"', b'"' + b"1" * 64 + b'"')
    write_audit(run, lines)

    assert verify_chain(run / "audit.jsonl") == (False, 0)
    code, output = verify_output(run, capsys)
    assert code == 1
    assert "audit hash mismatch on line 1" in output
    assert statuses(output)["V2"] == "FAIL"
    assert statuses(output)["V3"] == "FAIL"
    assert statuses(output)["V4"] == "FAIL"


def test_partial_rehash_is_still_detected(tmp_path, capsys):
    """Updating only the next record's prev_hash leaves the rest of the chain broken."""
    run = copy_passing(tmp_path)
    lines = audit_lines(run)
    rewritten = lines[0].replace(b"allowlist", b"rewritten")
    lines[0] = rewritten
    previous = sha256(rewritten).hexdigest().encode()
    old = lines[1].split(b'"prev_hash":"')[1].split(b'"')[0]
    lines[1] = lines[1].replace(old, previous, 1)
    write_audit(run, lines)

    assert verify_chain(run / "audit.jsonl") == (False, 2)
    code, output = verify_output(run, capsys)
    assert code == 1
    assert "audit hash mismatch on line 3" in output


def test_deleted_middle_record_breaks_the_chain(tmp_path, capsys):
    run = copy_passing(tmp_path)
    lines = audit_lines(run)
    del lines[3]
    write_audit(run, lines)

    ok, index = verify_chain(run / "audit.jsonl")
    assert ok is False and index == 3
    code, output = verify_output(run, capsys)
    assert code == 1
    assert "audit hash mismatch on line 4" in output


def test_swapped_records_break_the_chain(tmp_path, capsys):
    run = copy_passing(tmp_path)
    lines = audit_lines(run)
    lines[0], lines[1] = lines[1], lines[0]
    write_audit(run, lines)

    assert verify_chain(run / "audit.jsonl") == (False, 0)
    code, output = verify_output(run, capsys)
    assert code == 1
    assert "audit hash mismatch on line 1" in output


def test_duplicated_record_breaks_the_chain(tmp_path, capsys):
    run = copy_passing(tmp_path)
    lines = audit_lines(run)
    lines.insert(2, lines[2])
    write_audit(run, lines)

    ok, index = verify_chain(run / "audit.jsonl")
    assert ok is False and index is not None
    code, output = verify_output(run, capsys)
    assert code == 1
    assert "audit hash mismatch on line " in output


def test_invalid_audit_line_fails_verify(tmp_path, capsys):
    run = copy_passing(tmp_path)
    lines = audit_lines(run)
    lines[2] = b"{not-json"
    write_audit(run, lines)

    assert verify_chain(run / "audit.jsonl") == (False, 2)
    code, output = verify_output(run, capsys)
    assert code == 1
    assert "invalid audit record on line 3" in output
    assert statuses(output)["V1"] == "PASS"
    for check_id in ("V2", "V3", "V4"):
        assert statuses(output)[check_id] == "FAIL"


def test_wiped_audit_log_fails_state_backing_check(tmp_path, capsys):
    run = copy_passing(tmp_path)
    write_audit(run, [])

    assert verify_chain(run / "audit.jsonl") == (True, None)
    code, output = verify_output(run, capsys)
    assert code == 1
    assert statuses(output) == {"V1": "PASS", "V2": "FAIL", "V3": "PASS", "V4": "PASS"}
    assert "state changes without an allow record" in output
