import re
from dataclasses import dataclass

_PART = r"[A-Za-z0-9_.-]+"
_OWNER_AND_NAME = re.compile(rf"(?P<owner>{_PART})/(?P<name>{_PART})")
# HTTPS (with or without userinfo, which is dropped), scp-like SSH and ssh:// remotes of github.com.
_REMOTE_URL = re.compile(
    rf"(?:https://(?:[^@/]+@)?github\.com/|git@github\.com:|ssh://git@github\.com/)"
    rf"(?P<owner>{_PART})/(?P<name>{_PART}?)(?:\.git)?/?"
)


@dataclass(frozen=True)
class GitHubRepo:
    """The product repo on GitHub, `<owner>/<name>`."""

    owner: str
    name: str

    @classmethod
    def parse(cls, text: str) -> GitHubRepo:
        """`<owner>/<name>`; raises ValueError for anything else."""
        match = _OWNER_AND_NAME.fullmatch(text)
        if match is None:
            raise ValueError(f"{text!r} is not <owner>/<name>")
        return cls._checked(match["owner"], match["name"], text)

    @classmethod
    def from_remote_url(cls, url: str) -> GitHubRepo:
        """The repo of a github.com remote URL; raises ValueError for any other remote."""
        match = _REMOTE_URL.fullmatch(url.strip())
        if match is None:
            raise ValueError(f"{url!r} is not a github.com remote")
        return cls._checked(match["owner"], match["name"], url)

    @classmethod
    def _checked(cls, owner: str, name: str, text: str) -> GitHubRepo:
        if {owner, name} & {".", ".."}:
            raise ValueError(f"{text!r} is not <owner>/<name>")
        return cls(owner, name)

    @property
    def slug(self) -> str:
        """`<repo>` in Factory paths and keychain item names."""
        return f"{self.owner}-{self.name}"

    @property
    def url(self) -> str:
        return f"https://github.com/{self.owner}/{self.name}.git"

    def __str__(self) -> str:
        return f"{self.owner}/{self.name}"
