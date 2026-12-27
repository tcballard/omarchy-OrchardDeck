# Pair Deck over Wi-Fi

Use the normal Orchard boot. Keep USB attached during setup. Deck needs a trusted private Wi-Fi network where the two devices can reach one another. The desktop starts local only. There is no automatic discovery or firewall change.

## Install the launchers once

- **XPS** — [install and enable the plugin](../README.md#run-on-omarchy). For a menu shortcut, copy the supplied `Deck.desktop` to `~/.local/share/applications/`. It opens the existing shell panel.
- **Orchard** — use Python 3.11+, PySide6 QtWidgets with the Qt Wayland plugin, Chromium, NSS certutil, OpenSSL, iproute2 and util-linux. The XPS also needs iproute2 and OpenSSL. Check that the graphical session can find `~/.local/bin` on its PATH.
- Transfer `dist/Deck-Controller.tar.gz` from the trusted build once. With the file manager, extract it into an empty folder and enable **Show hidden files**. Copy the executable `.local/bin/deck-wifi` and `.local/share/applications/Deck-Controller.desktop` into the corresponding folders under your home directory. Preserve existing files. The same two files are in the repository root. The launcher uses no private host files. Do not transfer keys.
- If the desktop does not search that bin directory, edit the shortcut in a text editor. Set Exec to the absolute path to deck-wifi followed by a space and `gui`. Use the real home path, without a tilde. Reopen the app menu. Neither shortcut starts at login.

## Pair from the screens

1. **XPS** — open **Deck → Devices**. Select the private Wi-Fi interface and IP, then **Start sharing**. Use **Refresh** if the network changes. The plugin checks the address, creates a user-private 90-day certificate if needed and listens on that IP at TCP 8743.
2. **iPad** — open **Deck Controller**. Tap in the XPS IP with the keypad and choose **Check host**. Compare every group of all four fingerprint rows on both screens. On a match, tap **They match · Open Deck**. Otherwise go back. Never continue through a certificate warning. The launcher also reports whether internal storage could be confirmed.
3. **XPS** — tap **Pair device** when the controller is ready. **iPad** — accept or edit the device name, tap the eight digits within 90 seconds, then **Request access**. The code works once. Leaving Devices, closing the panel or choosing **Cancel code** cancels unused panel codes. Keep both screens off camera during setup.
4. **XPS** — compare the request ID with the iPad and deny any unfamiliar request. Select [permissions](pairing.md#additional-permissions), then **Approve for 8 hours** within 90 seconds. Choose **plugins** for Agents and **btop** for the monitor. Add **workspace** and **theme** for desktop controls. Each browser has independent access.
5. Switch workspaces on the iPad and restore the original on the XPS. Check the highlight follows. Test **Revoke** and **Pause all** in Devices. Pair again if needed.

**Before unplugging**, verify the launcher reports internal storage, the battery is charged and working and nothing else depends on USB. If uncertain or the launcher says keep USB attached, leave the cable in. A Wi-Fi connection alone proves nothing about storage or power. Once independent, unplug and repeat the workspace round trip. No boot changes are needed.

## Next time

Start sharing again if necessary. Open **Deck Controller → Check host → Open Deck**. The last host is prefilled. A saved fingerprint skips the comparison for that host only. For a changed IP or renewed certificate, compare again in person and explicitly confirm the new host. A different certificate gets a separate browser profile and layout. Host identity is independent of access approval. The latter lasts up to eight hours and a browser restart may end it. Lock, shell reload, disable or **Pause all** clear sharing and grants. Reopen Devices and pair again.

Deck retrieves only the public TLS leaf on the initial probe. It sends no HTTP request or code during discovery. It checks the private route, IP, leaf constraints and validity, then checks the same leaf again after confirmation. Only the dedicated Chromium profile trusts the approved peer. The system trust store is untouched. Binding one IP does not restrict all incoming routes. Use an address dedicated to trusted services.

To retire a controller, revoke access and close Deck. Remove the tablet shortcut, executable and its private `~/.local/share/deck-controller` folder if no longer needed. The XPS stores UI identities under `~/.config/tcballard.deck/wifi` separately from terminal-managed certificates. Pause sharing before removing the XPS shortcut or retiring keys.

## Optional terminal workflow

The following alternative is for diagnostics and installations without QtWidgets. It has its own certificate directory and browser profile. Use one workflow at a time.

### Once on the XPS

Install and enable Deck using the [README](../README.md#run-on-omarchy). Use a trusted private Wi-Fi network that allows clients to talk to each other. Both machines need Python 3.11+, OpenSSL and iproute2. Use a normal user account. The controller also needs Chromium and NSS certutil. The storage check requires util-linux findmnt and visible Linux procfs and sysfs.

In the source directory or the installed plugin directory on the unlocked XPS, run

```bash
./deck-wifi host
```

With a single private wireless IPv4 address this creates the first 90-day IP certificate and starts sharing on port 8743. With multiple addresses, specify the intended one using e.g. `./deck-wifi host 192.168.1.34`. The command refuses to replace a certificate or switch an active listener. It prints the URL, path to the public certificate and SHA-256 fingerprint. A stable LAN IP makes later launches easier. The host binds the chosen IP. Other routes to that address can still exist. Use a trusted network and an address dedicated to trusted services.

Transfer two files to the iPad by your usual trusted means while it is attached. Use the executable **deck-wifi** and the public **host.pem**. Never copy key.pem or the TLS directory. For example, if you already use verified SSH over USB, set IPAD to your usual SSH destination and run these on the XPS. The home directory on the iPad should be writable and local.

```bash
read -r -p 'Verified iPad SSH destination (user@address) ' IPAD
ssh "$IPAD" 'mkdir -m 700 -p ~/Deck'
scp ./deck-wifi "$HOME/.config/tcballard.deck/tls/host.pem" "$IPAD:Deck/"
```

### First launch on the mini

Join the same Wi-Fi network. Run these in a terminal on the iPad desktop. An SSH shell over the boot cable may go away when you disconnect.

```bash
cd ~/Deck
chmod u+x deck-wifi
./deck-wifi check host.pem
./deck-wifi open host.pem
```

**check** makes no writes. It reports the Wi-Fi interface and source IP, then tests TLS 1.3 against the XPS address in the certificate. Exit 0 means the network test and conservative Orchard storage checks passed. Exit 2 means the Wi-Fi and TLS tests passed but independent storage is uncertain. Keep USB attached. Exit 1 indicates a setup or connection failure.

**open** repeats these checks. It can launch while USB is attached even if the storage check is uncertain. Before the first import compare the **entire fingerprint** with the XPS terminal. Only type MATCH if they agree. Chromium opens in app mode with a full-screen request. Deck keeps a dedicated browser home under ~/.local/share/deck-wifi. It imports only the verified peer certificate into this profile's NSS stores. No system trust changes. Never click through browser warnings.

### Pair, then unplug

1. On the XPS, run `./deck pair`. Enter the one-use eight digits and a device name on the iPad within 90 seconds. Hide the code on the host with Enter.
2. Run `./deck open` on the XPS. Under Devices, match the request ID and approve only the controls you want. See [permissions](pairing.md#additional-permissions).
3. While still connected by cable, switch workspace on the tablet and restore it on the laptop. Confirm the highlight follows. A working browser alone does not prove storage independence.
4. Before unplugging, verify a charged working battery, an internal installation and no other USB dependency. Run `./deck-wifi check` again from a second local iPad terminal. If the check fails or anything is uncertain, **keep USB attached**. A pass checks the current route and common storage dependencies. It cannot validate battery health or every peripheral.
5. Only once independent, disconnect USB. Recheck the workspace round trip and watch btop update. If Wi-Fi drops, wait for Connected and verify the actual state before tapping again. Deck never queues offline actions.

The storage check recognises direct Orchard ANS1 asp devices for root, /usr, /var and home on ext4, F2FS or XFS. It warns on unrecognised layouts, known network mounts, USB or other block sources, overlays and swap other than zram. See the [Orchard J96 profile](https://github.com/OrchardLinux/orchard/blob/main/devices/j96/device.toml) and [ASP storage naming](https://github.com/OrchardLinux/orchard/blob/main/system/defaults/usr/lib/udev/rules.d/59-orchard-asp-storage.rules). No physical validation is implied.

### Next session

- XPS — run `./deck-wifi host` to start or check sharing.
- iPad — run `~/Deck/deck-wifi open`. Host identity is remembered. Access still needs a current grant. Pair again whenever the browser asks. Approval lasts at most eight hours and a browser restart can end the session.
- Stop with `./deck pause` on the XPS or **Pause all** in the panel. Locking, disabling or reloading the host shell clears sharing and grants. The next connection requires fresh approval.

### Troubleshooting and removal

- No Wi-Fi route or no connection — check the XPS Wi-Fi IP, the iPad route, access point client isolation and local policy for TCP 8743. Deck does not change routing or open firewall ports. For a wired XPS or existing private tunnel see [manual setup](pairing.md).
- Address changed or certificate expired — pause sharing. On the XPS, preserve the private directory with `mv -T ~/.config/tcballard.deck/tls ~/.config/tcballard.deck/tls-backup-$(date +%s)`. Run `./deck-wifi host` and transfer the new public certificate. On the iPad close the dedicated browser and move its old home aside with `mv -T ~/.local/share/deck-wifi ~/.local/share/deck-wifi-backup-$(date +%s)`. Repeat first launch and verify the new fingerprint. This starts a fresh browser layout.
- To retire the controller, revoke it on the XPS and close Chromium. Remove just the private ~/.local/share/deck-wifi folder and the two transferred files. Any saved backups also contain local profile or key material and should stay private.
