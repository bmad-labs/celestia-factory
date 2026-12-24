from collections.abc import Hashable

import yaml

MERGE_TAG = "tag:yaml.org,2002:merge"


class PyYamlParser:
    """PyYAML with a loader that refuses a repeated mapping key, so no value is dropped silently."""

    def parse(self, text: str) -> object:
        try:
            return yaml.load(text, Loader=_UniqueKeyLoader)
        except (yaml.YAMLError, RecursionError, MemoryError) as error:
            reason = " ".join(str(error).split()) or type(error).__name__
            raise ValueError(reason) from None


class _UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict:
        seen: set[Hashable] = set()
        for key_node, _ in node.value:
            if key_node.tag == MERGE_TAG:
                # A merge key is expanded by PyYAML after this scan; the explicit keys win over it.
                continue
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, Hashable):
                # The parent reports the unhashable key with its own constructor error.
                continue
            if key in seen:
                raise ValueError(f"repeated key {key!r} at line {key_node.start_mark.line + 1}")
            seen.add(key)
        return super().construct_mapping(node, deep=deep)
