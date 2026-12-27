"""Process lifetime belongs to Quickshell. The admin socket is user-private."""

import asyncio as aio
import fcntl
import json
import os
import signal
import stat
import sys
from pathlib import Path

from core import ROOT, Deck, clock
from desktop import Desktop
from remote import Remote
from pairing import Pairing

CONFIG = Path.home() / ".config/tcballard.deck"


def runtime():
    folder = Path(os.environ["XDG_RUNTIME_DIR"]) / "tcballard.deck"
    folder.mkdir(mode=0o700, exist_ok=True)
    info = folder.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise PermissionError
    return folder


async def main():
    folder = runtime()
    lock = (folder / "owner").open("a")
    for _ in range(20):
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except BlockingIOError:
            await aio.sleep(0.1)
    else:
        return
    loop = aio.get_running_loop()
    stop = aio.Event()
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        loop.add_signal_handler(sig, stop.set)
    deck = Deck(Desktop(), CONFIG / "tiles.json")
    remote = deck.share = Remote(deck)
    pairing = Pairing(deck, CONFIG)
    last = ""
    beat = clock()
    parent = os.getppid()

    def publish():
        nonlocal last
        msg = json.dumps(dict(deck.local(), wifi=pairing.panel()), separators=(",", ":"))
        if msg != last:
            print(msg, flush=True)
            last = msg

    async def admin(reader, writer):
        try:
            async with aio.timeout(5):
                args = (await reader.readline()).decode().strip().split()
                match args:
                    case ["share", ip]:
                        await remote.start(ip, CONFIG / "tls")
                        reply = "https://" + remote.address
                    case ["pair"]:
                        pairing.cancel()
                        reply = remote.pair()
                        publish()
                    case ["pause"]:
                        await remote.pause()
                        reply = "Paused"
                    case ["status"]:
                        reply = json.dumps(deck.local())
                    case ["revoke", tag]:
                        await remote.permit(tag, [])
                        reply = "Revoked"
                    case _:
                        raise ValueError
        except (ValueError, OSError, TimeoutError):
            reply = "Error. Check private IP, TLS, lock status and sharing state."
        writer.write((reply + "\n").encode())
        writer.close()

    async def command(msg):
        match msg:
            case {"op": "open", "value": value}:
                deck.visible = value is True
                if not deck.visible:
                    pairing.close()
                deck.wake.set()
            case {"op": "networks" | "shareWifi" | "showCode" | "cancelCode" | "leave"}:
                await pairing.handle(msg)
            case {"op": "tap", "id": key}:
                deck.notice = await deck.action(key)
            case {"op": "edit", "slot": slot, "id": key, "label": label}:
                deck.notice = deck.edit(slot, key, label, msg.get("tone", "auto"))
            case {"op": "permit", "id": tag, "grants": grants}:
                try:
                    await remote.permit(tag, grants)
                    deck.notice = ""
                except ValueError:
                    deck.notice = "Request expired"
            case {"op": "pause"}:
                await remote.pause()
                deck.notice = ""
        publish()

    pending = set()

    async def stdin():
        nonlocal beat
        reader = aio.StreamReader(limit=2048)
        await loop.connect_read_pipe(lambda: aio.StreamReaderProtocol(reader), sys.stdin)
        while line := await reader.readline():
            msg = json.loads(line)
            if msg.get("op") == "beat":
                beat = clock()
            elif msg.get("op") == "stop":
                break
            elif len(pending) < 8:
                job = aio.create_task(command(msg))
                pending.add(job)
                job.add_done_callback(pending.discard)
        stop.set()

    async def lifetime():
        while (
            os.getppid() == parent
            and parent != 1
            and clock() - beat < 6
            and (ROOT / "manifest.json").is_file()
            and (ROOT / "Service.qml").is_file()
        ):
            await aio.sleep(0.5)
        stop.set()

    path = folder / "host.sock"
    path.unlink(missing_ok=True)
    tasks = [aio.create_task(stdin()), aio.create_task(lifetime())]
    await deck.start()
    deck.notify = publish
    publish()
    try:
        server = await aio.start_unix_server(admin, path, limit=512)
    except OSError:
        server = None
        deck.notice = "CLI unavailable • use Devices for Wi-Fi"
        publish()
    tasks.extend(aio.create_task(fn()) for fn in (deck.watch, deck.events, remote.monitor))
    tasks.append(aio.create_task(stop.wait()))
    try:
        await aio.wait(tasks, return_when=aio.FIRST_COMPLETED)
    finally:
        if server:
            server.close()
            await server.wait_closed()
        path.unlink(missing_ok=True)
        for task in tasks + list(pending) + list(remote.jobs):
            task.cancel()
        await remote.pause()
        await aio.gather(*tasks, *pending, *remote.jobs, return_exceptions=True)


if __name__ == "__main__":
    os.umask(0o077)
    aio.run(main())
