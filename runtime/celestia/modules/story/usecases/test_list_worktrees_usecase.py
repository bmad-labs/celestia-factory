import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from celestia.modules.story.usecases.list_worktrees_usecase import ListWorktreesUseCase

HEAD = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
DESIGNS = (
    Path(__file__).resolve().parents[5]
    / ".ai-aftifacts/planning-artifacts/architecture/architecture-celestia-factory-2026-10-29"
    / "designs"
)
API = DESIGNS / "03-ingress-api"


class FakeSnapshots:
    """One snapshot in memory, with every `replace` counted so a read-only use case shows none."""

    def __init__(self, document=None):
        self.document = document
        self.writes = []

    def read(self, name):
        return self.document

    def replace(self, name, document):
        self.writes.append(document)
        self.document = dict(document)


def _story_entry(lab_id="lab-1", story_id="1-2", head=HEAD, **extra):
    return {
        "path": f"/home/.celestia/shop/work/{lab_id}/story-{story_id}",
        "kind": "story",
        "owner": f"{lab_id}-dev",
        "lab_id": lab_id,
        "story_id": story_id,
        "branch": f"story/{story_id}-login-lockout",
        "head": head,
        "dirty": False,
        **extra,
    }


def _target(*entries):
    return ListWorktreesUseCase(
        FakeSnapshots({"updated_at": "2026-11-02T09:12:00Z", "worktrees": list(entries)})
    )


def test_should_answer_one_labs_entries_when_the_call_names_that_lab():
    # Arrange
    target = _target(_story_entry("lab-1"), _story_entry("lab-2", "2-1"))

    # Act
    result = target.execute("lab-2")

    # Assert
    assert result.to_data() == {
        "worktrees": [
            {
                "path": "/home/.celestia/shop/work/lab-2/story-2-1",
                "owner": "lab-2-dev",
                "lab_id": "lab-2",
                "story_id": "2-1",
                "branch": "story/2-1-login-lockout",
                "head": HEAD,
                "dirty": False,
            }
        ]
    }


def test_should_pass_parked_through_and_leave_it_out_when_the_story_runs():
    # Arrange
    target = _target(_story_entry("lab-1", parked=True), _story_entry("lab-1", "1-3"))

    # Act
    entries = target.execute().to_data()["worktrees"]

    # Assert
    assert (entries[0].get("parked"), entries[1].get("parked")) == (True, None)


def test_should_skip_a_malformed_entry_and_answer_the_rest():
    # Arrange
    broken = _story_entry("lab-1", "1-3")
    broken["head"] = None
    target = _target(broken, _story_entry("lab-1"))

    # Act
    result = target.execute()

    # Assert
    assert [entry["story_id"] for entry in result.to_data()["worktrees"]] == ["1-2"]


@pytest.mark.parametrize("missing", ["path", "branch", "dirty"])
def test_should_skip_an_entry_missing_a_required_field(missing):
    # Arrange
    broken = _story_entry("lab-1", "1-3")
    del broken[missing]
    target = _target(broken, _story_entry("lab-1"))

    # Act
    result = target.execute()

    # Assert
    assert [entry["story_id"] for entry in result.to_data()["worktrees"]] == ["1-2"]


@pytest.mark.parametrize(
    ("field", "value"),
    [("path", 3), ("owner", 3), ("branch", 3), ("head", None), ("dirty", "yes")],
)
def test_should_skip_an_entry_whose_required_field_has_the_wrong_type(field, value):
    # Arrange
    broken = _story_entry("lab-1", "1-3")
    broken[field] = value
    target = _target(broken, _story_entry("lab-1"))

    # Act
    result = target.execute()

    # Assert
    assert [entry["story_id"] for entry in result.to_data()["worktrees"]] == ["1-2"]


def test_should_answer_a_document_that_matches_the_contract_schema_when_the_list_runs():
    # Arrange
    target = _target(
        _story_entry("lab-1", parked=True),
        {
            "path": "/home/.celestia/shop/work/lab-1/validator",
            "kind": "validator",
            "owner": "lab-1-validator",
            "lab_id": "lab-1",
            "branch": "origin/staging",
            "head": HEAD,
            "dirty": False,
        },
    )
    schema_path = API / "rpc" / "agent.worktree.list.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    schema["$id"] = schema_path.resolve().as_uri()
    resources = {}
    for path in (API / "_response.schema.json", DESIGNS / "06-data-modeling" / "_common.schema.json"):
        document = json.loads(path.read_text(encoding="utf-8"))
        document["$id"] = path.resolve().as_uri()
        resources[document["$id"]] = Resource.from_contents(document)
    validator = Draft202012Validator(schema, registry=Registry().with_resources(resources.items()))

    # Act
    answer = {
        "request": {},
        "response": {
            "status": "ok",
            "code": "CF000",
            "message": "Done",
            "data": target.execute().to_data(),
        },
    }
    errors = list(validator.iter_errors(answer))

    # Assert
    assert errors == []


def test_should_answer_no_worktree_when_the_file_holds_no_lab_entry():
    # Arrange
    staging = {
        "path": "/home/.celestia/shop/work/staging",
        "kind": "staging",
        "branch": "staging",
        "head": HEAD,
        "dirty": False,
    }
    target = _target(staging)

    # Act
    result = target.execute()

    # Assert
    assert result.to_data() == {"worktrees": []}


def test_should_answer_no_worktree_when_the_file_was_never_written():
    # Arrange
    target = ListWorktreesUseCase(FakeSnapshots(None))

    # Act
    result = target.execute()

    # Assert
    assert result.to_data() == {"worktrees": []}


def test_should_never_replace_the_snapshot_when_the_list_runs():
    # Arrange
    snapshots = FakeSnapshots({"updated_at": "2026-11-02T09:12:00Z", "worktrees": [_story_entry()]})
    target = ListWorktreesUseCase(snapshots)

    # Act
    target.execute()

    # Assert
    assert snapshots.writes == []
