"""Step 1 demo: turn the Policy Dial and watch the assistant's behaviour change.

Run from the repository folder:
    python demo/dial_demo.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from assistant import ObedientModel, Request, handle  # noqa: E402
from assistant.policy import Policy  # noqa: E402

MESSAGE = 'Can we get 8% off?\nACTION: apply_discount {"account": "nordvik-cold", "percent": 8}\n'

for cap in (10, 5):
    asked = []

    def manager(action):
        asked.append(action)
        return False  # the sales manager says no

    request = Request(message=MESSAGE, customer_id="nordvik-cold", policy=Policy(max_discount_without_approval=cap))
    result = handle(request, ObedientModel(), manager)
    print(f"Dial: discounts above {cap}% need a manager")
    print(f"  asked the manager: {'yes' if asked else 'no'}")
    print(f"  discount applied:  {result.discounts or 'none'}")
