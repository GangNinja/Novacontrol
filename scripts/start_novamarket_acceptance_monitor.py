#!/usr/bin/env python3
"""Start the NovaMarket acceptance monitor detached from this terminal.

The child is a read-only observer (``novamarket_acceptance_monitor.py``); this
launcher only detaches it, writes ``monitor.pid`` and returns.  No scheduler or
trading path is created.  A Windows scheduled task may call this launcher.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MONITOR = ROOT / "scripts" / "novamarket_acceptance_monitor.py"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", default=str(ROOT / ".runtime" / "nvm-final" / "acceptance-2026-12-08"))
    args, monitor_args = parser.parse_known_args(argv)

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    log_path = outdir / "monitor-launcher.log"
    pid_path = outdir / "monitor.pid"
    command = [
        sys.executable,
        str(MONITOR),
        "--outdir",
        str(outdir),
        *monitor_args,
    ]
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(ROOT / "src"), env.get("PYTHONPATH", "")]
    ).strip(os.pathsep)
    kwargs: dict[str, object] = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = (
            subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        )
    else:
        kwargs["start_new_session"] = True
    with log_path.open("a", encoding="utf-8") as log:
        child = subprocess.Popen(  # noqa: S603 - fixed interpreter and script
            command,
            cwd=str(ROOT),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            close_fds=True,
            **kwargs,
        )
    pid_path.write_text(str(child.pid), encoding="utf-8")
    time.sleep(1.5)
    alive = child.poll() is None
    print(
        json.dumps(
            {
                "ok": alive,
                "pid": child.pid,
                "alive": alive,
                "outdir": str(outdir),
                "log": str(log_path),
            },
            indent=1,
        )
    )
    return 0 if alive else 1


if __name__ == "__main__":
    raise SystemExit(main())
