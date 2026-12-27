"""Local Devices panel. Never include the prompt in a controller or CLI snapshot."""

import asyncio as aio
import math
import runpy
import subprocess

from certificates import generate
from core import ROOT, clock

# Also shipped as a standalone controller file. Importing it starts no UI.
wifi_addresses = runpy.run_path(str(ROOT / "deck-wifi"))["wifi_addresses"]


def prepare(config, ip):
    if ip not in wifi_addresses():
        raise ValueError("Wi-Fi changed. Refresh and select an address again.")
    # GUI identities are separate from operator-managed CLI certificates.
    folder = config / "wifi" / ip
    if not folder.exists():
        generate(folder, ip)
    elif subprocess.run(
        ["openssl", "x509", "-in", folder / "host.pem", "-checkend", "0", "-noout"],
        timeout=4,
        capture_output=True,
    ).returncode:
        # Preserve past identities for inspection. A new leaf needs a new comparison.
        folder.rename(folder.with_name(f"{ip}-old-{clock():.6f}"))
        generate(folder, ip)
    return folder


class Pairing:
    def __init__(self, deck, config):
        self.deck = deck
        self.remote = deck.share
        self.config = config
        self.addresses = {}
        self.active = False
        self.busy = False
        self.prompt = ""
        self.revision = 0
        self.error = ""

    def close(self):
        self.active = False
        self.revision += 1
        self.cancel()

    def cancel(self):
        if self.prompt and self.prompt == self.remote.code:
            self.remote.code = ""
        self.prompt = ""

    def panel(self):
        r = self.remote
        remaining = max(0, math.ceil(r.until - clock()))
        if not remaining or r.code != self.prompt or not self.active:
            self.cancel()
        return dict(
            choices=[dict(ip=k, label=f"{v}    {k}") for k, v in self.addresses.items()],
            busy=self.busy,
            error=self.error,
            fingerprint=r.fingerprint,
            digits=self.prompt,
            seconds=remaining if self.prompt else 0,
        )

    async def handle(self, msg):
        op = msg["op"]
        r = self.remote
        if op == "leave":
            self.close()
            return
        if op == "cancelCode":
            self.revision += 1
            self.cancel()
            return
        if not self.deck.visible:
            return
        if op == "networks":
            self.active = True
        if not self.active or self.busy:
            return
        revision = self.revision
        self.error = ""
        self.busy = True
        self.deck.notify()
        try:
            if op == "networks":
                self.addresses = {}
                if not r.runner:
                    self.addresses = await aio.to_thread(wifi_addresses)
                    if not self.addresses:
                        self.error = "Join a private Wi-Fi network and refresh."
            elif op == "shareWifi":
                ip = msg.get("ip")
                if not isinstance(ip, str) or ip not in self.addresses or r.address:
                    raise ValueError("Refresh and select one private Wi-Fi address.")
                generation = r.generation
                folder = await aio.to_thread(prepare, self.config, ip)
                if revision != self.revision or generation != r.generation:
                    return
                await r.start(ip, folder)
                if revision != self.revision:
                    await r.pause()
            elif op == "showCode":
                generation = r.generation
                if not r.runner or not await self.deck.desktop.unlocked():
                    raise ValueError("Sharing unavailable. Check the desktop lock.")
                if revision == self.revision and generation == r.generation:
                    self.prompt = r.pair()
        except (OSError, subprocess.SubprocessError, ValueError):
            self.error = {
                "networks": "Cannot read Wi-Fi. Check iproute2 and refresh.",
                "shareWifi": "Cannot share. Check Wi-Fi, lock status, OpenSSL and port 8743.",
                "showCode": "Check sharing and lock status, or revoke a device.",
            }[op]
        finally:
            self.busy = False
            self.deck.notify()
