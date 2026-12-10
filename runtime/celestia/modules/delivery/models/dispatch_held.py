from celestia.utils.factory_error import FactoryError


class DispatchHeld(FactoryError):
    """`CF602` while another Story's live Dev Agent holds the Lab (AD-1, D3, D31).

    The dispatch answers the refusal to the claim's caller, which parks the claim naming the holder. It
    lives here, not beside the use case, because the handler and the use case both name it and the
    command package imports the handler first.
    """
