import QtQuick
import Quickshell
import Quickshell.Wayland

Item {
  id: root
  property string omarchyPath: ""
  property var shell: null
  property var manifest: null
  property bool opened: false
  readonly property var service: shell ? shell.serviceFor("tcballard.deck") : null
  function open(payloadJson) {
    opened = true
    if (service) service.display(true)
    content.forceActiveFocus()
  }
  function close() {
    opened = false
    if (service) service.display(false)
    content.page = 0
  }
  onServiceChanged: if (opened && service) service.display(true)
  Component.onDestruction: if (service && opened) service.display(false)
  PanelWindow {
    visible: root.opened
    anchors { top: true; right: true }
    margins { top: 10; right: 10 }
    implicitWidth: Math.min(660, screen ? screen.width - 20 : 660)
    implicitHeight: Math.min(504, screen ? screen.height - 20 : 504)
    color: "transparent"
    WlrLayershell.namespace: "tcballard-deck"
    WlrLayershell.layer: WlrLayer.Top
    WlrLayershell.keyboardFocus: root.opened ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None
    exclusionMode: ExclusionMode.Ignore
    DeckView {
      id: content
      anchors.fill: parent
      service: root.service
      onDismiss: {
        root.close()
        if (root.shell) root.shell.hide("tcballard.deck")
      }
    }
  }
}
