from dataclasses import dataclass


@dataclass(frozen=True)
class TickResponse:
    """What one `tick` did, by fixed Agent id.

    `statuses_kept` means the tick could not read its inputs — the config, the registry,
    `claude agents --json`, or the tmux windows — so every status stays as it was
    (04-egress-api/claude-cli.md).
    """

    checked: int = 0
    blocked: tuple[str, ...] = ()
    ended: tuple[str, ...] = ()
    resumed: tuple[str, ...] = ()
    statuses_kept: bool = False
    # The interval one tick logged as sleep; 0 when the two clocks moved together.
    sleep_seconds: int = 0
