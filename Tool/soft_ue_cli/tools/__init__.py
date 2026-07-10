"""Tool definitions — single source of truth for CLI and MCP schemas.

Import submodules so ``@register`` decorators fire at import time.
"""

from .registry import (
    ParamSpec,
    ParamType,
    RunMode,
    ToolDef,
    ToolRegistry,
    register,
    tool_registry,
)

# Import tool modules to trigger @register decorators
from . import actors            # noqa: F401
from . import animation         # noqa: F401
from . import assets            # noqa: F401
from . import blueprints        # noqa: F401
from . import camera            # noqa: F401
from . import console           # noqa: F401
from . import customizable_object  # noqa: F401
from . import find              # noqa: F401
from . import function          # noqa: F401
from . import gameplay          # noqa: F401
from . import graph             # noqa: F401
from . import input             # noqa: F401 (shadowing builtin, but ok here)
from . import materials         # noqa: F401
from . import pie               # noqa: F401
from . import profiling         # noqa: F401
from . import project           # noqa: F401
from . import statetree         # noqa: F401
from . import widgets           # noqa: F401

__all__ = [
    "ParamSpec",
    "ParamType",
    "RunMode",
    "ToolDef",
    "ToolRegistry",
    "register",
    "tool_registry",
]
