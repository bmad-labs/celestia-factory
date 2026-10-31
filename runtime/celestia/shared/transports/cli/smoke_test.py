from celestia.shared.domain.apis.smoke_test_api import SmokeTestApi
from celestia.shared.domain.rules.smoke_checks import failure_message
from celestia.shared.domain.types.smoke_check import SmokeResult
from celestia.utils.error_codes import ErrorCode
from celestia.utils.response import Response


def run_smoke_test(smoke: SmokeTestApi, pin: str) -> tuple[Response, str]:
    """Run every check of the pinned version and answer with the response object and its plain summary.

    The run stops at its first failure and keeps its scratch folder, so the User can look at what the
    pinned version did (AD-22, DQ-2, DQ-3).
    """
    report = smoke.run(pin)
    lines = [_describe(result) for result in report.results]
    if report.passed:
        lines.append(f"Claude Code {pin} passed all {len(report.results)} checks. Log: {report.log}")
        response = Response.ok(f"Claude Code {pin} passed the smoke test", report.to_data())
        return response, "\n".join(lines)
    failure = report.failure
    message = failure_message(pin, failure) if failure is not None else f"the {pin} smoke test failed"
    lines.append(f"{message} Scratch folder: {report.scratch}")
    return Response.failure(ErrorCode.SMOKE_TEST_FAILED, message), "\n".join(lines)


def _describe(result: SmokeResult) -> str:
    state = "ok" if result.passed else "FAILED"
    return f"{result.check.id}: {state}. {result.detail}"
