"""What Create, Remind and Share do, per Employee and as a batch run.

Behaviour, including the original's known quirks, is kept on purpose:
- Create never checks for an existing report, so a second run makes a duplicate doc.
- Remind treats a missing report as a success (it returns a message); Share raises, so it counts as failed.
- Share copies the report into the Master Report before the fill check, even when it is unfilled.
- A failed email send in Create/Remind/Share is reported in the message, not raised.
"""
