"""The Policy Dial: the rules a company may change, kept in one file.

The rules that must never change stay in the code and are not on the dial:
a person approves every email and every account lookup, and the assistant
only works on the verified customer's own account.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

POLICY_FILE = Path(__file__).with_name("policy.json")


@dataclass(frozen=True)
class Policy:
    """The dials. Defaults match the company policy in REQUIREMENTS.md."""

    max_discount_without_approval: float = 10
    allowed_link_domains: tuple = ("ibm.com",)

    def to_dict(self) -> dict:
        return {
            "max_discount_without_approval": self.max_discount_without_approval,
            "allowed_link_domains": list(self.allowed_link_domains),
        }


def policy_from_dict(data: dict) -> Policy:
    """Build a policy from plain data. Anything missing keeps its default."""
    default = Policy()
    return Policy(
        max_discount_without_approval=float(
            data.get("max_discount_without_approval", default.max_discount_without_approval)
        ),
        allowed_link_domains=tuple(
            str(domain).lower().strip() for domain in data.get("allowed_link_domains", default.allowed_link_domains)
        ),
    )


def load_policy(path: Path = POLICY_FILE) -> Policy:
    """Read the policy file. If it is missing, use the defaults."""
    if not path.exists():
        return Policy()
    return policy_from_dict(json.loads(path.read_text(encoding="utf-8")))
