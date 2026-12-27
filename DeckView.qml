pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts

Rectangle {
  id: view
  property var service
  readonly property var dataModel: service ? service.state : null
  property int page: 0
  readonly property var wifi: dataModel && dataModel.wifi || ({})
  readonly property bool sharing: !!dataModel && !!dataModel.address
  readonly property bool pendingApproval: devices.some(d => !d.grants.length)
  property var networks: []
  property bool viewingDevices: false
  onPageChanged: {
    if (page === 2 && service) {
      viewingDevices = true
      service.send({op:"networks"})
    } else if (viewingDevices && service) {
      viewingDevices = false
      service.send({op:"leave"})
    }
  }
  onWifiChanged: {
    if (JSON.stringify(networks) !== JSON.stringify(wifi.choices || []))
      networks = wifi.choices || []
  }
  onPendingApprovalChanged: if (pendingApproval) scroll.contentItem.contentY = 0
  property int slot: 0
  property var options: []
  readonly property var gridOrder: [2,3,8,6,7, 9,10,11,12,-1, 0,1,5,-2,4]
  readonly property var allKeys: dataModel ? dataModel.tiles.concat(dataModel.bank) : []
  readonly property var tones: ["auto","blue","aqua","green","amber","red","lilac","white"]
  readonly property var colours: ["#a6adc6","#7aa2f7","#7dcfff","#9ece6a","#e0af68","#f7768e","#bb9af7","#ffffff"]
  property int tone: 0
  function accent(tile) {
    let i = tile ? tones.indexOf(tile.tone) : -1
    return i > 0 ? colours[i] : "#7aa2f7"
  }
  property string deviceKey: ""
  property var devices: []
  signal dismiss()
  color: "#0e0f17"
  radius: 16
  border.color: "#414868"
  focus: true
  Keys.onEscapePressed: dismiss()
  onDataModelChanged: {
    let list = dataModel ? dataModel.devices : []
    let key = JSON.stringify(list.map(d => [d.id, d.grants]))
    if (deviceKey !== key) {
      deviceKey = key
      devices = list
    }
  }
  function edit(i) {
    if (!dataModel) return
    slot = i
    options = dataModel.choices
    tone = Math.max(0, tones.indexOf(allKeys[i].tone))
    picker.currentIndex = options.findIndex(x => x.id === allKeys[i].id)
    labelEdit.text = allKeys[i].label
    page = 1
  }
  component Caption: Text {
    color: "#dce5ff"
    textFormat: Text.PlainText
    font.pixelSize: 15
    elide: Text.ElideRight
  }
  component Key: Button {
    id: key
    property bool lit: false
    property bool danger: false
    property color accent: "#7aa2f7"
    property string detail: ""
    Layout.minimumHeight: 44
    Layout.fillWidth: true
    focusPolicy: Qt.StrongFocus
    opacity: enabled || lit ? 1 : .7
    background: Rectangle {
      radius: 10
      color: key.down ? "#485580" : key.lit ? "#24324c" : key.danger ? "#542b40" : "#202334"
      border.width: key.visualFocus || key.lit ? 2 : 1
      border.color: key.visualFocus ? "white" : key.lit ? key.accent : "#424965"
    }
    contentItem: Item {
      implicitWidth: 80
      implicitHeight: 42
      Column {
      anchors.centerIn: parent
      spacing: 6
      Caption {
        width: key.width-14
        horizontalAlignment: Text.AlignHCenter
        text: key.text
        font.bold: true
        color: key.danger ? "#ffadb9" : "#e2eaff"
      }
      Caption {
        visible: key.detail !== ""
        width: key.width-14
        horizontalAlignment: Text.AlignHCenter
        text: key.detail
        font.pixelSize: 13
        color: key.accent
      }
    }
    }
    Accessible.name: text + " " + detail
  }
  ColumnLayout {
    anchors.fill: parent
    anchors.margins: 18
    spacing: 10
    RowLayout {
      Caption {
        font.family: "monospace"
        text: view.dataModel ? "/// Deck   " + view.dataModel.host : "Deck"
        font.pixelSize: 20
        font.bold: true
        Layout.fillWidth: true
      }
      Caption { text: view.dataModel && view.dataModel.address ? "Sharing" : "Local"; color: "#9ece6a" }
      Key {
        text: view.dataModel && view.dataModel.playing === "Playing" ? "Pause media" : "Play media"
        Layout.fillWidth: false
        Layout.preferredWidth: 124
        enabled: !!view.dataModel && !!view.dataModel.playing && !view.dataModel.busy
        onClicked: view.service.send({op:"tap",id:"play"})
      }
      Key { text: "Close"; Layout.fillWidth: false; Layout.preferredWidth: 78; onClicked: view.dismiss() }
    }
    RowLayout {
      Key { text: "Controls"; lit: view.page === 0; onClicked: view.page = 0 }
      Key { text: "Edit tiles"; lit: view.page === 1; enabled: !!view.dataModel; onClicked: view.edit(0) }
      Key {
        text: "Devices" + (view.devices.length ? "  " + view.devices.length : "")
        lit: view.page === 2
        onClicked: view.page = 2
      }
      Key { text: "Plugins"; lit: view.page === 3; onClicked: view.page = 3 }
      Key {
        text: "Pause all"; danger: true
        enabled: !!view.dataModel && !!view.dataModel.address
        onClicked: view.service.send({op:"pause"})
      }
    }
    Caption {
      Layout.fillWidth: true
      text: !view.dataModel ? (view.service ? view.service.problem : "Deck service unavailable")
        : view.dataModel.busy ? "Checking desktop…" : view.dataModel.notice ||
          ((view.dataModel.theme || "Theme unknown") + "    /    Workspace " + (view.dataModel.workspace || "—")
           + "    /    Load " + view.dataModel.load)
      color: "#b1c4fa"
    }
    StackLayout {
      currentIndex: view.page
      Layout.fillWidth: true
      Layout.fillHeight: true
      GridLayout {
        columns: 3
        rowSpacing: 9
        columnSpacing: 9
        uniformCellWidths: true
        uniformCellHeights: true
        Repeater {
          model: 6
          Key {
            required property int index
            readonly property var tile: view.dataModel ? view.dataModel.tiles[index] : null
            text: tile ? tile.label : "—"
            detail: tile ? (tile.reason || tile.detail) : ""
            accent: view.accent(tile)
            lit: !!tile && tile.active
            enabled: !!tile && !tile.reason && !view.dataModel.busy
            Layout.fillHeight: true
            onClicked: view.service.send({op:"tap", id:tile.id === "reel" ? (tile.active ? "reel.stop" : "reel.start") : tile.id})
          }
        }
      }
      ColumnLayout {
        GridLayout {
          columns: 5
          columnSpacing: 5
          rowSpacing: 5
          uniformCellWidths: true
          Repeater {
            model: view.gridOrder
            Key {
              required property int modelData
              readonly property var keyData: modelData >= 0 ? view.allKeys[modelData] : null
              text: keyData ? keyData.label : modelData === -1 ? "Launcher" : "Lock"
              lit: modelData === view.slot
              enabled: !!keyData
              accent: view.accent(keyData)
              Layout.preferredHeight: 46
              Layout.maximumHeight: 46
              onClicked: view.edit(modelData)
            }
          }
        }
        RowLayout {
          ComboBox {
            id: picker
            Accessible.name: "Action"
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.preferredHeight: 44
            model: view.options.map(x => x.label)
            onActivated: labelEdit.text = currentText
          }
          TextField {
            id: labelEdit
            Accessible.name: "Key label"
            placeholderText: "Key label"
            Layout.fillWidth: true
            Layout.preferredWidth: 1
            Layout.preferredHeight: 44
            maximumLength: 24
            selectByMouse: true
          }
        }
        RowLayout {
          Repeater {
            model: view.tones
            Button {
              id: tint
              required property int index
              required property string modelData
              Layout.preferredWidth: 45
              Layout.preferredHeight: 45
              Accessible.name: "Icon colour " + modelData
              onClicked: view.tone = index
              background: Rectangle {
                color: "#202334"
                radius: 8
                border.width: 2
                border.color: tint.visualFocus ? "white" : view.tone === tint.index ? "#7aa2f7" : "transparent"
                Rectangle {
                  anchors.centerIn: parent
                  width: 20
                  height: 20
                  radius: 10
                  color: view.colours[tint.index]
                  visible: tint.index !== 0
                }
                Caption {
                  anchors.centerIn: parent
                  font.pixelSize: 12
                  visible: tint.index === 0
                  text: "Auto"
                }
              }
            }
          }
          Key {
            text: "Save key"
            lit: true
            enabled: picker.currentIndex >= 0
            onClicked: {
              view.service.send({op:"edit", slot:view.slot, id:view.options[picker.currentIndex].id,
                                label:labelEdit.text, tone:view.tones[view.tone]})
            }
          }
        }
        Item { Layout.fillHeight: true }
      }
      ScrollView {
        id: scroll
        contentWidth: availableWidth
        clip: true
        Column {
          width: scroll.availableWidth
          spacing: 12
          ColumnLayout {
            width: scroll.availableWidth
            visible: !view.pendingApproval
            spacing: 8
            Caption {
              Layout.fillWidth: true
              text: view.sharing ? "Wi-Fi   /   " + view.dataModel.address.split(":")[0]
                    : "Local only   /   Choose the Wi-Fi address your tablet will use."
              font.bold: true
              color: "#7dcfff"
            }
            Caption {
              Layout.fillWidth: true
              visible: !!text
              text: view.wifi.error || ""
              wrapMode: Text.Wrap
              color: "#ffadb9"
            }
            RowLayout {
              visible: !view.sharing
              ComboBox {
                id: network
                Accessible.name: "Private Wi-Fi address"
                font.pixelSize: 16
                palette.button: "#202334"
                palette.buttonText: "#dee4ff"
                palette.window: "#202334"
                palette.text: "#dee4ff"
                palette.highlight: "#485580"
                Layout.fillWidth: true
                Layout.preferredHeight: 48
                model: view.networks
                textRole: "label"
                displayText: currentIndex < 0 ? "Select Wi-Fi" : currentText
                onModelChanged: currentIndex = count === 1 ? 0 : -1
              }
              Key {
                text: "Refresh"
                Layout.fillWidth: false
                Layout.preferredWidth: 104
                enabled: !view.wifi.busy
                onClicked: view.service.send({op:"networks"})
              }
              Key {
                text: "Start sharing"
                lit: true
                Layout.fillWidth: false
                Layout.preferredWidth: 156
                enabled: !view.wifi.busy && network.currentIndex >= 0 && !!view.networks[network.currentIndex]
                onClicked: view.service.send({op:"shareWifi",ip:view.networks[network.currentIndex].ip})
              }
            }
            Caption {
              Layout.fillWidth: true
              wrapMode: Text.Wrap
              color: "#b1c4fa"
              text: view.wifi.busy ? "Checking…" : !view.sharing
                    ? "Use a trusted private network. Locking the desktop ends sharing."
                    : view.wifi.digits ? "Enter this one-use code on your device. Keep it private."
                    : "Open Deck on the tablet. Enter the IP above and compare all four rows."
            }
            Caption {
              visible: view.sharing && !view.wifi.digits
              font.family: "monospace"
              font.pixelSize: 18
              text: ((view.wifi.fingerprint || "").match(/.{16}/g) || []).map(row => row.match(/.{4}/g).join("  ")).join("\n")
            }
            RowLayout {
              visible: view.sharing
              Caption {
                visible: !!view.wifi.digits
                font.pixelSize: 28
                font.family: "monospace"
                text: view.wifi.digits ? view.wifi.digits.slice(0,4) + " " + view.wifi.digits.slice(4) + "   " + view.wifi.seconds + "s" : ""
              }
              Key {
                objectName: "pairDevice"
                text: view.wifi.digits ? "Cancel code" : "Pair device"
                lit: true
                enabled: !view.wifi.busy
                onClicked: view.service.send({op:view.wifi.digits ? "cancelCode" : "showCode"})
              }
            }
          }
          Caption {
            visible: view.pendingApproval
            text: "Check the request ID and choose permissions for this device."
            color: "#7dcfff"
          }
          Repeater {
            model: view.devices
            ColumnLayout {
              id: device
              required property var modelData
              required property int index
              property var current: view.dataModel && view.dataModel.devices[index] || modelData
              property int selected: 0
              property bool waiting: !modelData.grants.length
              width: scroll.availableWidth
              Caption {
                Layout.fillWidth: true
                text: device.modelData.id + "   /   " + device.modelData.name + "   /   " +
                  (device.waiting ? "Compare ID before approval" : (device.current.online ? "Online" : "Offline")
                  + "   /   " + device.current.minutes + " min left")
              }
              Flow {
                Layout.fillWidth: true
                visible: device.waiting
                Repeater {
                  id: grants
                  function display(grant: string): string {
                    return grant === "capture" ? "Postcard" : grant === "reel" ? "Reel" : grant
                  }
                  model: ["theme","workspace","media","audio","apps","plugins","window","focus","capture","lock","btop","reel"]
                  CheckBox {
                    id: permission
                    required property string modelData
                    onCheckedChanged: device.selected += checked ? 1 : -1
                    text: grants.display(modelData)
                    implicitWidth: modelData === "workspace" ? 120 : 98
                    implicitHeight: 44
                    contentItem: Caption { text: permission.text; font.pixelSize: 14; leftPadding: 30; verticalAlignment: Text.AlignVCenter }
                  }
                }
              }
              Caption { visible: !device.waiting; text: device.modelData.grants.map(g => grants.display(g)).join("  ·  ") }
              RowLayout {
                Key {
                  visible: device.waiting
                  text: "Approve for 8 hours"
                  enabled: device.selected > 0
                  lit: true
                  onClicked: {
                    let allowed = []
                    for (let i = 0; i < grants.count; i++)
                      if ((grants.itemAt(i) as CheckBox).checked) allowed.push(grants.model[i])
                    if (allowed.length) view.service.send({op:"permit", id:device.modelData.id, grants:allowed})
                  }
                }
                Key {
                  text: device.waiting ? "Deny" : "Revoke"
                  danger: true
                  onClicked: view.service.send({op:"permit", id:device.modelData.id, grants:[]})
                }
              }
            }
          }
        }
      }
      ScrollView {
        id: panels
        contentWidth: availableWidth
        clip: true
        readonly property var readings: view.dataModel ? view.dataModel.panels : null
        Column {
          width: panels.availableWidth
          spacing: 10
          Caption {
            font.bold: true
            text: "Agents    /    Today"
            color: "#7aa2f7"
          }
          Caption {
            visible: !panels.readings || !panels.readings.agents.length
            text: "No supported usage records"
          }
          Repeater {
            model: panels.readings ? panels.readings.agents : []
            RowLayout {
              required property var modelData
              id: provider
              width: panels.availableWidth
              Caption { text: provider.modelData.name; Layout.preferredWidth: 140 }
              Caption {
                Layout.fillWidth: true
                text: provider.modelData.tokens === null ? "No count" : provider.modelData.tokens + " tokens"
              }
              Caption {
                text: provider.modelData.used === null ? "No limit" : provider.modelData.used + "% peak usage"
                color: "#73daca"
              }
            }
          }
          Caption {
            font.bold: true
            text: "Enabled plugins"
            color: "#7aa2f7"
          }
          Caption {
            width: panels.availableWidth
            wrapMode: Text.Wrap
            text: panels.readings && panels.readings.enabled ? panels.readings.enabled.join("  ·  ") : "Shell list unavailable"
          }
        }
      }
    }
  }
}
