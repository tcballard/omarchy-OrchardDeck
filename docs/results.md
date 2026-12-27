# Validation • 27 December 2026

## What ran here

Linux x86-64 sandbox. Python 3.12.16, aiohttp 3.14.5, Playwright 1.62.0, headless Chromium 143.0.7499.0 and Qt 6.8.3. Run `./tests/run --all` for the combined suite. The test browser trusts a fresh ephemeral leaf in temporary NSS databases. No TLS warnings are skipped.

| Check | Observed result |
| --- | --- |
| Portable unit and integration suite | 37 passed (26 host and protocol, 11 Wi-Fi and pairing). Includes actual HTTPS/WSS on loopback with a simulated desktop. |
| Desktop actions | Safe catalogue, persistence, missing tools, command timeout and overflow, stale state and verification failure. Scripted adapter tests cover theme, picker, menu, audio, Postcard region requests, Reel capture and stop, missing plugins, failed status reads, stale takes, lock and window commands. Agent projection tests cover stale, malformed and symlinked records, field filtering and grant isolation. |
| Remote boundary | Untrusted certificate, wrong host/origin, missing headers, bad/expired/reused codes, throttling, pending denial, malformed frames, unapproved controls, replay, stale ticket, lock, revocation during a probe, pause, session expiry and listener restart. |
| Actual helper process | Two starts with stdin heartbeat and EOF shutdown. Cold local mode starts without network access. TCP listener refused reconnection after simulated lock. |
| QML | All three files compiled to bytecode. Qt Quick offscreen clicks exercised DeckView with fixture data. Applied Tokyo Night, returned to Gruvbox, injected Catppuccin, restored previous, edited an extended key colour, opened Plugins and Devices, approved theme only. |
| Browser | Three independent contexts paired over TLS with separate grants. Touch applied Tokyo Night and restored Gruvbox. Both followed a simulated desktop change. Checked native picker request against fixture, active workspace, notification toggle, float, full screen, Postcard cancel and confirm, simulated Reel start, paused clock and stop, default widget marks, stale confirmation rejection, launcher, single play/pause, mute, seek, slider drag, keys, rotation, disconnect during drag, reconnect, revocation and lock. Verified a live usage update, denial on the other device, stopwatch, panel resize, undo, swap, search, persistence on reload and reset. |
| Touch sizes | 1024×768 tablet, five columns, minimum 186×164 CSS px. 390×844 phone in Quick, two columns, 178×159. Desktop in portrait uses three columns at 116×93. 844×390 phone in Quick, three columns, 271×118. |
| Idle | One five-second local helper sample with no desktop or controllers, 32.8 MiB RSS and 0.20% of a single core. Excludes browsers, shell, desktop and remote polling. Not an iPad benchmark. |
| Packaging | Schema validator and Quattro validator passed. Static review flagged the documented test dependency install, helper process and controller JavaScript network capability. No audited security claim. |

The Desktop previews Deck-Capture.png and Deck-Recording.png use a paired browser, the Linux test host’s btop metrics and simulated Agents, desktop and capture states. The native plugin IPC tests use scripted responses.

## Wireless checks

The offscreen pairing test clicked Devices, selected the test network, started sharing, generated and cancelled a code, then used the Qt controller keypad and compared the complete SHA-256 display. Back left no profile. Confirmation created isolated NSS databases and remembered the host. The test intercepted the desktop launcher at the process handoff and started headless Chromium with that trust store. It tapped all eight digits, checked the request ID, approved theme access through QML, observed Connected and pressed Pause all. The TLS server ran on loopback. Wi-Fi, storage and desktop state were simulated. The test saved no codes or fingerprints in screenshots.

The new launcher verified a real TLS endpoint on loopback and rejected another certificate for the same IP. The browser suite used its isolated NSS profile setup and tested disconnection, reconnection and stale input. The host command generated an actual certificate against a test address. Interface selection, route decisions, mounts, swap, host administration and the full-screen launch arguments used fixtures. The sandbox denies access to netlink and has no J96 or XPS. The physical wireless path, unplugging and power independence require [the on-device checks](wifi.md).

## btop checks

- Built upstream btop 1.4.8 in the test workspace and ran it with Deck's isolated CPU-only profile. A paired Chromium session observed nine logical CPUs over a full minute. The Linux monitor data in Deck-Native.png came from that Linux sandbox. Other desktop controls were simulated. The separate shutdown check verified the child PID and temporary profile were gone.
- Fixture browser tests exercised a pinned tile, tablet and phone layouts, process sorting, two authorised viewers sharing a sampler, a third client denied access, and individual revocation. Unit checks covered malformed fields, unavailable btop, group labels, lock, denial of control actions and final subscriber cleanup.
- Deck-Btop.png and Deck-Btop-Phone.png illustrate fixture data. Run the [native check](monitor.md) for local readings.

## Still to verify

No real shell picker, Hyprland commands, Postcard capture, Reel session or installed Agent record was exercised. No actual XPS, iPad, installed Omarchy, Quickshell host, compositor, player, audio sink or app launch was available. The simulated host names and themes in screenshots describe test data. The production helper's private Unix administration socket could not bind in this sandbox. Browser tests directly exercised its underlying pairing and authorisation methods. Confirm terminal administration, shell service injection, native lock behaviour, shell reload, real visual change and restoration using [the device checklist](hardware.md). Only headless browser mode and offscreen QML were run here. Visible two-window operation is provided for a local desktop.

![Phone controller, audio deliberately denied](Deck-Phone.png)
![Local panel, simulated desktop](Deck-Panel.png)
