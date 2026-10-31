from celestia.modules.guarding.models.requests.doorbell_request import DoorbellRequest
from celestia.modules.guarding.usecases.fakes import FakeRegistry
from celestia.modules.guarding.usecases.ring_doorbell_usecase import RingDoorbellUseCase
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.doorbell import line

SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"


class FakeDoorbell:
    def __init__(self, last=None):
        self.last = last
        self.read = []

    def ring(self, agent_id, line):
        self.last = line

    def last_line(self, agent_id):
        self.read.append(agent_id)
        return self.last


def _use_case(last=None, sessions=None):
    registered = [make_session("po", Role.PO, SESSION, 1001)] if sessions is None else sessions
    doorbell = FakeDoorbell(last)
    return RingDoorbellUseCase(FakeRegistry(registered), doorbell), doorbell


def test_should_exit_two_with_the_bell_line_on_stderr_when_the_doorbell_rings():
    # Arrange
    target, _ = _use_case(last=line("w-7"))

    # Act
    decision = target.execute(DoorbellRequest(SESSION))

    # Assert
    assert (decision.exit_code, decision.stdout, decision.stderr) == (2, None, line("w-7"))


def test_should_answer_nothing_when_the_bell_holds_other_text():
    # Arrange
    target, _ = _use_case(last="a note the Agent wrote")

    # Act
    decision = target.execute(DoorbellRequest(SESSION))

    # Assert
    assert (decision.exit_code, decision.stdout, decision.stderr) == (0, None, None)


def test_should_answer_nothing_when_the_agent_has_no_bell():
    # Arrange
    target, _ = _use_case(last=None)

    # Act
    decision = target.execute(DoorbellRequest(SESSION))

    # Assert
    assert (decision.exit_code, decision.stderr) == (0, None)


def test_should_answer_nothing_and_read_no_bell_when_the_session_is_not_registered():
    # Arrange
    target, doorbell = _use_case(last=line("w-7"), sessions=[])

    # Act
    decision = target.execute(DoorbellRequest(SESSION))

    # Assert
    assert (decision.exit_code, decision.stderr, doorbell.read) == (0, None, [])
