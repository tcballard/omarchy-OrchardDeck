"""Run the actual inner QML panel on a Qt offscreen display with fixture state."""

import asyncio
import os
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["QT_QUICK_BACKEND"] = "software"
from fixture import ROOT, Deck, Fixture
from PySide6.QtCore import Property, QObject, QPoint, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView
from PySide6.QtTest import QTest


class Host(QObject):
    changed = Signal()

    @Property("QVariantMap", notify=changed)
    def state(self):
        return {**model.local(), "host": "Dell XPS · Fixture", "devices": devices}

    @Slot("QVariantMap")
    def send(self, msg):
        if msg["op"] == "tap":
            assert not asyncio.run(model.action(msg["id"]))
        elif msg["op"] == "edit":
            assert not model.edit(msg["slot"], msg["id"], msg["label"], msg["tone"])
        else:
            calls.append(msg)
        self.changed.emit()


def click(x, y):
    QTest.mouseClick(window, Qt.LeftButton, Qt.NoModifier, QPoint(x, y))
    QTest.qWait(260)


with tempfile.TemporaryDirectory() as temp:
    model = Deck(Fixture(), Path(temp) / "tiles.json")
    devices = []
    calls = []
    asyncio.run(model.start())
    app = QGuiApplication([])
    host = Host()
    window = QQuickView()
    window.setResizeMode(QQuickView.SizeRootObjectToView)
    window.resize(660, 504)
    window.setSource(QUrl.fromLocalFile(str(ROOT / "DeckView.qml")))
    item = window.rootObject()
    assert item is not None
    item.setProperty("service", host)
    window.show()
    QTest.qWait(200)
    out = ROOT / "test-results"
    out.mkdir(exist_ok=True)
    assert window.grabWindow().save(str(out / "initial.png"))
    click(120, 220)
    assert model.desktop.current == "tokyo-night"
    assert window.grabWindow().save(str(out / "Deck-Panel.png"))
    click(120, 220)
    assert model.desktop.current == "gruvbox"
    model.desktop.live["theme"] = "catppuccin"
    asyncio.run(model.desktop.refresh())
    host.changed.emit()
    click(305, 220)
    assert model.desktop.current == "gruvbox"
    click(205, 95)
    assert item.property("page") == 1
    assert window.grabWindow().save(str(out / "edit.png"))
    click(315, 195)
    assert item.property("slot") == 8
    click(290, 405)
    click(540, 405)
    assert model.state()["bank"][2]["tone"] == "red"
    devices.append(dict(id="sample", grants=[], name="Fixture", online=True, minutes=1))
    host.changed.emit()
    click(455, 95)
    assert item.property("page") == 3
    assert window.grabWindow().save(str(out / "host-plugins.png"))
    click(325, 95)
    assert item.property("page") == 2
    assert window.grabWindow().save(str(out / "devices.png"))
    click(36, 249)
    click(230, 291)
    click(525, 291)
    click(110, 350)
    assert calls[-1] == {"op": "permit", "id": "sample", "grants": ["theme", "capture", "reel"]}, (
        calls
    )
    window.close()
    print(
        "PASS offscreen QML theme apply, restore, external change, previous, edit and devices views"
    )
