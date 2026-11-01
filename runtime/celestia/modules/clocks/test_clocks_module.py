from celestia.modules.clocks.clocks_module import timer_entries
from celestia.modules.clocks.models.requests.advance_help_clocks_request import (
    AdvanceHelpClocksRequest,
)
from celestia.modules.clocks.models.requests.apply_escalation_deadlines_request import (
    ApplyEscalationDeadlinesRequest,
)
from celestia.modules.clocks.models.requests.rewake_inboxes_request import RewakeInboxesRequest


class FakeUseCase:
    def __init__(self, answer):
        self.answer = answer
        self.requests = []

    def execute(self, request):
        self.requests.append(request)
        return self.answer


def _entries(rewake=None, advance=None, deadlines=None):
    return timer_entries(
        rewake or FakeUseCase("tick"),
        advance or FakeUseCase("loop"),
        deadlines or FakeUseCase("deadlines"),
    )


def test_should_hold_one_tick_entry_and_two_loop_entries_when_the_module_is_read():
    # Arrange
    target = timer_entries

    # Act
    entries = target(FakeUseCase("tick"), FakeUseCase("loop"), FakeUseCase("deadlines"))

    # Assert
    assert list(entries) == ["tick", "loop"]
    assert list(entries["tick"]) == ["clocks.rewake-inboxes"]
    assert list(entries["loop"]) == ["clocks.advance-help", "clocks.apply-escalation-deadlines"]


def test_should_rewake_the_inboxes_when_the_tick_entry_runs():
    # Arrange
    use_case = FakeUseCase("tick")
    [run] = _entries(rewake=use_case)["tick"].values()

    # Act
    result = run()

    # Assert
    assert result == "tick"
    assert use_case.requests == [RewakeInboxesRequest()]


def test_should_advance_the_help_clocks_when_the_loop_entry_runs():
    # Arrange
    use_case = FakeUseCase("loop")
    [run, _] = _entries(advance=use_case)["loop"].values()

    # Act
    result = run()

    # Assert
    assert result == "loop"
    assert use_case.requests == [AdvanceHelpClocksRequest()]


def test_should_apply_the_escalation_deadlines_when_the_loop_entry_runs():
    # Arrange
    use_case = FakeUseCase("deadlines")
    [_, run] = _entries(deadlines=use_case)["loop"].values()

    # Act
    result = run()

    # Assert
    assert result == "deadlines"
    assert use_case.requests == [ApplyEscalationDeadlinesRequest()]
