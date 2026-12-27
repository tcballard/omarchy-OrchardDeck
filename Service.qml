import QtQuick
import Quickshell
import Quickshell.Io

Item {
  id: root
  property string omarchyPath: ""
  property var shell: null
  property var manifest: null
  property var state: null
  property string problem: "Reading desktop…"
  property bool shown: false
  property bool ending: false

  function send(message) {
    if (helper.running) helper.write(JSON.stringify(message) + "\n")
  }
  function display(value) {
    shown = value
    send({op:"open", value:value})
  }

  Process {
    id: helper
    command: ["/usr/bin/python3", "-I", Quickshell.env("HOME") + "/.config/omarchy/plugins/tcballard.deck/helper"]
    stdinEnabled: true
    stdout: SplitParser {
      onRead: data => {
        if (data.length > 131072) return
        try {
          let first = !root.state
          root.state = JSON.parse(data)
          if (first) root.display(root.shown)
        } catch (e) { root.problem = "Invalid helper response" }
      }
    }
    onExited: {
      root.state = null
      root.problem = "Helper stopped. Check python-aiohttp and re-enable Deck."
      if (!root.ending && root.retries++ < 2) retry.start()
    }
  }
  property int retries: 0
  Timer { id: retry; interval: 1800; onTriggered: helper.running = true }
  Timer {
    interval: 1500
    repeat: true
    running: helper.running
    onTriggered: root.send({op:"beat"})
  }
  IpcHandler {
    target: "tcballard.deck"
    function pause(): void { root.send({op:"pause"}) }
    function status(): string { return !root.state ? "offline" : root.state.address ? "sharing" : "local" }
  }
  Component.onCompleted: helper.running = true
  Component.onDestruction: {
    ending = true
    send({op:"stop"})
    helper.running = false
  }
}
