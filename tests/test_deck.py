import asyncio as aio
import json
import os
import secrets
import ssl
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from aiohttp import (
    ClientConnectorCertificateError,
    ClientSession,
    CookieJar,
    TCPConnector,
    WSMsgType,
)
from fixture import ROOT, Deck, Fixture, setup
from desktop import Desktop, pick, run
from remote import clock, private


class Host(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.d = Deck(Fixture(), self.path / "tiles")
        await self.d.start()

    async def test_edit_persistence_and_typed_actions(self):
        for key in (
            "ws.-1",
            "theme.../name",
            "/bin/sh",
            "https://example.org",
            "ws.1;true",
            [],
            None,
        ):
            self.assertTrue(await self.d.action(key))
        self.assertFalse(self.d.desktop.calls)
        self.assertTrue(self.d.edit(0, "unknown", "test"))
        self.assertTrue(self.d.edit(0, "mute", "bad\n"))
        self.assertFalse(self.d.edit(2, "up", "Louder"))
        await self.d.start()
        self.assertEqual(self.d.state()["tiles"][2]["label"], "Louder")
        self.assertEqual(pick(["dawn", "night"], "night"), "dawn")

    async def test_legacy_layout_and_new_slots(self):
        old = self.d.layout[:6]
        old[1] = ["ws.9", "Focus"]
        self.d.config.write_text(json.dumps(old))
        await self.d.start()
        self.assertEqual(self.d.layout[:6], old)
        self.assertEqual(len(self.d.state()["bank"]), 7)
        self.assertTrue(self.d.edit(13, "ws.1", "Out of range"))
        self.assertFalse(self.d.edit(12, "ws.8", "Build", "red"))
        await self.d.start()
        self.assertFalse(self.d.edit(11, "down", "Quieter", "green"))
        self.assertTrue(self.d.edit(11, "down", "Quieter", "url(x)"))
        self.assertEqual(self.d.state()["bank"][6]["tone"], "red")
        self.assertEqual(self.d.state()["bank"][6]["label"], "Build")
        self.assertEqual(self.d.state(["theme"])["bank"][6]["reason"], "Not permitted")

    async def test_permissions_and_migration(self):
        for action, grant in [
            ("picker", "theme"),
            ("launcher", "apps"),
            ("lock", "lock"),
            ("capture", "capture"),
            ("focus", "focus"),
            ("reel.start", "reel"),
            ("full", "window"),
        ]:
            self.assertFalse(self.d.permitted(action, ["plugins"]))
            self.assertTrue(self.d.permitted(action, [grant]))
        old = self.d.layout.copy()
        old[4] = ["play", "Pause", "blue"]
        old[6] = ["theme.gruvbox", ""]
        old[7] = ["ws.8", "Work", "aqua"]
        self.d.config.write_text(json.dumps(old))
        await self.d.start()
        self.assertEqual(self.d.layout[4], ["picker", ""])
        self.assertEqual(self.d.layout[6][0], "ws.4")
        self.assertEqual(self.d.layout[7], old[7])
        self.assertTrue(self.d.edit(4, "play", "Pause"))
        self.assertNotIn("play", [v["id"] for v in self.d.local()["choices"]])

    async def test_panels_projection(self):
        from panels import agents, enabled

        folder = self.path
        data = dict(
            todayPrompts=22,
            todayTotalTokens=9384,
            email="SECRET",
            key="SECRET",
            limits=[dict(percent=0.62, label="SECRET"), dict(percent=0.89), dict(percent=99)],
            accounts=[dict(token="SECRET")],
            history=["SECRET"],
        )
        (folder / "codex.json").write_text(json.dumps(data))
        (folder / "kimi.json").symlink_to(folder / "codex.json")
        (folder / "SECRET.json").write_text(json.dumps(data))
        (folder / "claude.json").write_text("broken")
        actual = agents(folder)
        self.assertEqual(len(actual), 1)
        self.assertNotIn("SECRET", json.dumps(actual))
        self.assertEqual(actual[0]["used"], 89)
        self.assertEqual(actual[0]["tokens"], 9384)
        self.assertEqual(
            enabled('[{"name":"Deck","enabled":true},{"name":"SECRET","enabled":false}]'), ["Deck"]
        )
        os.utime(folder / "codex.json", (1, 1))
        self.assertIsNone(agents(folder)[0]["used"])
        self.assertIsNone(agents(folder)[0]["tokens"])
        self.assertIsNone(self.d.state(["workspace", "theme"])["panels"])
        self.assertNotIn("Codex", json.dumps(self.d.state(["workspace"])))
        self.assertIn("Codex", json.dumps(self.d.state(["plugins"])))
        self.assertNotIn("0xabc", json.dumps(self.d.state()))

    async def test_shell_and_window_contract(self):
        d = Desktop()
        d.can_pick = True
        with patch("desktop.run", new=AsyncMock(return_value="ok")) as command:
            self.assertFalse(await d.apply("picker"))
            command.assert_awaited_once_with(
                "omarchy-shell",
                "shell",
                "summon",
                "omarchy.image-picker",
                '{"source":"themes"}',
                timeout=3,
            )
            self.assertFalse(await d.apply("launcher"))
            command.assert_awaited_with(
                "omarchy-shell", "shell", "summon", "omarchy.menu", '{"menu":"root"}', timeout=3
            )
            command.return_value = "unknown"
            self.assertTrue(await d.apply("picker"))
            command.return_value = json.dumps(
                dict(address="0x123", floating=False, fullscreen=0, title="PRIVATE")
            )
            await d.refresh("window")
            self.assertEqual(d.values["window"], ("0x123", False, False))
            for k in ("float", "full"):
                args, verified = d.plan(k)
                self.assertIn("address:0x123", args[-1])
                self.assertFalse(verified(("0x678", True, True)))
                self.assertTrue(verified(("0x123", True, True)))
            command.return_value = json.dumps(
                dict(address="0x123; bad", floating=False, fullscreen=0)
            )
            self.assertIsNone(await d.read("window"))
            d.discover_capture('[{"id":"tahayvr.postcard","enabled":false}]')
            command.return_value = "ok"
            self.assertFalse(await d.apply("capture"))
            command.assert_awaited_with(
                "omarchy-shell",
                "shell",
                "summon",
                "tahayvr.postcard",
                '{"capture":"region"}',
                timeout=3,
            )
            command.return_value = ""
            self.assertTrue(await d.apply("capture"))
            self.assertTrue(await d.apply("lock"))
        self.d.desktop.live["window"] = ("0x456", False, False)
        self.assertIn("changed", await self.d.action("float"))
        self.assertFalse(self.d.desktop.calls)

    async def test_capture_discovery_and_argv(self):
        d = Desktop()
        d.can_pick = True
        for raw in [None, "{}", "[]", '[{"name":"Postcard","id":"evil.postcard"}]']:
            d.discover_capture(raw)
            self.assertTrue(d.catalogue()["capture"]["reason"])
            self.assertTrue(d.catalogue()["reel"]["reason"])
        plugin = dict(id="io.github.tahadx.reel", enabled=False)
        d.discover_capture(json.dumps([plugin]))
        self.assertIn("Enable", d.catalogue()["reel"]["reason"])
        plugin["enabled"] = True
        with patch("desktop.exists", return_value=False):
            d.discover_capture(json.dumps([plugin]))
            self.assertIn("CLI", d.catalogue()["reel"]["reason"])
        with patch("desktop.exists", return_value=True):
            d.discover_capture(json.dumps([plugin]))
        with patch("desktop.run", new=AsyncMock()) as cmd:
            for bad in [
                None,
                "[]",
                "bad",
                '{"status":"unknown"}',
                '{"status":"paused","startedAt":false}',
            ]:
                cmd.return_value = bad
                await d.refresh("reel")
                self.assertTrue(d.catalogue()["reel"]["reason"])
            cmd.return_value = '{"status":"idle"}'
            await d.refresh("reel")
            cmd.assert_awaited_with("reel", "status", "--json")
            cmd.side_effect = ["", '{"status":"starting"}']
            self.assertFalse(await d.apply("reel.start"))
            cmd.assert_any_await("omarchy-shell", "io.github.tahadx.reel", "capture", timeout=3)
            self.assertTrue(d.catalogue()["reel"]["reason"])
            self.assertFalse(d.catalogue()["reel"]["active"])
            cmd.side_effect = ['{"status":"paused","startedAt":987654321,"file":"SECRET"}']
            await d.refresh("reel")
            self.assertTrue(d.catalogue()["reel"]["active"])
            self.assertNotIn("SECRET", repr(d.values))
            self.assertNotIn("987654321", repr(d.catalogue()))
            cmd.side_effect = [None]
            self.assertTrue(await d.apply("reel.stop"))
            cmd.side_effect = ["", '{"status":"finalizing"}']
            self.assertFalse(await d.apply("reel.stop"))
            cmd.assert_any_await("omarchy-shell", "io.github.tahadx.reel", "stop", timeout=3)
            self.assertTrue(d.catalogue()["reel"]["reason"])
            cmd.side_effect = ['{"status":"idle"}', "", *(['{"status":"idle"}'] * 10)]
            await d.refresh("reel")
            with patch("desktop.aio.sleep", new=AsyncMock()):
                self.assertTrue(await d.apply("reel.start"))

    async def test_reel_clock_is_private_and_does_not_replace_a_take(self):
        d = self.d.desktop
        d.live["reel"] = ("recording", 44, 86)
        await d.refresh("reel")
        rev, identity = d.reel_revision, d.values["reel"]
        self.assertEqual(self.d.state(["reel"])["bank"][4]["elapsed"], 86)
        denied = self.d.state(["capture"])["bank"][4]
        for field in ["elapsed", "running", "revision"]:
            self.assertNotIn(field, denied)
        d.live["reel"] = ("recording", 44, 89)
        await d.refresh("reel")
        self.assertEqual((d.reel_revision, d.values["reel"]), (rev, identity))
        host = Desktop()
        host.reel_issue = ""
        for n in (False, -1, 0, 46, "file", 360000):
            with patch(
                "desktop.run",
                new=AsyncMock(
                    return_value=json.dumps(dict(status="paused", startedAt=2, elapsed=n))
                ),
            ):
                await host.refresh("reel")
            tile = host.catalogue()["reel"]
            if type(n) is int and n in (0, 46):
                self.assertEqual(tile["elapsed"], n)
                self.assertFalse(tile["running"])
            else:
                self.assertNotIn("elapsed", tile)

    async def test_reel_is_not_a_toggle(self):
        host = self.d
        for k in ("reel", "reel.stop", "reel.discard", "reel.capture", "capture.fullscreen"):
            self.assertFalse(host.permitted(k, ["reel", "capture"]))
        self.assertFalse(host.permitted("reel.start", ["capture"]))
        self.assertFalse(host.permitted("capture", ["reel"]))
        host.desktop.live["reel"] = ("recording", 44)
        self.assertIn("changed", await host.action("reel.start"))
        tile = host.state(["capture"])["bank"][4]
        self.assertFalse(tile["active"])
        self.assertNotIn("revision", tile)
        self.assertFalse(host.permitted("reel.start", ["reel"]))
        self.assertTrue(host.permitted("reel.stop", ["reel"]))
        host.desktop.live["reel"] = ("recording", 45)
        self.assertIn("changed", await host.action("reel.stop"))
        self.assertFalse(host.desktop.calls)
        self.assertFalse(host.edit(10, "float", "Float"))
        self.assertFalse(host.permitted("reel.stop", ["reel"]))
        self.assertTrue(host.permitted("float", ["window"]))

    async def test_bounded_mixer_controls(self):
        for bad in (
            "master.-1",
            "master.101",
            "player.04",
            "player.1.1",
            "seek.100",
            "seek.forward;id",
        ):
            self.assertFalse(self.d.permitted(bad, ["audio", "media"]))
            self.assertTrue(await self.d.action(bad))
        self.assertFalse(self.d.permitted("player.30", ["audio"]))
        self.assertFalse(self.d.permitted("master.30", ["media"]))
        self.assertFalse(self.d.permitted("seek.back", ["audio"]))
        self.assertTrue(self.d.permitted("player.30", ["audio", "media"]))
        self.assertTrue(self.d.permitted("master.30", ["audio"]))
        self.assertTrue(self.d.permitted("seek.back", ["media"]))
        self.assertIsNone(self.d.state(["media"])["player"])
        self.assertIsNone(self.d.state(["audio"])["timing"])
        self.assertFalse(await self.d.action("player.30"))
        self.assertEqual(self.d.desktop.calls[-1], ("playerctl", "volume", "0.30"))
        self.assertEqual(self.d.state()["player"], 30)

    async def test_numeric_playback_probes(self):
        d = Desktop()
        with patch("desktop.run", new=AsyncMock(return_value="95000000 220000000")):
            self.assertEqual(await d.read("transport"), (95, 220))
        with patch("desktop.run", new=AsyncMock(return_value="Unsupported")):
            self.assertIsNone(await d.read("transport"))
            self.assertIsNone(await d.read("player"))
        with patch("desktop.run", new=AsyncMock(return_value="0.82")):
            self.assertEqual(await d.read("player"), 82)

    async def test_unavailable_commands(self):
        d = Desktop()
        with (
            patch("desktop.run", new=AsyncMock(return_value=None)),
            patch("desktop.slug", return_value=""),
        ):
            await d.scan()
            await d.refresh()
            self.assertFalse(await d.unlocked())
            self.assertTrue(all(t["reason"] for t in d.catalogue().values()))
        self.assertIsNone(await run("deck-does-not-exist"))
        self.assertIsNone(await run("sleep", "10", timeout=0.05))
        self.assertIsNone(await run("head", "-c", "100000", "/dev/zero"))

    async def test_real_adapter_with_scripted_outputs(self):
        d = Desktop()
        d.themes = ["tokyo-night", "fabric"]
        d.can_theme = True
        with (
            patch("desktop.slug", side_effect=["fabric", "tokyo-night", "fabric"]),
            patch("desktop.run", new=AsyncMock(return_value="")) as command,
        ):
            await d.refresh("theme")
            self.assertFalse(await d.apply("theme.tokyo-night"))
            command.assert_awaited_with("omarchy-theme-set", "tokyo-night", timeout=10)
            self.assertFalse(await d.apply("theme.tokyo-night"))
            command.assert_awaited_with("omarchy-theme-set", "fabric", timeout=10)
        with patch("desktop.run", new=AsyncMock(return_value="Volume: 0.45 [MUTED]")):
            await d.refresh("audio")
            self.assertEqual(d.plan("mute")[0], ("wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"))
        with patch("desktop.run", new=AsyncMock(return_value=None)):
            self.assertTrue(await d.apply("mute"))

    async def test_stale_state_and_verification(self):
        self.d.desktop.live["media"] = "Paused"
        self.assertIn("changed", await self.d.action("play"))
        self.assertFalse(self.d.desktop.calls)
        d = Desktop()
        d.values["workspace"] = 1
        with patch("desktop.run", new=AsyncMock(return_value='{"id":1}')):
            self.assertIn("Timed out", await d.apply("ws.2"))

    async def test_numeric_screen_parser(self):
        from telemetry import decode

        self.assertEqual(
            decode(b"secret\x1b[1mCPU ###  57\x1b[0m% C0   21% C1   93%"), (57, [21, 93])
        )
        for bad in [b"CPU 500% C0    1%", b"CPU 42% C0 105%", b"CPU 0% /home/user", b""]:
            self.assertIsNone(decode(bad))

    async def test_btop_fallback_and_privacy(self):
        import telemetry

        with patch.object(telemetry, "BTOP", "/missing/btop"):
            stream = telemetry.samples()
            try:
                sample = await anext(stream)
                self.assertTrue(sample["ram"][1] > 0)
                self.assertFalse(sample.get("native"))
                self.assertTrue(
                    all(g[0] in [*telemetry.APPS.values(), "Other"] for g in sample["groups"])
                )
                self.assertNotIn("/", json.dumps(sample))
            finally:
                await stream.aclose()

    async def test_shared_feed_lifetime(self):
        import telemetry

        opened = []

        async def data():
            opened.append(1)
            try:
                yield {"cpu": 11}
                await aio.Event().wait()
            finally:
                opened.pop()

        feed = telemetry.Feed(data)
        await feed.watch("a", True)
        await feed.watch("b", True)
        await aio.sleep(0.02)
        self.assertEqual(opened, [1])
        await feed.watch("a", False)
        self.assertEqual(feed.latest["cpu"], 11)
        await feed.watch("b", False)
        self.assertFalse(opened or feed.task or feed.latest)

    async def test_helper_eof_and_reload(self):
        env = dict(
            os.environ,
            HOME=str(self.path),
            XDG_RUNTIME_DIR=str(self.path),
            OMARCHY_PATH=str(self.path),
            HYPRLAND_INSTANCE_SIGNATURE="",
        )
        for _ in range(2):
            proc = await aio.create_subprocess_exec(
                sys.executable,
                "-I",
                ROOT / "helper",
                stdin=aio.subprocess.PIPE,
                stdout=aio.subprocess.PIPE,
                env=env,
            )
            async with aio.timeout(10):
                state = json.loads(await proc.stdout.readline())
                self.assertFalse(state["demo"] or state["address"])
                await aio.sleep(0.25)
                self.assertIsNone(proc.returncode)
                proc.stdin.write(b'{"op":"beat"}\n')
                await proc.stdin.drain()
                proc.stdin.close()
                await proc.wait()
                self.assertEqual(proc.returncode, 0)
                self.assertFalse((self.path / "tcballard.deck/host.sock").exists())


class Protocol(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        aio.get_running_loop().set_debug(False)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.d, self.folder = await setup(Path(temp.name))
        self.r = self.d.share
        self.addAsyncCleanup(self.r.pause)
        self.url = "https://" + self.r.address
        self.ssl = ssl.create_default_context(cafile=str(self.folder / "host.pem"))
        self.client = ClientSession(
            connector=TCPConnector(ssl=self.ssl), cookie_jar=CookieJar(unsafe=True)
        )
        self.addAsyncCleanup(self.client.close)

    async def pair(self, code, origin=None):
        return await self.client.post(
            self.url + "/pair",
            json=dict(name="Desk", code=code),
            headers={"Origin": origin or self.url, "X-Deck": "1"},
        )

    async def connect(self):
        return await self.client.ws_connect(self.url + "/live", origin=self.url)

    async def authorized(self):
        response = await self.pair(self.r.pair())
        self.assertEqual(response.status, 200)
        tag = (await response.json())["id"]
        await self.r.permit(tag, ["theme", "audio"])
        ws = await self.connect()
        self.addAsyncCleanup(ws.close)
        return ws, tag

    async def event(self, ws, key):
        async with aio.timeout(4):
            while True:
                data = await ws.receive_json()
                if key in data:
                    return data

    async def tap(self, ws, key, ticket=None, rid=None):
        msg = dict(
            id=key,
            request=rid or secrets.token_hex(16),
            ticket=ticket or (await self.event(ws, "ticket"))["ticket"],
        )
        await ws.send_json(msg)
        return await self.event(ws, "done")

    async def test_monitor_grant_and_lock(self):
        response = await self.pair(self.r.pair())
        tag = (await response.json())["id"]
        await self.r.permit(tag, ["btop"])
        ws = await self.connect()
        self.addAsyncCleanup(ws.close)
        await ws.send_str('{"monitor":true}')
        async with aio.timeout(4):
            while True:
                state = (await self.event(ws, "state"))["state"]
                if state["monitor"]:
                    break
        self.assertTrue(state["monitorOnly"])
        self.assertTrue(self.r.feed.task)
        self.assertTrue((await self.tap(ws, "mute"))["error"])
        self.assertFalse(self.d.desktop.calls)
        self.d.desktop.locked = True
        task = aio.create_task(self.r.monitor())
        try:
            async with aio.timeout(4):
                while self.r.runner or self.r.feed.task:
                    await aio.sleep(0.05)
            self.assertFalse(self.r.feed.latest or self.r.feed.listeners)
        finally:
            task.cancel()
            await aio.gather(task, return_exceptions=True)

    async def test_monitor_denied(self):
        ws, _ = await self.authorized()
        await ws.send_str('{"monitor":true}')
        self.assertIn("not permitted", (await self.event(ws, "error"))["error"])
        self.assertFalse(self.r.feed.task)
        self.assertNotIn("monitor", (await self.event(ws, "state"))["state"])
        await ws.send_str('{"monitor":true,"command":"x"}')
        self.assertIn("Malformed", (await self.event(ws, "error"))["error"])

    async def test_bind_and_tls(self):
        self.assertFalse(any(private(s) for s in ("0.0.0.0", "127.0.0.1", "8.8.8.8", "::")))
        self.assertTrue(private("192.168.1.5"))
        with self.assertRaises(ClientConnectorCertificateError) as error:
            async with ClientSession() as c:
                await c.get(self.url)
        self.assertIn("certificate", str(error.exception).lower())
        self.assertEqual(
            (await self.client.get(self.url + "/key.pem", headers={"Origin": self.url})).status, 404
        )
        self.assertEqual(
            (await self.client.get(self.url + "/", headers={"Host": "fake"})).status, 403
        )
        self.assertEqual((await self.client.post(self.url + "/pair", json={})).status, 403)

    async def test_code_denial_reuse_rate_and_expiry(self):
        code = self.r.pair()
        self.assertEqual((await self.pair("invalid")).status, 403)
        self.r.until = 0
        self.assertEqual((await self.pair(code)).status, 403)
        code = self.r.pair()
        self.assertEqual((await self.pair(code, "https://example.org")).status, 403)
        res = await self.pair(code)
        self.assertEqual(res.status, 200)
        cookie = res.headers["Set-Cookie"]
        for attr in ("Secure", "HttpOnly", "SameSite=Strict"):
            self.assertIn(attr, cookie)
        self.assertEqual((await self.pair(code)).status, 403)
        tag = (await res.json())["id"]
        ws = await self.connect()
        self.assertIn("pending", await ws.receive_json())
        await self.r.permit(tag, [])
        self.assertEqual((await ws.receive()).type, WSMsgType.CLOSE)
        for _ in range(5):
            last = await self.pair(code)
        self.assertEqual(last.status, 429)

    async def test_denied_malformed_replay_and_revoke(self):
        ws, tag = await self.authorized()
        for raw in ("not-json", '{"id":"mute","id":"up"}', '{"id":1}', '{"path":"x"}'):
            await ws.send_str(raw)
            self.assertIn("Malformed", (await self.event(ws, "error"))["error"])
        for key in ("ws.2", "theme.unlisted", "play", "sh -c", "../../"):
            self.assertTrue((await self.tap(ws, key))["error"])
        rid = secrets.token_hex(16)
        ticket = (await self.event(ws, "ticket"))["ticket"]
        self.assertFalse((await self.tap(ws, "mute", ticket, rid))["error"])
        self.assertTrue((await self.tap(ws, "mute", ticket))["error"])
        self.assertTrue((await self.tap(ws, "mute", rid=rid))["error"])
        self.assertEqual(len(self.d.desktop.calls), 1)
        await self.r.permit(tag, [])
        self.assertFalse(self.r.peers or self.r.sessions)
        new = await self.connect()
        self.assertEqual((await new.receive()).type, WSMsgType.CLOSE)

    async def test_stale_lease_disconnect_lock_and_listener(self):
        ws, _ = await self.authorized()
        ticket = (await ws.receive_json())["ticket"]
        await aio.sleep(2.5)
        self.assertTrue((await self.tap(ws, "mute", ticket))["error"])
        await ws.close()
        new = await self.connect()
        self.assertTrue((await self.tap(new, "mute", ticket))["error"])
        self.d.desktop.locked = True
        self.assertTrue((await self.tap(new, "mute"))["error"])
        self.assertFalse(self.d.desktop.calls)
        addr = self.r.address
        task = aio.create_task(self.r.monitor())
        try:
            await aio.sleep(0.8)
            self.assertFalse(self.r.sessions or self.r.runner)
            with self.assertRaises(OSError):
                await aio.open_connection(*addr.split(":"))
        finally:
            task.cancel()
            await aio.gather(task, return_exceptions=True)
            await new.close()

    async def test_invalid_origin_and_explicit_pause(self):
        ws, _ = await self.authorized()
        with self.assertRaises(Exception) as error:
            await self.client.ws_connect(self.url + "/live", origin="https://example.org")
        self.assertEqual(error.exception.status, 403)
        await self.r.pause()
        self.assertFalse(self.r.sessions or self.r.peers or self.r.runner)
        async with aio.timeout(2):
            while (await ws.receive()).type == WSMsgType.TEXT:
                pass
        self.assertTrue(ws.closed)
        with self.assertRaises(ValueError):
            self.r.pair()

    async def test_revoke_during_probe(self):
        ws, tag = await self.authorized()
        state = await self.event(ws, "ticket")
        started, proceed = aio.Event(), aio.Event()

        async def slow_probe():
            started.set()
            await proceed.wait()
            return True

        self.d.desktop.unlocked = slow_probe
        await ws.send_json(dict(id="mute", request=secrets.token_hex(16), ticket=state["ticket"]))
        await aio.wait_for(started.wait(), 2)
        await self.r.permit(tag, [])
        proceed.set()
        await aio.sleep(0.1)
        self.assertFalse(self.d.desktop.calls)

    async def test_expired_grant_and_reloaded_host(self):
        ws, tag = await self.authorized()
        next(iter(self.r.sessions.values()))["end"] = clock() - 1
        denied = await self.connect()
        self.assertEqual((await denied.receive()).type, WSMsgType.CLOSE)
        port = int(self.r.address.split(":")[1])
        await self.r.pause()
        await self.r.start("127.0.0.1", self.folder, port)
        denied = await self.connect()
        self.assertEqual((await denied.receive()).type, WSMsgType.CLOSE)
        self.assertFalse(self.r.sessions)


if __name__ == "__main__":
    unittest.main()
