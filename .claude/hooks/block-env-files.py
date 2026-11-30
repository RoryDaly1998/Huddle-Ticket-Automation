"""PreToolUse hook: block reading environment files (.env, .env.*, *.env).

Covers Read, Grep, Glob (path/glob/pattern fields) and Bash/PowerShell (command text).
Template files (.env.example, .env.sample, .env.template) are allowed.
Exit code 2 blocks the tool call and feeds stderr back to the model.
"""
import json
import re
import sys

SAFE_SUFFIXES = (".example", ".sample", ".template", ".dist")

# A path component that is an env file: ".env", ".env.<suffix>", or "<name>.env".
ENV_NAME = r"(?:\.env(?:\.[\w-]+)*|[\w-]+\.env)"
PATH_RE = re.compile(r"(?:^|[\\/])" + ENV_NAME + r"$", re.IGNORECASE)
CMD_RE = re.compile(r"(?:^|[\s\"'`=/\\])(" + ENV_NAME + r")(?=$|[\s\"'`;|&<>)])", re.IGNORECASE)


def is_safe(name: str) -> bool:
    return name.lower().endswith(SAFE_SUFFIXES)


def path_is_env(value: str) -> bool:
    value = value.strip().strip("\"'")
    m = PATH_RE.search(value)
    return bool(m) and not is_safe(value)


def command_is_env(cmd: str) -> bool:
    return any(not is_safe(m.group(1)) for m in CMD_RE.finditer(cmd))


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except Exception:
        return 0
    tool = data.get("tool_name", "")
    inp = data.get("tool_input", {}) or {}

    hit = False
    if tool in ("Bash", "PowerShell"):
        hit = command_is_env(str(inp.get("command", "")))
    else:
        for key in ("file_path", "path", "glob", "pattern"):
            v = inp.get(key)
            if isinstance(v, str) and path_is_env(v):
                hit = True
                break

    if hit:
        print(
            "Blocked: reading environment files (.env, .env.*, *.env) is not allowed in this project.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
