"""End-to-end: `celestia` over the runner socket, on a scratch home, with no secret and no network.

The runner is the real `build_runner` composition, served on a real Unix socket, and the `celestia`
commands run in their own process. See `factory_scratch` for what is real and what is fake.
"""

import json
import os
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

import pytest
from factory_scratch import DISPLAY_NAMES, ROLES, ScratchFactory


@pytest.fixture
def factory(monkeypatch):
    # A short scratch root outside the pytest folder: an Agent's session connects to the home's socket
    # through its absolute `FACTORY_HOME`, and a macOS socket path holds only 103 bytes.
    root = Path(tempfile.mkdtemp(prefix="celestia-e2e-", dir="/tmp"))
    # `Path.home()` is the User's: the runner reads no keychain, no `~/.claude` file and writes none.
    monkeypatch.setenv("HOME", str(root / "home"))
    # The Factory's private tmux server, so the User's `celestia` server is never read or killed.
    monkeypatch.setenv("TMUX_TMPDIR", str(root / "tmux"))
    (root / "tmux").mkdir()
    target = ScratchFactory(root)
    try:
        target.prepare()
        # The runner's `git` is the stand-in that keeps the product repo local; see `ScratchFactory`.
        monkeypatch.setenv("PATH", target.search_path)
        target.start_runner()
        yield target
    finally:
        target.close()
        shutil.rmtree(root, ignore_errors=True)


def test_should_start_and_report_the_shared_agents_when_the_cli_starts_the_factory(factory):
    # Arrange
    target = factory
    blueprint = str(target.blueprint)

    # Act
    started = target.cli("start", blueprint)
    status = target.cli("status")

    # Assert
    assert (started["status"], started["code"]) == ("ok", "CF000")
    assert started["data"]["summary"].startswith(
        f"Started on {blueprint}. Agents running: {', '.join(DISPLAY_NAMES)}."
    )
    # Every shared Agent is a registered session in the scratch home ...
    sessions = {session["agent_id"]: session["display_name"] for session in target.sessions()}
    assert sessions == dict(zip(ROLES, DISPLAY_NAMES, strict=True))
    # ... with a live pane per Agent in the Factory tab of the private tmux server.
    panes = target.panes()
    assert {tab for tab, _ in panes} == {"Factory"}
    assert len(panes) == len(DISPLAY_NAMES)
    # ... and a `session.started` record in the scratch `.factory/`.
    for agent_id, display_name in zip(ROLES, DISPLAY_NAMES, strict=True):
        records = target.records(agent_id)
        assert [(record["kind"], record["agent"]) for record in records] == [("session.started", "runner")]
        assert records[0]["display_name"] == display_name
    # ... and the runner seeded every Agent's contacts before the first turn (Story 8.1, FR-41).
    contacts = target.snapshot("contacts.json")
    assert contacts["updated_by"] == "runner"
    assert sorted(contacts["may_message"]) == sorted(ROLES)
    assert all(
        len(members) == len(ROLES) - 1 and agent_id not in members
        for agent_id, members in contacts["may_message"].items()
    )
    # ... written before the first launch: the file's mtime is not later than any `session.started`
    # launch record. The precise order proof is the unit order test; this is the e2e cross-check.
    contacts_mtime = (target.home.factory_root / "contacts.json").stat().st_mtime
    started_times = [
        datetime.fromisoformat(target.records(agent_id)[0]["time"]).timestamp() for agent_id in ROLES
    ]
    assert contacts_mtime <= min(started_times)
    # `status` answers from the same socket, in the same facts.
    assert (status["status"], status["data"]["state"]) == ("ok", "running")
    assert [
        agent["agent_id"]
        for agent in sorted(status["data"]["agents"], key=lambda agent: ROLES.index(agent["agent_id"]))
    ] == list(ROLES)
    assert [
        agent["display_name"]
        for agent in sorted(status["data"]["agents"], key=lambda agent: ROLES.index(agent["agent_id"]))
    ] == list(DISPLAY_NAMES)
    assert status["data"]["health_problems"] == []


def test_should_pause_and_resume_the_factory_when_the_cli_asks_in_that_order(factory):
    # Arrange
    target = factory
    target.cli("start", str(target.blueprint))

    # Act
    paused = target.cli("pause")
    paused_status = target.cli("status")
    paused_control = target.snapshot("control.json")
    resumed = target.cli("resume")
    resumed_status = target.cli("status")

    # Assert
    assert (paused["status"], paused["data"]["state"]) == ("ok", "paused")
    assert paused_control["paused"] is True
    assert paused_status["data"]["state"] == "paused"
    # The pause told every Agent, in its own inbox log inside the scratch `.factory/`.
    for agent_id in ROLES:
        inbox = (target.home.factory_root / "agents" / agent_id / "inbox.jsonl").read_text(encoding="utf-8")
        assert "The Factory is pausing" in inbox
    assert (resumed["status"], resumed["data"]["state"]) == ("ok", "running")
    assert target.snapshot("control.json")["paused"] is False
    assert resumed_status["data"]["state"] == "running"


def test_should_end_every_session_and_boot_the_job_out_when_the_cli_stops(factory):
    # Arrange
    target = factory
    target.cli("start", str(target.blueprint))

    # Act
    stopped = target.cli("stop")

    # Assert
    assert (stopped["status"], stopped["data"]["state"]) == ("ok", "stopped")
    # Every Agent ended by the stop, and its final save is on its record.
    assert target.sessions() == []
    for agent_id in ROLES:
        ended = [record for record in target.records(agent_id) if record["kind"] == "session.ended"]
        assert [(record["end_reason"], record["final_save"]) for record in ended] == [("stop", True)]
    # The panes are closed; only the runner's log window is left.
    # The base log window goes with the session: a stop leaves no tmux server behind.
    assert target.windows() == []
    # The CLI unloaded the launchd job after the shutdown, under its own label.
    assert target.launchd_calls()[0] == f"launchctl bootout gui/{os.getuid()}/dev.celestia.acme-shop.runner"
    # The progress lines are the User's proof that a stop is working, and they go to stderr, so `--json`
    # keeps stdout to the response object alone.
    assert "Stopping. Each Agent saves its work first." in target.last_cli.stderr
    assert "Waited" in target.last_cli.stderr


def test_should_finish_the_stop_and_exit_zero_when_the_progress_stream_is_closed(factory):
    # Arrange
    target = factory
    # A pipe that closes after the headline, and a stderr closed before the CLI starts.
    shapes = [
        f'"{sys.executable}" "{target.cli_app}" stop --json 2>&1 | head -1',
        f'"{sys.executable}" "{target.cli_app}" stop --json 2>&-',
    ]
    results = []
    for shape in shapes:
        target.cli("start", str(target.blueprint))
        before = len(target.launchd_calls())

        # Act
        finished = target.cli_in_shell(shape)
        results.append((shape, finished, target.launchd_calls()[before:], target.sessions()))

    # Assert
    for shape, finished, calls, sessions in results:
        # The response's exit code, not CPython's failed flush of the closed stream (exit 120).
        assert finished.returncode == 0, (shape, finished.stderr)
        # The stop itself ran to the end: every session ended and the job was booted out.
        assert sessions == []
        assert f"launchctl bootout gui/{os.getuid()}/dev.celestia.acme-shop.runner" in calls
    # A closed stderr leaks no progress into the answer: the closed-descriptor shape still prints JSON.
    assert json.loads(results[-1][1].stdout)["data"]["state"] == "stopped"
    # The stop is finished in the runner state the CLI read before it booted the job out.
    stop = json.loads((target.home.root / "registry" / "stop.json").read_text(encoding="utf-8"))
    assert (stop["stopping"], stop["finished_at"] is not None) == (False, True)
