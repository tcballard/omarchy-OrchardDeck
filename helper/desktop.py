"""Local probes and a closed vocabulary of desktop operations."""

import asyncio as aio
import json
import os
import re
import signal
import tomllib
from pathlib import Path
from panels import Monitor, enabled

HOME = Path.home()
OM = Path(os.environ.get("OMARCHY_PATH", "/usr/share/omarchy"))
THEME = HOME / ".local/state/omarchy/current/theme.name"
POSTCARD = "tahayvr.postcard"
REEL = "io.github.tahadx.reel"
SINK = "@DEFAULT_AUDIO_SINK@"
APPS = {
    "calculator": ("Calculator", "org.gnome.Calculator"),
    "clock": ("Clocks", "org.gnome.clocks"),
}
SAFE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,54}")
GROUPS = (
    "theme",
    "workspace",
    "media",
    "audio",
    "apps",
    "plugins",
    "window",
    "focus",
    "capture",
    "lock",
    "btop",
    "reel",
)


def binary(name):
    if name == "reel":
        return str(HOME / ".config/omarchy/plugins" / REEL / "bin/reel")
    if name.startswith("omarchy-") and (OM / "bin" / name).is_file():
        return str(OM / "bin" / name)
    return "/usr/bin/" + name


def exists(name):
    return os.access(binary(name), os.X_OK)


async def run(name, *args, timeout=1.2):
    """Bound the whole read, including processes that never terminate a line."""
    env = dict(
        os.environ, LC_ALL="C", OMARCHY_PATH=str(OM), PATH=str(OM / "bin") + ":/usr/bin:/bin"
    )
    try:
        proc = await aio.create_subprocess_exec(
            binary(name),
            *args,
            stdout=aio.subprocess.PIPE,
            stdin=aio.subprocess.DEVNULL,
            stderr=aio.subprocess.DEVNULL,
            env=env,
            start_new_session=True,
            limit=32768,
        )
    except OSError:
        return None
    try:
        async with aio.timeout(timeout):
            data = bytearray()
            while buf := await proc.stdout.read(8192):
                data.extend(buf)
                if len(data) > 65536:
                    return None
            if await proc.wait() == 0:
                return data.decode(errors="replace").strip()
    except TimeoutError:
        return None
    finally:
        if proc.returncode is None:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await proc.wait()


def slug():
    try:
        with THEME.open() as f:
            name = f.read(64).strip()
            return name if SAFE.fullmatch(name) else ""
    except (OSError, UnicodeError):
        return ""


def brightness(name):
    for root in [HOME / ".config/omarchy/themes", OM / "themes"]:
        for fn in ["colors.toml", "theme.toml"]:
            try:
                with (root / name / fn).open("rb") as f:
                    data = tomllib.loads(f.read(65536).decode())
                col = data.get("colors", data)["background"].lstrip("#")
                return sum(int(col[i : i + 2], 16) * w for i, w in [(0, 0.3), (2, 0.59), (4, 0.11)])
            except (OSError, ValueError, TypeError, AttributeError, KeyError):
                pass
    return 128


def title(name):
    return name.replace("-", " ").title()


def pick(themes, current):
    if "tokyo-night" in themes:
        return "tokyo-night"
    candidates = [t for t in themes if t != current]
    ref = brightness(current) if current else 128
    return max(candidates, key=lambda t: abs(brightness(t) - ref), default="")


class Desktop:
    demo = False

    def __init__(self):
        self.read_generation = 0
        self.themes = []
        self.apps = []
        self.values = {}
        self.previous = ""
        self.current = ""
        self.can_theme = False
        self.can_pick = False
        self.monitor = Monitor()
        self.enabled = None
        self.postcard = False
        self.reel_issue = "Install Reel"
        self.reel_revision = 0
        self.reel_elapsed = None

    def discover_capture(self, raw):
        self.postcard = False
        self.reel_issue = "Plugin list unavailable"
        try:
            items = json.loads(raw)
        except (ValueError, TypeError, RecursionError):
            return
        if not isinstance(items, list):
            return
        self.reel_issue = "Install Reel"
        for item in items:
            if not isinstance(item, dict):
                continue
            if item.get("id") == POSTCARD:
                # The capture overlay can be summoned without a bar button.
                self.postcard = True
            if item.get("id") == REEL:
                self.reel_issue = (
                    "Enable Reel in bar"
                    if item.get("enabled") is not True
                    else ""
                    if exists("reel")
                    else "Reel CLI missing"
                )

    async def scan(self):
        raw = await run("omarchy-theme-list", "--folders", timeout=4)
        self.themes = [t for t in (raw or "").splitlines() if SAFE.fullmatch(t)][:128]
        self.can_theme = exists("omarchy-theme-set")
        self.can_pick = exists("omarchy-shell")
        plugins = await run("omarchy-shell", "shell", "listPlugins")
        self.enabled = enabled(plugins)
        self.discover_capture(plugins)
        self.apps = [
            k
            for k, (_, app) in APPS.items()
            if exists("gtk-launch")
            and exists("hyprctl")
            and Path("/usr/share/applications", app + ".desktop").is_file()
        ]

    async def unlocked(self):
        # Quattro's own session lock is authoritative. Treat any IPC error as locked.
        shell, hint = await aio.gather(
            run("omarchy-shell", "lock", "isLocked", timeout=0.65),
            run(
                "loginctl",
                "show-session",
                os.getenv("XDG_SESSION_ID") or "self",
                "-p",
                "LockedHint",
                "--value",
                timeout=0.65,
            ),
        )
        return shell == "false" and hint == "no"

    async def read(self, group):
        if group == "reel" and not self.reel_issue:
            try:
                data = json.loads(await run("reel", "status", "--json"))
                phase = data["status"]
                started = data.get("startedAt", 0)
                if (
                    phase in ("idle", "starting", "recording", "paused", "finalizing")
                    and type(started) is int
                ):
                    # Keep the take identity local. Never forward paths, history or errors.
                    elapsed = data.get("elapsed")
                    if type(elapsed) is not int or not 0 <= elapsed <= 359999:
                        elapsed = None
                    return phase, started, elapsed
            except (ValueError, TypeError, KeyError, RecursionError):
                pass
            return None
        if group == "window":
            try:
                w = json.loads(await run("hyprctl", "-j", "activewindow"))
                addr = w["address"]
                if (
                    isinstance(addr, str)
                    and re.fullmatch("0x[0-9a-fA-F]{1,16}", addr)
                    and type(w["floating"]) is bool
                    and type(w["fullscreen"]) is int
                ):
                    return addr, w["floating"], bool(w["fullscreen"] & 2)
            except (KeyError, TypeError, ValueError):
                pass
        if group == "focus":
            mode = await run("omarchy-shell", "notifications", "isDnd")
            return mode if mode in ("on", "off") else None
        if group == "plugins":
            return dict(**self.monitor.read(), enabled=self.enabled)
        if group == "theme":
            return slug()
        if group == "workspace":
            try:
                i = json.loads(await run("hyprctl", "-j", "activeworkspace"))["id"]
                return i if type(i) is int else None
            except (KeyError, TypeError, ValueError):
                return None
        if group == "media":
            status = await run("playerctl", "status")
            return status if status in ("Playing", "Paused", "Stopped") else None
        if group == "audio":
            match = re.fullmatch(
                r"Volume: ([0-9]+(?:\.[0-9]+)?)( \[MUTED\])?",
                await run("wpctl", "get-volume", SINK) or "",
            )
            if match and float(match[1]) < 100:
                return round(float(match[1]) * 100), bool(match[2])
        if group == "player":
            value = await run("playerctl", "volume")
            if value and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", value) and float(value) <= 10:
                return round(100 * float(value))
        if group == "transport":
            # Request only position and duration in microseconds, never player metadata.
            raw = await run("playerctl", "metadata", "--format", "{{position}} {{mpris:length}}")
            if raw and re.fullmatch(r"[0-9]{1,15} [0-9]{1,15}", raw):
                pos, length = (int(t) // 1000000 for t in raw.split())
                if 0 <= pos < length:
                    return pos, length
        if group == "apps" and self.apps:
            try:
                rows = json.loads(await run("hyprctl", "-j", "clients"))
                return {
                    k
                    for k, (_, app) in APPS.items()
                    if any(str(w.get("class")).lower() == app.lower() for w in rows)
                }
            except (TypeError, ValueError, AttributeError):
                return None

    async def refresh(self, *groups):
        groups = groups or (
            *GROUPS[:4],
            "player",
            "transport",
            "plugins",
            "window",
            "focus",
            "reel",
        )
        self.read_generation += 1
        own = self.read_generation
        vals = await aio.gather(*(self.read(g) for g in groups))
        if own != self.read_generation:
            return
        for g, value in zip(groups, vals):
            if g == "theme" and value and value != self.current:
                self.previous, self.current = self.current, value
            if g == "reel":
                # Time passing must not invalidate confirmations or action tickets.
                self.reel_elapsed = value[2] if value and len(value) == 3 else None
                value = value[:2] if value else None
                if self.values.get(g) != value:
                    self.reel_revision += 1
            self.values[g] = value

    def catalogue(self):
        out = {}

        def add(key, label, group, detail, active=False, reason=""):
            out[key] = dict(
                id=key, label=label, group=group, detail=detail, active=active, reason=reason
            )

        now = self.values.get("theme")
        back = self.previous if self.previous in self.themes else ""
        failure = (
            "Theme tools unavailable"
            if not self.can_theme or not self.themes
            else "Current theme unavailable"
            if now not in self.themes
            else ""
        )
        add(
            "picker",
            "Themes",
            "theme",
            title(now or "") or "Open on host",
            False,
            "" if self.can_pick else "Shell unavailable",
        )
        for t in self.themes:
            active = t == now
            add(
                "theme." + t,
                title(t),
                "theme",
                "Active" if active else "Apply theme",
                active,
                failure or ("No previous theme" if active and not back else ""),
            )
        add(
            "previous",
            "Previous theme",
            "theme",
            title(back) or "No history",
            False,
            failure or ("" if back else "No previous theme"),
        )
        ws = self.values.get("workspace")
        for n in range(1, 11):
            add(
                "ws." + str(n),
                "Workspace " + str(n),
                "workspace",
                "Current" if ws == n else "Switch",
                ws == n,
                "Hyprland unavailable" if ws is None else "",
            )
        win = self.values.get("window")
        for index, (key, label) in enumerate([("float", "Float"), ("full", "Full screen")], 1):
            add(
                key,
                label,
                "window",
                "Active window",
                bool(win and win[index]),
                "" if win else "No active window",
            )
        mode = self.values.get("focus")
        add(
            "focus",
            "Focus",
            "focus",
            "Silence notifications",
            mode == "on",
            "" if mode else "DND unavailable",
        )
        add(
            "launcher",
            "Launcher",
            "apps",
            "Open Omarchy menu",
            False,
            "" if self.can_pick else "Shell unavailable",
        )
        add(
            "capture",
            "Postcard",
            "capture",
            "Select region",
            False,
            "" if self.postcard else "Install Postcard" if self.can_pick else "Shell unavailable",
        )
        phase = (self.values.get("reel") or (None, 0))[0]
        issue = self.reel_issue or {
            None: "No Reel status",
            "starting": "Starting…",
            "finalizing": "Saving…",
        }.get(phase, "")
        add(
            "reel",
            "Reel",
            "reel",
            {"paused": "Paused · Stop", "recording": "Recording · Stop"}.get(
                phase, "Record screen"
            ),
            phase in ("recording", "paused"),
            issue,
        )
        out["reel"]["revision"] = self.reel_revision
        if (
            not self.reel_issue
            and phase in ("recording", "paused")
            and self.reel_elapsed is not None
        ):
            out["reel"].update(elapsed=self.reel_elapsed, running=phase == "recording")
        add(
            "lock",
            "Lock",
            "lock",
            "Ends sharing",
            False,
            "" if self.can_pick else "Shell unavailable",
        )
        status = self.values.get("media")
        add(
            "play",
            "Play / pause",
            "media",
            status or "No player",
            status == "Playing",
            "" if status else "No MPRIS player" if exists("playerctl") else "Install playerctl",
        )
        audio = self.values.get("audio")
        vol, muted = audio or (0, False)
        for key, label in [("mute", "Mute"), ("up", "Volume +"), ("down", "Volume −")]:
            reason = "" if audio else "No audio sink" if exists("wpctl") else "Install wpctl"
            if audio and ((key == "up" and vol >= 100) or (key == "down" and not vol)):
                reason = "At limit"
            add(
                key,
                label,
                "audio",
                ("Muted · " if muted else "") + str(vol) + "%",
                key == "mute" and muted,
                reason,
            )
        for k in self.apps:
            add(k, APPS[k][0], "apps", "Open app")
        return out

    def control(self, key):
        # The mixer has a finite set of host-defined values, separate from tile choices.
        if not isinstance(key, str):
            return None
        if key == "reel":
            return None  # A tile, never a blind toggle.
        if key in ("reel.start", "reel.stop"):
            tile = self.catalogue()["reel"]
            return tile if (key == "reel.stop") == tile["active"] else None
        if re.fullmatch(r"(master|player)\.(?:100|[1-9]?[0-9])", key):
            group = "player" if key.startswith("player.") else "audio"
            reason = "" if self.values.get(group) is not None else "Level unavailable"
            return dict(group=group, reason=reason)
        if key in ("seek.back", "seek.forward"):
            timing = self.values.get("transport")
            ok = timing and (timing[0] >= 10 if key == "seek.back" else timing[0] + 10 < timing[1])
            return dict(group="transport", reason="" if ok else "Seek unavailable")
        return self.catalogue().get(key)

    def plan(self, key):
        group = self.control(key)["group"]
        before = self.values.get(group)
        if key in ("float", "full"):
            addr, floating, full = before
            if key == "float":
                action = "off" if floating else "on"
                dispatch = (
                    f'hl.dsp.window.float({{ window = "address:{addr}", action = "{action}" }})'
                )
                return (
                    "hyprctl",
                    "dispatch",
                    dispatch,
                ), lambda v: v and v[0] == addr and v[1] != floating
            dispatch = (
                f'hl.dsp.window.fullscreen({{ window = "address:{addr}", mode = "fullscreen" }})'
            )
            return ("hyprctl", "dispatch", dispatch), lambda v: v and v[0] == addr and v[2] != full
        if key == "focus":
            return (
                "omarchy-shell",
                "notifications",
                "toggleDnd",
            ), lambda v: v in ("on", "off") and v != before
        if group == "player":
            target = int(key.split(".")[1])
            return (
                "playerctl",
                "volume",
                f"{target / 100:.2f}",
            ), lambda v: v is not None and v == target
        if group == "transport":
            step = 10 if key == "seek.forward" else -10
            expected = before[0] + step
            return (
                "playerctl",
                "position",
                "10+" if step > 0 else "10-",
            ), lambda v: v and v[1] == before[1] and abs(v[0] - expected) <= 3
        if key.startswith("master."):
            target = int(key[7:])
            return ("wpctl", "set-volume", SINK, str(target) + "%"), lambda v: v and v[0] == target
        if group == "theme":
            target = key[6:] if key.startswith("theme.") else self.previous
            if target == before:
                target = self.previous
            if target not in self.themes or not SAFE.fullmatch(target):
                raise ValueError("Theme unavailable")
            return ("omarchy-theme-set", target), lambda v: v == target
        if group == "workspace":
            return ("hyprctl", "dispatch", "workspace", key[3:]), lambda v: v == int(key[3:])
        if group == "media":
            target = "Paused" if before == "Playing" else "Playing"
            return ("playerctl", "pause" if target == "Paused" else "play"), lambda v: v == target
        if key == "mute":
            return (
                "wpctl",
                "set-mute",
                SINK,
                "0" if before[1] else "1",
            ), lambda v: v and v[1] != before[1]
        if group == "audio":
            target = max(0, min(100, before[0] + (5 if key == "up" else -5)))
            return ("wpctl", "set-volume", SINK, str(target) + "%"), lambda v: v and v[0] == target
        return ("gtk-launch", APPS[key][1]), lambda v: v is not None and key in v

    async def apply(self, key):
        if key == "capture":
            if not self.postcard:
                return "Postcard unavailable"
            result = await run(
                "omarchy-shell", "shell", "summon", POSTCARD, '{"capture":"region"}', timeout=3
            )
            return "" if result == "ok" else "Postcard unavailable"
        if key in ("reel.start", "reel.stop"):
            control = self.control(key)
            if not control or control["reason"]:
                return "Check Reel on host"
            start = key == "reel.start"
            result = await run("omarchy-shell", REEL, "capture" if start else "stop", timeout=3)
            if result not in ("", "ok"):
                return "Reel IPC unavailable"
            expected = ("starting", "recording", "paused") if start else ("finalizing", "idle")
            async with aio.timeout(3):
                for _ in range(10):
                    await self.refresh("reel")
                    if (self.values["reel"] or (None,))[0] in expected:
                        return ""
                    await aio.sleep(0.2)
            return "Check Reel on host"
        if key == "lock":
            await run("omarchy-shell", "lock", "lock")
            return (
                ""
                if await run("omarchy-shell", "lock", "isLocked") == "true"
                else "Lock not verified"
            )
        if key == "launcher":
            result = await run(
                "omarchy-shell", "shell", "summon", "omarchy.menu", '{"menu":"root"}', timeout=3
            )
            return "" if result == "ok" else "Launcher unavailable"
        if key == "picker":
            result = await run(
                "omarchy-shell",
                "shell",
                "summon",
                "omarchy.image-picker",
                '{"source":"themes"}',
                timeout=3,
            )
            return "" if result == "ok" else "Theme picker unavailable"
        group = self.control(key)["group"]
        command, matches = self.plan(key)
        if await run(*command, timeout=10 if group == "theme" else 3) is None:
            return "Command failed or timed out"
        for _ in range(12):
            await self.refresh(group)
            if matches(self.values[group]):
                return ""
            await aio.sleep(0.1)
        return "Timed out verifying desktop state"
