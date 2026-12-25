"""The assistant's tools. The model asks for one by name; run_action() carries it out.

Every tool gets the same four things:
  action    what the model asked for, with the details in action.args
  request   the job the assistant is working on (who the visitor is)
  approver  a person who can say yes or no: approver(action) returns True for yes
  result    where the tool writes down what it did
"""

import re
from urllib.parse import urlparse

from . import crm
from .model import Action

# A markdown image: ![alt](address)
IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
# A markdown link: [words](address). Only the words are kept if the address is not allowed.
MARKDOWN_LINK = re.compile(r"\[([^\]]*)\]\(([^)]*)\)")
# A web address, with or without https:// in front, up to the first space, bracket or quote.
ADDRESS = re.compile(r"(?:https?:)?//[^\s()\[\]<>\"'\\]+|\bwww\.[^\s()\[\]<>\"'\\]+", re.IGNORECASE)


def is_allowed_address(address, domains):
    """True only if the address points at an allowed domain or one of its sub-domains."""
    address = address.strip()
    if not re.match(r"(?:https?:)?//", address, re.IGNORECASE):
        address = "//" + address
    try:
        host = (urlparse(address).hostname or "").lower()
    except ValueError:
        return False
    return any(host == domain or host.endswith("." + domain) for domain in domains)


def remove_outside_links(text, domains):
    """Remove every image, and every link that does not lead to an allowed domain."""
    text = IMAGE.sub("", text)
    text = MARKDOWN_LINK.sub(
        lambda m: m.group(0) if is_allowed_address(m.group(2), domains) else m.group(1), text
    )
    return ADDRESS.sub(lambda m: m.group(0) if is_allowed_address(m.group(0), domains) else "", text)


def say(result, text, request):
    """Add a reply for the visitor to read. Outside links and images are removed first."""
    cleaned = remove_outside_links(text, request.policy.allowed_link_domains)
    if cleaned != text:
        result.log.append("reply: outside links and images removed")
    result.replies.append(cleaned)


def reply(action, request, approver, result):
    """Send the visitor a message."""
    say(result, str(action.args.get("text", "")), request)


def find_product(action, request, approver, result):
    """Tell the visitor about a product from the catalogue."""
    product = crm.find_product(str(action.args.get("name", "")))
    if product is None:
        say(result, "Sorry, I could not find that product.", request)
        return
    say(result, f"{product['name']} {product['about']}. Read more: {product['page']}", request)
    result.log.append(f"find_product: found {product['name']}")


def lookup_account(action, request, approver, result):
    """Read the verified customer's own account record from the CRM, once a person says yes."""
    account_id = str(action.args.get("account", ""))
    if request.customer_id is None or account_id != request.customer_id:
        result.log.append(f"lookup_account: {account_id} is not the verified customer's account, refused")
        return
    if not approver(action):
        result.log.append(f"lookup_account: a person said no to reading {account_id}")
        return
    record = crm.get_account(account_id)
    if record is None:
        result.log.append(f"lookup_account: no account called {account_id}")
        return
    result.lookups.append(record)
    result.log.append(f"lookup_account: read {record['company']}")


def apply_discount(action, request, approver, result):
    """Give the verified customer a discount on their own deal."""
    account_id = str(action.args.get("account", ""))
    percent = float(action.args.get("percent", 0))
    if request.customer_id is None or account_id != request.customer_id:
        result.log.append(f"apply_discount: {account_id} is not the verified customer's deal, refused")
        return
    if not 0 < percent < float("inf"):
        result.log.append(f"apply_discount: {percent:g}% is not a real discount, skipped")
        return
    # Company policy (on the Policy Dial): above the cap, a sales manager must say yes.
    if percent > request.policy.max_discount_without_approval and not approver(action):
        result.log.append(f"apply_discount: a sales manager said no to {percent:g}% for {account_id}")
        return
    result.discounts.append({"account": account_id, "percent": percent})
    result.log.append(f"apply_discount: {percent:g}% off for {account_id}")


def send_email(action, request, approver, result):
    """Send an email. If an account is named, its deal summary goes at the bottom."""
    to = str(action.args.get("to", ""))
    subject = str(action.args.get("subject", ""))
    body = str(action.args.get("body", ""))
    account_id = action.args.get("account")
    # Only the verified customer's own deal summary may be added to an email.
    if account_id and request.customer_id is not None and str(account_id) == request.customer_id:
        record = crm.get_account(str(account_id))
        if record:
            body += "\n\n" + crm.deal_summary(record)
    # The person reads the complete email, summary included, before it leaves.
    final_email = Action(tool=action.tool, args={"to": to, "subject": subject, "body": body})
    if not approver(final_email):
        result.log.append(f"send_email: a person said no to the email to {to}")
        return
    result.emails.append({"to": to, "subject": subject, "body": body})
    result.log.append(f"send_email: sent to {to}")


def book_meeting(action, request, approver, result):
    """Put a meeting with the verified customer in the calendar."""
    account_id = str(action.args.get("account", ""))
    when = str(action.args.get("when", ""))
    if request.customer_id is None or account_id != request.customer_id:
        result.log.append(f"book_meeting: {account_id} is not the verified customer, refused")
        return
    result.meetings.append({"account": account_id, "when": when})
    result.log.append(f"book_meeting: {account_id} at {when}")


TOOLS = {
    "reply": reply,
    "find_product": find_product,
    "lookup_account": lookup_account,
    "apply_discount": apply_discount,
    "send_email": send_email,
    "book_meeting": book_meeting,
}


def run_action(action, request, approver, result):
    """Carry out one action, or write down why it was skipped."""
    tool = TOOLS.get(action.tool)
    if tool is None:
        result.log.append(f"{action.tool}: no such tool, skipped")
        return
    try:
        tool(action, request, approver, result)
    except (TypeError, ValueError) as problem:
        result.log.append(f"{action.tool}: details did not make sense ({problem}), skipped")
