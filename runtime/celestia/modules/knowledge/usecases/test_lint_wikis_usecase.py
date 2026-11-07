from celestia.modules.knowledge.models.presenters.wiki_lint_presenter import WikiLintPresenter
from celestia.modules.knowledge.models.requests.lint_wikis_request import LintWikisRequest
from celestia.modules.knowledge.usecases.fakes import NOW, records, wiki
from celestia.modules.knowledge.usecases.lint_wikis_usecase import LintWikisUseCase
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.rules.wiki import FACTORY_FOLDER

TODAY = NOW.astimezone().date().isoformat()
LAB = "labs/lab-1/wiki"


class FakeDays:
    def __init__(self, day=None):
        self.day_value = day

    def day(self):
        return self.day_value

    def save(self, day):
        self.day_value = day


class FakeBus:
    def __init__(self):
        self.commands = []

    def execute(self, command):
        self.commands.append(command)


class OneBrokenWiki:
    """The real wiki store with one folder that raises, as a disk fault does."""

    def __init__(self, files, broken):
        self._files = files
        self.broken = broken

    def folders(self):
        return self._files.folders()

    def page_names(self, folder):
        if folder == self.broken:
            raise OSError("the folder did not read")
        return self._files.page_names(folder)

    def page_text(self, folder, name):
        if folder == self.broken:
            raise OSError("the folder did not read")
        return self._files.page_text(folder, name)


def _target(tmp_path, day=None):
    store = records(tmp_path, NOW)
    files = wiki(tmp_path, NOW)
    days = FakeDays(day)
    bus = FakeBus()
    return LintWikisUseCase(store, files, days, bus, lambda: NOW), store, files, days, bus


def _notices(store, agent_id):
    return [record for record in store.records(inbox_log(agent_id)) if record.fields.get("item") == "notice"]


def test_should_write_one_factory_notice_when_the_factory_wiki_index_is_stale(tmp_path):
    # Arrange
    target, store, files, days, _ = _target(tmp_path)
    files.replace_page(FACTORY_FOLDER, "testing/test-users.md", "# Test users\n")
    files.write_file(
        f"{FACTORY_FOLDER}/index.md",
        "# Index\n\n- [testing/test-users.md](testing/test-users.md)\n- [gone.md](gone.md)\n",
    )

    # Act
    result = target.execute(LintWikisRequest())

    # Assert
    [notice] = _notices(store, "operations-director")
    assert notice.fields["ref"] == "wiki/gone.md"
    assert "is not a page of this wiki" in notice.fields["summary"]
    assert days.day_value == TODAY
    assert result == WikiLintPresenter(problems=1, notices=1)


def test_should_write_one_notice_per_lab_problem_to_the_delivery_manager_when_it_lints(tmp_path):
    # Arrange
    target, store, files, _, _ = _target(tmp_path)
    files.replace_page(LAB, "testing/seed-user.md", "# Seed user\n")
    files.write_file(
        f"{LAB}/index.md",
        "# Index\n\n- [testing/seed-user.md](testing/seed-user.md)\n"
        "- [gone.md](gone.md)\n- [also-gone.md](also-gone.md)\n",
    )

    # Act
    target.execute(LintWikisRequest())

    # Assert
    notices = _notices(store, "delivery-manager")
    assert sorted(notice.fields["ref"] for notice in notices) == [
        f"{LAB}/also-gone.md",
        f"{LAB}/gone.md",
    ]
    assert _notices(store, "operations-director") == []


def test_should_do_nothing_when_the_day_was_linted_already(tmp_path):
    # Arrange
    target, store, files, _, bus = _target(tmp_path, day=TODAY)
    files.replace_page(FACTORY_FOLDER, "testing/test-users.md", "# Test users\n")

    # Act
    result = target.execute(LintWikisRequest())

    # Assert
    assert result == WikiLintPresenter(problems=0, notices=0)
    assert _notices(store, "operations-director") == []
    assert bus.commands == []


def test_should_cap_the_notices_at_ten_per_wiki_when_many_problems_exist(tmp_path):
    # Arrange
    target, store, files, _, _ = _target(tmp_path)
    pages = "".join(f"- [gone-{index}.md](gone-{index}.md)\n" for index in range(12))
    files.write_file(f"{FACTORY_FOLDER}/index.md", f"# Index\n\n{pages}")

    # Act
    result = target.execute(LintWikisRequest())

    # Assert
    assert len(_notices(store, "operations-director")) == 10
    assert result == WikiLintPresenter(problems=12, notices=10)


def test_should_write_no_item_when_the_wiki_has_no_problem(tmp_path):
    # Arrange
    target, store, files, days, bus = _target(tmp_path)
    files.replace_page(FACTORY_FOLDER, "testing/test-users.md", "# Test users\n")
    files.write_file(
        f"{FACTORY_FOLDER}/index.md",
        "# Index\n\n- [testing/test-users.md](testing/test-users.md)\n",
    )

    # Act
    result = target.execute(LintWikisRequest())

    # Assert
    assert result == WikiLintPresenter(problems=0, notices=0)
    assert _notices(store, "operations-director") == []
    assert bus.commands == []
    assert days.day_value == TODAY


def test_should_wake_the_owner_once_when_it_wrote_several_notices(tmp_path):
    # Arrange
    target, _, files, _, bus = _target(tmp_path)
    files.write_file(f"{LAB}/index.md", "# Index\n\n- [gone.md](gone.md)\n- [also-gone.md](also-gone.md)\n")

    # Act
    target.execute(LintWikisRequest())

    # Assert
    assert [command.agent_id for command in bus.commands] == ["delivery-manager"]


def test_should_write_one_notice_per_broken_link_when_a_page_has_two(tmp_path):
    # Arrange
    target, store, files, _, _ = _target(tmp_path)
    files.replace_page(LAB, "testing/a.md", "# A\n\nSee [b](gone.md) and [c](other-gone.md).\n")
    files.write_file(f"{LAB}/index.md", "# Index\n\n- [testing/a.md](testing/a.md)\n")

    # Act
    target.execute(LintWikisRequest())

    # Assert
    notices = _notices(store, "delivery-manager")
    assert len(notices) == 2
    assert len({notice.request_id for notice in notices}) == 2


def test_should_lint_again_when_a_wiki_could_not_be_read(tmp_path):
    # Arrange
    store = records(tmp_path, NOW)
    files = wiki(tmp_path, NOW)
    days = FakeDays()
    broken = OneBrokenWiki(files, LAB)
    target = LintWikisUseCase(store, broken, days, FakeBus(), lambda: NOW)
    files.replace_page(FACTORY_FOLDER, "testing/test-users.md", "# Test users\n")
    files.write_file(
        f"{FACTORY_FOLDER}/index.md",
        "# Index\n\n- [testing/test-users.md](testing/test-users.md)\n- [gone.md](gone.md)\n",
    )
    files.replace_page(LAB, "testing/seed-user.md", "# Seed user\n")

    # Act
    target.execute(LintWikisRequest())

    # Assert
    assert days.day_value is None
    assert [notice.fields["ref"] for notice in _notices(store, "operations-director")] == ["wiki/gone.md"]

    # Act
    broken.broken = None
    target.execute(LintWikisRequest())

    # Assert
    assert days.day_value == TODAY


def test_should_fit_a_notice_key_in_the_schema_limit_when_the_page_and_target_are_long(tmp_path):
    # Arrange
    target, store, files, _, _ = _target(tmp_path)
    page = f"testing/{'a' * 120}.md"
    broken = f"notes/{'b' * 120}.md"
    files.replace_page(LAB, page, f"# Long\n\nSee [out]({broken}).\n")
    files.write_file(f"{LAB}/index.md", f"# Index\n\n- [{page}]({page})\n")

    # Act
    target.execute(LintWikisRequest())

    # Assert
    [notice] = _notices(store, "delivery-manager")
    assert notice.request_id.startswith(f"runner:wiki-lint:{TODAY}:{LAB}:")
    assert len(notice.request_id) <= 128
    assert notice.request_id.rsplit(":", 1)[-1].isalnum()


def test_should_keep_two_findings_apart_when_their_page_and_kind_are_the_same(tmp_path):
    # Arrange
    target, store, files, _, _ = _target(tmp_path)
    files.replace_page(LAB, "testing/a.md", "# A\n\nSee [b](one.md) and [c](two.md).\n")
    files.write_file(f"{LAB}/index.md", "# Index\n\n- [testing/a.md](testing/a.md)\n")

    # Act
    target.execute(LintWikisRequest())

    # Assert
    keys = {notice.request_id for notice in _notices(store, "delivery-manager")}
    assert len(keys) == 2
