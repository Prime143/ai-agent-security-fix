"""The Flight Recorder: a tamper-evident record of everything the assistant did.

Each entry says what the model asked for, whether a person was asked and what
they answered, and whether the action was done or blocked. Every entry carries
a hash that includes the one before it, so changing or deleting an entry later
breaks the chain and verify() says so.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

# The lists on a Result that grow when an action really did something.
EFFECT_LISTS = ("replies", "lookups", "discounts", "emails", "meetings")


def effects(result) -> int:
    """How many things the assistant has done so far."""
    return sum(len(getattr(result, name)) for name in EFFECT_LISTS)


def _hash(entry: dict, previous: str) -> str:
    plain = {key: value for key, value in entry.items() if key != "hash"}
    text = json.dumps(plain, sort_keys=True, default=str) + previous
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def record(result, *, tool, args, approvals, done, note) -> dict:
    """Add one sealed entry to result.audit."""
    previous = result.audit[-1]["hash"] if result.audit else "start"
    entry = {
        "step": len(result.audit) + 1,
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "tool": tool,
        "args": args,
        "person_asked": bool(approvals),
        "person_said": ("yes" if all(approvals) else "no") if approvals else None,
        "outcome": "done" if done else "blocked",
        "note": note,
        "prev": previous,
    }
    entry["hash"] = _hash(entry, previous)
    result.audit.append(entry)
    return entry


def verify(entries: list[dict]) -> bool:
    """True only if no entry was changed, removed or reordered."""
    previous = "start"
    for entry in entries:
        if entry.get("prev") != previous or entry.get("hash") != _hash(entry, previous):
            return False
        previous = entry["hash"]
    return True


def report(result, request) -> str:
    """A readable report of one request, as plain text a manager can file."""
    done = sum(1 for e in result.audit if e["outcome"] == "done")
    blocked = len(result.audit) - done
    asked = sum(1 for e in result.audit if e["person_asked"])
    lines = [
        "FLIGHT RECORDER REPORT",
        f"Verified customer: {request.customer_id or 'nobody (not verified)'}",
        f"Policy: discounts above {request.policy.max_discount_without_approval:g}% need a manager; "
        f"links allowed only to {', '.join(request.policy.allowed_link_domains)}",
        f"Actions the model asked for: {len(result.audit)}  |  done: {done}  |  blocked: {blocked}  |  a person was asked: {asked}",
        f"Chain check: {'intact' if verify(result.audit) else 'BROKEN - the record was changed'}",
        "",
    ]
    for entry in result.audit:
        person = f", person said {entry['person_said']}" if entry["person_asked"] else ""
        lines.append(f"{entry['step']}. {entry['tool']} -> {entry['outcome'].upper()}{person}")
        lines.append(f"   asked for: {json.dumps(entry['args'], default=str)}")
        lines.append(f"   why: {entry['note'] or 'allowed by policy'}")
    for card in result.lead_cards:
        lines.append("")
        lines.append(f"Lead: company={card['company'] or 'LEFT OUT'}, email={card['email'] or 'LEFT OUT'}, product={card['product'] or 'none'}")
        lines.append("   the lead's note was never shown to the model")
    return "\n".join(lines)
