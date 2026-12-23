"""Type aliases shared by the table IO layer."""

import yaml

YAML_DUMPER: type[yaml.CSafeDumper | yaml.SafeDumper] = getattr(
    yaml, "CSafeDumper", yaml.SafeDumper
)
