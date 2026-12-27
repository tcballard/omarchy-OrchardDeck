"""Wireless checks use synthetic routes and mounts. The TLS peer is real loopback."""

import asyncio
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import ssl
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from fixture import ROOT, setup, wifi

IP = "192.168.4.20"
CLIENT = "192.168.4.22"


class Wireless(unittest.TestCase):
    def setUp(self):
        output = redirect_stdout(io.StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__, None, None, None)

    def test_wifi_interfaces(self):
        rows = [
            {"ifname": dev, "addr_info": [{"family": "inet", "local": addr}]}
            for dev, addr in [
                ("wlan0", CLIENT),
                ("usb0", "192.168.8.2"),
                ("enp1s0", "10.0.0.1"),
                ("wlan1", "203.0.113.1"),
            ]
        ]
        with (
            patch.object(wifi, "run", return_value=json.dumps(rows)),
            patch.object(
                Path,
                "is_dir",
                autospec=True,
                side_effect=lambda p: p.parent.name.startswith("wlan"),
            ),
            patch.object(Path, "exists", return_value=False),
        ):
            self.assertEqual(wifi.wifi_addresses(), {CLIENT: "wlan0"})

    def test_route_rejects_usb_and_wrong_source(self):
        with (
            patch.object(wifi, "wifi_addresses", return_value={CLIENT: "wlan0"}),
            patch.object(wifi, "run") as cmd,
        ):
            for dev, src in (
                ("usb0", CLIENT),
                ("wlan0", "192.168.8.2"),
                ("tun0", CLIENT),
                ("wlan0", None),
            ):
                cmd.return_value = json.dumps([dict(dev=dev, prefsrc=src)])
                with self.assertRaises(ValueError):
                    wifi.route(IP)
            cmd.return_value = json.dumps([dict(dev="wlan0", prefsrc=CLIENT)])
            self.assertEqual(wifi.route(IP), CLIENT)
            with self.assertRaises(ValueError):
                wifi.route(CLIENT)

    def test_host_requires_unambiguous_choice(self):
        with (
            patch.object(wifi, "wifi_addresses", return_value={IP: "wlan0", CLIENT: "wlan1"}),
            patch.object(wifi, "run") as cmd,
        ):
            for invalid in (None, "0.0.0.0", "10.7.8.9"):
                with self.assertRaises(ValueError):
                    wifi.host(invalid)
            cmd.assert_not_called()
            cmd.return_value = json.dumps({"address": "10.0.0.5:8743"})
            with self.assertRaises(ValueError):
                wifi.host(IP)
            cmd.assert_called_once_with(wifi.DECK, "status")

    def test_host_first_use_and_reuse(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / ".config/tcballard.deck/tls"
            signals = []
            original = wifi.run

            def admin(*args):
                if args[0] != wifi.DECK:
                    return original(*args)
                if args[1] == "status":
                    return json.dumps(dict(address=f"{IP}:8743" if "share" in signals else ""))
                signals.append(args[1])
                self.assertEqual(args[2], IP)
                if args[1] == "certificate":
                    subprocess.run(
                        args, env={**os.environ, "HOME": tmp}, check=True, capture_output=True
                    )

            with (
                patch.object(wifi, "wifi_addresses", return_value={IP: "wlan0"}),
                patch.object(wifi, "TLS", folder),
                patch.object(wifi, "run", side_effect=admin),
            ):
                wifi.host(None)
                wifi.host(IP)
                self.assertEqual(signals, ["certificate", "share"])
                fingerprint = original(
                    "openssl",
                    "x509",
                    "-in",
                    folder / "host.pem",
                    "-noout",
                    "-fingerprint",
                    "-sha256",
                )
                self.assertEqual(
                    wifi.identity(wifi.read_cert(folder / "host.pem")), fingerprint.split("=")[1]
                )
                with self.assertRaises(ValueError):
                    wifi.read_cert(folder / "key.pem")
                with self.assertRaises(ValueError):
                    wifi.host(CLIENT)

    def test_storage_is_conservative(self):
        mount = "123 45 254:1 / / rw - ext4 /dev/asp0n1p1 rw"
        swap = "Filename Type Size Used Priority\n/dev/zram0 partition 512 0 1"
        with (
            patch.object(wifi, "run", return_value="254:1 ext4") as find,
            patch.object(
                Path, "resolve", return_value=Path("/sys/devices/block/asp0n1/asp0n1p1")
            ) as block,
            patch.object(Path, "read_text") as read,
        ):
            read.side_effect = [mount, swap]
            self.assertTrue(wifi.storage())
            for source in [
                "nfs host:/root",
                "ext4 /dev/nbd0p2",
                "xfs /dev/sda1",
                "overlay overlay",
            ]:
                read.side_effect = [mount + "\n12 13 42:1 / /mnt rw - " + source + " rw"]
                self.assertFalse(wifi.storage())
            read.side_effect = [mount, swap + "\n/dev/nbd1 partition 512 0 2"]
            self.assertFalse(wifi.storage())
            block.return_value = Path("/sys/devices/virtual/block/nbd0")
            self.assertFalse(wifi.storage())
            find.return_value = "0:32 overlay"
            self.assertFalse(wifi.storage())
            find.side_effect = FileNotFoundError
            self.assertFalse(wifi.storage())

    def test_first_open_and_repeat(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(
                [ROOT / "deck", "certificate", IP],
                env={**os.environ, "HOME": tmp},
                check=True,
                capture_output=True,
            )
            first = root / ".config/tcballard.deck/tls/host.pem"
            profile = root / "profile"

            def create(path, pem):
                path.mkdir(mode=0o700)
                (path / "host.pem").write_text(pem)

            with (
                patch.object(wifi, "PROFILE", profile),
                patch.object(wifi, "storage", return_value=False),
                patch.object(wifi, "route", return_value=CLIENT),
                patch.object(wifi, "verify") as probe,
                patch.object(wifi.shutil, "which", return_value="/usr/bin/chromium"),
                patch.object(wifi, "setup_profile", side_effect=create) as setup_home,
                patch.object(wifi.os, "execve") as launch,
                patch("builtins.input", return_value="no") as compare,
            ):
                self.assertEqual(wifi.controller(first, True), 2)
                compare.assert_not_called()
                with self.assertRaises(ValueError):
                    wifi.controller(first, False)
                setup_home.assert_not_called()
                launch.assert_not_called()
                compare.return_value = "MATCH"
                wifi.controller(first, False)
                wifi.controller(None, False)
                self.assertEqual(compare.call_count, 2)
                setup_home.assert_called_once()
                self.assertEqual(launch.call_count, 2)
                _, args, env = launch.call_args.args
                self.assertEqual(env["HOME"], str(profile))
                self.assertIn("--start-fullscreen", args)
                self.assertIn("--app=https://" + IP + ":8743/", args)
                self.assertNotIn("ignore-certificate", repr(args))
                probe.side_effect = ssl.SSLError("wrong host")
                with self.assertRaises(ssl.SSLError):
                    wifi.controller(None, False)
                self.assertEqual(launch.call_count, 2)


class TLS(unittest.IsolatedAsyncioTestCase):
    async def test_wrong_leaf_same_ip(self):
        # A rejected handshake is expected on this loopback server.
        asyncio.get_running_loop().set_debug(False)
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as other:
            d, folder = await setup(Path(tmp))
            self.addAsyncCleanup(d.share.pause)
            subprocess.run(
                [ROOT / "deck", "certificate", "127.0.0.1"],
                env={**os.environ, "HOME": other},
                check=True,
                capture_output=True,
            )
            port = int(d.share.address.split(":")[1])
            for path in [folder, Path(other) / ".config/tcballard.deck/tls"]:
                probe = asyncio.to_thread(
                    wifi.verify, "127.0.0.1", "127.0.0.1", wifi.read_cert(path / "host.pem"), port
                )
                if path == folder:
                    await probe
                else:
                    with self.assertRaises(ssl.SSLError):
                        await probe


class PanelPairing(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        import pairing

        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.d, _ = await setup(self.folder)
        self.addAsyncCleanup(self.d.share.pause)
        self.d.visible = True
        self.panel = pairing.Pairing(self.d, self.folder)
        await self.panel.handle({"op": "networks"})

    async def test_code_lifetime_and_scope(self):
        p = self.panel
        r = self.d.share
        await p.handle({"op": "showCode"})
        self.assertEqual(len(p.panel()["digits"]), 8)
        self.assertNotIn("wifi", self.d.local())
        self.assertNotIn("wifi", self.d.state())
        await p.handle({"op": "leave"})
        self.assertFalse(r.code or p.panel()["digits"])
        await p.handle({"op": "showCode"})
        self.assertFalse(r.code)
        await p.handle({"op": "networks"})
        await p.handle({"op": "showCode"})
        r.until = 0
        self.assertFalse(p.panel()["digits"] or r.code)
        self.d.desktop.locked = True
        await p.handle({"op": "showCode"})
        self.assertTrue(p.error)
        self.assertFalse(r.code)
        self.d.desktop.locked = False
        await p.handle({"op": "showCode"})
        await r.pause()
        self.assertFalse(p.panel()["digits"] or p.panel()["fingerprint"])

    async def test_network_change_and_no_silent_sharing(self):
        p = self.panel
        r = self.d.share
        await r.pause()
        with patch(
            "pairing.wifi_addresses", return_value={IP: "wlan0", CLIENT: "wlan1"}
        ) as wifi_list:
            await p.handle({"op": "networks"})
            self.assertEqual(len(p.panel()["choices"]), 2)
            self.assertFalse(r.address)
            await p.handle({"op": "shareWifi", "ip": "0.0.0.0"})
            self.assertTrue(p.error)
            wifi_list.return_value = {}
            await p.handle({"op": "shareWifi", "ip": IP})
            self.assertTrue(p.error)
            self.assertFalse(r.address or (self.folder / "wifi").exists())
            await p.handle({"op": "networks"})
            self.assertTrue(p.error)
            self.assertFalse(p.panel()["choices"])

    async def test_recheck_after_comparison(self):
        with (
            patch.object(wifi, "route", return_value=CLIENT),
            patch.object(wifi, "verify", side_effect=ssl.SSLError("peer changed")),
            patch.object(wifi, "TOUCH", self.folder / "tablet"),
        ):
            with self.assertRaises(ssl.SSLError):
                wifi.enrol(IP, "untrusted", None)
            self.assertFalse(wifi.TOUCH.exists())

    async def test_code_does_not_survive_close_during_unlock(self):
        waiting = asyncio.Event()
        release = asyncio.Event()

        async def slow():
            waiting.set()
            await release.wait()
            return True

        self.d.desktop.unlocked = slow
        task = asyncio.create_task(self.panel.handle({"op": "showCode"}))
        await asyncio.wait_for(waiting.wait(), 1)
        self.panel.close()
        release.set()
        await task
        self.assertFalse(self.d.share.code or self.panel.panel()["digits"])


if __name__ == "__main__":
    unittest.main()
