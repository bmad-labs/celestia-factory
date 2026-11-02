"""Run the sole DM recorder with an address whose pid no session has, and print what it did."""

import sys
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

PROJECT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT / "runtime"))

from celestia.modules.observing.models.requests.record_sent_message_request import (
    RecordSentMessageRequest,
)
from celestia.modules.observing.usecases.fakes import FakeConfig, FakeHealth, FakeRecords, FakeRegistry
from celestia.modules.observing.usecases.record_sent_message_usecase import RecordSentMessageUseCase
from celestia.shared.domain.entities.config import TermSet

TERM_SET = TermSet(
    "teyvat", "Name this Domain.", {"delivery-manager": "Domain Keeper", "review-lead": "Neuvillette"}
)

health = FakeHealth()
records = FakeRecords()
target = RecordSentMessageUseCase(
    records,
    FakeConfig(TERM_SET),
    health,
    FakeRegistry([SimpleNamespace(agent_id="review-lead", pid=48211)]),
    lambda: datetime(2026, 11, 2, 9, tzinfo=UTC),
    lambda: "abc",
)
request = RecordSentMessageRequest.from_params(
    {"session_id": "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e", "to": "uds:/tmp/cc-socks/99999.sock", "text": "x"}
)
presenter = target.execute(request, "delivery-manager")
print("recorded:", presenter.to_data())
print("appended:", records.appended)
for problem in health.problems():
    print("key:", problem.key)
    print("message:", problem.message)
