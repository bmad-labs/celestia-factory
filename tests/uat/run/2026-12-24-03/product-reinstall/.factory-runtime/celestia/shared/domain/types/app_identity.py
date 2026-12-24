from dataclasses import dataclass


@dataclass(frozen=True)
class AppIdentity:
    """The Factory App's bot user, the author of every commit the runner makes (AD-14)."""

    slug: str
    bot_user_id: int

    @property
    def author_name(self) -> str:
        return f"{self.slug}[bot]"

    @property
    def author_email(self) -> str:
        return f"{self.bot_user_id}+{self.slug}[bot]@users.noreply.github.com"
