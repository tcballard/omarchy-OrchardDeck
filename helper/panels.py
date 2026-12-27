"""Narrow projections of existing Omarchy status. No collectors or agent IPC."""

import json
import os
import re
import stat
import time
from pathlib import Path

USAGE = (
    Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "omarchy/agents/usage"
)
PROVIDERS = {
    "codex": "Codex",
    "grok": "Grok",
    "claude": "Claude",
    "kimi": "Kimi",
    "cursor": "Cursor",
    "hermes": "Hermes",
    "copilot": "Copilot",
    "opencode": "OpenCode",
    "local": "Local",
    "ollama": "Ollama",
    "deepseek": "DeepSeek",
    "openrouter": "OpenRouter",
    "grokbot": "GrokBot",
    "agy": "Antigravity",
    "muse": "Muse",
    "kimchi": "Kimchi",
    "qwen": "Qwen",
    "zai": "Z.ai",
    "vibe": "Vibe",
    "devin": "Devin",
    "minimax": "MiniMax",
    "fireworks": "Fireworks",
    "synthetic": "Synthetic",
}


def count(n):
    return n if type(n) is int and 0 <= n < 2**53 else None


def agents(directory=USAGE):
    rows = []
    today = time.localtime()[:3]
    for key, name in PROVIDERS.items():
        try:
            fd = os.open(directory / (key + ".json"), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "rb") as f:
                info = os.fstat(f.fileno())
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_uid != os.getuid()
                    or info.st_size > 1048576
                ):
                    continue
                data = json.loads(f.read(1048576))
            if not isinstance(data, dict):
                continue
            limits = data.get("limits")
            values = (
                [
                    x["percent"]
                    for x in limits
                    if isinstance(x, dict)
                    and type(x.get("percent")) in (int, float)
                    and 0 <= x["percent"] <= 1
                ]
                if isinstance(limits, list)
                else []
            )
            tokens = count(data.get("todayTotalTokens"))
            prompts = count(data.get("todayPrompts"))
            if not values and not tokens and not prompts:
                continue
            if time.localtime(info.st_mtime)[:3] != today:
                tokens = prompts = None
            used = (
                None
                if not values or data.get("limitsStale") or time.time() - info.st_mtime > 3600
                else round(100 * max(values))
            )
            rows.append(
                dict(
                    name=name, tokens=tokens, prompts=prompts, used=used, updated=int(info.st_mtime)
                )
            )
        except (OSError, ValueError, RecursionError, OverflowError):
            continue
    return rows


def enabled(raw):
    try:
        rows = json.loads(raw)
        if isinstance(rows, list):
            return sorted(
                {
                    p["name"]
                    for p in rows
                    if isinstance(p, dict)
                    and p.get("enabled") is True
                    and isinstance(p.get("name"), str)
                    and re.fullmatch(r"[\w .+()-]{1,36}", p["name"])
                }
            )[:80]
    except (TypeError, ValueError, RecursionError):
        pass
    return None


class Monitor:
    def __init__(self):
        self.last = None

    def read(self):
        cpu = ram = battery = None
        try:
            with open("/proc/stat") as f:
                ticks = list(map(int, f.readline().split()[1:9]))
            total, idle = sum(ticks), sum(ticks[3:5])
            if self.last and total > self.last[0]:
                cpu = max(
                    0, min(100, round(100 * (1 - (idle - self.last[1]) / (total - self.last[0]))))
                )
            self.last = (total, idle)
            with open("/proc/meminfo") as f:
                mem = {line.split(":")[0]: int(line.split()[1]) for line in f}
            ram = round(100 * (1 - mem["MemAvailable"] / mem["MemTotal"]))
        except (OSError, KeyError, IndexError, ValueError, ZeroDivisionError):
            pass
        for path in Path("/sys/class/power_supply").glob("BAT[0-9]"):
            try:
                level = int((path / "capacity").read_text())
                if 0 <= level <= 100:
                    battery = level
                    break
            except (OSError, ValueError):
                continue
        return dict(agents=agents(), cpu=cpu, ram=ram, battery=battery)
