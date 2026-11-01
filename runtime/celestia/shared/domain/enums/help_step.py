from enum import StrEnum


class HelpStep(StrEnum):
    """A step of the help ladder (FR-34, D8): the Lab, the Delivery Manager, then the higher Agents."""

    LAB = "lab"
    DELIVERY_MANAGER = "delivery-manager"
    HIGHER = "higher"
