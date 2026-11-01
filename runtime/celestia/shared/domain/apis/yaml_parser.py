from typing import Protocol


class YamlParser(Protocol):
    def parse(self, text: str) -> object:
        """The document in `text`; refuses a repeated mapping key and any text that is not YAML."""
        ...
