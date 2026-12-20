"""The runner re-evaluates policy at execution time, including after approval."""

from .storage import prefs
from .registry import registry


def permitted(t):
    cfg = prefs()
    if t["mode"] == "Chat":
        return {}

    def allowed(tool):
        if tool.group not in t["groups"]:
            return False
        if tool.permission != "read" and (
            not cfg[tool.permission] or t["mode"] != "Agent"
        ):
            return False
        if tool.group == "Terminal" and not cfg["writes"]:
            return False
        if tool.group == "Memory" and not cfg["memory"]:
            return False
        return True

    return {k: v for k, v in registry.items() if allowed(v)}


def requires_approval(t, tool):
    return tool.permission != "read" or (
        tool.group == "Files" and t["provider"] != "local"
    )
