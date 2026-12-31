from pathlib import Path

import pytest

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.skill_check import (
    SkillNeed,
    missing_factory_message,
    missing_skill_message,
    missing_skills,
    named_skills,
    not_pushed_message,
    role_skill_message,
    skill_lines,
)

ROLE_FILE = """---
name: factory-dev
requires-skills: bmad-build-auto (fallback bmad-build), bmad-spec
---
"""


def test_should_read_each_named_skill_and_its_fallback_when_the_frontmatter_has_requires_skills():
    # Arrange
    target = named_skills

    # Act
    needs = target("factory-dev", ROLE_FILE)

    # Assert
    assert needs == (
        SkillNeed("factory-dev", "bmad-build-auto", "bmad-build"),
        SkillNeed("factory-dev", "bmad-spec", None),
    )


def test_should_read_no_need_when_the_role_skill_has_no_requires_skills_line():
    # Arrange
    target = named_skills

    # Act
    needs = target("factory-review-lead", "---\nname: factory-review-lead\n---\n")

    # Assert
    assert needs == ()


def test_should_refuse_a_requires_skills_item_that_does_not_name_a_skill_when_the_line_is_read():
    # Arrange
    target = named_skills
    text = "---\nrequires-skills: bmad-spec (fallback)\n---\n"

    # Act
    act = lambda: target("factory-po", text)

    # Assert
    with pytest.raises(ValueError) as raised:
        act()
    assert "bmad-spec (fallback)" in str(raised.value)
    assert "requires-skills" in str(raised.value)


def test_should_refuse_a_role_file_when_it_has_no_frontmatter():
    # Arrange
    target = named_skills

    # Act
    act = lambda: target("factory-dev", "# Dev Agent\n\nRun the build.\n")

    # Assert
    with pytest.raises(ValueError) as raised:
        act()
    assert "no readable frontmatter" in str(raised.value)


def test_should_refuse_a_requires_skills_line_that_names_nothing_when_the_line_is_read():
    # Arrange
    target = named_skills
    text = "---\nrequires-skills:\n---\n"

    # Act
    act = lambda: target("factory-po", text)

    # Assert
    with pytest.raises(ValueError) as raised:
        act()
    assert "requires-skills" in str(raised.value)
    assert "names no skill" in str(raised.value)


def test_should_refuse_a_fallback_that_names_the_skill_itself_when_the_line_is_read():
    # Arrange
    target = named_skills
    text = "---\nrequires-skills: bmad-build (fallback bmad-build)\n---\n"

    # Act
    act = lambda: target("factory-dev", text)

    # Assert
    with pytest.raises(ValueError) as raised:
        act()
    assert "own fallback" in str(raised.value)


def test_should_name_both_skills_when_the_named_skill_and_its_fallback_are_absent():
    # Arrange
    need = SkillNeed("factory-dev", "bmad-build-auto", "bmad-build")
    target = missing_skills
    exists = lambda name: False

    # Act
    missing = target((need,), exists)

    # Assert
    assert missing == (need,)
    message = missing_skill_message(missing, Path("/product"))
    assert "bmad-build-auto (fallback bmad-build)" in message
    assert "/product" in message
    assert "npx bmad-method@6.12.4 install" in message
    assert "run `npx bmad-method@6.12.4 install` in /product" in message
    assert "\n" not in message
    assert message.endswith("then run the check again")


def test_should_name_only_the_named_skill_when_a_need_has_no_fallback_and_is_absent():
    # Arrange
    need = SkillNeed("factory-po", "bmad-spec", None)
    target = missing_skills
    exists = lambda name: False

    # Act
    missing = target((need,), exists)

    # Assert
    assert missing == (need,)
    message = missing_skill_message(missing, Path("/product"))
    assert "bmad-spec" in message
    assert "fallback" not in message


def test_should_accept_the_need_when_only_the_fallback_exists():
    # Arrange
    need = SkillNeed("factory-dev", "bmad-build-auto", "bmad-build")
    target = missing_skills
    exists = lambda name: name == "bmad-build"

    # Act
    missing = target((need,), exists)

    # Assert
    assert missing == ()


def test_should_print_one_line_per_skill_group_when_every_named_skill_exists():
    # Arrange
    needs = (
        SkillNeed("factory-dev", "bmad-build-auto", "bmad-build"),
        SkillNeed("factory-po", "bmad-spec", None),
    )
    target = skill_lines
    exists = lambda name: name in {"bmad-build", "bmad-spec"}

    # Act
    lines = target(needs, exists)

    # Assert
    assert lines == (
        "factory-dev: bmad-build-auto (fallback bmad-build) ok",
        "factory-po: bmad-spec ok",
    )


def test_should_print_one_line_per_need_when_a_role_names_two_skills():
    # Arrange
    needs = (
        SkillNeed("factory-po", "bmad-spec", None),
        SkillNeed("factory-po", "bmad-build", None),
    )
    target = skill_lines
    exists = lambda name: True

    # Act
    lines = target(needs, exists)

    # Assert
    assert lines == ("factory-po: bmad-spec ok", "factory-po: bmad-build ok")


def test_should_name_the_product_and_the_skill_folder_when_no_role_skill_is_installed():
    # Arrange
    product = Path("/product")

    # Act
    message = missing_factory_message(product)

    # Assert
    assert "/product" in message
    assert "/product/.claude/skills" in message
    assert "requires-skills" in message
    assert "run `npx celestia-factory install` in /product" in message
    assert "npx bmad-method@6.12.4 install" not in message


def test_should_read_a_comment_a_quote_and_an_inline_list_when_the_line_uses_yaml():
    # Arrange
    target = named_skills

    # Act
    commented = target("factory-po", "---\nrequires-skills: bmad-spec  # the PO skill\n---\n")
    quoted = target("factory-po", '---\nrequires-skills: "bmad-spec"\n---\n')
    listed = target("factory-po", "---\nrequires-skills: [bmad-spec, bmad-build]\n---\n")

    # Assert
    assert commented == (SkillNeed("factory-po", "bmad-spec", None),)
    assert quoted == (SkillNeed("factory-po", "bmad-spec", None),)
    assert listed == (
        SkillNeed("factory-po", "bmad-spec", None),
        SkillNeed("factory-po", "bmad-build", None),
    )


def test_should_refuse_a_fallback_of_a_fallback_when_the_item_names_one():
    # Arrange
    target = named_skills
    text = "---\nrequires-skills: a (fallback b (fallback c))\n---\n"

    # Act
    act = lambda: target("factory-dev", text)

    # Assert
    with pytest.raises(ValueError) as raised:
        act()
    assert "fallback of a fallback" in str(raised.value)


def test_should_name_a_duplicate_need_once_when_two_roles_need_the_same_skill():
    # Arrange
    needs = (
        SkillNeed("factory-architect", "bmad-correct-course", None),
        SkillNeed("factory-po", "bmad-correct-course", None),
    )
    target = missing_skill_message

    # Act
    message = target(needs, Path("/product"))

    # Assert
    assert message.count("bmad-correct-course") == 1


def test_should_say_commit_and_push_when_the_checkout_holds_a_skill_the_staging_tree_lacks():
    # Arrange
    needs = (SkillNeed("factory-po", "bmad-spec", None),)
    target = not_pushed_message

    # Act
    message = target(needs, Path("/product"))

    # Assert
    assert "The product at /product" in message
    assert "origin/staging" in message
    assert "commit and push" in message
    assert "npx bmad-method@6.12.4 install" not in message


def test_should_name_the_worktree_when_a_role_worktree_lacks_a_declared_skill():
    # Arrange
    needs = (SkillNeed("factory-dev", "bmad-build-auto", "bmad-build"),)
    target = role_skill_message

    # Act
    message = target(needs, Path("/home/work/factory-dev"))

    # Assert
    assert "/home/work/factory-dev" in message
    assert "origin/staging" in message
    assert "push or discard" in message


def test_should_say_why_the_worktree_was_not_moved_when_a_stale_note_is_given():
    # Arrange
    needs = (SkillNeed("factory-po", "bmad-spec", None),)
    note = "It holds 1 uncommitted change. Commit it, then start again."
    target = role_skill_message

    # Act
    message = target(needs, Path("/home/work/po"), note)

    # Assert
    assert message == f"The po worktree at /home/work/po is missing bmad-spec. {note}"


def test_should_pin_the_shipped_role_declarations_when_the_skills_are_read():
    # Arrange
    skills = Path(__file__).resolve().parents[5] / "skills"
    expected = {
        "factory-architect": (
            SkillNeed("factory-architect", "bmad-architecture", None),
            SkillNeed("factory-architect", "bmad-correct-course", None),
            SkillNeed("factory-architect", "bmad-deep-recon", None),
        ),
        "factory-delivery-manager": (
            SkillNeed("factory-delivery-manager", "bmad-retrospective", None),
            SkillNeed("factory-delivery-manager", "bmad-deep-recon", None),
        ),
        "factory-dev": (
            SkillNeed("factory-dev", "bmad-build-auto", "bmad-build"),
            SkillNeed("factory-dev", "bmad-deep-recon", None),
        ),
        "factory-operations-director": (SkillNeed("factory-operations-director", "bmad-deep-recon", None),),
        "factory-po": (
            SkillNeed("factory-po", "bmad-spec", None),
            SkillNeed("factory-po", "bmad-build", None),
            SkillNeed("factory-po", "bmad-correct-course", None),
            SkillNeed("factory-po", "bmad-create-epics-and-stories", None),
            SkillNeed("factory-po", "bmad-sprint-planning", None),
            SkillNeed("factory-po", "bmad-deep-recon", None),
        ),
        "factory-review-lead": (SkillNeed("factory-review-lead", "bmad-deep-recon", None),),
        "factory-validator": (SkillNeed("factory-validator", "bmad-deep-recon", None),),
    }

    # Act
    actual = {
        role: named_skills(role, (skills / role / "SKILL.md").read_text(encoding="utf-8"))
        for role in expected
    }

    # Assert
    assert actual == expected


def test_should_report_the_research_skill_for_every_role_when_the_product_lacks_it():
    # Arrange
    skills = Path(__file__).resolve().parents[5] / "skills"
    needs = tuple(
        need
        for role in Role
        for need in named_skills(f"factory-{role}", (skills / f"factory-{role}/SKILL.md").read_text("utf-8"))
    )

    # Act
    missing = missing_skills(needs, lambda name: name != "bmad-deep-recon")

    # Assert
    assert [(need.role, need.name) for need in missing] == [
        (f"factory-{role}", "bmad-deep-recon") for role in Role
    ]


def test_should_name_the_fallback_in_the_dev_skill_when_the_check_reports_it():
    # Arrange
    skills = Path(__file__).resolve().parents[5] / "skills"

    # Act
    body = (skills / "factory-dev/SKILL.md").read_text(encoding="utf-8")

    # Assert
    assert "or `bmad-build` when `celestia install-check` reports that" in body
