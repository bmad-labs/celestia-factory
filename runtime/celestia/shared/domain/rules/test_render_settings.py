import json
from pathlib import Path

import pytest

from celestia.shared.domain.enums.role import SHARED_ROLES, Role
from celestia.shared.domain.rules.render_settings import (
    broken_pins,
    holdout_deny_rules,
    login_deny_rule,
    permission_mode,
    render_settings,
    secrets_deny_rule,
)
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT

HOME = Path('/Users/u/.celestia/a"b')
HOLDOUTS = DEFAULT_LAYOUT.holdouts_folder
TEMPLATES = Path(__file__).resolve().parents[4] / "settings"
GOOD = {
    "disableAllHooks": False,
    "crossSessionInbound": "accept",
    "cleanupPeriodDays": 30,
    "statusLine": {
        "type": "command",
        "command": "/h/bin/celestia-statusline",
        "refreshInterval": 30,
    },
    "permissions": {"defaultMode": "acceptEdits"},
    "env": {"FACTORY_SETTINGS_MARKER": "n-1"},
    "hooks": {
        "SessionStart": [
            {"hooks": [{"type": "command", "command": "/h/bin/celestia-hook session-start", "timeout": 10}]}
        ],
        "CwdChanged": [
            {"hooks": [{"type": "command", "command": "/h/bin/celestia-hook cwd-changed", "timeout": 5}]}
        ],
        "PreToolUse": [
            {"hooks": [{"type": "command", "command": "/h/bin/celestia-hook pre-tool-use", "timeout": 5}]}
        ],
        "PermissionRequest": [
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": "/h/bin/celestia-hook permission-request",
                        "timeout": 5,
                    }
                ]
            }
        ],
        "PostToolUse": [
            {"hooks": [{"type": "command", "command": "/h/bin/celestia-hook post-tool-use", "timeout": 5}]}
        ],
        "FileChanged": [
            {"hooks": [{"type": "command", "command": "/h/bin/celestia-hook file-changed", "timeout": 30}]}
        ],
        "StopFailure": [
            {"hooks": [{"type": "command", "command": "/h/bin/celestia-hook stop-failure", "timeout": 5}]}
        ],
        "Stop": [{"hooks": [{"type": "command", "command": "/h/bin/celestia-hook stop", "timeout": 10}]}],
        "PreCompact": [
            {"hooks": [{"type": "command", "command": "/h/bin/celestia-hook pre-compact", "timeout": 5}]}
        ],
    },
}
EVERY_HOOK = [
    "hooks.SessionStart must run a command that names celestia-hook session-start",
    "hooks.CwdChanged must run a command that names celestia-hook cwd-changed",
    "hooks.PreToolUse must run a command that names celestia-hook pre-tool-use",
    "hooks.PermissionRequest must run a command that names celestia-hook permission-request",
    "hooks.PostToolUse must run a command that names celestia-hook post-tool-use",
    "hooks.FileChanged must run a command that names celestia-hook file-changed",
    "hooks.StopFailure must run a command that names celestia-hook stop-failure",
    "hooks.Stop must run a command that names celestia-hook stop",
    "hooks.PreCompact must run a command that names celestia-hook pre-compact",
]


def test_should_fill_every_placeholder_as_json_text_when_the_template_is_rendered():
    # Arrange
    template = (
        '{"allow": ["Read(/{{home}}/work/lab-*/**)"], "env": {"FACTORY_SETTINGS_MARKER": "{{marker}}",'
        ' "FACTORY_AGENT_ID": "{{agent_id}}", "FACTORY_ROLE": "{{role}}"}}'
    )

    # Act
    result = render_settings(template, HOME, "n-1", "lab-1-dev", "dev", HOLDOUTS)

    # Assert
    assert result == {
        "allow": ['Read(//Users/u/.celestia/a"b/work/lab-*/**)'],
        "env": {"FACTORY_SETTINGS_MARKER": "n-1", "FACTORY_AGENT_ID": "lab-1-dev", "FACTORY_ROLE": "dev"},
    }


@pytest.mark.parametrize(("template", "error"), [("[1]", TypeError), ("{", ValueError)])
def test_should_raise_when_the_template_is_not_a_json_object(template, error):
    # Arrange
    home = HOME

    # Act
    act = lambda: render_settings(template, home, "n-1", "po", "po", HOLDOUTS)

    # Assert
    with pytest.raises(error):
        act()


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({}, []),
        ({"disableAllHooks": True}, ["disableAllHooks must be false"]),
        ({"crossSessionInbound": "deny"}, ['crossSessionInbound must be "accept"']),
        ({"cleanupPeriodDays": 7}, ["cleanupPeriodDays must be 30"]),
        (
            {"permissions": {"defaultMode": "bypassPermissions"}},
            ["permissions.defaultMode must be set and never bypassPermissions"],
        ),
        ({"permissions": {}}, ["permissions.defaultMode must be set and never bypassPermissions"]),
        ({"env": {"FACTORY_SETTINGS_MARKER": "n-2"}}, ["env.FACTORY_SETTINGS_MARKER must be {{marker}}"]),
        ({"statusLine": None}, ["statusLine must run bin/celestia-statusline"]),
        (
            {"statusLine": {"type": "command", "command": "/h/bin/mine", "refreshInterval": 30}},
            ["statusLine.command must name bin/celestia-statusline"],
        ),
        (
            {"statusLine": {"type": "command", "command": "/h/bin/celestia-statusline"}},
            ["statusLine.refreshInterval must be 30"],
        ),
    ],
)
def test_should_name_each_broken_pin_when_a_rendered_file_is_checked(change, expected):
    # Arrange
    settings = json.loads(json.dumps({**GOOD, **change}))

    # Act
    result = broken_pins(settings, "n-1")

    # Assert
    assert result == expected


@pytest.mark.parametrize(
    ("hooks", "expected"),
    [
        (None, EVERY_HOOK),
        ({}, EVERY_HOOK),
        (
            {"SessionStart": [{"hooks": [{"type": "command", "command": "/bin/true"}]}]},
            EVERY_HOOK,
        ),
        (
            {"SessionStart": "celestia-hook session-start"},
            EVERY_HOOK,
        ),
    ],
)
def test_should_name_every_missing_hook_when_a_rendered_file_has_no_working_hook(hooks, expected):
    # Arrange
    settings = {name: value for name, value in GOOD.items() if name != "hooks"} | {"hooks": hooks}

    # Act
    result = broken_pins(settings, "n-1")

    # Assert
    assert result == expected


def test_should_refuse_a_template_that_holds_a_placeholder_the_renderer_does_not_fill():
    # Arrange
    template = '{"permissions": {"deny": ["Read({{repo}}/**)"]}}'

    # Act
    act = lambda: render_settings(template, HOME, "n-1", "po", "po", HOLDOUTS)

    # Assert
    with pytest.raises(ValueError) as raised:
        act()
    assert "placeholder" in str(raised.value)


def test_should_read_the_default_mode_when_permissions_hold_one():
    # Arrange
    settings = GOOD

    # Act
    result = permission_mode(settings)

    # Assert
    assert result == "acceptEdits"


@pytest.mark.parametrize("role", (*SHARED_ROLES, Role.VALIDATOR))
def test_should_render_the_agent_identity_and_keep_every_pin_when_a_shipped_template_is_rendered(role):
    # Arrange
    template = (TEMPLATES / f"{role}.json").read_text()
    base = ["Bash", "Edit", "Write", "Read", "Grep", "Glob", "WebSearch", "WebFetch"]
    lab_read = f"Read(/{HOME}/work/lab-*/**)"

    # Act
    result = render_settings(template, HOME, "n-1", str(role), str(role), HOLDOUTS)

    # Assert
    assert (result["env"]["FACTORY_AGENT_ID"], result["env"]["FACTORY_ROLE"]) == (str(role), str(role))
    assert broken_pins(result, "n-1") == []
    assert permission_mode(result) == "acceptEdits"
    assert result["permissions"]["allow"] == (base if role is Role.VALIDATOR else [*base, lab_read])


def test_should_allow_the_web_tools_with_no_ask_or_agent_rule_when_every_shipped_template_is_rendered():
    # Arrange
    templates = sorted(TEMPLATES.glob("*.json"))

    # Act
    rendered = {
        path.stem: render_settings(path.read_text(), HOME, "n-1", path.stem, path.stem, HOLDOUTS)[
            "permissions"
        ]
        for path in templates
    }

    # Assert
    assert set(rendered) == {str(role) for role in Role}
    for role, permissions in rendered.items():
        assert {"WebSearch", "WebFetch"} <= set(permissions["allow"]), role
        assert "ask" not in permissions, role
        assert not [rule for rule in permissions["deny"] if rule.startswith("Agent")], role


def test_should_name_the_two_worktree_depths_when_the_holdout_rules_are_rendered():
    # Arrange
    home = HOME

    # Act
    rules = holdout_deny_rules(home, HOLDOUTS)

    # Assert
    assert rules == (
        f"Read(/{HOME}/work/*/.ai-aftifacts/planning-artifacts/holdouts/**)",
        f"Read(/{HOME}/work/*/*/.ai-aftifacts/planning-artifacts/holdouts/**)",
    )


@pytest.mark.parametrize("role", (*SHARED_ROLES, Role.DEV))
def test_should_carry_the_holdout_and_secrets_deny_rules_when_a_non_validator_template_is_rendered(role):
    # Arrange
    template = (TEMPLATES / f"{role}.json").read_text()
    required = (*holdout_deny_rules(HOME, HOLDOUTS), secrets_deny_rule(HOME), login_deny_rule(HOME))

    # Act
    result = render_settings(template, HOME, "n-1", str(role), str(role), HOLDOUTS)

    # Assert
    assert result["permissions"]["deny"] == list(required)
    assert broken_pins(result, "n-1", required) == []


def test_should_hide_only_the_pending_login_when_the_validator_template_is_rendered():
    # Arrange
    template = (TEMPLATES / "validator.json").read_text()

    # Act
    result = render_settings(template, HOME, "n-1", "validator", "validator", HOLDOUTS)

    # Assert
    assert result["permissions"]["deny"] == [login_deny_rule(HOME)]


def test_should_name_the_secrets_folder_when_the_secrets_deny_rule_is_rendered():
    # Arrange
    home = HOME

    # Act
    rule = secrets_deny_rule(home)

    # Assert
    assert rule == f"Read(/{HOME}/secrets/**)"


def test_should_name_the_pending_login_when_the_login_deny_rule_is_rendered():
    # Arrange
    home = HOME

    # Act
    rule = login_deny_rule(home)

    # Assert
    assert rule == f"Read(/{HOME}/registry/login.json)"


@pytest.mark.parametrize(
    ("deny", "expected"),
    [
        ([], ["permissions.deny must hold Read(//h/work/*/.ai-aftifacts/planning-artifacts/holdouts/**)"]),
        (
            ["Read(/h/work/*/.ai-aftifacts/planning-artifacts/holdouts/**)"],
            ["permissions.deny must hold Read(//h/work/*/.ai-aftifacts/planning-artifacts/holdouts/**)"],
        ),
        (["Read(//h/work/*/.ai-aftifacts/planning-artifacts/holdouts/**)"], []),
    ],
    ids=["no-deny", "single-slash", "double-slash"],
)
def test_should_refuse_a_single_slash_rule_when_the_holdout_deny_is_checked(deny, expected):
    # Arrange
    rule = "Read(//h/work/*/.ai-aftifacts/planning-artifacts/holdouts/**)"
    settings = json.loads(json.dumps({**GOOD, "permissions": {"defaultMode": "acceptEdits", "deny": deny}}))

    # Act
    result = broken_pins(settings, "n-1", (rule,))

    # Assert
    assert result == expected


@pytest.mark.parametrize("role", (*SHARED_ROLES, Role.DEV, Role.VALIDATOR))
def test_should_match_the_pane_question_in_every_shipped_template_when_the_guard_is_rendered(role):
    # Arrange
    template = (TEMPLATES / f"{role}.json").read_text()

    # Act
    result = render_settings(template, HOME, "n-1", str(role), str(role), HOLDOUTS)

    # Assert
    [pretool] = result["hooks"]["PreToolUse"]
    assert "AskUserQuestion" in pretool["matcher"].split("|")


@pytest.mark.parametrize("role", (*SHARED_ROLES, Role.VALIDATOR))
def test_should_register_the_guards_and_the_doorbell_with_their_timeouts_when_a_shipped_template_is_rendered(
    role,
):
    # Arrange
    template = (TEMPLATES / f"{role}.json").read_text()

    # Act
    result = render_settings(template, HOME, "n-1", str(role), str(role), HOLDOUTS)

    # Assert
    assert result["hooks"] == {
        "SessionStart": [
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": f"{HOME}/bin/celestia-hook session-start",
                        "timeout": 10,
                    }
                ]
            }
        ],
        "CwdChanged": [
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": f"{HOME}/bin/celestia-hook cwd-changed",
                        "timeout": 5,
                    }
                ]
            }
        ],
        "PreToolUse": [
            {
                "matcher": "Bash|Read|Edit|Write|MultiEdit|NotebookEdit|Grep|Glob|AskUserQuestion",
                "hooks": [
                    {
                        "type": "command",
                        "command": f"{HOME}/bin/celestia-hook pre-tool-use",
                        "timeout": 5,
                    }
                ],
            }
        ],
        "PermissionRequest": [
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": f"{HOME}/bin/celestia-hook permission-request",
                        "timeout": 5,
                    }
                ]
            }
        ],
        "PostToolUse": [
            {
                "matcher": "*",
                "hooks": [
                    {
                        "type": "command",
                        "command": f"{HOME}/bin/celestia-hook post-tool-use",
                        "timeout": 5,
                    }
                ],
            }
        ],
        "FileChanged": [
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": f"{HOME}/bin/celestia-hook file-changed",
                        "asyncRewake": True,
                        "timeout": 30,
                    }
                ]
            }
        ],
        "StopFailure": [
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": f"{HOME}/bin/celestia-hook stop-failure",
                        "timeout": 5,
                    }
                ]
            }
        ],
        "Stop": [
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": f"{HOME}/bin/celestia-hook stop",
                        "timeout": 10,
                    }
                ]
            }
        ],
        "PreCompact": [
            {
                "hooks": [
                    {
                        "type": "command",
                        "command": f"{HOME}/bin/celestia-hook pre-compact",
                        "timeout": 5,
                    }
                ]
            }
        ],
    }


@pytest.mark.parametrize("template", sorted(TEMPLATES.glob("*.json")), ids=lambda path: path.stem)
def test_should_hide_the_commit_trailer_when_any_role_settings_file_renders(template):
    # Arrange
    text = template.read_text()

    # Act
    result = render_settings(text, HOME, "n-1", template.stem, template.stem, HOLDOUTS)

    # Assert
    assert result["attribution"] == {"commit": "", "pr": "", "sessionUrl": False}


@pytest.mark.parametrize("template", sorted(TEMPLATES.glob("*.json")), ids=lambda path: path.stem)
def test_should_disable_the_feedback_survey_when_any_role_settings_render(template):
    # Arrange
    text = template.read_text()

    # Act
    result = render_settings(text, HOME, "n-1", template.stem, template.stem, HOLDOUTS)

    # Assert
    assert result["env"]["CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY"] == "1"


@pytest.mark.parametrize("role", (*SHARED_ROLES, Role.VALIDATOR))
def test_should_hold_a_permission_request_hook_when_any_role_settings_render(role):
    # Arrange
    template = (TEMPLATES / f"{role}.json").read_text()

    # Act
    result = render_settings(template, HOME, "n-1", str(role), str(role), HOLDOUTS)

    # Assert
    assert result["hooks"]["PermissionRequest"] == [
        {
            "hooks": [
                {
                    "type": "command",
                    "command": f"{HOME}/bin/celestia-hook permission-request",
                    "timeout": 5,
                }
            ]
        }
    ]


def test_should_name_the_permission_request_hook_when_a_rendered_file_has_none():
    # Arrange
    hooks = {name: value for name, value in GOOD["hooks"].items() if name != "PermissionRequest"}
    settings = {**GOOD, "hooks": hooks}

    # Act
    result = broken_pins(settings, "n-1")

    # Assert
    assert result == [
        "hooks.PermissionRequest must run a command that names celestia-hook permission-request"
    ]


def test_should_name_the_permission_request_hook_when_its_timeout_is_not_five():
    # Arrange
    hooks = json.loads(json.dumps(GOOD["hooks"]))
    hooks["PermissionRequest"][0]["hooks"][0]["timeout"] = 30
    settings = {**GOOD, "hooks": hooks}

    # Act
    result = broken_pins(settings, "n-1")

    # Assert
    assert result == [
        "hooks.PermissionRequest must run a command that names celestia-hook permission-request"
    ]


def test_should_name_the_permission_request_hook_when_the_file_lists_it_twice():
    # Arrange
    hooks = json.loads(json.dumps(GOOD["hooks"]))
    duplicate = json.loads(json.dumps(hooks["PermissionRequest"][0]))
    duplicate["hooks"][0]["timeout"] = 1
    hooks["PermissionRequest"].append(duplicate)
    settings = {**GOOD, "hooks": hooks}

    # Act
    result = broken_pins(settings, "n-1")

    # Assert
    assert result == [
        "hooks.PermissionRequest must run a command that names celestia-hook permission-request"
    ]


def test_should_name_the_permission_request_hook_when_its_entry_holds_two_hooks():
    # Arrange
    hooks = json.loads(json.dumps(GOOD["hooks"]))
    correct = hooks["PermissionRequest"][0]["hooks"][0]
    hooks["PermissionRequest"][0]["hooks"].append({**correct, "timeout": 1})
    settings = {**GOOD, "hooks": hooks}

    # Act
    result = broken_pins(settings, "n-1")

    # Assert
    assert result == [
        "hooks.PermissionRequest must run a command that names celestia-hook permission-request"
    ]


@pytest.mark.parametrize("role", (*SHARED_ROLES, Role.VALIDATOR))
def test_should_name_the_status_line_and_its_refresh_when_a_shipped_template_is_rendered(role):
    # Arrange
    template = (TEMPLATES / f"{role}.json").read_text()

    # Act
    result = render_settings(template, HOME, "n-1", str(role), str(role), HOLDOUTS)

    # Assert
    assert result["statusLine"] == {
        "type": "command",
        "command": f"{HOME}/bin/celestia-statusline",
        "refreshInterval": 30,
    }


DESIGN_SETTINGS = (
    Path(__file__).resolve().parents[5]
    / ".ai-aftifacts"
    / "planning-artifacts"
    / "architecture"
    / "architecture-celestia-factory-2026-10-29"
    / "designs"
    / "05-claude-code-integration"
    / "settings"
)


@pytest.mark.parametrize("name", ["dev.settings.json", "project.settings.json"])
def test_should_hide_the_commit_trailer_when_a_design_settings_file_is_read(name):
    # Arrange
    path = DESIGN_SETTINGS / name

    # Act
    settings = json.loads(path.read_text(encoding="utf-8"))

    # Assert
    assert settings["attribution"] == {"commit": "", "pr": "", "sessionUrl": False}


def test_should_name_the_configured_folder_when_the_layout_moves_the_holdouts():
    # Arrange
    holdouts = ".ai-artifacts/planning-artifacts/holdouts"
    template = (TEMPLATES / "po.json").read_text()

    # Act
    result = render_settings(template, HOME, "n-1", "po", "po", holdouts)

    # Assert
    assert result["permissions"]["deny"][:2] == [
        f"Read(/{HOME}/work/*/{holdouts}/**)",
        f"Read(/{HOME}/work/*/*/{holdouts}/**)",
    ]
    assert list(holdout_deny_rules(HOME, holdouts)) == result["permissions"]["deny"][:2]
