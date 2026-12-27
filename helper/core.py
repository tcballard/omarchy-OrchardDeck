import asyncio as aio
import json
import os
import socket
import tempfile
import time
from pathlib import Path

from desktop import APPS, GROUPS, pick, title

ROOT = Path(__file__).resolve().parent.parent


TONES = ("auto", "blue", "aqua", "green", "amber", "red", "lilac", "white")


def clock():
    return time.clock_gettime(time.CLOCK_BOOTTIME)


def save(path, value):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as f:
        json.dump(value, f)
    os.replace(f.name, path)


class Deck:
    def __init__(self, desktop, config):
        self.desktop = desktop
        self.host = "Dell XPS" if desktop.demo else socket.gethostname()[:48]
        self.config = config
        self.layout = []
        self.busy = ""
        self.notice = ""
        self.share = None
        self.notify = lambda: None
        self.guard = aio.Lock()
        self.visible = False
        self.wake = aio.Event()
        self.last_action = 0

    async def start(self):
        d = self.desktop
        await d.scan()
        await d.refresh()
        target = pick(d.themes, d.current)
        ids = ["theme." + target, "previous", "ws.1", "ws.2", "picker", "mute"]
        # Quick favourites and the additional Desktop positions.
        ids += ["ws.4", "ws.5", "ws.3", "capture", "reel", "full", "focus"]
        roles = {
            "ws.1": "Terminal",
            "ws.2": "Code",
            "ws.3": "Browser",
            "ws.4": "Chat",
            "ws.5": "Music",
        }
        self.layout = [[key, roles.get(key, "")] for key in ids]
        try:
            with self.config.open() as f:
                rows = json.loads(f.read(16384))
            if (
                isinstance(rows, list)
                and len(rows) in (6, 13)
                and all(
                    isinstance(row, list)
                    and (len(row) == 2 or (len(row) == 3 and row[2] in TONES))
                    and all(isinstance(s, str) and len(s) < 80 for s in row)
                    for row in rows
                )
            ):
                # The transport now owns playback. Map old play keys to the picker.
                for i, row in enumerate(rows):
                    if row[0] == "play":
                        self.layout[i] = ["picker", ""]
                    elif len(row) == 2 and not row[1] and i in (6, 7, 9, 10, 11, 12):
                        continue  # Unedited defaults from earlier layouts
                    else:
                        self.layout[i] = row
        except (OSError, ValueError):
            pass

    def edit(self, slot, key, label, tone="auto"):
        if (
            type(slot) is not int
            or not 0 <= slot < len(self.layout)
            or tone not in TONES
            or not isinstance(key, str)
            or key in ("play", "lock", "launcher")
            or key not in self.desktop.catalogue()
            or not isinstance(label, str)
            or len(label) > 24
            or not all(c.isprintable() for c in label)
        ):
            return "Invalid tile"
        rows = self.layout.copy()
        rows[slot] = [key, label.strip(), tone]
        try:
            save(self.config, rows)
        except OSError:
            return "Cannot save layout"
        self.layout = rows
        self.notify()
        return ""

    def state(self, grants=GROUPS):
        d = self.desktop
        cat = d.catalogue()

        def tile(key, label="", tone="auto"):
            t = cat.get(
                key,
                dict(
                    id=key,
                    group="theme",
                    label=title(key[6:]) or "Theme",
                    detail="",
                    reason="Theme not installed",
                    active=False,
                ),
            ).copy()
            if key not in cat and key in APPS:
                t.update(label=APPS[key][0], group="apps", reason="App or launcher unavailable")
            t["tone"] = tone
            if label:
                t["label"] = label
            if t["group"] not in grants:
                for field in ("revision", "elapsed", "running"):
                    t.pop(field, None)
                t.update(reason="Not permitted", detail="", active=False)
            return t

        audio = d.values.get("audio")
        return dict(
            host=self.host,
            demo=d.demo,
            tiles=[tile(*r) for r in self.layout[:6]],
            bank=[tile(*r) for r in self.layout[6:]],
            extra=[tile(k) for k in ("down", "up", "launcher", "lock")],
            panels=d.values.get("plugins") if "plugins" in grants else None,
            theme=title(d.values.get("theme") or "") if "theme" in grants else "",
            workspace=d.values.get("workspace") if "workspace" in grants else None,
            volume=audio[0] if audio and "audio" in grants else None,
            playing=d.values.get("media") if "media" in grants else None,
            timing=d.values.get("transport") if "media" in grants else None,
            player=d.values.get("player") if "audio" in grants and "media" in grants else None,
            muted=audio[1] if audio and "audio" in grants else None,
            load=round(os.getloadavg()[0], 2),
            busy=bool(self.busy),
        )

    def permitted(self, key, grants):
        control = self.desktop.control(key)
        if not control or control["reason"]:
            return False
        if key in ("reel.start", "reel.stop"):
            return "reel" in grants and any(row[0] == "reel" for row in self.layout)
        if key.startswith("master."):
            return "audio" in grants
        if key.startswith("player."):
            return "audio" in grants and "media" in grants
        if key in ("seek.back", "seek.forward", "play"):
            return "media" in grants
        return control["group"] in grants and (
            key in ("down", "up", "launcher", "lock") or any(row[0] == key for row in self.layout)
        )

    def local(self):
        return dict(
            **self.state(),
            choices=[
                v
                for k, v in self.desktop.catalogue().items()
                if k not in ("play", "lock", "launcher")
            ],
            notice=self.notice,
            address=self.share.address if self.share else "",
            devices=self.share.devices() if self.share else [],
        )

    async def action(self, key, allowed=lambda: True):
        if not self.desktop.control(key):
            return "Unknown control"
        if self.guard.locked() or clock() - self.last_action < 0.22:
            return "Busy • try again"
        async with self.guard:
            d = self.desktop
            group = d.control(key)["group"]
            old = d.values.get(group)
            if not allowed():
                return "Not permitted"
            self.busy = key
            self.notify()
            try:
                async with aio.timeout(16):
                    await d.refresh(group)
                    if group == "transport" and old and d.values.get(group):
                        new = d.values[group]
                        if old[1] != new[1] or abs(old[0] - new[0]) > 5:
                            return "Media changed • tap again"
                    elif group != "apps" and d.values.get(group) != old:
                        return "Desktop changed • tap again"
                    reason = d.control(key)["reason"]
                    if reason:
                        return reason
                    if not allowed():
                        return "Expired or disconnected"
                    self.last_action = clock()
                    return await d.apply(key)
            except (ValueError, TimeoutError, OSError, KeyError):
                return "Failed or timed out"
            finally:
                self.busy = ""
                self.notify()
                self.wake.set()

    async def watch(self):
        # Only the published name is checked on the fast path. Slow probes sleep
        # when no surface is visible and no controller is connected.
        full, scan = 0, clock() + 60
        while True:
            live = self.visible or bool(self.share and self.share.peers)
            if not self.guard.locked():
                discovery = clock() > scan
                if discovery:
                    await self.desktop.scan()
                    scan = clock() + 60
                if self.guard.locked():
                    await aio.sleep(0.1)
                    continue
                if live and (clock() > full or self.wake.is_set()):
                    self.wake.clear()
                    await self.desktop.refresh()
                    full = clock() + 3
                    self.notify()
                else:
                    before = self.desktop.values.get("theme")
                    await self.desktop.refresh("theme")
                    if discovery or self.desktop.values.get("theme") != before:
                        self.notify()
            await aio.sleep(0.25 if live else 1)

    async def events(self):
        signature = os.getenv("HYPRLAND_INSTANCE_SIGNATURE", "")
        if not signature or "/" in signature:
            await aio.Event().wait()
            return
        path = Path(os.environ["XDG_RUNTIME_DIR"]) / "hypr" / signature / ".socket2.sock"
        while True:
            try:
                reader, writer = await aio.open_unix_connection(path, limit=16384)
                try:
                    while line := await reader.readline():
                        if line.startswith((b"workspace", b"focusedmon")):
                            self.wake.set()
                finally:
                    writer.close()
            except (OSError, ValueError):
                pass
            await aio.sleep(5)
