from dataclasses import dataclass


@dataclass(frozen=True)
class GitHubRepo:
    """The product repo on GitHub, `<owner>/<name>`."""

    owner: str
    name: str

    @property
    def slug(self) -> str:
        """`<repo>` in Factory paths and keychain item names."""
        return f"{self.owner}-{self.name}"

    @property
    def url(self) -> str:
        return f"https://github.com/{self.owner}/{self.name}.git"
