"""HTTPS only. Keep session tokens and authorisation records inside the helper."""

import asyncio as aio
import hashlib
import ipaddress
import json
import re
import secrets
import ssl
from collections import deque

from aiohttp import WSMsgType, web
from core import GROUPS, ROOT, clock
from telemetry import Feed

COOKIE = "__Host-deck"
ASSETS = {
    "/": "index.html",
    "/deck.js": "deck.js",
    "/deck.css": "deck.css",
    "/scenes.webp": "scenes.webp",
}
PRIVATE = [
    ipaddress.ip_network(s)
    for s in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10")
]


def private(ip):
    return any(ipaddress.ip_address(ip) in net for net in PRIVATE)


def tls_context(folder):
    key = folder / "key.pem"
    if key.stat().st_mode & 0o077 or key.is_symlink():
        raise ValueError("Private key permissions")
    cert = folder / "host.pem"
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(cert, key)
    # Verify address and validity with the configured leaf as the trust anchor.
    return ctx


def unique(pairs):
    result = dict(pairs)
    if len(pairs) != len(result):
        raise ValueError
    return result


def parse(raw, keys):
    data = json.loads(raw, object_pairs_hook=unique)
    if (
        type(data) is not dict
        or set(data) != set(keys)
        or any(type(s) is not str or len(s) > 80 for s in data.values())
    ):
        raise ValueError
    return data


class Remote:
    def __init__(self, deck):
        self.deck = deck
        self.address = ""
        self.fingerprint = ""
        self.sessions = {}
        self.peers = {}
        self.attempts = deque()
        self.code = ""
        self.until = 0
        self.runner = None
        self.generation = 0
        self.epoch = 0
        self.snapshot = None
        self.probe = 0
        self.jobs = set()
        self.starting = aio.Lock()
        self.feed = Feed()

    async def start(self, ip, folder, port=8743):
        if self.starting.locked():
            raise ValueError("Sharing is starting")
        async with self.starting:
            await self._start(ip, folder, port)

    async def _start(self, ip, folder, port):
        if not private(ip) and not (self.deck.desktop.demo and ip == "127.0.0.1"):
            raise ValueError("Use a private IPv4 address")
        generation = self.generation
        if self.runner or not await self.deck.desktop.unlocked():
            raise ValueError("Already sharing or lock status unavailable")
        ctx = tls_context(folder)
        app = web.Application(client_max_size=1024)
        app.router.add_route("*", "/{path:.*}", self.route)
        run = web.AppRunner(
            app,
            access_log=None,
            shutdown_timeout=0.4,
            keepalive_timeout=4,
            handler_cancellation=True,
            auto_decompress=False,
        )
        await run.setup()
        try:
            await web.TCPSite(run, ip, port, ssl_context=ctx).start()
            self.address = str(run.addresses[0][0]) + ":" + str(run.addresses[0][1])
            # Check the actual TLS endpoint before allowing a pairing.
            verify = ssl.create_default_context(cafile=str(folder / "host.pem"))
            verify.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
            async with aio.timeout(2):
                _, writer = await aio.open_connection(ip, run.addresses[0][1], ssl=verify)
                der = writer.get_extra_info("ssl_object").getpeercert(binary_form=True)
                writer.close()
                await writer.wait_closed()
        except BaseException:
            self.address = ""
            await run.cleanup()
            raise
        if generation != self.generation:
            self.address = ""
            await run.cleanup()
            raise ValueError("Sharing cancelled")
        self.probe = clock()
        self.fingerprint = hashlib.sha256(der).hexdigest().upper()
        self.runner = run
        self.generation += 1
        self.deck.notify()

    async def pause(self):
        self.generation += 1
        self.code = self.address = self.fingerprint = ""
        self.sessions.clear()
        await self.feed.watch(None, False)
        peers, self.peers = self.peers, {}
        run, self.runner = self.runner, None
        self.deck.notify()
        if run:
            for site in list(run.sites):
                await site.stop()
            await aio.gather(
                *(ws.close(code=4003) for ws in peers.values()), return_exceptions=True
            )
            await run.cleanup()

    def devices(self):
        return [
            dict(
                id=s["id"],
                name=s["name"],
                grants=s["grants"],
                online=t in self.peers,
                minutes=max(0, int((s["end"] - clock() + 59) // 60)),
            )
            for t, s in sorted(self.sessions.items(), key=lambda item: bool(item[1]["grants"]))
        ]

    def pair(self):
        if not self.runner or len(self.sessions) >= 8:
            raise ValueError("Start sharing first or revoke a device")
        self.code = f"{secrets.randbelow(100000000):08d}"
        self.until = clock() + 90
        return self.code

    async def permit(self, ident, grants):
        for token, s in list(self.sessions.items()):
            if ident != s["id"] or clock() >= s["end"]:
                continue
            if not grants:
                await self.drop(token)
            elif s["grants"] or type(grants) is not list or any(g not in GROUPS for g in grants):
                raise ValueError("Invalid grant")
            else:
                s.update(grants=grants, end=clock() + 8 * 3600)
                self.deck.wake.set()
            self.deck.notify()
            return
        raise ValueError("Request expired")

    async def drop(self, token):
        self.sessions.pop(token, None)
        ws = self.peers.pop(token, None)
        if ws:
            await self.feed.watch(ws, False)
            await ws.close(code=4003)
        self.deck.notify()

    async def monitor(self):
        then = clock()
        while True:
            if self.runner:
                if clock() - then > 3 or not await self.deck.desktop.unlocked():
                    await self.pause()
                self.probe = clock()
                if clock() >= self.until:
                    self.code = ""
                for token, s in list(self.sessions.items()):
                    if clock() >= s["end"]:
                        await self.drop(token)
                self.deck.notify()
            then = clock()
            await aio.sleep(0.75)

    async def route(self, req):
        if (
            not self.runner
            or not req.secure
            or req.host != self.address
            or req.query_string
            or len(req.headers.getall("Host", [])) != 1
        ):
            raise web.HTTPForbidden()
        headers = {
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Content-Security-Policy": "default-src 'none'; script-src 'self'; "
            "style-src 'self'; img-src 'self'; connect-src 'self' wss://"
            + self.address
            + "; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
        }
        if req.path in ASSETS and req.method == "GET":
            return web.Response(
                body=(ROOT / "web" / ASSETS[req.path]).read_bytes(),
                content_type={
                    "/": "text/html",
                    "/deck.js": "text/javascript",
                    "/deck.css": "text/css",
                    "/scenes.webp": "image/webp",
                }[req.path],
                headers=headers,
            )
        if req.headers.getall("Origin", []) != ["https://" + self.address]:
            raise web.HTTPForbidden()
        if req.path == "/pair" and req.method == "POST":
            if (
                req.headers.get("Content-Encoding")
                or req.content_type != "application/json"
                or req.headers.get("X-Deck") != "1"
            ):
                raise web.HTTPForbidden()
            while self.attempts and clock() - self.attempts[0] > 60:
                self.attempts.popleft()
            if len(self.attempts) >= 8:
                raise web.HTTPTooManyRequests()
            self.attempts.append(clock())
            try:
                async with aio.timeout(2):
                    data = parse(await req.read(), ["code", "name"])
                if not re.fullmatch(r"[\w .-]{1,24}", data["name"]) or not data["name"].strip():
                    raise ValueError
            except (ValueError, RecursionError, TimeoutError):
                raise web.HTTPBadRequest()
            if (
                not self.runner
                or not self.code
                or clock() >= self.until
                or not re.fullmatch(r"[0-9]{8}", data["code"])
                or not secrets.compare_digest(data["code"], self.code)
            ):
                raise web.HTTPForbidden()
            self.code = ""
            token = secrets.token_urlsafe(32)
            tag = secrets.token_hex(4)
            self.sessions[token] = dict(
                id=tag,
                name=data["name"],
                grants=[],
                end=clock() + 90,
                history=deque(maxlen=256),
            )
            self.deck.notify()
            res = web.json_response({"id": tag}, headers=headers)
            res.set_cookie(COOKIE, token, secure=True, httponly=True, samesite="Strict", path="/")
            return res
        if req.path != "/live" or req.method != "GET":
            raise web.HTTPNotFound()
        token = req.cookies.get(COOKIE)
        s = self.sessions.get(token)
        ws = web.WebSocketResponse(max_msg_size=1024, compress=False, timeout=0.5)
        await ws.prepare(req)
        if not s or self.sessions.get(token) is not s or s["end"] <= clock():
            await ws.close(code=4003)
            return ws
        old = self.peers.get(token)
        self.peers[token] = ws
        if old:
            await old.close(code=4001)
        self.deck.wake.set()
        self.deck.notify()
        try:
            await self.channel(req, ws, token, s)
        finally:
            if self.peers.get(token) is ws:
                self.peers.pop(token, None)
                self.deck.notify()
        return ws

    def version(self):
        d = self.deck
        snap = (
            repr(d.layout),
            repr(
                sorted(
                    (k, v)
                    for k, v in d.desktop.values.items()
                    if k not in ("transport", "plugins", "apps", "lock", "capture")
                )
            ),
            d.desktop.previous,
            repr(d.desktop.themes),
        )
        if snap != self.snapshot:
            self.epoch += 1
            self.snapshot = snap
        return self.epoch

    async def channel(self, req, ws, token, s):
        tickets = {}
        last = 0
        view = None
        count = deque()

        def alive():
            return (
                self.peers.get(token) is ws
                and not ws.closed
                and req.transport is not None
                and not req.transport.is_closing()
                and clock() < s["end"]
            )

        async def send(data):
            async with aio.timeout(1):
                await ws.send_json(data)

        async def update():
            nonlocal last, view
            while alive():
                if not s["grants"]:
                    await send(dict(pending=s["id"]))
                else:
                    state = self.deck.state(s["grants"])
                    if "btop" in s["grants"]:
                        state["monitorOnly"] = s["grants"] == ["btop"]
                        state["monitor"] = self.feed.latest if ws in self.feed.listeners else {}
                    if state != view or clock() - last >= 1:
                        last = clock()
                        view = state
                        ticket = secrets.token_urlsafe(16)
                        tickets[ticket] = (last + 2.4, self.version())
                        while len(tickets) > 4:
                            tickets.pop(next(iter(tickets)))
                        await send(dict(state=state, ticket=ticket))
                await aio.sleep(0.12 if s["grants"] else 0.45)

        async def perform(key, until, version, rid):
            def allowed():
                return (
                    alive()
                    and clock() - self.probe < 3
                    and clock() < until
                    and version == self.version()
                    and self.deck.permitted(key, s["grants"])
                )

            if not allowed():
                return "Expired or not permitted"
            if not await self.deck.desktop.unlocked():
                return "Session locked"
            if not allowed():
                return "Expired or not permitted"
            await send(dict(ack=rid))
            return await self.deck.action(key, allowed)

        task = aio.create_task(update())
        task.add_done_callback(lambda _: None if ws.closed else aio.create_task(ws.close()))
        try:
            async for msg in ws:
                if msg.type != WSMsgType.TEXT or not alive():
                    break
                while count and clock() - count[0] > 5:
                    count.popleft()
                if len(count) >= 16:
                    break
                count.append(clock())
                # Read subscriptions accept two literal messages and no arguments.
                if msg.data in ('{"monitor":true}', '{"monitor":false}'):
                    on = msg.data == '{"monitor":true}'
                    if (
                        "btop" not in s["grants"]
                        or not alive()
                        or self.sessions.get(token) is not s
                    ):
                        await send(dict(error="Monitor not permitted"))
                    elif not on or (
                        await self.deck.desktop.unlocked()
                        and alive()
                        and self.sessions.get(token) is s
                    ):
                        await self.feed.watch(ws, on)
                    else:
                        break
                    continue
                try:
                    data = parse(msg.data, ["id", "ticket", "request"])
                    rid = data["request"]
                    if not re.fullmatch("[a-f0-9]{32}", rid):
                        raise ValueError
                except (ValueError, RecursionError):
                    await send(dict(error="Malformed request"))
                    continue
                ticket = tickets.pop(data["ticket"], None)
                if not ticket or rid in s["history"] or not s["grants"]:
                    await send(dict(error="Repeated or expired tap", done=rid))
                    continue
                tickets.clear()
                last = 0
                s["history"].append(rid)
                # A second frame must never sit behind the first operation.
                if self.deck.guard.locked() or self.jobs:
                    await send(dict(error="Busy • try again", done=rid))
                    continue

                async def reply(key, lease, ident):
                    try:
                        error = await perform(key, *lease, ident)
                        if alive():
                            await send(dict(done=ident, error=error))
                    except (OSError, TimeoutError):
                        pass

                job = aio.create_task(reply(data["id"], ticket, rid))
                self.jobs.add(job)
                job.add_done_callback(self.jobs.discard)
        finally:
            task.cancel()
            await self.feed.watch(ws, False)
            await aio.gather(task, return_exceptions=True)
        await ws.close()
