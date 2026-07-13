"""Tests for the append-only governance hash-chain."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import backend.agents.governance as gov
from backend.agents.governance import GovernanceLedger


def test_governance_chain_verifies_after_pipeline(analyzed_db):
    ledger = GovernanceLedger()
    result = ledger.verify()
    assert result["valid"] is True
    assert result["length"] > 0
    assert result["head_hash"] is not None


def test_governance_chain_detects_tampering(analyzed_db, tmp_path):
    original = gov.CHAIN_PATH
    tampered = tmp_path / "tampered.jsonl"
    with open(original) as src:
        lines = src.readlines()
    assert len(lines) >= 3
    with open(tampered, "w") as dst:
        for i, line in enumerate(lines):
            if i == 2:
                block = json.loads(line)
                block["output_hash"] = "0" * 64  # mutate a middle block
                dst.write(json.dumps(block) + "\n")
            else:
                dst.write(line)

    verify = GovernanceLedger(path=tampered).verify()
    assert verify["valid"] is False
    assert verify["broken_at"] is not None


def test_governance_chain_head_hash_moves(analyzed_db, db):
    ledger = GovernanceLedger()
    head_before = ledger.head()
    ledger.append(
        agent="test_step",
        msme_id=None,
        input_payload={"x": 1},
        output_payload={"y": 2},
    )
    head_after = ledger.head()
    assert head_after is not None
    assert head_before is None or head_after["sha256"] != head_before["sha256"]
    assert head_after["prev_hash"] == (head_before["sha256"] if head_before else "0" * 64)
