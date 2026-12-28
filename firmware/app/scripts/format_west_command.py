#!/usr/bin/env python

# Copyright (c) 2026 Daniel Kampert
# SPDX-License-Identifier: Apache-2.0

import os
import shutil
import subprocess
import sys

from pathlib import Path
from west.commands import WestCommand

# Root of the West application (the directory with 'west.yml')
APP_DIR = Path(__file__).resolve().parents[1]

class FormatCodeWestCommand(WestCommand):
    def __init__(self):
        super().__init__(
            "format",
            "Format the codebase",
            """Format all .c and .h files with clang-format (style: .clang-format)""",
        )

    def do_add_parser(self, parser_adder):
        parser = parser_adder.add_parser(self.name, help = self.help, description = self.description)

        parser.add_argument(
            "--dry-run",
            action = "store_true",
            help = "Only check the files, fails if a file has to be formatted.",
        )

        return parser

    def find_clang_format(self):
        """clang-format from CLANG_FORMAT, the PATH or the C/C++ extension of VS Code"""
        program = os.environ.get("CLANG_FORMAT") or shutil.which("clang-format")
        if program:
            return program

        extensions = Path.home() / ".vscode" / "extensions"
        found = [p for p in extensions.glob("ms-vscode.cpptools-*/LLVM/bin/clang-format*") if p.is_file()]
        return str(max(found, key = lambda p: p.stat().st_mtime)) if found else None

    def do_run(self, args, _unknown_args):
        program = self.find_clang_format()
        if program is None:
            print("ERROR: 'clang-format' not found, install version 16 or later", file = sys.stderr)
            sys.exit(127)

        files = sorted(str(p) for p in (APP_DIR / "src").rglob("*") if p.suffix in (".c", ".h"))
        mode = ["--dry-run", "--Werror"] if args.dry_run else ["-i"]
        result = subprocess.run([program, "--style=file", *mode, *files])
        if result.returncode == 0:
            print("{} files {}".format(len(files), "checked" if args.dry_run else "formatted"))
        sys.exit(result.returncode)
