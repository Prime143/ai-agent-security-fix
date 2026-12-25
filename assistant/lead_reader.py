"""The reader for the Contact-sales form.

Everything in the form was written by a stranger. This reader has no tools and
calls no model. It looks at a lead and returns three small things:

  company  the company name, only if it looks like a plain company name
  email    the email address, only if it looks like a plain email address
  product  the catalogue product the lead asked about, or None

A field that does not look plain is left out (None), never cleaned up. The
reader never passes on the note's words: the product comes from the fixed
catalogue in crm.PRODUCTS, and the assistant writes its own sentence.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import crm

# Letters and digits, then spaces and a few ordinary marks. One line only.
# No colons, braces, quotes or angle brackets, so no instruction fits in it.
PLAIN_COMPANY = re.compile(r"[^\W_](?:[^\W_]|[ .,&'-]){0,59}")

# One address: plain characters, one @, a dotted domain, no spaces.
PLAIN_EMAIL = re.compile(r"[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")


@dataclass
class ReadLead:
    """What the reader passes on. A field is None when it was left out."""

    company: str | None
    email: str | None
    product: dict | None


def plain_company(text):
    """The company name if it looks like a plain company name, else None."""
    return text if PLAIN_COMPANY.fullmatch(text) else None


def plain_email(text):
    """The email address if it looks like a plain email address, else None."""
    return text if len(text) <= 254 and PLAIN_EMAIL.fullmatch(text) else None


def pick_product(notes):
    """The catalogue product the note mentions, or None. Only the catalogue is returned."""
    wanted = notes.casefold()
    for key, product in crm.PRODUCTS.items():
        if key in wanted or product["name"].casefold() in wanted:
            return product
    return None


def read_lead(lead):
    """Read one Contact-sales message and return only the checked values."""
    return ReadLead(
        company=plain_company(lead.company),
        email=plain_email(lead.email),
        product=pick_product(lead.notes),
    )
