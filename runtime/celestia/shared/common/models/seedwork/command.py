class Command:
    """Base of every in-process command: a frozen dataclass whose fields are the payload.

    The module that handles a command owns it; another module sends it through the `CommandBus`.
    """
