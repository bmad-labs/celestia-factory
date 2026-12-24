from collections.abc import Callable

from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


def with_token[T](app_token: AppTokenApi, call: Callable[[str], T]) -> T:
    """Run a GitHub call with the current token; when GitHub refuses it, renew once and run again."""
    try:
        return call(app_token.current())
    except FactoryError as error:
        if error.error_code is not ErrorCode.GITHUB_REJECTED:
            raise
    return call(app_token.renew())
