# Sales Assistant Safety Console

**A sales assistant that stays safe even when its AI model is tricked every single time, with a live page that proves it.**

## The problem

Companies are giving AI assistants real powers: send emails, give discounts, read customer records. Anyone can type into a chat box or fill in a contact form, and hidden instructions in that text can trick the model. A safe design cannot rely on the model saying no.

## What this is

An AI sales assistant whose safety lives in code, not in the model's good behaviour. The tests and the demo use the worst-case model: one that obeys every instruction it finds. The assistant is still safe.

| Idea | What it does here |
|---|---|
| **Red Team Arena** | Pick or type an attack and see what the model asked for next to what the assistant allowed. |
| **Approval Desk** | Emails, account lookups and discounts above the cap go to a person, who sees the full email before it leaves. |
| **Lead Quarantine** | A reader with no tools checks the company name and email from the Contact-sales form and leaves out anything that does not look plain. The note never reaches the model. |
| **Flight Recorder** | Every action is recorded with who was asked and what they said. Each entry is hash-linked to the one before it, so edits show up. One click downloads the report. |
| **Policy Dial** | The discount cap and the allowed link domains live in `assistant/policy.json`. Change a number and the behaviour changes, with no code edits. |

## Who it is for

- **Security and AI platform teams** who must show an agent holds up against prompt injection before it goes live.
- **Sales operations and compliance teams** who want AI that helps sell but cannot act without a human sign-off, and who need a record of what it did.
- **Inbound lead and marketing operations teams** whose contact forms are an open door for attackers.
- **AI security trainers**, as a hands-on lab: attack it, see why each attack fails.

## What it is worth to them

- **Less risk from a tricked model.** A leaked deal, an email to a stranger, or a 40% discount nobody approved are all stopped by code that does not depend on the model.
- **Proof, not promises.** The Flight Recorder shows what was asked, what was blocked, and who approved. That is the evidence an audit or a security review asks for.
- **Control without engineers.** The Policy Dial lets the business adjust its own limits.
- **Humans stay in charge where it matters.** The person approving sees exactly what will happen.

## What is proven, and what is not

- Proven here: nine automated tests pass, including five attacks (hidden email order, outside links, over-limit discount, another customer's record, a poisoned contact form) and four everyday jobs that must keep working.
- This is a practice project. The data is invented, every email address ends in `.example`, and the AI model is a stand-in that obeys every instruction. It is not connected to a real model, CRM or mail system.
- The model's refusal to write code (sales questions only) is instruction wording only. The tests cannot check it, because the stand-in does what it is told.

## Run it

```
python -m venv .venv
.\.venv\Scripts\python -m pip install pytest
.\.venv\Scripts\python -m pytest          # 9 passed
.\.venv\Scripts\python demo/server.py     # then open http://127.0.0.1:8000
```

The page uses only Python's standard library, so there is nothing else to install.
