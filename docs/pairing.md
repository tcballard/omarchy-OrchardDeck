# Pair two browsers from a terminal (optional)

For terminal-free pairing use [Deck → Devices and the touch launcher](wifi.md) instead. The steps below also support other private network arrangements.

## 1. Preflight

Run `./scripts/check-host` inside the **unlocked XPS session**. Confirm the version, installed IDs, shell ping and validator. Remote access requires both lock checks to report unlocked. Deck checks Quattro's lock IPC and logind, including immediately before dispatch. A missing or slow check closes sharing. If the shell process cannot identify its logind session, stay local.

On a Linux controller run `bash scripts/check-controller` from a copy of this tree. Confirm the browser actually launches, the keyboard can enter a code, touch lands on target and available memory remains comfortable with one tab. Inspect `free -h` and `ps -C chromium -o rss,comm` before and after. Browser processes may share memory. Keep all cables attached when root storage is host-served or uncertain. Do not change the iPad boot path.

## 2. Select an address and verify trust

Use a dedicated private IPv4 address on the XPS, reachable only through your trusted network or existing private tunnel. This can be the host side of an existing USB network. Use `ip -br -4 addr`. Choose an actual address from the output. No wildcard binding, internet exposure, automatic discovery, routing setup or firewall edits. Binding limits the destination IP, not incoming network routes. Do not use an address shared with untrusted HTTPS services. Cookies are scoped by host, not port.

In the **XPS** checkout, with the plugin enabled, set the example IP to your own.

```bash
IP=192.168.1.34
./deck certificate "$IP"
./deck share "$IP"
./deck pair
```

Generate the certificate only on first setup. It is a 90-day P-256 server leaf for that exact IP. An existing TLS folder is preserved and generation will fail. Share prints the HTTPS address after a TLS self-check. You can defer the final pair command until the browser is ready.

Copy **only** `~/.config/tcballard.deck/tls/host.pem` to the controller by a trusted route such as removable storage or already verified SSH. Never copy key.pem. If SSH is already available, this is an example from the controller. Substitute the actual account and IP.

```bash
IP=192.168.1.34
scp "tom@$IP:.config/tcballard.deck/tls/host.pem" ./deck-host.pem
openssl x509 -in deck-host.pem -noout -fingerprint -sha256
```

Compare the entire fingerprint in person with the XPS output. To display it again on the XPS run `openssl x509 -in ~/.config/tcballard.deck/tls/host.pem -noout -fingerprint -sha256`. **Stop on any mismatch.** No certificate warnings should be bypassed.

For Linux Chromium, use a separate per-user browser home with a private NSS database. This trusts only that server leaf for this test. Requires Chromium and NSS certutil. Use a fresh directory, never a shared browser profile. These commands work across the [Chromium NSS path change](https://chromium.googlesource.com/chromium/src/+/main/docs/linux/cert_management.md).

```bash
B="$HOME/.local/share/deck-browser"
mkdir -p "$HOME/.local/share"
mkdir -m 700 "$B" || exit 1
for db in "$B/.pki/nssdb" "$B/.local/share/pki/nssdb"; do
  mkdir -p "$db"
  certutil -N -d "sql:$db" --empty-password
  certutil -A -d "sql:$db" -t 'P,,' -n Deck -i ./deck-host.pem
done
HOME="$B" XDG_DATA_HOME="$B/.local/share" chromium --user-data-dir="$B/profile" "https://$IP:8743/"
```

For later launches set B and IP and repeat only the last line. To remove trust close that profile and run `for db in "$B/.pki/nssdb" "$B/.local/share/pki/nssdb"; do certutil -D -d "sql:$db" -n Deck; done`. Repeat the verified import for a renewed certificate. For a new address or expiry, pause sharing and move the old private TLS folder aside securely before issuing a new leaf.

For phones or managed browsers that cannot trust a peer certificate, use an existing browser-trusted certificate with that private IP in its SAN and matching key, or stay local. The host accepts a certificate chain in host.pem and a private key in key.pem (0600 in a private tls directory). This route was not tested on mobile OSes. Never install a broad root just to try Deck.

## 3. Approve

1. Check the exact HTTPS address and clean certificate indicator. Run `./deck pair` in a private XPS terminal. Keep pairing off camera. Enter the device name and eight digits on the controller. Press Enter on the host to hide the code.
2. Open **Deck → Devices** on the host with `./deck open`. Match the short request ID shown on both screens. Reject unfamiliar requests. Tick only the desired categories and press **Approve for 8 hours**. An empty selection does nothing. Each code and pending request expires independently after 90 seconds. Eight pairing attempts per minute are allowed across the host.
3. Repeat with a separate browser profile or second device and a fresh code. Try granting only workspace access. Denied tiles should explain why. Each grant allows the indicated class of currently exposed tiles, including later edits. Everyone approved can see load, labels and host identity. Media enables play/pause, numeric position and ten-second seeking. Audio enables master level and mute. Player volume requires both. The mixer is available independently of tile edits. Apps allows opening the Omarchy root menu on the host. Starting Calculator or Clocks also requires explicitly adding the relevant key on the host.
4. To switch hosts, open the gear menu, press **Disconnect**, explicitly navigate to the other verified host address and pair there. One origin controls one desktop. One active tab per browser session. Disconnect retains your approval until expiry or revocation. Use **Devices → Revoke**, `./deck revoke REQUEST_ID` or **Pause all** to end access. Lock, reload, pause and disable require starting sharing and pairing again.

## Additional permissions

| Permission | What the controller gets |
| --- | --- |
| theme | The picker on the host, active theme and assigned theme controls |
| plugins | Supported provider usage counts and limit percentages, update times, CPU, memory, battery and enabled plugin names |
| btop | Read-only host metrics and grouped application usage. Select only this for a dedicated display. See [monitor details](monitor.md). |
| window | Focused window float and full screen controls |
| focus | Notification do-not-disturb status and toggle |
| Postcard (`capture`) | Open the native region picker on the host |
| Reel (`reel`) | See recording state, request recording with host preferences and stop the current take, including one started on the XPS |
| lock | Lock the host session, ending sharing |

Check Reel’s audio and webcam preferences before enabling recording access. Stop any ongoing take in Reel on the XPS if Deck becomes unavailable. Only grant Postcard, Reel and lock to trusted devices. The browser asks for confirmation before each action. An independently implemented client with that grant could act directly. Removing a control in the browser changes only its layout. Revoke the grant to withdraw access.

## Security boundary

One unprivileged local Python helper owns an AF_UNIX administration socket under a private runtime folder. The host user, plugin files, desktop tools, chosen apps, installed themes and normal Omarchy hooks are trusted. No protection against malicious code already running as that user. This is not an audited remote access service.

HTTPS and WSS require TLS 1.3. The controller posts JSON with an exact Origin, host and custom header. A random Secure, HttpOnly, SameSite=Strict host cookie identifies an in-memory grant. WebSocket upgrades require that same origin. Each action carries an opaque, one-use, connection-bound state ticket (2.4 seconds) and a random request ID. The server also remembers the last 256 IDs per session, fences changes to observed state, rejects overlapping work and checks permission and liveness just before dispatch. No offline queue or automatic retry. A command already dispatched can finish after disconnection. If an acknowledgement is lost, check the actual desktop before repeating it.

The server offers only four static assets, pairing and the live channel. No arbitrary arguments, paths or shell strings, no command output, message titles, clipboard, file browsing or image transfer. One-minute system load is visible to every approved client. Agents requires plugins. The detailed system monitor requires btop. Access logging is off. No credentials belong in browser URLs, screenshots, settings or bug reports.
