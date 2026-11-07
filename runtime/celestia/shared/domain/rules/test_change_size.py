from celestia.shared.domain.rules.change_size import ChangeSize, change_size, changed_lines

DIFF = """\
diff --git a/src/a.py b/src/a.py
index 1111111..2222222 100644
--- a/src/a.py
+++ b/src/a.py
@@ -1,0 +2,2 @@
+one
+two
@@ -5 +8,0 @@
-removed
diff --git a/src/b.py b/src/b.py
new file mode 100644
--- /dev/null
+++ b/src/b.py
@@ -0,0 +1 @@
+three
"""


def test_should_count_added_and_removed_lines_when_a_diff_is_counted():
    # Arrange
    expected = 4

    # Act
    lines = changed_lines(DIFF)

    # Assert
    assert lines == expected


def test_should_leave_the_file_headers_out_when_a_diff_is_counted():
    # Arrange
    header_only = "--- a/src/a.py\n+++ b/src/a.py\n@@ -1 +1 @@\n"

    # Act
    lines = changed_lines(header_only)

    # Assert
    assert lines == 0


def test_should_count_each_changed_file_once_when_the_change_is_measured():
    # Arrange
    paths = ("src/a.py", "src/b.py", "src/a.py")

    # Act
    size = change_size(DIFF, paths)

    # Assert
    assert size == ChangeSize(lines=4, files=2)
