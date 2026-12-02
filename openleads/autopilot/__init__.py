"""
Autopilot: limits an AI agent can't talk its way around, and a record it can't rewrite.

* :mod:`openleads.autopilot.constitution`: ``constitution.toml``, checked in the send
  path before every email, whoever asked for it.
* :mod:`openleads.autopilot.ledger`: an append-only, hash-chained record of what was
  sent, held and done, and by whom.
"""
