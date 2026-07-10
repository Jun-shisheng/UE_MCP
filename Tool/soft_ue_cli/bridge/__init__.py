"""UE bridge communication layer — HTTP JSON-RPC client, server discovery, error types."""

from .client import call_tool, health_check
from .discovery import get_server_url
from .errors import BridgeError, ErrorKind, bug_nudge_payload, format_bug_nudge

__all__ = [
    "BridgeError",
    "ErrorKind",
    "bug_nudge_payload",
    "call_tool",
    "format_bug_nudge",
    "get_server_url",
    "health_check",
]
