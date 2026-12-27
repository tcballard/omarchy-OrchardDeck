"""Exercise the two pairing UIs over real TLS, mapping only the network to loopback."""

import asyncio as aio
import json
import os
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch

os.environ.update(QT_QPA_PLATFORM="offscreen", QT_QUICK_BACKEND="software")
from fixture import ROOT, Deck, Fixture, Remote, wifi
import pairing
from PySide6.QtCore import Property, QObject, QPoint, Qt, QUrl, Signal, Slot
from PySide6.QtQuick import QQuickView
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton
from playwright.async_api import async_playwright, expect

IP = "127.0.0.1"
out = ROOT / "test-results"


async def until(test):
    async with aio.timeout(8):
        while not test():
            QApplication.processEvents()
            await aio.sleep(0.015)
        for _ in range(5):
            QApplication.processEvents()
            await aio.sleep(0.02)


async def exercise(tmp):
    out.mkdir(exist_ok=True)
    model = Deck(Fixture(), tmp / "tiles.json")
    await model.start()
    model.visible = True
    r = model.share = Remote(model)
    setup = pairing.Pairing(model, tmp)
    queue = aio.Queue()

    class Host(QObject):
        changed = Signal()

        @Property("QVariantMap", notify=changed)
        def state(self):
            return dict(model.local(), wifi=setup.panel())

        @Slot("QVariantMap")
        def send(self, msg):
            queue.put_nowait(msg)

    host = Host()
    model.notify = host.changed.emit
    window = QQuickView()
    window.setResizeMode(QQuickView.SizeRootObjectToView)
    window.resize(660, 504)
    window.setSource(QUrl.fromLocalFile(str(ROOT / "DeckView.qml")))
    window.rootObject().setProperty("service", host)
    window.show()

    async def tap(x, y, op):
        point = QPoint(x, y)
        if op in ("showCode", "cancelCode"):
            key = window.rootObject().findChild(QObject, "pairDevice")
            point = key.mapToScene(key.boundingRect().center()).toPoint()
            assert key.isEnabled() and key.isVisible(), point
        QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, point)
        await until(lambda: not queue.empty())
        msg = queue.get_nowait()
        assert msg["op"] == op, msg["op"]
        if op == "permit":
            await r.permit(msg["id"], msg["grants"])
        elif op == "pause":
            await r.pause()
        else:
            await setup.handle(msg)
        host.changed.emit()
        await until(lambda: True)
        assert not setup.error, setup.error

    try:
        await until(lambda: window.isExposed())
        await tap(325, 95, "networks")
        window.grabWindow().save(str(out / "wifi-select.png"))
        await tap(540, 222, "shareWifi")
        assert r.runner and not r.code
        await tap(290, 340, "showCode")
        assert len(r.code) == 8
        await tap(510, 235, "cancelCode")
        assert not r.code
        ui = wifi.gui_window()
        ui.resize(1024, 768)
        ui.show()
        await until(ui.isVisible)
        ui.grab().save(str(out / "controller-start.png"))
        for char in IP:
            num = "123456789.0".index(char)
            ui.findChild(QPushButton, "digit" + str(num)).click()
        assert ui.ip.text() == IP
        ui.go.click()
        await until(ui.isEnabled)
        assert ui.confirming and "Keep USB" in ui.warning.text()
        assert "".join(ui.hash.text().split()) == r.fingerprint
        ui.back.click()
        assert not wifi.TOUCH.exists()
        ui.go.click()
        await until(ui.isEnabled)
        with patch.object(wifi, "launch_browser") as launch:
            ui.go.click()
            await until(ui.isEnabled)
            launch.assert_called_once_with(IP, wifi.gui_profile(ui.pem))
        assert wifi.saved_leaf() == ui.pem
        ui.close()
        later = wifi.gui_window()
        assert later.ip.text() == IP
        later.close()
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                executable_path=os.getenv("CHROMIUM") or shutil.which("chromium"),
                env=wifi.browser_env(wifi.gui_profile(ui.pem)),
            )
            page = await browser.new_page(viewport={"width": 1024, "height": 768}, has_touch=True)
            await page.goto("https://" + r.address)
            await expect(page.locator("#pair")).to_be_visible()
            await page.screenshot(path=out / "touch-pair.png")
            await tap(290, 340, "showCode")
            code = setup.panel()["digits"]
            assert (
                len(code) == 8
                and code not in json.dumps(model.local())
                and code not in json.dumps(model.state())
            )
            for digit in code:
                await page.get_by_role("button", name=digit, exact=True).tap()
            await page.get_by_role("button", name="Request access").tap()
            await expect(page.locator("#matchID")).to_have_text(r.devices()[0]["id"])
            assert not setup.panel()["digits"]
            await until(lambda: True)
            QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, QPoint(36, 249))
            await tap(110, 350, "permit")
            await expect(page.locator("#status")).to_have_text("Connected")
            assert r.devices()[0]["grants"] == ["theme"]
            await tap(575, 95, "pause")
            assert not r.runner and not r.sessions and not setup.panel()["fingerprint"]
            await browser.close()
        print(
            "PASS QML selection, sharing, cancel, Qt touch trust, saved host, Chromium keypad, ID, approval and pause"
        )
    finally:
        await r.pause()
        window.close()


if __name__ == "__main__":
    os.umask(0o077)
    app = QApplication([])
    with (
        tempfile.TemporaryDirectory() as temp,
        patch.object(pairing, "wifi_addresses", return_value={IP: "test-wifi"}),
        patch.object(wifi, "TOUCH", Path(temp) / "controller"),
        patch.object(wifi, "private", side_effect=lambda ip: ip == IP),
        patch.object(wifi, "route", return_value=IP),
        patch.object(wifi, "storage", return_value=False),
    ):
        aio.run(exercise(Path(temp)))
