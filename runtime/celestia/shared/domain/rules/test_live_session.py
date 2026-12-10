from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.live_session import is_live, live_dev_session, live_lab_dev

SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
PID = 48211


class FakeLocks:
    """The `factory-exec` locks in memory; `error` makes a probe unreadable while it is set."""

    def __init__(self, held=(), error: Exception | None = None):
        self.held = set(held)
        self.error = error

    def is_held(self, session_id):
        if self.error is not None:
            raise self.error
        return session_id in self.held


class FakeProcess:
    """A pid's command line in memory; a pid outside it reads as gone."""

    def __init__(self, commands=None):
        self.commands = dict(commands or {})

    def command_of(self, pid):
        return self.commands.get(pid)


def _session(session_id=SESSION, pid=PID):
    return make_session("lab-1-dev", Role.DEV, session_id, pid)


def test_should_answer_live_when_the_lock_is_held():
    # Arrange
    locks = FakeLocks(held={SESSION})
    process = FakeProcess()

    # Act
    answer = is_live(_session(), locks, process)

    # Assert
    assert answer is True


def test_should_answer_live_when_the_lock_cannot_be_read():
    # Arrange
    locks = FakeLocks(error=PermissionError("the lock file refuses to open"))
    process = FakeProcess()

    # Act
    answer = is_live(_session(), locks, process)

    # Assert
    assert answer is True


def test_should_answer_live_when_the_pid_names_the_session():
    # Arrange
    locks = FakeLocks()
    process = FakeProcess(commands={PID: f"claude --session-id {SESSION} --name Nahida"})

    # Act
    answer = is_live(_session(), locks, process)

    # Assert
    assert answer is True


def test_should_answer_dead_when_the_pid_names_another_session():
    # Arrange
    locks = FakeLocks()
    process = FakeProcess(commands={PID: "claude --session-id s-other --name Ganyu"})

    # Act
    answer = is_live(_session(), locks, process)

    # Assert
    assert answer is False


def test_should_answer_dead_when_the_pid_is_gone():
    # Arrange
    locks = FakeLocks()
    process = FakeProcess()

    # Act
    answer = is_live(_session(), locks, process)

    # Assert
    assert answer is False


def test_should_name_the_live_dev_session_when_it_holds_the_story():
    # Arrange
    locks = FakeLocks(held={SESSION})
    process = FakeProcess()
    session = make_session("lab-1-dev", Role.DEV, SESSION, PID, story_id="4-3")

    # Act
    answer = live_dev_session([session], "4-3", "lab-1-dev", locks, process)

    # Assert
    assert answer is session


def test_should_find_the_lab_dev_when_it_holds_another_story():
    # Arrange
    locks = FakeLocks(held={SESSION})
    process = FakeProcess()
    other = make_session("lab-1-dev", Role.DEV, SESSION, PID, story_id="4-4")

    # Act
    answer = live_lab_dev([other], "lab-1-dev", locks, process)

    # Assert
    assert answer is other


def test_should_answer_none_when_another_roles_session_holds_the_story():
    # Arrange
    locks = FakeLocks(held={SESSION})
    process = FakeProcess()
    validator = make_session("lab-1-validator", Role.VALIDATOR, SESSION, PID, story_id="4-3")

    # Act
    answer = live_dev_session([validator], "4-3", "lab-1-dev", locks, process)

    # Assert
    assert answer is None


def test_should_answer_none_when_another_storys_dev_session_lives():
    # Arrange
    locks = FakeLocks(held={SESSION})
    process = FakeProcess()
    other = make_session("lab-1-dev", Role.DEV, SESSION, PID, story_id="4-4")

    # Act
    answer = live_dev_session([other], "4-3", "lab-1-dev", locks, process)

    # Assert
    assert answer is None


def test_should_name_the_live_dev_when_its_story_id_is_unknown():
    # Arrange
    locks = FakeLocks(held={SESSION})
    process = FakeProcess()
    unknown = make_session("lab-1-dev", Role.DEV, SESSION, PID)

    # Act
    answer = live_dev_session([unknown], "4-3", "lab-1-dev", locks, process)

    # Assert
    assert answer is unknown


def test_should_answer_none_when_an_unknown_story_dev_is_dead():
    # Arrange
    locks = FakeLocks()
    process = FakeProcess()
    unknown = make_session("lab-1-dev", Role.DEV, SESSION, PID)

    # Act
    answer = live_dev_session([unknown], "4-3", "lab-1-dev", locks, process)

    # Assert
    assert answer is None
