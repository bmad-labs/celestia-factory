import pytest

from celestia.shared.domain.rules.diff_paths import unreadable_paths


@pytest.mark.parametrize(
    "line",
    [
        "rename from old.md",
        "old mode 100644",
        "new file mode 100644",
        "deleted file mode 100644",
        "Binary files a/x.md and b/x.md differ",
        "GIT binary patch",
    ],
)
def test_should_name_only_the_file_whose_change_the_diff_cannot_show(line):
    # Arrange
    plain = "diff --git a/y.md b/y.md\n--- a/y.md\n+++ b/y.md\n@@ -1 +1 @@\n-a\n+b\n"
    diff = f"{plain}diff --git a/x.md b/x.md\n{line}\n"

    # Act
    paths = unreadable_paths(diff)

    # Assert
    assert paths == frozenset({"x.md"})
