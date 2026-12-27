"""Only tests/demo import this. Never installed into the host plugin."""

import importlib.machinery
import importlib.util
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "helper"))
from core import Deck
from desktop import Desktop
from remote import Remote


loader = importlib.machinery.SourceFileLoader("wifi", str(ROOT / "deck-wifi"))
wifi = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(wifi)


class Fixture(Desktop):
    demo = True
    locked = False

    def __init__(self):
        super().__init__()
        self.live = dict(
            theme="gruvbox",
            workspace=1,
            reel=("idle", 0),
            window=("0xabc", False, False),
            focus="off",
            media="Playing",
            audio=(45, False),
            player=72,
            transport=(98, 241),
            plugins=dict(
                cpu=24,
                ram=61,
                battery=84,
                enabled=[
                    "Agents",
                    "Battery",
                    "Bluetooth",
                    "Clock",
                    "Deck",
                    "Network",
                    "Orb",
                    "Postcard",
                    "Reel",
                    "Task Manager",
                    "Volume",
                    "Workspaces",
                ],
                agents=[
                    dict(
                        name=name,
                        tokens=tokens,
                        prompts=prompts,
                        used=used,
                        updated=int(time.time()),
                    )
                    for name, tokens, prompts, used in [
                        ("Codex", 12840000, 82, 68),
                        ("Grok", 4280000, 31, 42),
                        ("Claude", 1960000, 14, 21),
                        ("Kimi", 640000, 7, 12),
                    ]
                ],
            ),
        )
        self.calls = []
        self.started = None

    async def scan(self):
        self.themes = ["gruvbox", "tokyo-night", "catppuccin", "kanagawa", "nord"]
        self.can_theme = self.can_pick = self.postcard = True
        self.reel_issue = ""

    async def unlocked(self):
        return not self.locked

    async def read(self, group):
        if group == "reel" and self.started and self.live["reel"] == ("recording", 42):
            return ("recording", 42, int(time.monotonic() - self.started))
        return self.live.get(group)

    async def apply(self, key):
        if key in ("reel.start", "reel.stop"):
            self.calls.append(("simulated-" + key,))
            self.started = time.monotonic() if key == "reel.start" else None
            self.live["reel"] = ("recording", 42) if key == "reel.start" else ("idle", 0)
            await self.refresh("reel")
            return ""
        if key in ("picker", "launcher", "capture", "lock"):
            self.calls.append(("simulated-" + key,))
            if key == "lock":
                self.locked = True
            return ""
        cmd, matches = self.plan(key)
        self.calls.append(cmd)
        g = self.control(key)["group"]
        if g == "window":
            addr, floating, full = self.live[g]
            self.live[g] = (
                addr,
                not floating if key == "float" else floating,
                not full if key == "full" else full,
            )
        elif g == "focus":
            self.live[g] = "on" if self.live[g] == "off" else "off"
        elif g == "theme":
            self.live[g] = cmd[-1]
        elif g == "audio":
            vol, mute = self.live[g]
            self.live[g] = (vol, cmd[-1] == "1") if key == "mute" else (int(cmd[-1][:-1]), mute)
        elif g == "player":
            self.live[g] = round(float(cmd[-1]) * 100)
        elif g == "transport":
            pos, length = self.live[g]
            self.live[g] = (pos + (10 if cmd[-1] == "10+" else -10), length)
        elif g == "media":
            self.live[g] = "Paused" if cmd[-1] == "pause" else "Playing"
        else:
            self.live[g] = int(cmd[-1])
        await self.refresh(g)
        return "" if matches(self.live[g]) else "Unverified"


async def setup(tmp):
    subprocess.run(
        [ROOT / "deck", "certificate", "127.0.0.1"],
        env={**__import__("os").environ, "HOME": str(tmp)},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=True,
    )
    folder = tmp / ".config/tcballard.deck/tls"
    d = Deck(Fixture(), tmp / "tiles.json")
    await d.start()
    d.share = Remote(d)
    d.share.feed.source = chart_demo
    await d.share.start("127.0.0.1", folder, 0)
    return d, folder


async def chart_demo():
    import asyncio
    import math

    mb = 1024**2

    def sample(i):
        level = round(
            28
            + 10 * math.sin(i * 0.28)
            + 6 * math.cos(i * 0.67)
            + 5 * math.sin(i * 1.83)
            + 24 * (i % 17 < 3)
        )
        return [
            level,
            round(mb * (2 + 1.2 * math.sin(i * 0.41) + 0.7 * math.cos(i * 0.8) + 3 * (i % 14 < 2))),
            round(mb * (0.35 + 0.29 * math.sin(i * 0.27) + 0.74 * (i % 18 < 3))),
        ]

    for i in range(60, 100000):
        cpu, rx, tx = sample(i)
        yield dict(
            cpu=cpu,
            cores=[
                max(1, min(100, round(cpu + 25 * math.sin(i * 0.27 + n * 1.84)))) for n in range(16)
            ],
            ram=[9474 * mb, 16000 * mb],
            swap=[630 * mb, 4096 * mb],
            disk=[211000 * mb, 476000 * mb],
            uptime=25776 + i,
            load=[2.34, 1.76, 1.04],
            net=[rx, tx],
            groups=[
                ["Chromium", 12, round(cpu * 0.38, 1), 2870 * mb],
                ["Codex", 3, round(cpu * 0.22, 1), 657 * mb],
                ["Hyprland", 1, round(cpu * 0.14, 1), 162 * mb],
                ["Quickshell", 1, 2.6, 146 * mb],
                ["Spotify", 5, 2.2, 421 * mb],
                ["Neovim", 2, 1.3, 128 * mb],
                ["btop", 1, 0.3, 12 * mb],
                ["Other", 89, 0.1, 1730 * mb],
            ],
            history=[sample(j) for j in range(i - 59, i + 1)],
        )
        await asyncio.sleep(1)
