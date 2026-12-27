"""Short silent walkthrough from actual browser frames with fixture data only."""

import asyncio as aio
import subprocess
from playwright.async_api import expect


async def record(tab, deck, out):
    # Start only once pairing has finished. Hold settled frames and pace taps
    # independently of test-machine latency. No browser chrome or credentials.
    frames = []

    async def take(count):
        assert await tab.locator("#controls").is_visible()
        assert await tab.locator("#status").inner_text() == "Connected"
        frame = await tab.screenshot(type="png")
        frames.append((frame, count))

    async def centre(selector):
        box = await tab.locator(selector).bounding_box()
        return box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5

    async def key(selector):
        await tab.mouse.move(*await centre(selector))
        await tab.mouse.down()
        await aio.sleep(0.13)
        await take(4)
        await tab.mouse.up()
        await aio.sleep(0.48)
        assert await tab.locator("#notice").is_hidden()
        await take(20)

    await take(16)
    await key("#tile3")
    await key("#tile12")
    await key("#tileagents")
    await take(16)
    await key("#desktop")
    await key("#edit")
    await key("#tilewatch")
    await key("#remove")
    await key("#tileagents")
    await key("#formats button:nth-child(3)")
    await key("#undo")
    await key("#undo")
    await key("#done")
    x, y = await centre("#level-master")
    await tab.mouse.move(x, y)
    await tab.mouse.down()
    for delta in range(0, 82, 6):
        await tab.mouse.move(x + delta, y)
        await take(2)
    await tab.mouse.up()
    await aio.sleep(1)
    assert deck.desktop.live["audio"][0] > 70
    await expect(tab.locator("#level-master")).to_have_value(str(deck.desktop.live["audio"][0]))
    await expect(tab.locator("#tile3")).to_have_attribute("aria-disabled", "false")
    await take(16)
    await key("#toggle")
    await expect(tab.locator("#playstate")).to_have_text("Paused")
    await key("#quick")
    await key("#tile0")
    await expect(tab.locator("#tile0")).to_have_attribute("aria-pressed", "true")
    await key("#desktop")
    await take(20)
    path = out / "Deck-Walkthrough.mp4"
    with subprocess.Popen(
        [
            "ffmpeg",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "image2pipe",
            "-framerate",
            "24",
            "-c:v",
            "png",
            "-i",
            "-",
            "-an",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-preset",
            "veryfast",
            "-crf",
            "16",
            "-movflags",
            "+faststart",
            str(path),
        ],
        stdin=subprocess.PIPE,
    ) as encoder:
        for frame, count in frames:
            for _ in range(count):
                encoder.stdin.write(frame)
        encoder.stdin.close()
        assert encoder.wait(timeout=40) == 0
    print("Saved", path)
