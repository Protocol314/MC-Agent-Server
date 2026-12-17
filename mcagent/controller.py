"""Serial execution over the frozen snapshot. The adapter holds no policy state."""
from .adapters import AdapterError
from .job import require
from .ledger import record, transition


def survey(window, adapter, blocks):
    for item in window.job.placements:
        window.current()
        try:
            adapter.check(item.expected(blocks))
            window.current()
        except AdapterError as exc:
            raise AdapterError(f"{item.task}/{item.step} at {item.position}: {exc}") from exc


def apply(db, window, adapter, approval):
    require(window.ticket == approval and window.state == "prepared", "wrong ticket or already used")
    # Preflight every site before claiming the writer. A competing claim or
    # cancellation during this pass invalidates the compare-and-set below.
    survey(window, adapter, window.job.initial)
    transition(db, window.ticket, "prepared", "running")
    blocks = window.job.initial.copy()
    try:
        for index, item in enumerate(window.job.placements):
            expected = item.expected(blocks)
            record(db, window, index)
            window.current()
            adapter.place(expected, item.position, item.desired)
            blocks[item.position] = item.desired
            window.current()
            adapter.check(item.expected(blocks))
            record(db, window, index, observed=True)
            window.current()
        transition(db, window.ticket, "running", "review")
    except BaseException:
        transition(db, window.ticket, "running", "held")
        raise


def verify(db, window, adapter):
    require(window.state == "review", "expected a completed placement run")
    transition(db, window.ticket, "review", "checking")
    try:
        survey(window, adapter, window.job.final)
        window.current()
        transition(db, window.ticket, "checking", "verified")
    except BaseException:
        transition(db, window.ticket, "checking", "held")
        raise
