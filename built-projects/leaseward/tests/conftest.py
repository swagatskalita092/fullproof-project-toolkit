import pytest

from leaseward import tenancy


@pytest.fixture(autouse=True)
def audit_settings(monkeypatch, tmp_path):
    monkeypatch.setenv("LEASEWARD_AUDIT_KEY", "test-only-key-" + "x" * 32)
    monkeypatch.setenv("LEASEWARD_ANCHOR_PATH", str(tmp_path / "anchors.jsonl"))


@pytest.fixture
def fresh_schema():
    tenancy.reset_schema()
