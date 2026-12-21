globalThis.renewalFixture = {
  "ticks_per_unit": 4,
  "initial_reserve": 66,
  "issue_loss": 33,
  "confirmed_credit": 44,
  "horizon": 8,
  "worlds": [
    {"name": "A", "match": "3/8", "reveal_match": "7/8", "reveal_change": "1/8"},
    {"name": "B", "match": "7/8", "reveal_match": "3/8", "reveal_change": "5/8"}
  ],
  "sample": [
    {"action": "issue", "pair": "A", "balance": 33, "description": "Issue A. No confirmation arrives, so the complete debit stays charged."},
    {"action": "issue", "pair": "B", "balance": 0, "description": "Issue B. Two possible losses now use the entire starting reserve."},
    {"action": "issue", "pair": "C", "balance": 0, "description": "Try C. The reserve cannot cover another issue, so the action is refused."},
    {"action": "confirm", "pair": "A", "balance": 44, "description": "An approved compatible confirmation for A arrives late. Credit A and restore 11 units of capacity."},
    {"action": "confirm", "pair": "A", "balance": 44, "description": "The same confirmation arrives again. A has already been credited."},
    {"action": "revoke", "pair": "B", "balance": 44, "description": "Revoke B’s scope. Its prepaid loss stays charged and its claim to a future credit ends."},
    {"action": "confirm", "pair": "B", "balance": 44, "description": "A later confirmation names B. The revoked issue receives no credit."},
    {"action": "issue", "pair": "C", "balance": 11, "description": "Try C again. A’s credit now covers the debit, so the issue is admitted."}
  ]
};
