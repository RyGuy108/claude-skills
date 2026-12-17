# Event replay

You're building the piece of a payments backend that rebuilds account balances
from a log of events. Each line of the log is one JSON object.

Work in `replayer.py`. The interviewer gives you one stage at a time. Each stage
has a short spec (`spec_stageN.md`) and tests (`test_stageN.py`). Run all tests
you have so far:

    python3 -m unittest discover -p "test_stage*.py" -v

Earlier stages must keep passing when you add a new one.

Talk while you work: say what you're assuming, what you'd ask a teammate, and
what you'd test next.
