"""Measure the isolated production process over five idle seconds on Linux."""

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

with tempfile.TemporaryDirectory() as home:
    env = dict(
        os.environ,
        HOME=home,
        XDG_RUNTIME_DIR=home,
        OMARCHY_PATH=home,
        HYPRLAND_INSTANCE_SIGNATURE="",
    )
    p = subprocess.Popen(
        [sys.executable, "-I", Path(__file__).resolve().parents[1] / "helper"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        env=env,
    )

    def stats():
        proc = Path("/proc", str(p.pid))
        fields = (proc / "stat").read_text().split()
        return (
            (int(fields[13]) + int(fields[14])) / os.sysconf("SC_CLK_TCK"),
            int((proc / "statm").read_text().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 2**20,
        )

    try:
        assert not json.loads(p.stdout.readline())["address"]
        time.sleep(0.3)
        start = time.monotonic()
        cpu, _ = stats()
        for _ in range(5):
            p.stdin.write(b'{"op":"beat"}\n')
            p.stdin.flush()
            time.sleep(1)
        after, rss = stats()
        print(
            f"Idle RSS {rss:.1f} MiB • CPU {(after - cpu) * 100 / (time.monotonic() - start):.2f}% of one core"
        )
    finally:
        p.stdin.close()
        assert p.wait(timeout=5) == 0
        assert not Path(home, "tcballard.deck/host.sock").exists()
