"""
check-hardware.py - Static checks of a KiCad project that do not need KiBot.

Checks:
    Component count     Counts the components of the schematic and the footprints
                        of the layout (component type, side, DNP, pads) and writes
                        the counts into the report.
    Schematic / layout  Every component of the schematic that is placed on the
                        board has exactly one footprint with the same reference,
                        footprint, value and DNP state in the layout and vice
                        versa. References must be annotated and unique.
    Component type      The component type ('attr') of every footprint of the
                        layout and of the project libraries ('*.pretty') matches
                        its pads: 'through_hole' needs plated through-hole pads
                        or only non-plated holes (press-fit parts such as light
                        pipes), 'smd' must not have them. A wrong type puts the part into
                        the wrong assembly data (position file, ODB++). Plated
                        holes that share the number of an SMD pad (thermal vias of
                        an exposed pad) are allowed. Other legitimate hits (plated
                        retention pegs or shield tabs of SMD connectors) are
                        accepted with '--ignore-type'.
    Temporary files     No KiCad lock, autosave, backup or cache files are part of
                        the project directory.

Usage:
    python check-hardware.py -s <root>.kicad_sch [-p <board>.kicad_pcb] [-d <project dir>]
                             [-i <reference or footprint> ...] [--parity-warn-only]
                             [-r <report>.md]

Arguments:
    -s, --schematic         Root schematic (.kicad_sch).
    -p, --pcb               Layout (.kicad_pcb). Without it, or when the file does not
                            exist, the layout checks are skipped with a warning.
    -d, --project-dir       Directory searched for project libraries and temporary
                            files (default: directory of the schematic).
    -i, --ignore-type       Reference (e.g. J1) or footprint name (e.g. USB_C_Receptacle)
                            excluded from the component type check. Can be given several
                            times, a value can contain several names separated by spaces
                            or commas.
    --parity-warn-only      Report schematic / layout differences as warnings (e.g. while
                            the layout is not started yet).
    -r, --report            Write the Markdown report to this file.

Exit codes:
    0   No error
    1   At least one error
    2   Missing or unreadable input
"""

import re
import os
import sys
import argparse
import importlib.util
import collections

# The S-expression parser is shared with the BoM check
_spec = importlib.util.spec_from_file_location("check_bom", os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                                        "check-bom.py"))
check_bom = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check_bom)

parse_sexpr = check_bom.parse_sexpr
children = check_bom.children
child_value = check_bom.child_value
properties = check_bom.properties
natural_key = check_bom.natural_key

# Files KiCad creates while working on a project. They must not be committed.
TEMPORARY_FILES = [
    (r".*\.lck$", "Lock file"),
    (r"^~.*", "Lock file"),
    (r"^_autosave-.*", "Autosave file"),
    (r"^fp-info-cache$", "Footprint cache"),
    (r".*\.kicad_(sch|pcb|pro)-bak$", "Backup file"),
]
TEMPORARY_DIRS = [
    (r".*-backups$", "Backup directory"),
]


def load(file_path):
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return parse_sexpr(f.read())
    except (OSError, UnicodeDecodeError, IndexError) as e:
        print(f"Error: Can not read '{file_path}': {e}", file=sys.stderr)
        sys.exit(2)


def read_schematic(root_file):
    """
    Walks the sheet hierarchy and returns the components (reference -> details).
    Power symbols are ignored. Units of a multi-unit symbol are combined. The unit numbers and the
    library symbols of every reference are kept, so a reference that is used by two different
    components (same unit twice or different symbols) can be reported.
    """
    cache = {}
    components = {}

    def walk(file_path, path, sheet_name, sheet_on_board, sheet_in_bom, sheet_dnp, depth):
        if depth > 32:
            print(f"Error: Sheet hierarchy too deep at '{file_path}'.", file=sys.stderr)
            sys.exit(2)

        if file_path not in cache:
            cache[file_path] = load(file_path)
        tree = cache[file_path]

        for symbol in children(tree, "symbol"):
            props = properties(symbol)
            reference = props.get("Reference", "?")
            for instances in children(symbol, "instances"):
                for project in children(instances, "project"):
                    for instance in children(project, "path"):
                        if instance[1] == path:
                            reference = child_value(instance, "reference", reference)

            if reference.startswith("#"):
                continue

            component = components.setdefault(reference, {
                "value": props.get("Value", ""),
                "footprint": props.get("Footprint", ""),
                "sheet": sheet_name,
                "on_board": False,
                "in_bom": False,
                "dnp": False,
                "units": 0,
                "unit_numbers": collections.Counter(),
                "lib_ids": set(),
            })
            component["units"] += 1
            component["unit_numbers"][child_value(symbol, "unit", "1")] += 1
            component["lib_ids"].add(child_value(symbol, "lib_id", ""))
            component["on_board"] |= sheet_on_board and child_value(symbol, "on_board", "yes") == "yes"
            component["in_bom"] |= sheet_in_bom and child_value(symbol, "in_bom", "yes") == "yes"
            component["dnp"] |= sheet_dnp or child_value(symbol, "dnp", "no") == "yes"

        for sheet in children(tree, "sheet"):
            props = properties(sheet)
            sheet_file = os.path.join(os.path.dirname(file_path), props.get("Sheetfile", ""))
            if not os.path.isfile(sheet_file):
                print(f"Error: Sheet file '{sheet_file}' not found.", file=sys.stderr)
                sys.exit(2)

            walk(sheet_file,
                 path + "/" + child_value(sheet, "uuid", ""),
                 props.get("Sheetname", os.path.basename(sheet_file)),
                 sheet_on_board and child_value(sheet, "on_board", "yes") == "yes",
                 sheet_in_bom and child_value(sheet, "in_bom", "yes") == "yes",
                 sheet_dnp or child_value(sheet, "dnp", "no") == "yes",
                 depth + 1)

    root_file = os.path.abspath(root_file)
    root = load(root_file)
    cache[root_file] = root
    walk(root_file, "/" + child_value(root, "uuid", ""), "Root", True, True, False, 0)

    return components


def footprint_info(node, name=None):
    """
    Returns the details of a footprint node of a layout or a '.kicad_mod' file.
    """
    props = properties(node)
    attr = next(iter(children(node, "attr")), ["attr"])
    flags = set(attr[1:])
    pads = children(node, "pad")
    smd_numbers = {p[1] for p in pads if len(p) > 2 and p[2] in ("smd", "connect")}
    plated = [p[1] for p in pads if len(p) > 2 and p[2] == "thru_hole"]

    return {
        "name": name or node[1],
        "reference": props.get("Reference", ""),
        "value": props.get("Value", ""),
        "layer": child_value(node, "layer", "F.Cu"),
        "type": "smd" if "smd" in flags else "through_hole" if "through_hole" in flags else "unspecified",
        "dnp": "dnp" in flags,
        "board_only": "board_only" in flags,
        "linked": bool(child_value(node, "path", "")),
        "in_bom": "exclude_from_bom" not in flags,
        "in_pos": "exclude_from_pos_files" not in flags,
        "pads": len(pads),
        "smd_pads": sum(1 for p in pads if len(p) > 2 and p[2] == "smd"),
        "press_fit": bool(pads) and all(len(p) > 2 and p[2] == "np_thru_hole" for p in pads),
        "plated": plated,
        "thermal": [n for n in plated if n and n in smd_numbers],
    }


def read_pcb(pcb_file):
    return [footprint_info(fp) for fp in children(load(pcb_file), "footprint")]


def is_layout_only(fp):
    """
    Footprints without symbol: marked as 'board_only' or mechanical parts placed
    in the layout (e.g. mounting holes) that are neither in the BoM nor in the
    position file.
    """
    return fp["board_only"] or (not fp["linked"] and not fp["in_bom"] and not fp["in_pos"])


def same_value(a, b):
    # An empty value is stored as '~' in the layout
    return (a if a != "~" else "") == (b if b != "~" else "")


def read_libraries(project_dir):
    footprints = []
    for directory, dirs, files in os.walk(project_dir):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        if not directory.endswith(".pretty"):
            continue

        library = os.path.basename(directory)[:-len(".pretty")]
        for file_name in sorted(files):
            if file_name.endswith(".kicad_mod"):
                file_path = os.path.join(directory, file_name)
                info = footprint_info(load(file_path), f"{library}:{file_name[:-len('.kicad_mod')]}")
                info["file"] = os.path.relpath(file_path, project_dir)
                footprints.append(info)

    return footprints


def type_problem(fp):
    """
    Returns the problem of the component type of a footprint or None.
    """
    other_plated = [n for n in fp["plated"] if n not in fp["thermal"]]

    if fp["pads"] == 0 and fp["type"] != "unspecified":
        return f"Type '{fp['type']}' without any pads (broken footprint)"

    if fp["type"] == "smd" and other_plated:
        return (f"Type 'smd' with plated through-hole pads "
                f"({', '.join(sorted(set(n or '<no number>' for n in other_plated), key=natural_key))})")

    # Press-fit parts (e.g. light pipes) only have non-plated holes and are inserted like leaded parts
    if fp["type"] == "through_hole" and not fp["plated"] and not fp["press_fit"]:
        return "Type 'through_hole' without plated through-hole pads"

    return None


def type_warning(fp):
    """
    Footprints without type are not part of the position file. That is correct
    for mounting holes or logos, but not for a component of the BoM.
    """
    if fp["type"] == "unspecified" and fp["pads"] and fp["in_bom"] and not fp["dnp"]:
        return "No component type ('smd' or 'through_hole'), the part is missing in the assembly data"

    return None


def is_ignored(fp, ignore):
    short_name = fp["name"].split(":")[-1]

    return bool({fp["reference"], fp["name"], short_name} & ignore)


def check_temporary_files(project_dir):
    found = []
    for directory, dirs, files in os.walk(project_dir):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in dirs:
            for pattern, kind in TEMPORARY_DIRS:
                if re.match(pattern, name):
                    found.append((kind, os.path.relpath(os.path.join(directory, name), project_dir)))

        for name in files:
            for pattern, kind in TEMPORARY_FILES:
                if re.match(pattern, name):
                    found.append((kind, os.path.relpath(os.path.join(directory, name), project_dir)))
                    break

    return found


def table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join(" --- " for _ in header) + "|"]
    lines += ["| " + " | ".join(str(c).replace("|", "\\|") for c in row) + " |" for row in rows]

    return lines


def prefix(reference):
    match = re.match(r"[A-Za-z_#]+", reference)

    return match.group() if match else reference


def main():
    parser = argparse.ArgumentParser(description="Static checks of a KiCad project")
    parser.add_argument("-s", "--schematic", required=True)
    parser.add_argument("-p", "--pcb")
    parser.add_argument("-d", "--project-dir")
    parser.add_argument("-i", "--ignore-type", action="append", default=[])
    parser.add_argument("--parity-warn-only", action="store_true")
    parser.add_argument("-r", "--report")
    args = parser.parse_args()

    if not os.path.isfile(args.schematic):
        print(f"Error: Schematic '{args.schematic}' not found.", file=sys.stderr)
        sys.exit(2)

    project_dir = args.project_dir or os.path.dirname(os.path.abspath(args.schematic))
    ignore = {name for value in args.ignore_type for name in re.split(r"[,\s]+", value) if name}

    errors = []
    warnings = []
    report = ["# Hardware Check", ""]

    # -------------------------------------------------------------------------
    # Schematic
    # -------------------------------------------------------------------------
    schematic = read_schematic(args.schematic)
    on_board = {r: c for r, c in schematic.items() if c["on_board"]}

    unannotated = sorted((r for r in schematic if "?" in r), key=natural_key)
    if unannotated:
        errors.append(f"Schematic: Components without annotation: {' '.join(unannotated)}")

    # Units of a multi-unit symbol share the reference. A unit that occurs twice or units of
    # different symbols mean that two components have the same reference.
    duplicates = sorted((r for r, c in schematic.items() if "?" not in r and
                         (max(c["unit_numbers"].values()) > 1 or len(c["lib_ids"]) > 1)), key=natural_key)
    if duplicates:
        errors.append(f"Schematic: References used more than once: {' '.join(duplicates)}")

    # -------------------------------------------------------------------------
    # Layout
    # -------------------------------------------------------------------------
    footprints = []
    pcb_loaded = bool(args.pcb and os.path.isfile(args.pcb))
    if pcb_loaded:
        footprints = read_pcb(args.pcb)
    else:
        warnings.append(f"Layout '{args.pcb or '-'}' not found, the layout checks are skipped")

    report += ["## Component Count", ""]
    rows = [
        ("Schematic", "Components", len(schematic)),
        ("Schematic", "Placed on the board", len(on_board)),
        ("Schematic", "Fitted (not DNP, in BoM)",
         sum(1 for c in on_board.values() if not c["dnp"] and c["in_bom"])),
        ("Schematic", "Do not populate (DNP)", sum(1 for c in schematic.values() if c["dnp"])),
        ("Schematic", "Excluded from the BoM", sum(1 for c in schematic.values() if not c["in_bom"])),
    ]

    if footprints:
        assembled = [fp for fp in footprints if not fp["dnp"] and fp["in_bom"] and fp["in_pos"]]
        rows += [
            ("Layout", "Footprints", len(footprints)),
            ("Layout", "Only in the layout (no symbol)", sum(1 for fp in footprints if is_layout_only(fp))),
            ("Layout", "Do not populate (DNP)", sum(1 for fp in footprints if fp["dnp"])),
            ("Layout", "Assembled parts", len(assembled)),
            ("Layout", "Assembled SMD parts", sum(1 for fp in assembled if fp["type"] == "smd")),
            ("Layout", "Assembled THT parts", sum(1 for fp in assembled if fp["type"] == "through_hole")),
            ("Layout", "Assembled parts on the top side", sum(1 for fp in assembled if fp["layer"] == "F.Cu")),
            ("Layout", "Assembled parts on the bottom side", sum(1 for fp in assembled if fp["layer"] == "B.Cu")),
            ("Layout", "SMD pads of the assembled parts", sum(fp["smd_pads"] for fp in assembled)),
            ("Layout", "THT solder joints of the assembled parts", sum(len(fp["plated"]) for fp in assembled
                                                                    if fp["type"] == "through_hole")),
            ("Layout", "Different footprints of the assembled parts", len({fp["name"] for fp in assembled})),
        ]

    report += table(["Source", "Count", "Number"], rows) + [""]

    if footprints:
        by_prefix = collections.Counter(prefix(fp["reference"]) for fp in footprints if not fp["dnp"] and fp["in_bom"])
        report += ["### Fitted Parts by Reference Prefix", ""]
        report += table(["Prefix", "Number"], sorted(by_prefix.items(), key=lambda x: natural_key(x[0]))) + [""]

    # -------------------------------------------------------------------------
    # Schematic / layout. Also runs for a layout without footprints, then every
    # component placed on the board is missing in the layout.
    # -------------------------------------------------------------------------
    if pcb_loaded:
        parity = []
        by_reference = collections.defaultdict(list)
        for fp in footprints:
            if not is_layout_only(fp):
                by_reference[fp["reference"]].append(fp)

        duplicates = sorted((r for r, fps in by_reference.items() if len(fps) > 1 and r), key=natural_key)
        if duplicates:
            errors.append(f"Layout: References used more than once: {' '.join(duplicates)}")

        unannotated = sorted((r for r in by_reference if not r or "?" in r), key=natural_key)
        if unannotated:
            errors.append(f"Layout: Footprints without annotation: {' '.join(r or '<empty>' for r in unannotated)}")

        missing = sorted((r for r in on_board if r not in by_reference), key=natural_key)
        if missing:
            parity.append(f"Missing in the layout: {' '.join(missing)}")

        extra = sorted((r for r in by_reference if r not in on_board), key=natural_key)
        if extra:
            parity.append(f"Missing in the schematic (or not placed on the board): {' '.join(extra)}")

        for reference in sorted(set(on_board) & set(by_reference), key=natural_key):
            component = on_board[reference]
            fp = by_reference[reference][0]
            if component["footprint"] != fp["name"]:
                parity.append(f"{reference}: Footprint '{component['footprint']}' in the schematic, "
                              f"'{fp['name']}' in the layout")
            if not same_value(component["value"], fp["value"]):
                parity.append(f"{reference}: Value '{component['value']}' in the schematic, "
                              f"'{fp['value']}' in the layout")
            if component["dnp"] != fp["dnp"]:
                parity.append(f"{reference}: DNP is {'set' if component['dnp'] else 'not set'} in the schematic, "
                              f"but {'set' if fp['dnp'] else 'not set'} in the layout")

        hint = " (run 'Update PCB from Schematic')"
        target = warnings if args.parity_warn_only else errors
        target += [f"Schematic / layout: {p}{hint}" for p in parity]

    # -------------------------------------------------------------------------
    # Component type
    # -------------------------------------------------------------------------
    type_rows = []
    for fp in footprints:
        where = f"{fp['reference'] or '<no reference>'} ({fp['name']})"
        problem = type_problem(fp)
        if problem and is_ignored(fp, ignore):
            type_rows.append((where, "Ignored", problem))
        elif problem:
            type_rows.append((where, "Error", problem))
            errors.append(f"Component type: {where}: {problem}")
        elif type_warning(fp):
            type_rows.append((where, "Warning", type_warning(fp)))
            warnings.append(f"Component type: {where}: {type_warning(fp)}")

    for fp in read_libraries(project_dir):
        problem = type_problem(fp)
        if problem and is_ignored(fp, ignore):
            type_rows.append((fp["file"], "Ignored", problem))
        elif problem:
            type_rows.append((fp["file"], "Error", problem))
            errors.append(f"Component type: {fp['file']}: {problem}")

    report += ["## Component Type", ""]
    if type_rows:
        report += table(["Footprint", "Result", "Finding"], type_rows) + [""]
    else:
        report += ["The component type of all footprints matches their pads.", ""]

    # -------------------------------------------------------------------------
    # Temporary files
    # -------------------------------------------------------------------------
    for kind, path in check_temporary_files(project_dir):
        errors.append(f"Temporary files: {kind} '{path}' must not be committed")

    # -------------------------------------------------------------------------
    # Result
    # -------------------------------------------------------------------------
    report += ["## Result", ""]
    report += [f"- [ ] Error: {e}" for e in errors]
    report += [f"- [ ] Warning: {w}" for w in warnings]
    if not errors and not warnings:
        report += ["- [x] No findings"]
    report += ["", f"**{'FAILED' if errors else 'PASSED'}**: {len(errors)} error(s), {len(warnings)} warning(s)", ""]

    if args.report:
        with open(args.report, "w", encoding="utf-8") as f:
            f.write("\n".join(report))

    for warning in warnings:
        print(f"Warning: {warning}")
    for error in errors:
        print(f"Error: {error}")
    print(f"Hardware check {'FAILED' if errors else 'PASSED'}: {len(errors)} error(s), {len(warnings)} warning(s)")

    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
