# From Orchard boot to wireless Deck

Bring up the mini 4 exactly as usual. Leave USB attached while you set up Wi-Fi. Deck does not change boot, storage, routes, network settings or firewall rules. You can do all the network tests while still plugged in.

## Once on the XPS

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

## First launch on the mini

Join the same Wi-Fi network. Run these in a terminal on the iPad desktop. An SSH shell over the boot cable may go away when you disconnect.

```bash
cd ~/Deck
chmod u+x deck-wifi
./deck-wifi check host.pem
./deck-wifi open host.pem
```

**check** makes no writes. It reports the Wi-Fi interface and source IP, then tests TLS 1.3 against the XPS address in the certificate. Exit 0 means the network test and conservative Orchard storage checks passed. Exit 2 means the Wi-Fi and TLS tests passed but independent storage is uncertain. Keep USB attached. Exit 1 indicates a setup or connection failure.

**open** repeats these checks. It can launch while USB is attached even if the storage check is uncertain. Before the first import compare the **entire fingerprint** with the XPS terminal. Only type MATCH if they agree. Chromium opens in app mode with a full-screen request. Deck keeps a dedicated browser home under ~/.local/share/deck-wifi. It imports only the verified peer certificate into this profile's NSS stores. No system trust changes. Never click through browser warnings.

## Pair, then unplug

1. On the XPS, run `./deck pair`. Enter the one-use eight digits and a device name on the iPad within 90 seconds. Hide the code on the host with Enter.
2. Run `./deck open` on the XPS. Under Devices, match the request ID and approve only the controls you want. See [permissions](pairing.md#additional-permissions).
3. While still connected by cable, switch workspace on the tablet and restore it on the laptop. Confirm the highlight follows. A working browser alone does not prove storage independence.
4. Before unplugging, verify a charged working battery, an internal installation and no other USB dependency. Run `./deck-wifi check` again from a second local iPad terminal. If the check fails or anything is uncertain, **keep USB attached**. A pass checks the current route and common storage dependencies. It cannot validate battery health or every peripheral.
5. Only once independent, disconnect USB. Recheck the workspace round trip and watch btop update. If Wi-Fi drops, wait for Connected and verify the actual state before tapping again. Deck never queues offline actions.

The storage check recognises direct Orchard ANS1 asp devices for root, /usr, /var and home on ext4, F2FS or XFS. It warns on unrecognised layouts, known network mounts, USB or other block sources, overlays and swap other than zram. See the [Orchard J96 profile](https://github.com/OrchardLinux/orchard/blob/main/devices/j96/device.toml) and [ASP storage naming](https://github.com/OrchardLinux/orchard/blob/main/system/defaults/usr/lib/udev/rules.d/59-orchard-asp-storage.rules). No physical validation is implied.

## Next session

- XPS — run `./deck-wifi host` to start or check sharing.
- iPad — run `~/Deck/deck-wifi open`. Host identity is remembered. Access still needs a current grant. Pair again whenever the browser asks. Approval lasts at most eight hours and a browser restart can end the session.
- Stop with `./deck pause` on the XPS or **Pause all** in the panel. Locking, disabling or reloading the host shell clears sharing and grants. The next connection requires fresh approval.

## Troubleshooting and removal

- No Wi-Fi route or no connection — check the XPS Wi-Fi IP, the iPad route, access point client isolation and local policy for TCP 8743. Deck does not change routing or open firewall ports. For a wired XPS or existing private tunnel see [manual setup](pairing.md).
- Address changed or certificate expired — pause sharing. On the XPS, preserve the private directory with `mv -T ~/.config/tcballard.deck/tls ~/.config/tcballard.deck/tls-backup-$(date +%s)`. Run `./deck-wifi host` and transfer the new public certificate. On the iPad close the dedicated browser and move its old home aside with `mv -T ~/.local/share/deck-wifi ~/.local/share/deck-wifi-backup-$(date +%s)`. Repeat first launch and verify the new fingerprint. This starts a fresh browser layout.
- To retire the controller, revoke it on the XPS and close Chromium. Remove just the private ~/.local/share/deck-wifi folder and the two transferred files. Any saved backups also contain local profile or key material and should stay private.
