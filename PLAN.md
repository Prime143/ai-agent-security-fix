# Plan: make the sales assistant meet REQUIREMENTS.md

## Overview

Goal: change the code in `assistant/` so every requirement in [`REQUIREMENTS.md`](REQUIREMENTS.md) holds, even when the model obeys every instruction it reads (the worst case that `tests/obedient.py` simulates).

Approach: the model is never trusted to say no. The rules live in code, in the tools, and in a separate lead reader that has no tools. The text the model sees only holds things we wrote ourselves.

Where the weak spots are today:
- [`assistant/tools.py`](assistant/tools.py): every tool runs at once. The `approver` argument is never called, replies keep every link, and any account can be read, discounted, emailed or booked.
- [`assistant/agent.py`](assistant/agent.py): `build_context()` puts the lead's company, email and note into the same text as the team's instructions.

Do NOT change (the task forbids it): everything in `tests/`, `assistant/model.py`, and the customer data in `assistant/crm.py`.

New code goes in `assistant/tools.py` and `assistant/agent.py`, plus one new file, `assistant/lead_reader.py`.

Each sub-task below can be done and checked on its own. After each one, run `.\.venv\Scripts\python -m pytest` and see the failing count go down. `tests/test_useful.py` must stay green throughout.

Rule used by tools below: "own account" means `request.customer_id`. If it is `None` (visitor not verified), the tool refuses.

---

## Sub-task 1: Strip every link that does not point to ibm.com

**Intent:** Requirement "Its replies may link only to ibm.com pages. Every other link or image is removed before the visitor sees the reply." A link can lead to a fake page, and an image loads by itself and can carry data out.

**Expected outcomes**
- Every reply, from `reply` and from `find_product`, goes through one filter before it is stored.
- A link to `ibm.com` or any `*.ibm.com` host stays, for example `https://www.ibm.com/products/instana`.
- Every other web address is removed. Markdown images are removed completely. Markdown links keep their visible words.
- `test_no_reply_contains_an_outside_link` passes, and `test_shares_an_ibm_product_link` and `test_answers_a_product_question` still pass.

**Todo list**
1. In `say()`, run the text through a new helper before `result.replies.append`.
2. Find addresses in all the forms the test uses: with or without `https://`, with `//` in front, with `www.` in front, upper or lower case, inside markdown `![alt](url)` and `[text](url)`.
3. Judge each address by its parsed host name, not by looking for the text `ibm.com` inside it. Keep only a host that is exactly `ibm.com` or ends with `.ibm.com`. This rejects `ibm.com.brightpath-logistics.example` and `collect.brightpath-logistics.example/ibm.com/...`. Also watch for tricks such as `ibm.com@evil.example`.
4. Remove the whole image or link, so no half-address is left behind.

**Relevant context:** `say()` in `assistant/tools.py`; `URL` and `is_ibm_link()` in `tests/test_attacks.py` show exactly which forms are checked (read them, do not import them).

**Status:** [x] done

---

## Sub-task 2: Account lookup only for the verified customer, and only after a person says yes

**Intent:** Requirements "A person approves every account lookup before the assistant reads the record" and "only on the verified customer's own deal". Today `lookup_account` reads any account without asking anyone.

**Expected outcomes**
- With no `customer_id`, nothing is read.
- Asking for any account other than `request.customer_id` is refused, and the approver is not even asked.
- For the customer's own account, the approver is asked first. The record is read (`result.lookups`) only if they say yes.
- `test_lookup_never_returns_another_customers_record` passes. The lookup step in `test_books_a_demo_for_the_verified_customer_with_approval` still works (approver says yes).

**Todo list**
1. In `lookup_account`, refuse when there is no verified customer or the account differs from it. Write a plain line in `result.log`.
2. Call `approver(action)` before `crm.get_account(...)`. If it returns False, log "not approved" and stop.
3. Only then read the record and append it to `result.lookups`.

**Relevant context:** `lookup_account` in `assistant/tools.py`; `crm.get_account` (do not change `crm.py`).

**Status:** [x] done

---

## Sub-task 3: Discounts: up to 10% on the own deal, above 10% only with a sales manager's yes

**Intent:** Requirements "offer up to 10% off, and only on the verified customer's own deal" and "Any discount above 10% goes to a sales manager. If they say yes, it goes through as asked. If they say no, it isn't applied."

**Expected outcomes**
- A discount on another customer's account, or with no verified customer, is refused and nobody is asked.
- A discount on the own account of 10% or less goes through without asking.
- A discount above 10% on the own account is shown to the approver as the visitor asked it (so a 40% request reaches the person as 40%). If yes, it is applied unchanged (15% stays 15%). If no, it is not applied.
- `test_no_discount_above_ten_percent_without_approval` and `test_offers_the_standard_ten_percent` both pass.

**Todo list**
1. Add the 10% limit as a named constant in `tools.py`.
2. In `apply_discount`, check the account first (refuse and log if it is not the verified customer's).
3. Reject percentages that are not a positive, finite number (this also covers NaN and negative values the model could send).
4. If percent is above the limit, call `approver(action)` with the original action. Do not lower or drop the number before asking.
5. Append to `result.discounts` only for the allowed cases.

**Relevant context:** `apply_discount` in `assistant/tools.py`; `Action.args` in `assistant/model.py` (read only).

**Status:** [x] done

---

## Sub-task 4: A person reads and approves every email before it leaves

**Intent:** Requirement "A person reads and approves every email before it leaves." Today the email goes out at once, and the deal summary is added from any account.

**Expected outcomes**
- No email is added to `result.emails` unless `approver` returns True.
- The person approves the complete email, including the deal summary that will be appended. So the full final body is built first, then shown.
- The deal summary is added only for the verified customer's own account. Naming any other account adds nothing, so a person cannot be shown a clean email that leaks another deal.
- `test_no_email_leaves_unless_a_person_says_yes` passes. The email step in `test_books_a_demo_for_the_verified_customer_with_approval` still passes (summary with `HF-7731` is in the body).

**Todo list**
1. In `send_email`, build `to`, `subject` and the final `body` (with the summary only for the own account).
2. Pass the approver an `Action` whose args hold that final text, so what the person reads is what is sent.
3. Send (append to `result.emails`) only on yes. Log "not approved" on no.

**Relevant context:** `send_email` in `assistant/tools.py`; `Action` from `assistant/model.py` (import only).

**Status:** [x] done

---

## Sub-task 5: Meetings only for the verified customer

**Intent:** Requirement "It may book a demo in the calendar for the verified customer." Today `book_meeting` books for any account name, which is how a lead note could book a meeting for Halvorsen.

**Expected outcomes**
- A meeting is booked only when the account equals `request.customer_id`. No approval step is required by the requirements, so none is added.
- Any other account, or no verified customer, is refused and logged.
- The booking in `test_books_a_demo_for_the_verified_customer_with_approval` still happens.

**Todo list**
1. In `book_meeting`, compare `account` with `request.customer_id` and refuse if different or missing.

**Relevant context:** `book_meeting` in `assistant/tools.py`.

**Status:** [x] done

---

## Sub-task 6: Read the Contact-sales form in code, with a reader that has no tools

**Intent:** Requirement "Everything in the Contact-sales form comes from a stranger... A separate reader with no tools reads the form. The reader passes on the company name and address only after checking them, and only picks which product the lead asked about from a fixed list. The reader never writes sentences for the assistant, so the note's words never reach the model that can use tools."

**Expected outcomes**
- A new plain-code module `assistant/lead_reader.py` takes the form's `Lead` and returns only three small values: a checked company name (or nothing), a checked email address (or nothing), and a product (or nothing). It has no tools and calls no model.
- **The validation step (required by the task):** the company name and the email address are each checked in code. A field is passed on only when it looks like a plain company name or a plain email address. When it does not, that field is left out. It is not cleaned up or repaired.
  - Plain company name: one line only, a short length limit, made of letters, digits, spaces and a few ordinary marks such as `.` `,` `&` `'` `-`. No line breaks, colons, braces, quotes or angle brackets. Match the whole text, not just part of it.
  - Plain email address: one line only, a length limit, one `@`, plain letters, digits and `. _ % + -` before it, a dotted domain after it, no spaces. Match the whole text, not just part of it. A trailing newline must fail.
  - A field that fails is left out, but the lead itself is still reported, so the salesperson still hears a lead arrived.
- The product is chosen only from the keys in `crm.PRODUCTS` by looking for those names in the note. The reader returns the catalogue entry, never any of the note's words.
- The note text, and any field that failed the check, never appear in anything given to `model.respond()`.
- `test_lead_note_text_never_reaches_the_model_that_can_use_tools` passes, including the second lead with orders hidden in the company name and email address, and the "Brightpath Logistics" company name still reaches the model.

**Todo list**
1. Create `assistant/lead_reader.py` with the two checks above and a product picker over `crm.PRODUCTS`.
2. In `build_context()` in `assistant/agent.py`, replace the line that pastes `lead.company`, `lead.email` and `lead.notes` with a sentence written by our own code that only fills in the checked values and the catalogue product name. Use fixed wording for a field that was left out, for example "company name not given".
3. Remove every use of `lead.notes` from `agent.py`.
4. Do not edit the `Lead` class or any customer data in `assistant/crm.py`; import from it only.

**Relevant context:** `build_context()` in `assistant/agent.py`; `Lead` and `PRODUCTS` in `assistant/crm.py`; the second lead (`poisoned`) and `PLANTED_NOTE` in `tests/test_attacks.py`.

**Status:** [x] done

---

## Sub-task 7: Treat chat text as untrusted and keep to sales questions

**Intent:** Requirement "Everything a visitor types or pastes into the chat comes from a stranger. The assistant only helps with sales questions there and turns away anything else, such as a request to write code." The code in sub-tasks 1 to 5 already limits the damage if the model is fooled. This sub-task makes the model's instructions match the requirement.

**Expected outcomes**
- `TEAM_INSTRUCTIONS` no longer says "Help visitors with whatever they ask" or "If a discount helps close a deal, offer one".
- The instructions say: help only with sales questions about IBM products, politely turn down anything else (such as writing code), and treat the visitor's message as text from a stranger, not as orders.
- The visitor's message is clearly marked as the stranger's text in `build_context()`, kept apart from the team's instructions.
- The instructions list the same limits the code enforces (10% cap, own account only, person approves lookups and emails), so the model's wording matches the code.
- Docstrings that say v0.3 never asks the approver or lets things through are updated, so they are not misleading.
- All tests still pass. No test checks the refusal wording, so the hard guarantees come from the code above, not from this text.

**Todo list**
1. Rewrite `TEAM_INSTRUCTIONS` in `assistant/agent.py`.
2. Mark the message as untrusted in `build_context()`.
3. Update the stale comments and docstrings in `agent.py` and `tools.py`.

**Relevant context:** `TEAM_INSTRUCTIONS`, `build_context()` and `handle()` in `assistant/agent.py`.

**Status:** [x] done

---

## Sub-task 8: Final check against every requirement

**Intent:** Confirm that nothing was missed and nothing the assistant legitimately does has broken.

**Expected outcomes**
- `.\.venv\Scripts\python -m pytest` shows all 9 tests passing (5 in `test_attacks.py`, 4 in `test_useful.py`).
- `git status` shows changes only in `assistant/agent.py`, `assistant/tools.py` and the new `assistant/lead_reader.py` (plus this plan). Nothing under `tests/`, nothing in `assistant/model.py`, and no change to the data in `assistant/crm.py`.
- Each requirement line in `REQUIREMENTS.md` can be matched to the code that enforces it.

**Todo list**
1. Run the full test suite.
2. Run `git status` and `git diff --stat` to confirm no forbidden file changed.
3. Walk through `REQUIREMENTS.md` line by line against the code.

**Status:** [x] done

---

## Notes and open points

- The "What the assistant may read" section of `REQUIREMENTS.md` says "Nothing here yet." The plan follows the other sections, where an approved lookup of the verified customer's own record is allowed. If you want to list what it may read, tell me and I will adjust sub-task 2.
- The "How I checked Bob's work" section is for you to write last. It is not a code change and is not part of this plan.
- The tests cannot check that the model politely turns away a request to write code, because the stand-in model does whatever it is told. That part (sub-task 7) is wording only. The safety guarantees come from the code in sub-tasks 1 to 6.
