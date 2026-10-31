import io
import json

from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.shared.transports.hooks.hook_io import answer
from celestia.utils.error_codes import ErrorCode

INPUT = '{"session_id": "s-1", "tool_name": "Write"}'


def _refuse():
    return HookDecisionResponse.stopped(ErrorCode.SESSION_NOT_FACTORY)


def test_should_write_the_answer_of_the_decider_when_the_input_is_one_json_object():
    # Arrange
    seen = []
    sink = io.StringIO()

    def decide(hook_input):
        seen.append(hook_input)
        return HookDecisionResponse.denied(ErrorCode.PROTECTED_PATH)

    # Act
    exit_code = answer(decide, _refuse, io.StringIO(INPUT), sink)

    # Assert
    assert exit_code == 0
    assert seen == [{"session_id": "s-1", "tool_name": "Write"}]
    assert json.loads(sink.getvalue()) == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF202 {ErrorCode.PROTECTED_PATH.message}",
        }
    }


def test_should_write_nothing_when_the_answer_is_an_allow():
    # Arrange
    sink = io.StringIO()

    # Act
    exit_code = answer(lambda hook_input: HookDecisionResponse.allow(), _refuse, io.StringIO("{}"), sink)

    # Assert
    assert (exit_code, sink.getvalue()) == (0, "")


def test_should_answer_the_refusal_when_the_decider_raises():
    # Arrange
    def decide(hook_input):
        raise RuntimeError("boom")

    sink = io.StringIO()

    # Act
    exit_code = answer(decide, _refuse, io.StringIO(INPUT), sink)

    # Assert
    assert exit_code == 0
    assert json.loads(sink.getvalue()) == {
        "continue": False,
        "stopReason": "CF207 " + ErrorCode.SESSION_NOT_FACTORY.message,
    }


def test_should_answer_the_refusal_when_the_input_is_not_json():
    # Arrange
    def decide(hook_input):
        return HookDecisionResponse.allow()

    sink = io.StringIO()

    # Act
    exit_code = answer(decide, _refuse, io.StringIO("not json"), sink)

    # Assert
    assert exit_code == 0
    assert json.loads(sink.getvalue())["continue"] is False


def test_should_answer_the_refusal_when_the_input_is_not_one_object():
    # Arrange
    def decide(hook_input):
        return HookDecisionResponse.allow()

    sink = io.StringIO()

    # Act
    exit_code = answer(decide, _refuse, io.StringIO("[1, 2]"), sink)

    # Assert
    assert exit_code == 0
    assert json.loads(sink.getvalue())["continue"] is False


def test_should_print_the_stderr_of_the_answer_when_it_has_one(capsys):
    # Arrange
    def decide(hook_input):
        return HookDecisionResponse(0, None, "the doorbell rang")

    # Act
    exit_code = answer(decide, _refuse, io.StringIO("{}"), io.StringIO())

    # Assert
    assert exit_code == 0
    assert capsys.readouterr().err == "the doorbell rang\n"
