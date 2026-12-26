#!/usr/bin/env python3
"""
check_revision.py - Check that the hardware revision is written on the copper of the layout.

Usage:
    python3 check_revision.py <board>.kicad_pcb [--version <x.y.z>] [--project <board>.kicad_pro]

Checks:
    1. Revision text: at least one visible text on the top or bottom copper layer (F.Cu / B.Cu)
       contains the revision. Board texts, text boxes and texts of footprints (e.g. a logo footprint)
       are searched. The revision is the text variable '${REVISION}', which the release pipeline sets
       to the version of the tag, or the version given with --version as fixed text.
    2. Readability: a revision text on the bottom copper must be mirrored, one on the top copper
       must not be mirrored, otherwise it is written backwards on the board.
    3. Old versions: with --version, a fixed version on the copper (e.g. 'Rev 1.0.0' or 'v1.0')
       that differs from the given version is reported, because it would be released unchanged.
    4. Project value: with --project and --version, the text variable REVISION of the project must be
       the given version. The pipeline only sets it in its own copy, so the layout in the repository
       (opened in KiCad) shows the value of the project file.

Texts with the revision on other layers (e.g. silkscreen) are listed as hint, they do not count.

Exit codes:
    0   Revision text found and correct
    1   No revision text on the copper or problems found
    2   Unreadable input
"""

import argparse
import json
import re
import sys

COPPER_LAYERS = ("F.Cu", "B.Cu")
TEXT_NODES = ("gr_text", "gr_text_box", "fp_text", "fp_text_box", "property")
REVISION_VARIABLE = "${REVISION}"

# Fixed version strings: 'Rev 1.0', 'Rev. A1.2', 'v1.0' or a plain 'x.y.z'
OLD_VERSION = re.compile(r"(?i)(?:\brev(?:ision)?\.?\s*|\bv)(\d+\.\d+(?:\.\d+)?)\b|(?<![\d.])(\d+\.\d+\.\d+)(?![\d.])")


def parse_sexpr(text):
    """
    Parses a KiCad S-expression into nested lists. Quoted strings are returned
    as ('str', value) to keep them apart from keywords.
    """
    stack = [[]]
    for token in re.findall(r'"(?:\\.|[^"\\])*"|[()]|[^\s()]+', text):
        if token == "(":
            stack.append([])
        elif token == ")":
            node = stack.pop()
            stack[-1].append(node)
        elif token.startswith('"'):
            stack[-1].append(("str", token[1:-1].replace('\\"', '"').replace("\\n", "\n").replace("\\\\", "\\")))
        else:
            stack[-1].append(token)

    return stack[0][0]


def value(item):
    return item[1] if isinstance(item, tuple) else item


def child(node, name):
    return next((x for x in node[1:] if isinstance(x, list) and x and x[0] == name), None)


def flag(node, name):
    """True for '(name yes)' or a bare keyword 'name' inside the node"""
    found = child(node, name)
    if found is not None:
        return len(found) < 2 or value(found[1]) == "yes"

    return name in node[1:]


def texts(node, footprint=None):
    """
    Yields (kind, text, layer, mirrored, hidden, owner) for every text of the layout.
    """
    for item in node[1:]:
        if not isinstance(item, list) or not item:
            continue

        if item[0] == "footprint":
            reference = next((value(p[2]) for p in item[1:] if isinstance(p, list) and p and p[0] == "property"
                              and len(p) > 2 and value(p[1]) == "Reference"), "?")
            yield from texts(item, reference)
            continue

        if item[0] not in TEXT_NODES:
            continue

        # fp_text has its type first: (fp_text reference "R1" ...), property its name: (property "Value" "10k" ...)
        strings = [value(x) for x in item[1:] if isinstance(x, tuple)]
        if not strings:
            continue
        text = strings[-1] if item[0] == "property" else strings[0]

        layer_node = child(item, "layer")
        layer = value(layer_node[1]) if layer_node and len(layer_node) > 1 else ""
        effects = child(item, "effects") or ["effects"]
        justify = child(effects, "justify") or ["justify"]
        hidden = flag(item, "hide") or flag(effects, "hide")
        yield item[0], text, layer, "mirror" in justify[1:], hidden, footprint


def main():
    parser = argparse.ArgumentParser(description="Check the revision text on the copper of a KiCad layout")
    parser.add_argument("pcb", help="Layout (.kicad_pcb)")
    parser.add_argument("--version", help="Version of the release (x.y.z)")
    parser.add_argument("--project", help="Project (.kicad_pro), its text variable REVISION must be the version")
    args = parser.parse_args()

    if args.project and not args.version:
        parser.error("--project needs --version")

    project_revision = None
    if args.project:
        try:
            with open(args.project, "r", encoding="utf-8") as f:
                project_revision = json.load(f).get("text_variables", {}).get("REVISION")
        except (OSError, UnicodeDecodeError, ValueError, AttributeError) as e:
            print(f"Error: Can not read '{args.project}': {e}", file=sys.stderr)
            sys.exit(2)

    try:
        with open(args.pcb, "r", encoding="utf-8") as f:
            board = parse_sexpr(f.read())
    except (OSError, UnicodeDecodeError, IndexError) as e:
        print(f"Error: Can not read '{args.pcb}': {e}", file=sys.stderr)
        sys.exit(2)

    if not board or board[0] != "kicad_pcb":
        print(f"Error: '{args.pcb}' is not a KiCad layout.", file=sys.stderr)
        sys.exit(2)

    def has_revision(text):
        if REVISION_VARIABLE in text:
            return True

        return bool(args.version) and re.search(r"(?<![\d.])" + re.escape(args.version) + r"(?![\d.])", text)

    found = []
    problems = []
    hints = []
    for kind, text, layer, mirrored, hidden, footprint in texts(board):
        where = f"{kind} '{text}' on {layer}" + (f" (footprint {footprint})" if footprint else "")

        if has_revision(text) and not hidden:
            if layer not in COPPER_LAYERS:
                hints.append(where)
                continue

            found.append(where)
            if layer == "B.Cu" and not mirrored:
                problems.append(f"{where}: Not mirrored, the text is written backwards on the bottom side")
            elif layer == "F.Cu" and mirrored:
                problems.append(f"{where}: Mirrored, the text is written backwards on the top side")

        if args.version and layer in COPPER_LAYERS and not hidden:
            for match in OLD_VERSION.finditer(text):
                old = match.group(1) or match.group(2)
                if old != args.version:
                    problems.append(f"{where}: Fixed version '{old}' differs from the release {args.version}, "
                                    f"use '{REVISION_VARIABLE}'")

    if not found:
        expected = f"'{REVISION_VARIABLE}'" + (f" or '{args.version}'" if args.version else "")
        problems.insert(0, f"No visible text with {expected} on the copper layers {' / '.join(COPPER_LAYERS)}")

    if args.project:
        if project_revision is None:
            problems.append(f"{args.project}: Text variable REVISION is missing")
        elif project_revision != args.version:
            problems.append(f"{args.project}: Text variable REVISION is '{project_revision}', "
                            f"expected the release {args.version}")

    for where in found:
        print(f"Revision text: {where}")
    if project_revision is not None:
        print(f"Project REVISION: {project_revision}")
    for where in hints:
        print(f"Hint: Revision text not on the copper, does not count: {where}")
    for problem in problems:
        print(f"Problem: {problem}")

    print("Revision check " + ("FAILED" if problems else "PASSED"))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
