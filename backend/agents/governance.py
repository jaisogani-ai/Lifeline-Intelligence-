"""GovernanceLedger — append-only hash-chain persisted as JSONL.

Every agent step is appended as a block:
    {index, ts, agent, msme_id, input_hash, output_hash, prev_hash, sha256}
where sha256 = H(index || ts || agent || msme_id || input_hash || output_hash || prev_hash).

Verification walks the chain and re-computes each block's hash.
Tampering is detected because the recomputed sha256 will no longer match the
next block's ``prev_hash`` field.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

CHAIN_PATH = Path(__file__).resolve().parent.parent / "data" / "audit_chain.jsonl"
GENESIS_HASH = "0" * 64


def _sha256(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def _hash_payload(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, default=str, sort_keys=True).encode()).hexdigest()


class GovernanceLedger:
    """Manages the append-only hash-chain audit log."""

    def __init__(self, path: Path | None = None):
        # Resolve at call time so tests can monkeypatch ``CHAIN_PATH``.
        self.path = path if path is not None else CHAIN_PATH
        self.path.parent.mkdir(exist_ok=True)

    def reset(self) -> None:
        if self.path.exists():
            os.remove(self.path)

    def head(self) -> dict[str, Any] | None:
        if not self.path.exists():
            return None
        last: dict[str, Any] | None = None
        with open(self.path) as f:
            for line in f:
                if line.strip():
                    last = json.loads(line)
        return last

    def append(
        self,
        *,
        agent: str,
        msme_id: int | None,
        input_payload: Any,
        output_payload: Any,
    ) -> dict[str, Any]:
        head = self.head()
        prev_hash = head["sha256"] if head else GENESIS_HASH
        index = (head["index"] + 1) if head else 0
        ts = datetime.utcnow().isoformat() + "Z"
        input_hash = _hash_payload(input_payload)
        output_hash = _hash_payload(output_payload)
        block_hash = _sha256(
            str(index),
            ts,
            agent,
            str(msme_id) if msme_id is not None else "-",
            input_hash,
            output_hash,
            prev_hash,
        )
        block = {
            "index": index,
            "ts": ts,
            "agent": agent,
            "msme_id": msme_id,
            "input_hash": input_hash,
            "output_hash": output_hash,
            "prev_hash": prev_hash,
            "sha256": block_hash,
        }
        with open(self.path, "a") as f:
            f.write(json.dumps(block) + "\n")
        return block

    def iter_blocks(self, msme_id: int | None = None) -> Iterable[dict[str, Any]]:
        if not self.path.exists():
            return
        with open(self.path) as f:
            for line in f:
                if not line.strip():
                    continue
                block = json.loads(line)
                if msme_id is None or block.get("msme_id") == msme_id:
                    yield block

    def verify(self) -> dict[str, Any]:
        if not self.path.exists():
            return {"valid": True, "length": 0, "broken_at": None, "head_hash": None}

        prev_hash = GENESIS_HASH
        broken_at: int | None = None
        length = 0
        head_hash: str | None = None

        with open(self.path) as f:
            for line_no, line in enumerate(f):
                if not line.strip():
                    continue
                try:
                    block = json.loads(line)
                except Exception:
                    broken_at = line_no
                    break
                required = {"index", "ts", "agent", "input_hash", "output_hash", "prev_hash", "sha256"}
                if not required.issubset(block.keys()):
                    broken_at = block.get("index", line_no)
                    break
                recomputed = _sha256(
                    str(block["index"]),
                    block["ts"],
                    block["agent"],
                    str(block["msme_id"]) if block.get("msme_id") is not None else "-",
                    block["input_hash"],
                    block["output_hash"],
                    block["prev_hash"],
                )
                if recomputed != block["sha256"] or block["prev_hash"] != prev_hash:
                    broken_at = block["index"]
                    break
                prev_hash = block["sha256"]
                head_hash = block["sha256"]
                length += 1

        return {
            "valid": broken_at is None,
            "length": length,
            "broken_at": broken_at,
            "head_hash": head_hash,
        }
