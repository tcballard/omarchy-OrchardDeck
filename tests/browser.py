"""Two isolated browser contexts, trusted ephemeral leaf, no certificate exceptions."""

import asyncio as aio
import os
import shutil
import sys
import tempfile
from pathlib import Path

from fixture import ROOT, setup, wifi
from playwright.async_api import async_playwright, expect


async def browser_test(tmp, demo=False):
    deck, folder = await setup(tmp)
    r = deck.share
    if "--native-btop" in sys.argv:
        import telemetry

        telemetry.BTOP = os.path.abspath(sys.argv[sys.argv.index("--native-btop") + 1])
        r.feed.source = telemetry.samples
        deck.host = "Linux test host"
    profile = tmp / "tablet"
    pem = wifi.read_cert(folder / "host.pem")
    await aio.to_thread(wifi.verify, "127.0.0.1", "127.0.0.1", pem, int(r.address.split(":")[1]))
    wifi.setup_profile(profile, pem)
    print("Verified TLS on loopback and imported the public certificate into the Deck browser home")
    jobs = [aio.create_task(f()) for f in (r.monitor, deck.watch)]
    out = ROOT / "test-results"
    out.mkdir(exist_ok=True)
    errors = []
    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=not demo,
            executable_path=os.getenv("CHROMIUM") or shutil.which("chromium"),
            env=wifi.browser_env(profile),
        )
        print("Chromium", browser.version, flush=True)
        try:

            async def pair(name, w, h, grants):
                ctx = await browser.new_context(viewport={"width": w, "height": h}, has_touch=True)
                page = await ctx.new_page()
                page.set_default_timeout(5500)
                page.on("pageerror", lambda e: errors.append(str(e)))
                await page.goto("https://" + r.address)
                await page.fill("#name", name)
                for digit in r.pair():
                    await page.get_by_role("button", name=digit, exact=True).tap()
                await page.locator("#pair form button[type=submit]").tap()
                await expect(page.locator("#status")).to_have_text("Waiting")
                ident = next(x["id"] for x in r.devices() if x["name"] == name)
                await expect(page.locator("#matchID")).to_have_text(ident)
                await r.permit(ident, grants)
                await expect(page.locator("#status")).to_have_text("Connected")
                return page, ident

            tab, _tag = await pair(
                "Tablet",
                1024,
                768,
                [
                    "theme",
                    "workspace",
                    "audio",
                    "media",
                    "window",
                    "focus",
                    "apps",
                    "plugins",
                    "btop",
                    "lock",
                    "capture",
                    "reel",
                ],
            )
            phone, second = await pair("Phone", 390, 844, ["theme", "workspace", "media"])
            print("Two paired TLS clients", flush=True)

            async def layout(page, n):
                await aio.sleep(0.28)
                boxes = await page.locator("#grid button").evaluate_all("""els=>els.map(e=>{
                    const r=e.getBoundingClientRect();return [r.x,r.width,r.height,r.right,r.bottom,
                    e.scrollWidth<=e.clientWidth && e.scrollHeight<=e.clientHeight]})""")
                assert len({x[0] for x in boxes}) == n, boxes
                assert all(
                    w >= 48
                    and h >= 48
                    and right <= page.viewport_size["width"]
                    and bottom <= page.viewport_size["height"]
                    and fits
                    for _, w, h, right, bottom, fits in boxes
                ), boxes
                assert await page.evaluate("document.body.scrollWidth<=innerWidth")
                print(
                    n,
                    "columns, min target",
                    int(min(b[1] for b in boxes)),
                    int(min(b[2] for b in boxes)),
                )

            async def ready(page, idx=0):
                await expect(page.locator("#tile" + str(idx))).to_have_attribute(
                    "aria-disabled", "false"
                )
                await aio.sleep(0.26)

            async def active(page, idx, yes=True):
                await expect(page.locator("#tile" + str(idx))).to_have_attribute(
                    "aria-pressed", str(yes).lower()
                )

            await layout(tab, 5)
            await layout(phone, 2)
            await expect(phone.locator("#tile5")).to_be_disabled()
            await tab.locator("#btop").tap()
            await expect(tab.locator("#monitorBlocks")).to_be_visible()
            if "--native-btop" in sys.argv:
                await expect(tab.locator("#source")).to_have_text("btop ++", timeout=9000)
                if demo:
                    print(
                        "LIVE Linux telemetry. All desktop controls simulated. Press Return to exit."
                    )
                    await aio.to_thread(input)
                    return
                await aio.sleep(63 if "--history" in sys.argv else 5)
                assert r.feed.latest["native"] and r.feed.latest["cores"]
                await tab.screenshot(path=out / "Deck-Native.png")
                print("PASS live btop", len(r.feed.latest["cores"]), "cores", flush=True)
                await tab.locator("#desktop").tap()
                async with aio.timeout(4):
                    while r.feed.task:
                        await aio.sleep(0.1)
                assert not errors, errors
                return
            await tab.screenshot(path=out / "Deck-Btop.png")
            readonly, ro_id = await pair("Read only", 1024, 768, ["btop"])
            await expect(readonly.locator("#monitorBlocks")).to_be_visible()
            assert len(r.feed.listeners) == 2
            await r.permit(ro_id, [])
            await expect(readonly.locator("#status")).to_have_text("Unpaired")
            assert len(r.feed.listeners) == 1
            await readonly.context.close()
            await tab.locator("#sortRam").tap()
            await expect(tab.locator("#sortRam")).to_have_attribute("aria-pressed", "true")
            await phone.locator("#btop").tap()
            await expect(phone.locator("#sampleStatus")).to_contain_text("permission")
            await expect(phone.locator("#monitorBlocks")).not_to_be_visible()
            await phone.locator("#quick").tap()
            await tab.set_viewport_size({"width": 390, "height": 844})
            await tab.screenshot(path=out / "Deck-Btop-Phone.png")
            await tab.set_viewport_size({"width": 1024, "height": 768})
            await tab.locator("#desktop").tap()
            await aio.sleep(0.4)
            assert not r.feed.listeners and not r.feed.task
            if "--record" in sys.argv:
                from record import record

                await record(tab, deck, out)
                return
            if demo:
                print(
                    "SIMULATED HOST • Two paired windows. Tablet has audio access, phone does not."
                )
                print(
                    "Use either window. In this terminal press Return to change the desktop theme, q to exit."
                )
                while (await aio.to_thread(input)).strip() != "q":
                    live = deck.desktop.live
                    live["theme"] = "tokyo-night" if live["theme"] != "tokyo-night" else "gruvbox"
                    print("External theme:", live["theme"])
                return
            await tab.locator("#quick").tap()
            await tab.locator("#tile0").tap()
            await active(tab, 0)
            await active(phone, 0)
            await ready(tab)
            await tab.screenshot(path=out / "Deck-Six.png")
            await phone.screenshot(path=out / "Deck-Phone.png")
            await layout(tab, 3)
            await tab.locator("#tile0").tap()
            await active(phone, 0, False)
            assert deck.desktop.live["theme"] == "gruvbox"
            deck.desktop.live["theme"] = "tokyo-night"
            await active(tab, 0)
            await active(phone, 0)
            await tab.locator("#desktop").tap()
            await ready(tab, 4)
            await tab.locator("#tile4").tap()
            await aio.sleep(0.5)
            assert deck.desktop.calls[-1] == ("simulated-picker",)
            deck.desktop.live["theme"] = "catppuccin"
            await expect(tab.locator("#tile4 .detail")).to_have_text("Catppuccin")
            await active(phone, 0, False)
            await ready(phone, 1)
            await phone.locator("#tile1").tap()
            await active(phone, 0)
            await ready(phone, 3)
            await phone.locator("#tile3").focus()
            await phone.keyboard.press("Tab")
            assert await phone.locator("#tile4").evaluate("e=>e.matches(':focus-visible')")
            await phone.keyboard.press("Shift+Tab")
            await phone.keyboard.press("Enter")
            await active(tab, 3)
            await expect(tab.locator("#tile4 .detail")).to_have_text("Tokyo Night")
            await expect(tab.locator("#notice")).to_be_hidden()
            for key, icon in (("9", "crop-free"), ("10", "reel"), ("agents", "robot-excited")):
                await expect(tab.locator(f"#tile{key} [data-icon='{icon}']")).to_be_visible()
            await tab.screenshot(path=out / "Deck-Tablet.png")
            await tab.locator("#tileagents").tap()
            await expect(tab.locator("#providers")).to_contain_text("Codex")
            await expect(tab.locator("#inventory [data-icon]")).to_have_count(3)
            await tab.screenshot(path=out / "Deck-Plugins.png")
            deck.desktop.live["plugins"]["agents"][0]["used"] = 71
            await expect(tab.locator("#providers")).to_contain_text("71%")
            await phone.locator("#plugins").tap()
            await expect(phone.locator("#providers")).to_contain_text("permission")
            assert "Codex" not in await phone.inner_text("body")
            await phone.locator("#quick").tap()
            await tab.locator("#desktop").tap()
            await expect(tab.locator("#tileagents")).to_contain_text("71%")
            await tab.locator("#tilewatch").tap()
            await tab.locator("#start").tap()
            await expect(tab.locator("#elapsed")).not_to_have_text("00:00")
            await tab.locator("#zero").tap()
            await tab.locator("#closeWatch").tap()
            before = len(deck.desktop.calls)
            await tab.locator("#edit").tap()
            await tab.locator("#tilewatch").tap()
            await tab.get_by_role("button", name="Add btop").tap()
            await tab.locator("#done").tap()
            await expect(tab.locator("#tilebtop")).to_contain_text("RAM")
            await tab.locator("#tilebtop").tap()
            await expect(tab.locator("#monitorBlocks")).to_be_visible()
            await tab.locator("#edit").tap()
            await tab.locator("#defaults").tap()
            await tab.locator("#tilewatch").tap()
            await tab.locator("#remove").tap()
            await tab.locator("#tileagents").tap()
            await tab.screenshot(path=out / "Deck-Edit.png")
            await tab.get_by_role("button", name="3 × 1").tap()
            await expect(tab.locator("#tileagents").locator("..")).to_have_attribute(
                "data-width", "3"
            )
            await tab.locator("#undo").tap()
            await tab.locator("#tileblank12").tap()
            await tab.locator("#search").fill("system")
            await tab.get_by_role("button", name="Add System").tap()
            await tab.locator("#done").tap()
            await tab.reload()
            await expect(tab.locator("#tilesystem")).to_be_visible()
            await tab.locator("#edit").tap()
            await tab.locator("#tile3").tap()
            await tab.get_by_role("button", name="Move Terminal").tap()
            await expect(tab.locator("#tile2")).to_have_attribute("data-pos", "1")
            await tab.locator("#defaults").tap()
            await tab.locator("#done").tap()
            await expect(tab.locator("#tilewatch")).to_be_visible()
            assert len(deck.desktop.calls) == before
            await expect(tab.locator("#tile9 .label")).to_have_text("Postcard")
            await expect(tab.locator("#tile10 .label")).to_have_text("Reel")
            await ready(tab, 10)
            await tab.locator("#tile10").tap()
            await tab.locator("#no").tap()
            assert len(deck.desktop.calls) == before
            await tab.locator("#tile10").tap()
            await expect(tab.locator("#question")).to_contain_text("Record with Reel")
            await tab.locator("#yes").tap()
            await active(tab, 10)
            await expect(tab.locator("#tile10 .take-clock.running")).to_be_visible()
            deck.desktop.live["reel"] = ("paused", 42, 79)
            await deck.desktop.refresh("reel")
            deck.notify()
            await expect(tab.locator("#tile10 .take-clock")).to_have_text("1:19")
            await expect(tab.locator("#tile10 .take-clock.running")).to_have_count(0)
            await ready(tab, 10)
            await tab.locator("#tile10").tap()
            await expect(tab.locator("#question")).to_contain_text("Stop Reel")
            deck.desktop.live["reel"] = ("recording", 43)
            await deck.desktop.refresh("reel")
            deck.notify()
            await expect(tab.locator("#tile10")).to_have_attribute(
                "data-revision", str(deck.desktop.reel_revision)
            )
            await tab.locator("#yes").tap()
            await aio.sleep(0.35)
            assert ("simulated-reel.stop",) not in deck.desktop.calls
            await ready(tab, 10)
            await tab.locator("#tile10").tap()
            await tab.locator("#yes").tap()
            await active(tab, 10, False)
            await expect(tab.locator("#tile10 [data-icon=reel]")).to_be_visible()
            assert deck.desktop.calls[-2:] == [("simulated-reel.start",), ("simulated-reel.stop",)]
            assert not deck.edit(10, "float", "Float")
            await expect(tab.locator("#tile10")).to_have_attribute("data-key", "float")
            for i in [10, 11, 12]:
                await ready(tab, i)
                await tab.locator("#tile" + str(i)).tap()
                await active(tab, i)
            assert not deck.edit(10, "reel", "")
            await ready(tab, 9)
            await tab.locator("#tile9").tap()
            await tab.locator("#no").tap()
            assert ("simulated-capture",) not in deck.desktop.calls
            await tab.locator("#tile9").tap()
            await tab.locator("#yes").tap()
            await aio.sleep(0.5)
            assert ("simulated-capture",) in deck.desktop.calls
            await ready(tab, 15)
            await tab.locator("#tile15").tap()
            await aio.sleep(0.5)
            assert ("simulated-launcher",) in deck.desktop.calls
            await phone.set_viewport_size({"width": 844, "height": 390})
            await layout(phone, 3)
            await phone.set_viewport_size({"width": 390, "height": 844})
            await phone.locator("#desktop").tap()
            await layout(phone, 3)
            for idx in (9, 10):
                await expect(phone.locator(f"#tile{idx}")).to_be_disabled()
            await phone.screenshot(path=out / "Deck-Phone15.png")
            await phone.locator("#quick").tap()
            await layout(phone, 2)
            await phone.locator("#settings").tap()
            await phone.locator("#switch").tap()
            await expect(phone.locator("#load")).to_be_visible()
            await phone.locator("#quick").tap()
            await tab.locator("#quick").tap()
            await ready(tab, 5)
            await tab.locator("#tile5").tap()
            await active(tab, 5)
            await ready(tab, 4)
            await expect(tab.get_by_role("button", name="Pause media")).to_have_count(1)
            await tab.locator("#toggle").click()
            await expect(phone.locator("#playstate")).to_have_text("Paused")
            await tab.locator("#settings").tap()
            await tab.locator("#switch").tap()
            await ready(tab, 14)
            await tab.locator("#tile14").tap()
            await expect(tab.locator("#volume")).to_have_text("50%")
            await tab.locator("#tileback").tap()
            await tab.locator("#desktop").tap()
            assert not deck.edit(8, "ws.7", "Writing", "lilac")
            await expect(tab.locator("#tile8 .label")).to_have_text("7 Writing")
            await expect(tab.locator("#tile8")).to_have_attribute("data-tone", "lilac")
            await ready(tab, 8)
            await tab.locator("#tile8").tap()
            await active(tab, 8)
            await ready(tab, 8)
            await tab.locator("#level-master").press("ArrowUp")
            await expect(tab.locator("#level-master")).to_have_value("51")
            await ready(tab, 8)
            await tab.locator("#forward").tap()
            await expect(tab.locator("#timing")).to_have_text("1:48 / 4:01")
            await ready(tab, 8)
            level = await tab.locator("#level-master").bounding_box()
            x, y = level["x"] + level["width"] * 0.5, level["y"] + level["height"] * 0.5
            before = len(deck.desktop.calls)
            await tab.mouse.move(x, y)
            await tab.mouse.down()
            await tab.mouse.move(x + 75, y, steps=8)
            assert deck.desktop.live["audio"][0] == 51
            await tab.mouse.up()
            await aio.sleep(0.6)
            assert deck.desktop.live["audio"][0] > 70 and len(deck.desktop.calls) == before + 1
            await tab.locator("#level-display").press("ArrowDown")
            await expect(tab.locator("#level-display")).to_have_value("99")
            await expect(phone.locator("#level-master")).to_be_disabled()
            await tab.locator("#settings").tap()
            await expect(tab.locator("#prefs")).to_be_visible()
            await tab.locator("#level-player").press("ArrowLeft")
            await expect(tab.locator("#level-player")).to_have_value("71")
            await tab.locator("#dismiss").tap()
            await tab.locator("#quick").tap()
            await tab.mouse.move(x, y)
            await tab.mouse.down()
            await tab.mouse.move(x - 50, y, steps=4)
            await tab.context.set_offline(True)
            await expect(tab.locator("#status")).to_have_text("Offline")
            await expect(tab.locator("#tile0")).to_be_disabled()
            before = len(deck.desktop.calls)
            await tab.locator("#tile0").dispatch_event("click")
            await tab.context.set_offline(False)
            await expect(tab.locator("#status")).to_have_text("Connected")
            await tab.mouse.up()
            await aio.sleep(0.5)
            assert len(deck.desktop.calls) == before
            await r.permit(second, [])
            await expect(phone.locator("#status")).to_have_text("Unpaired")
            await expect(tab.locator("#status")).to_have_text("Connected")
            await tab.locator("#desktop").tap()
            await tab.locator("#tile16").tap()
            await tab.locator("#yes").tap()
            await expect(tab.locator("#status")).not_to_have_text("Connected")
            assert deck.desktop.locked and "Codex" not in await tab.inner_text("body")
            assert not errors, errors
            print(
                "PASS touch, keyboard, rotation, restore, external change, mute, offline, reconnect, revoke, lock"
            )
        finally:
            for t in jobs:
                t.cancel()
            await r.pause()
            await browser.close()
            await aio.gather(*jobs, return_exceptions=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        aio.run(browser_test(Path(folder), "--interactive" in sys.argv))
