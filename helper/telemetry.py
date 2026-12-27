"""Read-only numeric telemetry. One isolated btop, never an interactive shell."""

import asyncio as aio
import os
import pty
import re
import subprocess
import tempfile
import termios
import time
from collections import defaultdict
from pathlib import Path

BTOP = "/usr/bin/btop"
PROFILE = """shown_boxes = "cpu"
update_ms = 1000
custom_cpu_name = "Deck"
clock_format = ""
show_battery = False
show_cpu_freq = False
show_uptime = False
check_temp = False
cpu_single_graph = True
"""
CSI = re.compile(rb"\x1b\[[0-?]*[ -/]*[@-~]")
PERCENT = re.compile(rb"(CPU |C[0-9]{1,2} )[^%\r\n]{0,400}?\s*([0-9]{1,3})%")


def decode(frame):
    # Strip only escape sequences, then extract bounded percentages from a CPU-only
    # frame. No unrecognised character, label or escape ever leaves the helper.
    raw = CSI.sub(b"", frame)
    result = {}
    for label, n in PERCENT.findall(raw):
        if int(n) <= 100:
            result[label.strip()] = int(n)
    if b"CPU" not in result:
        return None
    cores = []
    for i in range(64):
        label = f"C{i}".encode()
        if label not in result:
            break
        cores.append(result[label])
    if not cores:
        return None
    return result[b"CPU"], cores


class Btop:
    def __init__(self):
        self.proc = None
        self.master = None
        self.tmp = None
        self.buf = bytearray()
        self.reading = None
        self.last = 0

    def start(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="deck-btop-")
        home = Path(self.tmp.name)
        (home / "btop").mkdir(mode=0o700)
        (home / "btop/btop.conf").write_text(PROFILE)
        self.master, slave = pty.openpty()
        try:
            termios.tcsetwinsize(slave, (38, 146))
            os.set_blocking(self.master, False)
            self.proc = subprocess.Popen(
                [BTOP],
                stdin=slave,
                stdout=slave,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                cwd=home,
                env=dict(
                    HOME=str(home),
                    XDG_CONFIG_HOME=str(home),
                    XDG_STATE_HOME=str(home),
                    PATH="/usr/bin",
                    TERM="xterm-256color",
                    LANG="C.UTF-8",
                ),
            )
        finally:
            os.close(slave)
        aio.get_running_loop().add_reader(self.master, self.drain)
        self.last = time.monotonic()

    def drain(self):
        try:
            chunk = os.read(self.master, 65536)
        except BlockingIOError:
            return
        except OSError:
            chunk = b""
        if not chunk:
            aio.get_running_loop().remove_reader(self.master)
            return
        self.buf.extend(chunk)
        while (end := self.buf.find(b"Load avg:")) >= 0:
            values = decode(self.buf[:end])
            del self.buf[: end + 9]
            if values:
                self.last = time.monotonic()
                self.reading = values
        if len(self.buf) > 262144:
            self.buf.clear()

    async def stop(self):
        if self.master is not None:
            aio.get_running_loop().remove_reader(self.master)
            os.close(self.master)
            self.master = None
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                await aio.to_thread(self.proc.wait, 0.65)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                await aio.to_thread(self.proc.wait)
        if self.tmp:
            self.tmp.cleanup()
            self.tmp = None


# Read a fixed, public label from this table only. Never return a PID, argv, path,
# account, arbitrary process name, network address or window information.
APPS = {
    "chromium": "Chromium",
    "chrome": "Chrome",
    "firefox": "Firefox",
    "brave": "Brave",
    "Hyprland": "Hyprland",
    "quickshell": "Quickshell",
    "qs": "Quickshell",
    "nvim": "Neovim",
    "code": "VS Code",
    "Code": "VS Code",
    "ghostty": "Ghostty",
    "alacritty": "Alacritty",
    "pipewire": "PipeWire",
    "spotify": "Spotify",
    "btop": "btop",
    "python3": "Python",
    "python": "Python",
    "node": "Node.js",
    "codex": "Codex",
    "claude": "Claude",
    "grok": "Grok",
    "kitty": "Kitty",
    "slack": "Slack",
    "foot": "Foot",
    "rustc": "Rust",
    "cc1plus": "C++",
}


def totals():
    with open("/proc/stat") as f:
        counts = []
        for line in f:
            if not line.startswith("cpu"):
                break
            n = list(map(int, line.split()[1:9]))
            counts.append((sum(n), sum(n[3:5])))
            if len(counts) >= 65:
                break
    return counts


def utilization(prev, now):
    readings = []
    for (total, idle), (old, rest) in zip(now, prev):
        readings.append(
            max(0, min(100, round(100 * (1 - (idle - rest) / (total - old)))))
            if total > old
            else None
        )
    return readings


def network():
    rx = tx = 0
    with open("/proc/net/dev") as f:
        for line in f:
            if ":" not in line:
                continue
            name, stats = line.split(":", 1)
            if name.strip() == "lo":
                continue
            data = stats.split()
            rx += int(data[0])
            tx += int(data[8])
    return rx, tx


def processes(previous, delta):
    ticks = {}
    usage = defaultdict(lambda: [0, 0, 0])
    page = os.sysconf("SC_PAGE_SIZE")
    with os.scandir("/proc") as entries:
        for entry in entries:
            if not entry.name.isdigit():
                continue
            if len(ticks) >= 4096:
                break
            try:
                if entry.stat().st_uid != os.getuid():
                    continue
                with open(entry.path + "/stat", errors="replace") as f:
                    head, tail = f.read(8192).rsplit(")", 1)
                n = tail.split()
                key = (entry.name, n[19])
                ticks[key] = int(n[11]) + int(n[12])
                label = APPS.get(head.partition("(")[2], "Other")
                group = usage[label]
                group[0] += 1
                group[1] += max(0, ticks[key] - previous.get(key, ticks[key]))
                group[2] += max(0, int(n[21])) * page
            except (OSError, ValueError, IndexError):
                continue
    return ticks, [
        [name, num, round(min(100, busy * 100 / delta), 1) if delta > 0 else None, rss]
        for name, (num, busy, rss) in usage.items()
    ]


class Linux:
    def __init__(self):
        self.counts = []
        self.prev = {}
        self.when = 0
        self.net = None

    def sample(self):
        counts = totals()
        readings = utilization(self.counts, counts)
        delta = counts[0][0] - self.counts[0][0] if self.counts else 0
        self.counts = counts
        self.prev, groups = processes(self.prev, delta)
        with open("/proc/meminfo") as f:
            mem = {line.split(":")[0]: int(line.split()[1]) * 1024 for line in f}
        with open("/proc/uptime") as f:
            uptime = int(float(f.readline().split()[0]))
        now = time.monotonic()
        rates = [None, None]
        try:
            net = network()
            if self.net and now > self.when:
                rates = [
                    round((n - p) / (now - self.when)) if n >= p else None
                    for n, p in zip(net, self.net)
                ]
            self.net = net
        except (OSError, ValueError, IndexError):
            self.net = None
        self.when = now
        disk = os.statvfs("/")
        return dict(
            cpu=readings[0] if readings else None,
            cores=readings[1:],
            ram=[mem["MemTotal"] - mem["MemAvailable"], mem["MemTotal"]],
            swap=[mem["SwapTotal"] - mem["SwapFree"], mem["SwapTotal"]],
            disk=[(disk.f_blocks - disk.f_bfree) * disk.f_frsize, disk.f_blocks * disk.f_frsize],
            load=[round(v, 2) for v in os.getloadavg()],
            uptime=uptime,
            net=rates,
            groups=groups,
        )


async def samples():
    reader = Btop()
    linux = Linux()
    try:
        try:
            reader.start()
        except OSError:
            await reader.stop()
        while True:
            start = time.monotonic()
            try:
                sample = await aio.to_thread(linux.sample)
            except (ValueError, OSError, IndexError, KeyError):
                sample = {}
            if reader.proc:
                if reader.proc.poll() is not None or start - reader.last > 4:
                    await reader.stop()
                    reader.proc = None
                elif reader.reading and sample:
                    sample["cpu"], sample["cores"] = reader.reading
                    sample["native"] = True
            yield sample
            await aio.sleep(max(0.1, 1 - (time.monotonic() - start)))
    finally:
        await reader.stop()


class Feed:
    """Share a single sampler among authorised, currently visible subscribers."""

    def __init__(self, source=samples):
        self.source = source
        self.listeners = set()
        self.task = None
        self.latest = {}
        self.guard = aio.Lock()

    async def run(self):
        stream = self.source()
        try:
            async for reading in stream:
                self.latest = dict(reading, at=round(time.monotonic() * 1000))
        finally:
            await stream.aclose()
            self.latest = {}

    async def watch(self, client, on):
        async with self.guard:
            if on:
                self.listeners.add(client)
                if self.task is None:
                    self.task = aio.create_task(self.run())
                return
            if client is None:
                self.listeners.clear()
            else:
                self.listeners.discard(client)
            if not self.listeners and self.task:
                self.task.cancel()
                await aio.gather(self.task, return_exceptions=True)
                self.task = None
                self.latest = {}
