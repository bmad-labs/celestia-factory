import json
import stat
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.modules.auth.usecases.fakes import FakeLoginGate
from celestia.modules.control.usecases.fakes import FakeConfig, FakeLocks
from celestia.modules.sessions.commands.handlers.launch_session_handler import LaunchSessionHandler
from celestia.modules.sessions.commands.launch_session_command import LaunchSessionCommand
from celestia.shared.api.impl.claude_cli_process_api import ClaudeCliProcessApi
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.run_fakes import FakeRun
from celestia.shared.api.impl.tmux_cli_api import TmuxCliApi
from celestia.shared.domain.entities.fakes import SHA, make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.runtime_deploy import RuntimeDeploy
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.render_settings import (
    holdout_deny_rules,
    login_deny_rule,
    secrets_deny_rule,
)
from celestia.shared.domain.rules.transcript_path import transcript_path
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, BlueprintGlobs, ProductLayout
from celestia.shared.files.repositories.file_claude_config_repository import FileClaudeConfigRepository
from celestia.shared.files.repositories.file_session_env_repository import FileSessionEnvRepository
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.shared.files.repositories.user_claude_settings_repository import (
    UserClaudeSettingsRepository,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

RUNTIME = Path(__file__).resolve().parents[5]
TEMPLATES = RUNTIME / "settings"
SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
LAB = "lab-1"
STORY = "4-3"
NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
FACTORY_EXEC = [sys.executable, str(RUNTIME / "celestia" / "apps" / "factory_exec.py")]
DEPLOY = RuntimeDeploy(SHA, "d" * 64, NOW, RUNTIME)
PROMPT = "Load the factory-po skill and follow its boot read order."
LOGIN = {"PATH": "/opt/homebrew/bin:/usr/bin", "GITHUB_TOKEN": "secret", "LANG": "C"}


class FakeLoginEnv:
    def environment(self):
        return dict(LOGIN)


class UnreadableRegistry:
    """A registry whose read raises, as an unreadable `sessions.json` does; a save still lands."""

    def __init__(self, error):
        self.error = error
        self.saved = []

    def sessions(self):
        raise self.error

    def save(self, session):
        self.saved.append(session)


class Launcher:
    """The handler with real file stores under `tmp_path`; tmux and `claude` answer through one fake run.

    `dead_panes` is one flag per pane read: 1 answers a dead pane, so a launch retries as it would.
    """

    def __init__(
        self,
        tmp_path,
        config,
        agents="[]",
        held=(),
        template_folder=TEMPLATES,
        records=None,
        dead_panes=(),
        lock_error=None,
        registry=None,
        login=None,
        layout=DEFAULT_LAYOUT,
    ):
        self.home = FactoryHome(tmp_path / "home")
        self.run = FakeRun(self._answer)
        self.config = config
        self.config_folders: list[Path] = []
        self.agents = agents
        self.dead_panes = list(dead_panes)
        self.opened: list[tuple[str, int]] = []
        self.placeholders_answer = ""
        self.session_tags: dict[str, str] = {}
        self.killed_panes: set[str] = set()
        self.session_list_error: str | None = None
        self.registry = registry or JsonRegistryRepository(self.home.sessions_file, lambda: NOW)
        self.records = records or JsonlRecordRepository(
            self.home.factory_root, FileWriteJournal(self.home.write_journal), JsonschemaValidator()
        )
        self.user_skills = tmp_path / "user" / ".claude" / "skills"
        deploy = (
            RuntimeDeploy(SHA, DEPLOY.digest, NOW, template_folder.parent)
            if template_folder != TEMPLATES
            else DEPLOY
        )
        self.target = LaunchSessionHandler(
            self._config_at,
            login or FakeLoginGate(),
            ClaudeCliProcessApi(tmp_path / "tools", self.home.claude_config, self.run, own_environment={}),
            TmuxCliApi(lambda: "", self.run),
            FakeLoginEnv(),
            FakeLocks(held, lock_error),
            FileSessionEnvRepository(self.home.session_env),
            FileClaudeConfigRepository(self.home.claude_config, self.user_skills),
            self.registry,
            self.records,
            self.home,
            lambda: deploy,
            UserClaudeSettingsRepository(tmp_path / "user" / ".claude" / "settings.json"),
            now=lambda: NOW,
            new_session_id=lambda: SESSION,
            new_marker=lambda: "n-1",
            layout=layout,
        )

    def _config_at(self, folder):
        self.config_folders.append(folder)
        return FakeConfig(self.config)

    def _answer(self, argv):
        if "agents" in argv:
            return (0, self.agents, "")
        if "has-session" in argv:
            return (0, "", "") if self.opened else (1, "", "no server running on /tmp/tmux-501/celestia")
        if "new-session" in argv or "new-window" in argv or "split-window" in argv:
            self.opened.append((f"%{len(self.opened) + 3}", 48211 + len(self.opened)))
            pane_id, pid = self.opened[-1]
            return (0, f"{pane_id} {pid}\n", "")
        if "list-panes" in argv:
            fmt = argv[argv.index("-F") + 1]
            if "celestia-placeholder" in fmt:
                return (0, self.placeholders_answer, "")
            if "celestia-session" in fmt:
                if self.session_list_error is not None:
                    return (1, "", self.session_list_error)
                return (
                    0,
                    "".join(
                        f"{pane} {self.session_tags.get(pane, '-')} {pid}\n"
                        for pane, pid in self.opened
                        if pane not in self.killed_panes
                    ),
                    "",
                )
            if not self.opened:
                return (0, "", "")
            pane_id, pid = self.opened[-1]
            dead = self.dead_panes.pop(0) if self.dead_panes else 0
            return (0, f"{pane_id} {pid} {dead}\n", "")
        if "set-option" in argv and "@celestia-session" in argv:
            self.session_tags[argv[argv.index("-t") + 1]] = argv[-1]
        if "kill-pane" in argv:
            pane = argv[argv.index("-t") + 1]
            self.session_tags.pop(pane, None)
            self.killed_panes.add(pane)
        return (0, "", "")

    @property
    def claude(self):
        return str(self.home.root.parent / "tools" / "2.1.308" / "claude")


def _command(home: FactoryHome, resume_session_id=None) -> LaunchSessionCommand:
    return LaunchSessionCommand("po", Role.PO, home.work / "po", PROMPT, resume_session_id)


def test_should_open_the_factory_tab_register_the_pane_pid_and_record_the_start_when_a_new_session_launches(
    tmp_path, config
):
    # Arrange
    launcher = Launcher(tmp_path, config)
    home = launcher.home
    cwd = home.work / "po"

    # Act
    result = launcher.target.execute(_command(home))

    # Assert
    assert result == "Nahida"
    tmux = ["tmux", "-L", "celestia"]
    claude = str(tmp_path / "tools" / "2.1.308" / "claude")
    assert launcher.run.argvs[:2] == [
        [claude, "agents", "--json"],
        [*tmux, "has-session", "-t", "factory"],
    ]
    env_file = home.session_env(SESSION)
    assert launcher.run.argvs[3] == [
        *tmux,
        "new-session",
        "-d",
        "-s",
        "factory",
        "-n",
        "Factory",
        "-c",
        str(cwd),
        "-P",
        "-F",
        "#{pane_id} #{pane_pid}",
        *FACTORY_EXEC,
        SESSION,
        str(env_file),
        "--",
        claude,
        "--session-id",
        SESSION,
        "--name",
        "Nahida",
        "--settings",
        str(home.settings / "po.json"),
        "--setting-sources",
        "project",
        "--strict-mcp-config",
        "--disallowedTools",
        "AskUserQuestion",
        "--permission-mode",
        "acceptEdits",
        "--model",
        config.profiles[Role.PO].model,
        "--effort",
        config.profiles[Role.PO].effort,
        "--autocompact",
        str(config.profiles[Role.PO].autocompact_window),
        PROMPT,
    ]
    assert launcher.run.argvs[4] == [
        *tmux,
        "set-option",
        "-w",
        "-t",
        "factory:Factory",
        "automatic-rename",
        "off",
    ]
    assert launcher.run.argvs[5] == [
        *tmux,
        "set-option",
        "-w",
        "-t",
        "factory:Factory",
        "remain-on-exit",
        "on",
    ]
    assert launcher.run.argvs[6] == [*tmux, "set-option", "-p", "-t", "%3", "@celestia-session", SESSION]
    assert launcher.run.argvs[7] == [*tmux, "select-layout", "-t", "factory:Factory", "tiled"]
    assert launcher.run.argvs[8] == [
        *tmux,
        "list-panes",
        "-s",
        "-t",
        "factory",
        "-F",
        "#{pane_id} #{pane_pid} #{pane_dead}",
    ]
    environment = json.loads(env_file.read_text())
    assert stat.S_IMODE(env_file.stat().st_mode) == 0o600
    assert environment["LANG"] == "C"
    assert environment["CLAUDE_CONFIG_DIR"] == str(home.claude_config)
    assert environment["FACTORY_WORKTREE"] == str(cwd)
    assert environment["PATH"] == f"{home.bin}:/opt/homebrew/bin:/usr/bin"
    assert "GITHUB_TOKEN" not in environment
    assert launcher.registry.sessions() == [
        make_session(
            "po",
            Role.PO,
            SESSION,
            48211,
            display_name="Nahida",
            window_id="%3",
            marker="n-1",
            profile=config.profiles[Role.PO],
        )
    ]
    [record] = launcher.records.tail("agents/po/sessions.jsonl", 5)
    assert record.request_id == f"runner:session:{SESSION}:start"
    assert dict(record.fields) == {
        "agent_id": "po",
        "session_id": SESSION,
        "resumed": False,
        "display_name": "Nahida",
        "cwd": str(cwd),
        "model": config.profiles[Role.PO].model,
        "effort": config.profiles[Role.PO].effort,
        "autocompact_window": config.profiles[Role.PO].autocompact_window,
        "runtime_sha": SHA,
        "transcript": str(transcript_path(home.claude_config, cwd, SESSION)),
    }


def test_should_record_the_story_a_dev_agent_builds_when_the_launch_names_one(tmp_path, config):
    # Arrange
    launcher = Launcher(tmp_path, config)
    home = launcher.home
    prompt = "Load the factory-dev skill and follow its boot read order."

    # Act
    launcher.target.execute(
        LaunchSessionCommand(
            "lab-1-dev",
            Role.DEV,
            home.work / LAB / f"story-{STORY}",
            prompt,
            story_id=STORY,
        )
    )

    # Assert
    [session] = launcher.registry.sessions()
    [record] = launcher.records.tail(f"labs/{LAB}/agents/lab-1-dev/sessions.jsonl", 5)
    assert (session.story_id, record.fields["story_id"]) == (STORY, STORY)


def test_should_kill_the_placeholder_pane_when_the_first_lab_agent_opens(tmp_path, config):
    # Arrange
    launcher = Launcher(tmp_path, config)
    home = launcher.home
    launcher.placeholders_answer = "%5 1 0 sleep\n"

    # Act
    launcher.target.execute(
        LaunchSessionCommand("lab-1-dev", Role.DEV, home.work / LAB / "story", "Build it.", story_id=STORY)
    )

    # Assert
    killed = ["tmux", "-L", "celestia", "kill-pane", "-t", "%5"]
    assert killed in launcher.run.argvs
    assert launcher.run.argvs.index(killed) > launcher.run.argvs.index(
        next(argv for argv in launcher.run.argvs if "new-session" in argv)
    )


@pytest.mark.parametrize("label", ["relaunch", "crash-resume", "runtime-restart"])
def test_should_keep_one_pane_per_agent_when_a_session_relaunches(tmp_path, config, label):
    # Arrange: every relaunch of one session id must replace its pane, not split a second one.
    launcher = Launcher(tmp_path, config)
    home = launcher.home
    launcher.target.execute(_command(home))
    first_pane = launcher.session_tags.copy()

    # Act
    launcher.target.execute(_command(home, SESSION))

    # Assert
    assert list(first_pane) == ["%3"]
    assert ("%3", SESSION) in first_pane.items()
    assert list(launcher.session_tags) == ["%4"]
    assert launcher.session_tags["%4"] == SESSION
    killed = ["tmux", "-L", "celestia", "kill-pane", "-t", "%3"]
    assert killed in launcher.run.argvs
    tagged = [
        index
        for index, argv in enumerate(launcher.run.argvs)
        if "set-option" in argv and "@celestia-session" in argv
    ]
    assert tagged[-1] < launcher.run.argvs.index(killed)


def test_should_replace_an_untagged_pane_when_the_registry_pid_matches_it(tmp_path, config):
    # Arrange: a pane the previous runtime launched carries no option, only its recorded pid.
    launcher = Launcher(tmp_path, config)
    home = launcher.home
    launcher.target.execute(_command(home))
    launcher.session_tags.clear()

    # Act
    launcher.target.execute(_command(home, SESSION))

    # Assert
    assert ["tmux", "-L", "celestia", "kill-pane", "-t", "%3"] in launcher.run.argvs
    assert launcher.session_tags == {"%4": SESSION}


def test_should_refuse_the_launch_when_the_session_panes_do_not_list(tmp_path, config):
    # Arrange: a guessed pane list could tag a second pane with the same session id.
    launcher = Launcher(tmp_path, config)
    home = launcher.home
    launcher.target.execute(_command(home))
    launcher.session_list_error = "server is busy"

    # Act
    act = lambda: launcher.target.execute(_command(home, SESSION))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
    assert len(launcher.opened) == 1


def test_should_keep_the_old_pane_when_the_relaunch_never_lives(tmp_path, config):
    # Arrange: the kept crash pane must survive a launch that cannot start.
    launcher = Launcher(tmp_path, config)
    home = launcher.home
    launcher.target.execute(_command(home))
    launcher.dead_panes = [1, 1]

    # Act
    act = lambda: launcher.target.execute(_command(home, SESSION))

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert ["tmux", "-L", "celestia", "kill-pane", "-t", "%3"] not in launcher.run.argvs


def test_should_keep_the_old_pane_when_the_new_session_cannot_be_registered(tmp_path, config):
    # Arrange: the commit is the last chance to keep the kept pane's history.
    launcher = Launcher(tmp_path, config)
    home = launcher.home
    launcher.target.execute(_command(home))
    launcher.registry.save = lambda session: (_ for _ in ()).throw(
        FactoryError(ErrorCode.UNKNOWN, "the registry did not write")
    )

    # Act
    act = lambda: launcher.target.execute(_command(home, SESSION))

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert ["tmux", "-L", "celestia", "kill-pane", "-t", "%3"] not in launcher.run.argvs
    assert ["tmux", "-L", "celestia", "kill-pane", "-t", "%4"] in launcher.run.argvs


def test_should_name_the_pane_and_the_session_with_the_generated_name_when_one_is_given(tmp_path, config):
    # Arrange
    launcher = Launcher(tmp_path, config)
    home = launcher.home
    command = LaunchSessionCommand(
        "lab-1-validator",
        Role.VALIDATOR,
        home.work / "lab-1" / "validator",
        "Load the factory-validator skill and follow its boot read order.",
        display_name="Ganyu",
    )

    # Act
    result = launcher.target.execute(command)

    # Assert
    launched = next(argv for argv in launcher.run.argvs if "--session-id" in argv)
    assert result == "Ganyu"
    assert launched[launched.index("-n") + 1] == "Labs"
    assert launched[launched.index("--name") + 1] == "Ganyu"
    assert launcher.registry.sessions()[0].display_name == "Ganyu"


LAB_CREATED = Record.create(
    "runner",
    "lab.created",
    "runner:lab.created:lab-1",
    {
        "lab_id": "lab-1",
        "work_unit": "epic-1",
        "term_set": "teyvat",
        "lab_name": "Liyue",
        "dev_name": "Keqing",
        "validator_name": "Ganyu",
        "port_base": 4100,
    },
    NOW,
)


@pytest.mark.parametrize(
    ("lab_records", "expected"),
    [([LAB_CREATED], "Ganyu"), ([], "Domain 1 App Validator")],
    ids=["its-own-name", "the-title-when-no-lab-names-it"],
)
def test_should_name_a_lab_member_from_its_lab_record_when_the_launch_brings_no_name(
    tmp_path, config, lab_records, expected
):
    # Arrange
    launcher = Launcher(tmp_path, config)
    for record in lab_records:
        launcher.records.append("labs.jsonl", record)
    command = LaunchSessionCommand(
        "lab-1-validator", Role.VALIDATOR, launcher.home.work / "lab-1" / "validator", PROMPT
    )

    # Act
    result = launcher.target.execute(command)

    # Assert
    assert result == expected
    assert launcher.registry.sessions()[0].display_name == expected


def test_should_launch_under_the_title_when_the_lab_records_do_not_read(tmp_path, config):
    # Arrange
    launcher = Launcher(tmp_path, config)
    launcher.home.factory_root.mkdir(parents=True, exist_ok=True)
    (launcher.home.factory_root / "labs.jsonl").mkdir()
    command = LaunchSessionCommand(
        "lab-1-validator", Role.VALIDATOR, launcher.home.work / "lab-1" / "validator", PROMPT
    )

    # Act
    result = launcher.target.execute(command)

    # Assert
    assert result == "Domain 1 App Validator"


def test_should_add_the_lab_values_when_a_lab_two_validator_session_launches(tmp_path, config):
    # Arrange
    launcher = Launcher(tmp_path, config)
    command = LaunchSessionCommand(
        "lab-2-validator",
        Role.VALIDATOR,
        launcher.home.work / "lab-2" / "validator",
        "Load the factory-validator skill and follow its boot read order.",
    )

    # Act
    launcher.target.execute(command)

    # Assert
    environment = json.loads(launcher.home.session_env(SESSION).read_text())
    assert (
        environment["FACTORY_LAB_PORT_BASE"],
        environment["FACTORY_LAB_DB"],
        environment["FACTORY_LAB_PROJECT"],
    ) == ("4200", "lab-2", "lab-2")


def test_should_render_the_role_settings_pre_trust_the_folder_and_link_user_skills_when_a_session_launches(
    tmp_path, config
):
    # Arrange
    launcher = Launcher(tmp_path, config)
    home = launcher.home

    # Act
    launcher.target.execute(_command(home))

    # Assert
    settings_file = home.settings / "po.json"
    settings = json.loads(settings_file.read_text())
    assert stat.S_IMODE(settings_file.stat().st_mode) == 0o600
    assert (settings["disableAllHooks"], settings["crossSessionInbound"], settings["cleanupPeriodDays"]) == (
        False,
        "accept",
        30,
    )
    assert settings["permissions"]["defaultMode"] == "acceptEdits"
    assert f"Read(/{home.root}/work/lab-*/**)" in settings["permissions"]["allow"]
    assert settings["env"]["FACTORY_SETTINGS_MARKER"] == "n-1"
    assert settings["env"]["FACTORY_HOME"] == str(home.root)
    trusted = json.loads((home.claude_config / ".claude.json").read_text())["projects"]
    assert trusted == {str(home.work / "po"): {"hasTrustDialogAccepted": True}}
    assert (home.claude_config / "skills").readlink() == launcher.user_skills
    assert sorted(path.name for path in home.claude_config.iterdir()) == [".claude.json", "skills"]


def test_should_resume_with_the_same_flags_keep_compaction_counts_and_record_a_resume_when_an_id_is_given(
    tmp_path, config
):
    # Arrange
    launcher = Launcher(tmp_path, config)
    marked = datetime(2026, 11, 2, 8, 55, tzinfo=UTC)
    launcher.registry.save(
        make_session(
            "po",
            Role.PO,
            SESSION,
            100,
            compactions=2,
            status=SessionStatus.DOWN,
            last_outcome_at=marked,
        )
    )

    # Act
    launcher.target.execute(_command(launcher.home, resume_session_id=SESSION))

    # Assert
    launched = next(argv for argv in reversed(launcher.run.argvs) if FACTORY_EXEC[1] in argv)
    assert launched[launched.index("--", launched.index(FACTORY_EXEC[1])) + 2 : launched.index("--name")] == [
        "--resume",
        SESSION,
    ]
    [session] = launcher.registry.sessions()
    assert (session.pid, session.compactions, session.status) == (48211, 2, SessionStatus.STARTING)
    assert session.last_outcome_at == marked
    [record] = launcher.records.tail("agents/po/sessions.jsonl", 5)
    assert record.request_id == f"runner:session:{SESSION}:resume:n-1"
    assert record.fields["resumed"] is True


def test_should_render_the_holdout_and_secrets_deny_rules_when_a_non_validator_session_launches(
    tmp_path, config
):
    # Arrange
    launcher = Launcher(tmp_path, config)

    # Act
    launcher.target.execute(_command(launcher.home))

    # Assert
    settings = json.loads((launcher.home.settings / "po.json").read_text())
    assert settings["permissions"]["deny"] == [
        *holdout_deny_rules(launcher.home.root, DEFAULT_LAYOUT.holdouts_folder),
        secrets_deny_rule(launcher.home.root),
        login_deny_rule(launcher.home.root),
    ]


def test_should_hide_only_the_pending_login_when_the_validator_session_launches(tmp_path, config):
    # Arrange
    launcher = Launcher(tmp_path, config)
    command = LaunchSessionCommand(
        "lab-1-validator", Role.VALIDATOR, launcher.home.work / "lab-1" / "validator", PROMPT
    )

    # Act
    launcher.target.execute(command)

    # Assert
    settings = json.loads((launcher.home.settings / "lab-1-validator.json").read_text())
    assert settings["permissions"]["deny"] == [login_deny_rule(launcher.home.root)]


def test_should_refuse_with_cf608_when_the_template_carries_no_holdout_deny_rule(tmp_path, config):
    # Arrange
    templates = tmp_path / "templates" / "settings"
    templates.mkdir(parents=True)
    template = json.loads((TEMPLATES / "po.json").read_text())
    del template["permissions"]["deny"]
    (templates / "po.json").write_text(json.dumps(template))
    launcher = Launcher(tmp_path, config, template_folder=templates)

    # Act
    act = lambda: launcher.target.execute(_command(launcher.home))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_INVALID
    assert raised.value.message.count("permissions.deny must hold Read(//") == 3


def test_should_start_fresh_when_a_flagged_session_is_resumed(tmp_path, config):
    # Arrange
    launcher = Launcher(tmp_path, config)
    launcher.registry.save(
        make_session("po", Role.PO, SESSION, 100, status=SessionStatus.DOWN, holdout_read=True)
    )

    # Act
    launcher.target.execute(_command(launcher.home, resume_session_id=SESSION))

    # Assert
    launched = next(argv for argv in reversed(launcher.run.argvs) if FACTORY_EXEC[1] in argv)
    assert launched[launched.index("--", launched.index(FACTORY_EXEC[1])) + 2 : launched.index("--name")] == [
        "--session-id",
        SESSION,
    ]
    [session] = launcher.registry.sessions()
    assert session.holdout_read is False
    [record] = launcher.records.tail("agents/po/sessions.jsonl", 5)
    assert record.request_id == f"runner:session:{SESSION}:start"
    assert record.fields["resumed"] is False


def test_should_start_fresh_when_the_registry_does_not_read_at_a_flagged_resume(tmp_path, config):
    # Arrange
    registry = UnreadableRegistry(OSError("sessions.json cannot be read"))
    launcher = Launcher(tmp_path, config, registry=registry)

    # Act
    launcher.target.execute(_command(launcher.home, resume_session_id=SESSION))

    # Assert
    launched = next(argv for argv in reversed(launcher.run.argvs) if FACTORY_EXEC[1] in argv)
    assert launched[launched.index("--", launched.index(FACTORY_EXEC[1])) + 2 : launched.index("--name")] == [
        "--session-id",
        SESSION,
    ]
    [saved] = registry.saved
    assert (saved.session_id, saved.holdout_read) == (SESSION, False)
    [record] = launcher.records.tail("agents/po/sessions.jsonl", 5)
    assert record.fields["resumed"] is False


def test_should_resume_a_flagged_session_when_the_role_is_the_app_validator(tmp_path, config):
    # Arrange
    launcher = Launcher(tmp_path, config)
    launcher.registry.save(
        make_session(
            "lab-1-validator",
            Role.VALIDATOR,
            SESSION,
            100,
            status=SessionStatus.DOWN,
            holdout_read=True,
        )
    )
    command = LaunchSessionCommand(
        "lab-1-validator",
        Role.VALIDATOR,
        launcher.home.work / LAB / "validator",
        "Load the factory-validator skill and follow its boot read order.",
        resume_session_id=SESSION,
    )

    # Act
    launcher.target.execute(command)

    # Assert
    launched = next(argv for argv in reversed(launcher.run.argvs) if FACTORY_EXEC[1] in argv)
    assert launched[launched.index("--", launched.index(FACTORY_EXEC[1])) + 2 : launched.index("--name")] == [
        "--resume",
        SESSION,
    ]
    [session] = launcher.registry.sessions()
    assert session.holdout_read is True


@pytest.mark.parametrize(
    ("agents", "held", "code"),
    [
        ("[]", {SESSION}, ErrorCode.SESSION_RUNNING),
        (f'[{{"sessionId": "{SESSION}", "pid": 7, "status": "idle"}}]', (), ErrorCode.SESSION_RUNNING),
        ('[{"sessionId": "other", "name": "Nahida", "pid": 7, "status": "busy"}]', (), ErrorCode.NAME_TAKEN),
    ],
    ids=["lock-held", "live-process", "name-taken"],
)
def test_should_refuse_and_launch_nothing_when_the_session_or_its_name_is_in_use(
    tmp_path, config, agents, held, code
):
    # Arrange
    launcher = Launcher(tmp_path, config, agents=agents, held=held)

    # Act
    act = lambda: launcher.target.execute(_command(launcher.home, resume_session_id=SESSION))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code == code
    assert launcher.run.argvs == [[launcher.claude, "agents", "--json"]]
    assert launcher.registry.sessions() == []


def test_should_refuse_cf602_naming_the_lock_when_it_cannot_be_read(tmp_path, config):
    # Arrange
    launcher = Launcher(tmp_path, config, lock_error=PermissionError("the lock file refuses to open"))

    # Act
    act = lambda: launcher.target.execute(_command(launcher.home))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_RUNNING
    assert str(launcher.home.session_lock(SESSION)) in raised.value.message
    assert launcher.registry.sessions() == []


@pytest.mark.parametrize(
    "agents",
    [
        '[{"sessionId": "other", "name": "Nahida", "status": "idle"}]',
        f'[{{"sessionId": "{SESSION}", "name": "Nahida"}}]',
    ],
    ids=["other-gone", "own-gone"],
)
def test_should_launch_when_the_listed_session_of_that_name_or_id_has_no_process(tmp_path, config, agents):
    # Arrange
    launcher = Launcher(tmp_path, config, agents=agents)

    # Act
    result = launcher.target.execute(_command(launcher.home, resume_session_id=SESSION))

    # Assert
    assert result == "Nahida"


def test_should_refuse_with_cf608_naming_the_pin_when_the_template_allows_bypass_permissions(
    tmp_path, config
):
    # Arrange
    templates = tmp_path / "templates" / "settings"
    templates.mkdir(parents=True)
    template = json.loads((TEMPLATES / "po.json").read_text())
    template["permissions"]["defaultMode"] = "bypassPermissions"
    (templates / "po.json").write_text(json.dumps(template))
    launcher = Launcher(tmp_path, config, template_folder=templates)

    # Act
    act = lambda: launcher.target.execute(_command(launcher.home))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert (raised.value.error_code, raised.value.message) == (
        ErrorCode.CONFIG_INVALID,
        "settings/po.json: permissions.defaultMode must be set and never bypassPermissions",
    )
    assert launcher.opened == []


class FailingRecords:
    def append(self, path, record):
        raise FactoryError(ErrorCode.LOCK_TIMEOUT)


def test_should_kill_the_new_pane_and_pass_the_error_on_when_recording_the_start_fails(tmp_path, config):
    # Arrange
    launcher = Launcher(tmp_path, config, records=FailingRecords())

    # Act
    act = lambda: launcher.target.execute(_command(launcher.home))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code == ErrorCode.LOCK_TIMEOUT
    assert launcher.run.argvs[-1] == ["tmux", "-L", "celestia", "kill-pane", "-t", "%3"]


def test_should_inherit_the_users_provider_and_keep_the_key_out_of_the_settings(tmp_path, config):
    # Arrange
    launcher = Launcher(tmp_path, config)
    user = tmp_path / "user" / ".claude" / "settings.json"
    user.parent.mkdir(parents=True)
    user.write_text(
        json.dumps(
            {
                # The file names a helper too; the key in `env` wins, so the Factory's own script runs.
                "apiKeyHelper": "/usr/local/bin/get-key",
                "env": {
                    "ANTHROPIC_BASE_URL": "http://localhost:4000",
                    "ANTHROPIC_API_KEY": "sk-uat-secret",
                    "ANTHROPIC_DEFAULT_OPUS_MODEL": "copilot-opus-5.5",
                },
            }
        )
    )
    home = launcher.home

    # Act
    launcher.target.execute(_command(home))

    # Assert
    text = (home.settings / "po.json").read_text()
    settings = json.loads(text)
    assert settings["env"]["ANTHROPIC_BASE_URL"] == "http://localhost:4000"
    assert settings["apiKeyHelper"] == str(home.bin / "claude-key")
    assert "sk-uat-secret" not in text
    helper = (home.bin / "claude-key").read_text()
    assert str(user) in helper and "ANTHROPIC_API_KEY" in helper
    argv = next(argv for argv in launcher.run.argvs if "--model" in argv)
    assert argv[argv.index("--model") + 1] == "copilot-opus-5.5"
    record = launcher.records.records("agents/po/sessions.jsonl")[-1]
    assert record.fields["model"] == "copilot-opus-5.5"


def test_should_keep_the_config_model_and_no_helper_when_the_user_names_no_provider(tmp_path, config):
    # Arrange
    launcher = Launcher(tmp_path, config)
    home = launcher.home

    # Act
    launcher.target.execute(_command(home))

    # Assert
    settings = json.loads((home.settings / "po.json").read_text())
    assert "apiKeyHelper" not in settings
    assert "ANTHROPIC_BASE_URL" not in settings.get("env", {})
    argv = next(argv for argv in launcher.run.argvs if "--model" in argv)
    assert argv[argv.index("--model") + 1] == config.profiles[Role.PO].model
    assert launcher.config_folders == [DEPLOY.root / "config"]


def test_should_carry_the_users_key_helper_when_the_settings_name_no_key(tmp_path, config):
    # Arrange
    launcher = Launcher(tmp_path, config)
    user = tmp_path / "user" / ".claude" / "settings.json"
    user.parent.mkdir(parents=True)
    user.write_text(json.dumps({"apiKeyHelper": "/usr/local/bin/get-key"}))
    home = launcher.home

    # Act
    launcher.target.execute(_command(home))

    # Assert
    settings = json.loads((home.settings / "po.json").read_text())
    assert settings["apiKeyHelper"] == "/usr/local/bin/get-key"
    assert not (home.bin / "claude-key").exists()


def test_should_retry_once_and_register_the_second_pane_when_the_first_pane_is_dead(tmp_path, config):
    # Arrange
    launcher = Launcher(tmp_path, config, dead_panes=[1])

    # Act
    result = launcher.target.execute(_command(launcher.home))

    # Assert
    assert result == "Nahida"
    assert launcher.opened == [("%3", 48211), ("%4", 48212)]
    assert ["tmux", "-L", "celestia", "kill-pane", "-t", "%3"] in launcher.run.argvs
    [session] = launcher.registry.sessions()
    assert (session.window_id, session.pid) == ("%4", 48212)


def test_should_refuse_with_cf999_and_close_both_panes_when_both_panes_die(tmp_path, config):
    # Arrange
    launcher = Launcher(tmp_path, config, dead_panes=[1, 1])

    # Act
    act = lambda: launcher.target.execute(_command(launcher.home))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
    assert "ended at once after 2 launches" in raised.value.message
    assert launcher.registry.sessions() == []
    kills = [argv for argv in launcher.run.argvs if "kill-pane" in argv]
    assert [argv[-1] for argv in kills] == ["%3", "%4"]


def test_should_not_retry_when_the_pane_is_alive(tmp_path, config):
    # Arrange
    launcher = Launcher(tmp_path, config)

    # Act
    launcher.target.execute(_command(launcher.home))

    # Assert
    launches = [argv for argv in launcher.run.argvs if "new-session" in argv]
    assert len(launches) == 1
    assert not [argv for argv in launcher.run.argvs if "kill-pane" in argv]


def test_should_refuse_cf612_and_open_no_pane_when_claude_code_is_not_logged_in(tmp_path, config):
    # Arrange
    gate = FakeLoginGate(error=FactoryError(ErrorCode.LOGIN_REQUIRED, "Claude Code is not logged in."))
    launcher = Launcher(tmp_path, config, login=gate)

    # Act
    act = lambda: launcher.target.execute(_command(launcher.home))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.LOGIN_REQUIRED
    assert launcher.opened == []
    assert launcher.run.argvs == []
    # A launch refusal reaches logs, records and an Agent's inbox, so its gate never names the URL.
    assert (gate.calls, gate.revealed) == (1, False)


def test_should_name_the_configured_holdouts_in_the_deny_rules_and_env_when_the_layout_moves_them(
    tmp_path, config
):
    # Arrange
    layout = ProductLayout(
        planning_artifacts=".ai-artifacts/planning-artifacts",
        implementation_artifacts=".ai-artifacts/implementation-artifacts",
        specs=".ai-artifacts/specs",
        blueprint=BlueprintGlobs(design=("docs/designs/**",)),
    )
    launcher = Launcher(tmp_path, config, layout=layout)

    # Act
    launcher.target.execute(_command(launcher.home))

    # Assert
    settings = json.loads((launcher.home.settings / "po.json").read_text())
    root = launcher.home.root
    assert settings["permissions"]["deny"][:2] == [
        f"Read(/{root}/work/*/.ai-artifacts/planning-artifacts/holdouts/**)",
        f"Read(/{root}/work/*/*/.ai-artifacts/planning-artifacts/holdouts/**)",
    ]
    environment = json.loads(launcher.home.session_env(SESSION).read_text())
    assert environment["CELESTIA_HOLDOUTS"] == ".ai-artifacts/planning-artifacts/holdouts"
    assert json.loads(environment["CELESTIA_BLUEPRINT_DESIGN"]) == ["docs/designs/**"]
