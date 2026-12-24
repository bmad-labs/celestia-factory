from datetime import UTC, datetime

from celestia.modules.help.commands.open_escalation_command import OpenEscalationCommand
from celestia.modules.help.usecases.fakes import escalation_body
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.enums.role import Role

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


def test_should_put_every_layout_field_in_the_issue_when_the_runner_asks():
    # Arrange
    command = OpenEscalationCommand(
        agent_id="delivery-manager",
        role=Role.DELIVERY_MANAGER,
        request_id="runner:test:1",
        escalation_kind=EscalationKind.DECISION,
        question="Which way?",
        context="The problem.",
        options=("Go left", "Go right"),
        recommendation="Left is short.",
        default="It waits.",
        default_safe=True,
        work="The work so far.",
        steps=("Pack", "Walk"),
        current_step=2,
        option_effects=("You see the lake.", "You see the hill."),
        recommended_option=1,
        details="- Trail: `t-9`",
    )

    # Act
    body = escalation_body(command, NOW)

    # Assert
    assert "The work so far." in body
    assert 's1["Pack"]' in body
    assert 's2["Walk<br/>(we are here)"]' in body
    assert "| **1** (recommended) | Go left | You see the lake. |" in body
    assert "| **2** | Go right | You see the hill. |" in body
    assert "- Trail: `t-9`" in body.partition("<details>")[2]
