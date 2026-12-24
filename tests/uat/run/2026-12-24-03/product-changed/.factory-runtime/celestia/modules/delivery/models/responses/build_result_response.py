from typing import Any


class BuildResultResponse:
    """`data` of one `hook.stop` answer: an empty object, because the records carry the result.

    `03-ingress-api/_api.json` gives `hook.stop` no output field, and `hooks.md:35` says the hook answers
    nothing: the outcome reaches the Delivery Manager through its inbox item and the `run.build-result`
    record, which the hook's own turn never has to read.
    """

    def to_data(self) -> dict[str, Any]:
        return {}
