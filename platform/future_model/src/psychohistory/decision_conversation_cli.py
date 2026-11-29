"""Personal terminal session. Protocol is one command per input line."""
import json
import sys

from .contracts import canonical
from .decision_conversation_api import (
    create_conversation_root, current_capabilities, invoke, operation_schemas,
)


def talk(data, *, current=False, release=False, candidate_model=None, candidate_sha256=None):
    current = current or release
    operations = operation_schemas(current=current, release=release)
    hub = create_conversation_root(data, candidate_model=candidate_model, candidate_sha256=candidate_sha256)
    while raw := sys.stdin.buffer.readline(262145):
        try:
            if len(raw) > 262144:
                raise ValueError("Input too long")
            message = json.loads(raw)
            if not isinstance(message, dict) or set(message) != {"operation", "data"}:
                raise ValueError("Invalid message")
            operation = message["operation"]
            if operation == "status" and message["data"] == {}:
                result = hub.status(current=current, release=release)
            elif operation == "capabilities" and message["data"] == {}:
                result = current_capabilities(hub, release=release) if current else hub.capabilities()
            elif isinstance(operation, str) and operation in operations:
                result = invoke(hub, operation, message["data"], current=current, release=release)
            else:
                raise ValueError("Unknown operation")
        except (TypeError, ValueError, KeyError, PermissionError, RecursionError):
            result = {"status": "REJECTED", "reason": "请核对会话、修订及请求格式。"}
        print(canonical(result), flush=True)
        if len(raw) > 262144:
            return 1
    return 0
