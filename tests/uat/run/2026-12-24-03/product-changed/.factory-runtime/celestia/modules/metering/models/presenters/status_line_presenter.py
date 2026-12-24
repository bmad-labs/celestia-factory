from dataclasses import dataclass

MISSING = "—"
SEPARATOR = " · "


@dataclass(frozen=True)
class StatusLinePresenter:
    """The visible line of one status-line refresh (05-claude-code-integration/status-line.md)."""

    line: str

    @classmethod
    def of(
        cls,
        display_name: str,
        role: str | None,
        model: str | None,
        effort: str | None,
        subagents: int,
        cost_usd: float,
        context_used_pct: float | None,
        five_pct: float | None,
    ) -> StatusLinePresenter:
        return cls(
            SEPARATOR.join(
                (
                    display_name,
                    role or MISSING,
                    f"{model or MISSING} {effort or MISSING}",
                    f"{subagents} sub",
                    f"${cost_usd:.2f}",
                    f"ctx {_percent(context_used_pct)}",
                    f"5h {_percent(five_pct)}",
                )
            )
        )

    @classmethod
    def blank(cls) -> StatusLinePresenter:
        """What a status line Claude Code sent no reading for shows."""
        return cls(MISSING)


def _percent(value: float | None) -> str:
    """`22`, `37.5` or `—`: one decimal at most, and no trailing `.0`."""
    if value is None:
        return MISSING
    return f"{value:.1f}".removesuffix(".0")
