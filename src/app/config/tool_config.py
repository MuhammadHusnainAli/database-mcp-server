"""
Load and evaluate the tool-exposure configuration (enable_tools.yml).

The server uses this to decide which MCP tools to register at start-up. See
enable_tools.yml (in this directory) for the file format and resolution rules.

The resolution order for a single tool name (first match wins):
    1. name in `disable`            -> False
    2. name has a value in `tools`  -> that bool
    3. name in `enable`             -> True
    4. `enable` is a non-empty list -> False   (whitelist mode)
    5. otherwise                    -> `default`
"""

import logging
from functools import lru_cache
from pathlib import Path

import yaml

_log = logging.getLogger("database-mcp-server")

_CONFIG_PATH = Path(__file__).resolve().parent / "enable_tools.yml"


class ToolConfig:
    """
    In-memory view of enable_tools.yml with per-tool enable/disable resolution.

    Attributes:
        default: Fallback state for tools not mentioned anywhere.
        tools: Explicit per-tool boolean overrides.
        enable: Allow-list of tool names (whitelist mode when non-empty).
        disable: Deny-list of tool names (always wins).
    """

    def __init__(
        self,
        *,
        default: bool = True,
        tools: dict[str, bool] | None = None,
        enable: list[str] | None = None,
        disable: list[str] | None = None,
    ) -> None:
        self.default = default
        self.tools = tools or {}
        self.enable = enable or []
        self.disable = disable or []

    def is_enabled(self, name: str) -> bool:
        """
        Decide whether the tool named ``name`` should be exposed.

        Args:
            name: The tool's registered name (the handler function name).

        Returns:
            True if the tool should be registered, False otherwise.
        """
        if name in self.disable:
            return False
        if name in self.tools:
            return bool(self.tools[name])
        if name in self.enable:
            return True
        if self.enable:  # non-empty allow-list => whitelist mode
            return False
        return self.default


def _coerce_name_list(value: object, field: str) -> list[str]:
    """
    Normalize a YAML value into a list of tool-name strings.

    Args:
        value: Raw parsed YAML value for the field.
        field: Field name, used only for error messages.

    Returns:
        List of stripped names (empty if value is None).

    Raises:
        ValueError: If value is not a list of strings.
    """
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ValueError(f"enable_tools.yml: `{field}` must be a list of tool names")
    return [v.strip() for v in value if v.strip()]


def _load_config(path: Path) -> ToolConfig:
    """
    Parse enable_tools.yml into a ToolConfig (all-enabled if missing/empty).

    Args:
        path: Path to the YAML file.

    Returns:
        A ToolConfig instance.

    Raises:
        ValueError: If the file is present but malformed.
    """
    if not path.is_file():
        _log.info("No enable_tools.yml at %s — all tools enabled", path)
        return ToolConfig()

    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    if raw is None:
        return ToolConfig()
    if not isinstance(raw, dict):
        raise ValueError("enable_tools.yml: top level must be a mapping")

    default = raw.get("default", True)
    if not isinstance(default, bool):
        raise ValueError("enable_tools.yml: `default` must be true or false")

    tools_raw = raw.get("tools") or {}
    if not isinstance(tools_raw, dict):
        raise ValueError("enable_tools.yml: `tools` must be a mapping of name -> true/false")
    tools: dict[str, bool] = {}
    for name, enabled in tools_raw.items():
        if not isinstance(enabled, bool):
            raise ValueError(f"enable_tools.yml: `tools.{name}` must be true or false")
        tools[str(name).strip()] = enabled

    return ToolConfig(
        default=default,
        tools=tools,
        enable=_coerce_name_list(raw.get("enable"), "enable"),
        disable=_coerce_name_list(raw.get("disable"), "disable"),
    )


@lru_cache
def get_tool_config() -> ToolConfig:
    """
    Return the cached ToolConfig loaded from enable_tools.yml.

    Returns:
        Validated ToolConfig instance.

    Raises:
        ValueError: If the config file exists but is malformed.
    """
    return _load_config(_CONFIG_PATH)
