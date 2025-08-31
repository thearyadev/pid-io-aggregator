#!/usr/bin/env python3

import argparse
from pathlib import Path
from typing import Dict, List

from rich.console import Console
from rich.table import Table


def get_cmdline(pid_path: Path) -> str:
    try:
        data = (pid_path / "cmdline").read_bytes()
        if data:
            parts = data.rstrip(b"\x00").split(b"\x00")
            cmd = " ".join(p.decode("utf-8", errors="replace") for p in parts if p)
            if cmd:
                return cmd
        return (pid_path / "comm").read_text(encoding="utf-8", errors="replace").strip()
    except Exception:
        try:
            return (pid_path / "comm").read_text(encoding="utf-8", errors="replace").strip()
        except Exception:
            return "<unknown>"


def get_io(pid_path: Path) -> Dict[str, int]:
    result: Dict[str, int] = {}
    try:
        with open(pid_path / "io", "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                if ":" in line:
                    key, val = line.split(":", 1)
                    key = key.strip()
                    try:
                        result[key] = int(val.strip())
                    except ValueError:
                        # If unexpected format, skip
                        pass
    except Exception:
        pass
    return result


def collect_processes() -> List[Dict[str, object]]:
    procs: List[Dict[str, object]] = []
    for p in Path("/proc").iterdir():
        if not p.name.isdigit():
            continue
        try:
            pid = int(p.name)
        except ValueError:
            continue

        cmd = get_cmdline(p)
        io = get_io(p)
        procs.append({"pid": pid, "cmd": cmd, **io})
    return procs


def build_table(rows: List[Dict[str, object]]) -> Table:
    # Known io keys in a consistent order (if present on this kernel)
    io_keys = [
        "read_bytes",
        "write_bytes",
        "rchar",
        "wchar",
        "syscr",
        "syscw",
        "cancelled_write_bytes",
    ]

    table = Table(title="Process I/O (from /proc/*/io)")
    table.add_column("PID", justify="right", style="cyan", no_wrap=True)
    table.add_column("Command", style="magenta", overflow="fold", max_width=80)
    for k in io_keys:
        table.add_column(k, justify="right")

    for row in rows:
        table.add_row(
            str(row.get("pid", "")),
            str(row.get("cmd", "")),
            *[f"{int(row.get(k, 0)):,}" for k in io_keys],
        )
    return table


def main():
    parser = argparse.ArgumentParser(description="List /proc/*/io using a Rich table.")
    parser.add_argument(
        "--sort",
        choices=["read", "write", "none"],
        default="none",
        help="Sort by read (read_bytes), write (write_bytes), or none",
    )
    parser.add_argument(
        "--reverse",
        action="store_true",
        help="Reverse sort order (only applies when --sort is read/write)",
    )
    args = parser.parse_args()

    rows = collect_processes()

    if args.sort == "read":
        rows.sort(key=lambda r: int(r.get("read_bytes", 0)), reverse=args.reverse)
    elif args.sort == "write":
        rows.sort(key=lambda r: int(r.get("write_bytes", 0)), reverse=args.reverse)

    console = Console()
    console.print(build_table(rows))


if __name__ == "__main__":
    main()
