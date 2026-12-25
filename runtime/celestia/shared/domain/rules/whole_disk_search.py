"""A recursive search that starts above the home folder opens the User's photos and other apps' data.

macOS then asks the User for access in the name of the program that started the runner, once per kind of
data. The rule is a tripwire like `gh_write_command`: it reads the command as written. A search inside double
quotes, a script or a variable passes, and so does one behind a program the rule does not know (`xargs`).
"""

import posixpath
from collections.abc import Iterable, Iterator
from fnmatch import fnmatchcase
from itertools import dropwhile, takewhile

from celestia.shared.domain.rules.gh_write_command import program_calls

# Programs that always go into subfolders, and whether their first plain word is a pattern, not a folder.
SEARCHES = {
    "find": False,
    "gfind": False,
    "bfs": False,
    "du": False,
    "tree": False,
    "fd": True,
    "rg": True,
    "ag": True,
}
FINDS = frozenset({"find", "gfind", "bfs"})
# The options that stand before the folders of a `find`.
FIND_OPTIONS = frozenset({"-H", "-L", "-P", "-E", "-X", "-d", "-s", "-x"})
# Programs that go into subfolders only with a flag: the letters of a short flag, and the long flag.
RECURSIVE_FLAGS = {
    "ls": ("R", ("--recursive",)),
    "grep": ("rR", ("--recursive", "--dereference-recursive")),
    "egrep": ("rR", ("--recursive",)),
    "fgrep": ("rR", ("--recursive",)),
    "ugrep": ("rR", ("--recursive",)),
}
PATTERN_FIRST = frozenset({"grep", "egrep", "fgrep", "ugrep"})
# With one of these flags no plain word is the pattern, so each plain word is a folder.
PATTERN_LETTERS = "ef"
PATTERN_FLAGS = frozenset({"--regexp", "--file", "--files"})
# The flags that take the next word as their value: it is not a folder.
GREP_VALUES = "efABCmdD"
RG_VALUES = "efABCmgtTjMrd"
VALUE_LETTERS = {
    "grep": GREP_VALUES,
    "egrep": GREP_VALUES,
    "fgrep": GREP_VALUES,
    "ugrep": GREP_VALUES,
    "rg": RG_VALUES,
    "ag": RG_VALUES,
    "fd": "eEtdSxXcj",
    "tree": "IPLo",
}
VALUE_FLAGS = frozenset({"--regexp", "--file", "--glob", "--type", "--max-depth", "--max-count", "--context"})
# A search of one level only lists names, as `ls` does.
DEPTH_FLAGS = {
    "find": ("-maxdepth",),
    "gfind": ("-maxdepth",),
    "bfs": ("-maxdepth",),
    "tree": ("-L",),
    "fd": ("-d", "--max-depth"),
    "rg": ("-d", "--max-depth"),
}
ONE_LEVEL = ("0", "1")
# Programs that run the rest of their words as a command; `gh_write_command` follows only its own wrappers.
RUNNERS = frozenset({"timeout", "gtimeout", "nice", "command", "exec", "builtin", "caffeinate"})
# The writable disk is also mounted here, so each path has a second name below it.
DATA_VOLUME = "/system/volumes/data"
# The folders of the home that hold photos and the data of other apps: any search in them raises the question.
PRIVATE_FOLDERS = ("library/containers", "library/group containers", "pictures")
GLOB = frozenset("*?[")


def searches_whole_disk(command: str, home: str, folder: str) -> bool:
    """True when a command of the line searches the whole Mac, the whole home folder or other apps' data.

    `folder` is where the command starts; a `cd` in the line moves it, because `cd ~ && find .` reads the
    same files as `find ~`.
    """
    start = folder
    for words in program_calls(command):
        call = _without_runner(list(_without_redirects(words)))
        if not call:
            continue
        name = call[0].rsplit("/", 1)[-1]
        if name in ("cd", "pushd"):
            # `cd -` goes back to a folder the line does not name; the start folder stands for it.
            folder = start if "-" in call else _absolute(next(_plain(call[1:]), "~"), home, folder)
        elif any(is_whole_disk(target, home, folder) for target in _targets(name, call[1:])):
            return True
    return False


def is_whole_disk(target: str, home: str, folder: str) -> bool:
    """True when a search of `target` reaches the home folder from above, photos or other apps' data."""
    path = _absolute(target, home, folder)
    # macOS compares names without case.
    path = path.casefold()
    if path == DATA_VOLUME or path.startswith(f"{DATA_VOLUME}/"):
        path = path.removeprefix(DATA_VOLUME) or "/"
    home = home.casefold()
    if any(f"{path}/".startswith(f"{posixpath.join(home, private)}/") for private in PRIVATE_FOLDERS):
        return True
    wide = _wide_folders(home)
    if GLOB.isdisjoint(path):
        return path in wide
    return any(fnmatchcase(candidate, path) for candidate in wide)


def _wide_folders(home: str) -> tuple[str, ...]:
    above = [home]
    while above[-1] not in ("/", ""):
        above.append(posixpath.dirname(above[-1]))
    return (*above, posixpath.join(home, "library"), "/system", "/system/volumes")


def _targets(name: str, arguments: list[str]) -> Iterable[str]:
    """The folders the call searches; the current folder when it names none, and nothing for one level."""
    if name in RECURSIVE_FLAGS:
        letters, long_flags = RECURSIVE_FLAGS[name]
        if not any(_has_flag(word, letters, long_flags) for word in arguments):
            return ()
    elif name not in SEARCHES:
        return ()
    if _is_one_level(name, arguments):
        return ()
    if name in FINDS:
        return list(_start_folders(arguments)) or (".",)
    words = list(_plain(_without_values(name, arguments)))
    pattern_first = name in PATTERN_FIRST or SEARCHES.get(name, False)
    if pattern_first and not any(_gives_pattern(name, word) for word in arguments):
        words = words[1:]
    return words or (".",)


def _gives_pattern(name: str, word: str) -> bool:
    if word.startswith("--"):
        return word.split("=", 1)[0] in PATTERN_FLAGS
    # `fd -e py` names an extension, and its pattern stays a plain word.
    return name != "fd" and word.startswith("-") and word[-1] in PATTERN_LETTERS


def _without_values(name: str, arguments: list[str]) -> Iterator[str]:
    """The words without the values of flags, so the pattern of `rg -A 3 / src` stays the first word."""
    letters = VALUE_LETTERS.get(name, "")
    words = iter(arguments)
    for word in words:
        yield word
        if word in VALUE_FLAGS or (len(word) > 1 and word[0] == "-" != word[1] and word[-1] in letters):
            next(words, None)


def _without_redirects(words: list[str]) -> Iterator[str]:
    """The words without `2>/dev/null` and the like, which `shlex` splits into `2`, `>` and the file."""
    index = 0
    while index < len(words):
        following = words[index + 1] if index + 1 < len(words) else ""
        if _is_redirect(words[index]):
            index += 2
        elif words[index].isdigit() and _is_redirect(following):
            index += 3
        else:
            yield words[index]
            index += 1


def _is_redirect(word: str) -> bool:
    return bool(word) and set(word) <= set("<>&|") and not set(word).isdisjoint("<>")


def _start_folders(arguments: list[str]) -> Iterator[str]:
    """The folders of a `find`: the plain words before its first test, because `-path '/x/*'` only filters."""
    words = dropwhile(FIND_OPTIONS.__contains__, arguments)
    return takewhile(lambda word: not word.startswith(("-", "(", "!")), words)


def _has_flag(word: str, letters: str, long_flags: tuple[str, ...]) -> bool:
    if word.startswith("--"):
        return word in long_flags
    return word.startswith("-") and any(letter in word for letter in letters)


def _is_one_level(name: str, arguments: list[str]) -> bool:
    flags = DEPTH_FLAGS.get(name, ())
    for index, word in enumerate(arguments):
        flag, equals, value = word.partition("=")
        if flag in flags:
            following = arguments[index + 1] if index + 1 < len(arguments) else ""
            return (value if equals else following) in ONE_LEVEL
        if len(flag) == 3 and flag[:2] in flags:
            return flag[2] in ONE_LEVEL
    return False


def _plain(arguments: list[str]) -> Iterator[str]:
    return (word for word in arguments if word and not word.startswith("-"))


def _without_runner(words: list[str]) -> list[str]:
    """The words after `timeout 60`, `nice -n 5` or `command`, which run the rest as a command."""
    while words and words[0].rsplit("/", 1)[-1] in RUNNERS:
        words = words[1:]
        while words and (words[0].startswith("-") or words[0][0].isdigit()):
            words = words[1:]
    return words


def _absolute(target: str, home: str, folder: str) -> str:
    for name in ("~", "$HOME", "${HOME}"):
        if target == name or target.startswith(f"{name}/"):
            target = home + target.removeprefix(name)
            break
    path = posixpath.normpath(posixpath.join(folder, target))
    # POSIX keeps two leading slashes, and macOS reads them as one.
    return f"/{path.lstrip('/')}" if path.startswith("/") else path
