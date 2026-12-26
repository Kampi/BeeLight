#!/usr/bin/env python3
"""
check_logs.py - Summarize the logs and the outputs of a KiBot pipeline run.

Usage:
    python3 check_logs.py <log directory> --job-log <file> [--output-dir <directory>]

    <log directory>   Extracted artifact 'Log-<variant>.zip' (KiBot and KiCost logs)
    --job-log         Job log of the run ('gh run view <id> --log')
    --output-dir      Extracted artifact '<variant>.zip'. Leave it out if the run has no outputs

The script prints a Markdown summary with the sections 'Critical' and 'Warnings'. Equal messages are
combined with their number. It reports as critical:
    - errors and Python tracebacks in the logs, error annotations in the job log
    - credentials in the logs or the text outputs (only file and line, never the value)
    - ERC/DRC errors and a failed BoM check in the reports
    - missing or empty reports and production files

The summary is the starting point of the review and does not replace it: the script only finds known
patterns. Values that look like credentials are removed from all printed messages.

Exit codes:
    0   No critical finding
    1   At least one critical finding
    2   The input can not be read
"""

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
# Messages can follow a progress bar, so they do not have to start at the beginning of the line
MESSAGE = re.compile(r"\b(WARNING|ERROR|CRITICAL):\s*(.*)")
TRACEBACK = "Traceback (most recent call last)"
ANNOTATION = re.compile(r"##\[(error|warning)\](.*)")
# Values of credentials, e.g. "Mouser.key = 1234...", "- client_secret: abcd..." or "apiKey=1234..."
# Names that always mark a secret match every value. The generic name 'key' only matches values with a
# digit, otherwise every "key: <name>" line of a log would be a finding. The value includes dots, so a
# dotted token is redacted completely.
CREDENTIAL = re.compile(
    r"(?i)((?:\b|[._-])(?:api[_-]?key|client[_-]?secret|app[_-]?secret|secret|"
    r"(?:access[_-]?|refresh[_-]?)?token|password)['\"`]?\s*[=:]\s*['\"`]?)"
    r"([A-Za-z0-9+/_.-]{16,}={0,2})")
GENERIC_KEY = re.compile(
    r"(?i)((?:\b|[._-])key['\"`]?\s*[=:]\s*['\"`]?)"
    r"(?=[A-Za-z0-9+/_.-]*\d)([A-Za-z0-9+/_.-]{16,}={0,2})")
BEARER = re.compile(r"(?i)(\bBearer\s+)([A-Za-z0-9+/_.=-]{16,})")
# Masked values are no finding. KiCost keeps the first and the last character and the '-' and replaces
# the rest by 'X' (hide_secrets), e.g. "1XXXXXXX-XXXX-XXXX-XXXX-XXXXXXXXXXX2"
MASKED = re.compile(r".[X-]+.")
# Keys of the caches in hw-pcb.yaml with run ID and attempt, e.g. "key: cache_3d-12345678901-1"
CACHE_KEY = re.compile(r"(?:cache_3d|kicost_cache)-\d+-\d+")
TEXT_OUTPUTS = {".csv", ".json", ".log", ".md", ".net", ".rpt", ".txt", ".xml", ".yaml"}

# Outputs that every checked release needs (glob patterns below the output directory)
REQUIRED = {
    "ERC report": "*-erc.rpt",
    "DRC report": "*-drc.rpt",
    "Schematic PDF": "*-schematic.pdf",
    "Fabrication PDF": "*-fabrication.pdf",
    "Assembly PDF": "*-assembly.pdf",
    "Gerber archive": "*-GERBERS.zip",
    "Gerber files": "*.gbr",
    "Drill files": "*.drl",
    "BoM": "*-bom.csv",
    "BoM check": "*-bom_check.md",
    "Placement file": "*-CPL.csv",
    "Netlist": "*-netlist.net",
}


def read_lines(path):
    """Return the lines without colors. The line numbers are the same as in the file."""
    text = path.read_bytes().decode("utf-8", errors="replace")
    return ANSI.sub("", text).split("\n")


def redact(text):
    for pattern in (CREDENTIAL, GENERIC_KEY, BEARER):
        text = pattern.sub(r"\1<redacted>", text)
    return text.strip()[:300]


def has_credential(line):
    return any(not MASKED.fullmatch(match.group(2)) and not CACHE_KEY.fullmatch(match.group(2))
               for pattern in (CREDENTIAL, GENERIC_KEY, BEARER) for match in pattern.finditer(line))


def find_credentials(name, lines, critical):
    numbers = [n for n, line in enumerate(lines, 1) if has_credential(line)]
    if numbers:
        shown = ", ".join(str(n) for n in numbers[:10]) + (", ..." if len(numbers) > 10 else "")
        critical[f"{name}: possible credential in line {shown} (value not shown)"] += 1


def check_log(path, critical, warnings):
    lines = read_lines(path)
    find_credentials(path.name, lines, critical)
    for line in lines:
        if TRACEBACK in line:
            critical[f"{path.name}: Python traceback"] += 1
        if line.startswith(("DEBUG:", "INFO:")):
            continue
        # A progress bar writes several messages into one line, separated by carriage returns
        for part in line.split("\r"):
            match = MESSAGE.search(part)
            if match:
                target = warnings if match.group(1) == "WARNING" else critical
                target[f"{path.name}: {redact(match.group(2))}"] += 1


def check_job_log(path, critical, warnings):
    lines = read_lines(path)
    find_credentials("Job log", lines, critical)
    for line in lines:
        # Format of 'gh run view --log': job, step and message, separated by tabs
        step = line.split("\t")[1] if line.count("\t") >= 2 else "unknown step"
        if TRACEBACK in line:
            critical[f"Job log, {step}: Python traceback"] += 1
        match = ANNOTATION.search(line)
        if match:
            target = warnings if match.group(1) == "warning" else critical
            target[f"Job log, {step}: {redact(match.group(2))}"] += 1


def check_outputs(directory, critical):
    for name, pattern in REQUIRED.items():
        files = [f for f in directory.rglob(pattern) if f.is_file()]
        if not files:
            critical[f"Outputs: Missing {name} ({pattern})"] += 1
        for file in files:
            if file.stat().st_size == 0:
                critical[f"Outputs: {file.relative_to(directory)} is empty"] += 1

    for pattern in ("*-erc.rpt", "*-drc.rpt"):
        for file in directory.rglob(pattern):
            errors = sum(1 for line in read_lines(file) if re.match(r"\s*;\s*error\b", line, re.I))
            if errors:
                critical[f"{file.name}: {errors} errors"] += 1

    for file in directory.rglob("*-bom_check.md"):
        if not any(re.match(r"- Result: \*\*PASS\*\*", line) for line in read_lines(file)):
            critical[f"{file.name}: BoM check has not passed"] += 1

    for file in sorted(directory.rglob("*")):
        if file.is_file() and file.suffix.lower() in TEXT_OUTPUTS:
            find_credentials(str(file.relative_to(directory)), read_lines(file), critical)


def print_section(title, findings):
    print(f"## {title}\n")
    for message, count in findings.most_common():
        print(f"- {message}" + (f" ({count}x)" if count > 1 else ""))
    if not findings:
        print("- None")
    print()


def main():
    parser = argparse.ArgumentParser(description="Summarize the logs of a KiBot pipeline run")
    parser.add_argument("log_dir", type=Path)
    parser.add_argument("--job-log", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()

    critical, warnings = Counter(), Counter()
    try:
        logs = sorted(args.log_dir.rglob("*.log"))
        if not logs:
            raise OSError(f"No log files in {args.log_dir}")
        if args.job_log.stat().st_size == 0:
            raise OSError(f"{args.job_log} is empty")
        if args.output_dir and not args.output_dir.is_dir():
            raise OSError(f"{args.output_dir} is not a directory")
        for log in logs:
            check_log(log, critical, warnings)
        check_job_log(args.job_log, critical, warnings)
        if args.output_dir:
            check_outputs(args.output_dir, critical)
    except OSError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    print("Checked logs: " + ", ".join(log.name for log in logs) + ", job log\n")
    print_section("Critical", critical)
    print_section("Warnings", warnings)
    return 1 if critical else 0


if __name__ == "__main__":
    sys.exit(main())
