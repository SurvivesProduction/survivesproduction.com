#!/usr/bin/env python3
"""Lint GitHub Actions workflow files (stdlib only, line based, no YAML parser).

Errors (exit 1):
  - pull_request_target anywhere outside comments
  - the trigger block has no pull_request
  - any secrets.* use, or "secrets: inherit"
  - no top-level "permissions:" block, no "contents: read", or any write / write-all permission
  - a `uses:` that is not a local path (./) and not pinned to a 40-hex commit SHA,
    unless the line carries a "# TODO pin" marker (then it is a TODO, see below)
TODO pins: reported on stdout; they fail only with --strict.

Usage: python3 scripts/ci_lint.py [--strict] FILE [FILE...]
"""
import re
import sys

SHA = re.compile(r"^[0-9a-f]{40}$")
TODO = re.compile(r"#\s*TODO pin\b")


def strip_comment(line):
    """Drop a trailing/whole-line comment (a '#' at line start or after whitespace)."""
    m = re.search(r"(^|\s)#", line)
    return line[: m.start()] if m else line


def lint_text(text):
    """Return (errors, todos), each a list of 'line N: message' strings."""
    errors, todos = [], []
    lines = text.splitlines()
    code = [strip_comment(l) for l in lines]

    def err(i, msg):
        errors.append("line %d: %s" % (i + 1, msg))

    # triggers
    on_idx = next((i for i, l in enumerate(code) if re.match(r"^(on|\"on\"|'on')\s*:", l)), None)
    if on_idx is None:
        errors.append("no top-level 'on:' trigger block")
    else:
        end = next((j for j in range(on_idx + 1, len(code)) if re.match(r"^\S", code[j])), len(code))
        block = "\n".join(code[on_idx:end])
        if not re.search(r"\bpull_request\b(?!_target)", block):
            err(on_idx, "trigger block does not include pull_request")
        if len([x for x in re.findall(r"\b[a-z_]+\b", block) if x in
                ("push", "schedule", "workflow_dispatch", "workflow_run", "issue_comment")]):
            err(on_idx, "only pull_request is allowed as a trigger")
    for i, l in enumerate(code):
        if "pull_request_target" in l:
            err(i, "pull_request_target is forbidden")
        if re.search(r"\bsecrets\s*\.", l) or re.search(r"\bsecrets\s*\[", l) or re.match(r"^\s*secrets\s*:", l):
            err(i, "secrets are forbidden (no secrets.* / secrets: inherit)")

    # permissions
    perm_idx = next((i for i, l in enumerate(code) if re.match(r"^permissions\s*:", l)), None)
    if perm_idx is None:
        errors.append("no top-level 'permissions:' block")
    else:
        if re.match(r"^permissions\s*:\s*\S", code[perm_idx]):
            err(perm_idx, "top-level permissions must be a block with 'contents: read'")
        else:
            end = next((j for j in range(perm_idx + 1, len(code)) if re.match(r"^\S", code[j])), len(code))
            if not any(re.match(r"^\s+contents\s*:\s*read\s*$", code[j]) for j in range(perm_idx + 1, end)):
                err(perm_idx, "top-level permissions must set 'contents: read'")
    for i, l in enumerate(code):
        if re.search(r":\s*write(-all)?\s*$", l) and re.match(r"^\s*([a-z-]+|permissions)\s*:", l):
            err(i, "write permission is forbidden")
        if re.match(r"^\s*permissions\s*:\s*write-all", l):
            err(i, "write-all is forbidden")

    # uses pins
    for i, l in enumerate(code):
        m = re.match(r"^\s*-?\s*uses\s*:\s*(\S+)\s*$", l)
        if not m:
            continue
        ref = m.group(1).strip("\"'")
        if ref.startswith("./"):
            continue
        if ref.startswith("docker://"):
            err(i, "docker:// actions are not allowed: %s" % ref)
            continue
        _, _, pin = ref.partition("@")
        if SHA.match(pin):
            continue
        if TODO.search(lines[i]):
            todos.append("line %d: TODO pin: %s" % (i + 1, ref))
        else:
            err(i, "not pinned to a 40-char commit SHA (add the SHA, or a '# TODO pin' marker): %s" % ref)
    return errors, todos


def main(argv):
    strict = "--strict" in argv
    files = [a for a in argv if not a.startswith("--")]
    if not files:
        print(__doc__)
        return 2
    bad = 0
    for f in files:
        try:
            with open(f, encoding="utf-8") as fh:
                errors, todos = lint_text(fh.read())
        except OSError as e:
            print("%s: cannot read: %s" % (f, e))
            bad += 1
            continue
        for e in errors:
            print("%s: ERROR %s" % (f, e))
        for t in todos:
            print("%s: %s %s" % (f, "ERROR" if strict else "todo", t))
        if errors or (strict and todos):
            bad += 1
        else:
            print("%s: ok (%d TODO pin%s)" % (f, len(todos), "" if len(todos) == 1 else "s"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
