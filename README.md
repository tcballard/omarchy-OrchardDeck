# Omarchy Deck

**Unreleased development build · 0.0.1**

Awaiting hardware testing on the XPS and iPad mini 4. Development checkpoints use Git commits. Keep the manifest at 0.0.1 until Tom has tested the hardware and chosen the next version.

Deck is an Omarchy Quattro shell plugin (`tcballard.deck`). The XPS hosts a service and a panel. The optional iPad controller opens in a browser over Wi-Fi. Choose Desktop, Plugins, btop, Quick or Edit. Each paired browser has independent permissions. Local by default. No account or network setup is required for the panel.

![Desktop with Postcard, Reel, Agents and btop in the paired demo](docs/Deck-Capture.png)

## Go wireless after Orchard boots

Pair using the screens after [one-time installation](docs/wifi.md#install-the-launchers-once). The build includes a Deck menu shortcut for the XPS and a small optional Qt launcher for the tablet. No terminal or certificate transfer is needed to pair.

1. On the XPS, open **Deck → Devices**, choose a private Wi-Fi address and tap **Start sharing**.
2. On the iPad, open **Deck Controller**, enter the IP, tap **Check host** and compare all four rows on both screens before trusting it.
3. On the XPS tap **Pair device**. Enter the eight digits on the tablet and tap **Request access**.
4. Match the request ID and approve only the desired controls in Devices. **Pause all** stops sharing.

Boot Orchard normally and [check USB independence](docs/wifi.md#pair-from-the-screens) before unplugging. Leave the cable attached whenever unsure.

## Run the local demo

Use Linux with Python 3.11–3.13, OpenSSL, Chromium and NSS certutil. The demo uses two independent browser contexts and a temporary trusted server certificate on loopback. Its simulated desktop cannot execute host actions. No real devices are required. The installed plugin excludes all fixtures.

```bash
python3 -m venv ../deck-checks
source ../deck-checks/bin/activate
python -m pip install -r requirements-test.txt
./tests/run --all
./demo/run
```

Press Enter in the demo terminal to simulate a change made on the desktop, or enter q to close. Use `./demo/run --headless` for the automated browser run. With FFmpeg installed, `./demo/run --record` produces a silent, paced walkthrough from browser frames after pairing. Set CHROMIUM to the full browser binary if needed. Screenshots go to test-results. See [test evidence](docs/results.md).

## Leave the iPad on btop

1. On the XPS, check `/usr/bin/btop -V`. Deck uses that executable with a temporary CPU-only profile. If unavailable or incompatible, the page identifies the fallback as **Linux monitor**.
2. Follow [pairing](docs/pairing.md). In **Devices** tick **btop** alone for a read-only monitor. That browser opens directly on the monitor. To use controls too, grant the desired categories alongside btop. Existing grants require revoking and pairing again to change them.
3. On a multi-purpose controller, tap **btop**, or use **Edit → select a position → btop → Done** for a small CPU/RAM panel. Tap the pinned panel to expand. Sort process groups by CPU or RAM. The expand button requests browser full screen.

![Monitor using actual Linux test host data](docs/Deck-Native.png)

The iPad draws the last minute of readings. CPU and per-core values come from a host btop process, with memory, disk, throughput, load, uptime and grouped app usage from Linux. Closing the last visible monitor or pinned panel stops the sampler. No interactive terminal, process control or command lines are exposed. See [data and limitations](docs/monitor.md).

After installing the demo dependencies above, try `./demo/run --btop` on Linux with btop on PATH. This starts two temporary paired browser windows. Monitoring uses your actual host. Desktop controls remain simulated. Press Return in the terminal to exit. Use `./demo/run --headless-btop` for an automated check that requires real btop readings.

## Run on Omarchy

The XPS needs the Quattro plugin commands, Quickshell with Qt Quick Controls, system Python 3.11+ with python-aiohttp, GNU tar, gzip, Bash, jq and the standard Omarchy theme tools. Hyprland enables workspace controls, playerctl enables MPRIS and wpctl enables PipeWire controls. Optional capture keys use [Postcard](https://github.com/tcballard/postcard) and [Reel](https://github.com/tahadx/reel). Enable Reel in the bar and check its native engine on the host. Missing plugins disable their own keys. Optional GNOME Calculator and Clocks require their desktop entries and gtk-launch. Sharing also needs logind, a private runtime directory, OpenSSL and a trusted TLS address.

From the extracted source tree in a normal Omarchy terminal run the following. The installer validates and copies a fresh user-local directory only. It refuses to overwrite an existing install. No hooks, packages, system units or firewall rules are installed.

```bash
./scripts/check-host
./scripts/build
./scripts/install
omarchy plugin enable tcballard.deck
./deck open
./deck status
```

If you already installed an earlier development build, pause sharing and remove that plugin using the commands below before installing this one. Keep the layout directory. Saved custom slots migrate automatically.

## Using the controller

**Desktop** has five numbered Hyprland workspace shortcuts. The miniature apps are illustrations for the default roles. No live windows, titles or messages are mirrored. A blue outline follows the actual workspace. Edit role labels on the host. Full screen affects the focused window, Focus silences notifications and Launcher opens the Omarchy menu. Lock ends sharing. Float is still available in the host’s Edit tiles picker.

**Postcard** opens region selection on the host. Finish in Postcard. **Reel** opens the recording picker on the host with your Reel preferences. The recording key turns red and offers Stop, with a timer when Reel reports elapsed time. Postcard, Reel and Agents use their [default bar icons](docs/icons.md). Either key can be granted independently in Devices. Captures stay on the host. Disconnecting Deck does not stop a take. Use Reel on the XPS to stop it.

The screenshot shows an edited layout. In Edit, remove Lock, replace Stopwatch with btop, select 2 × 1, then tap Done. The [recording view](docs/Deck-Recording.png) uses simulated capture state.

**Themes** opens Omarchy’s native image picker on the host. Select a theme there. Deck follows the published name, including changes from other tools. **Quick** retains a one-tap favourite and Previous theme for the tablet. Tap the active favourite to restore the previous theme. History starts with the helper. Quick is the default on phones.

**Plugins** expands the Agents panel, system readings and enabled plugin list. Agents displays usage from supported Omarchy records. The percentage is the highest used fraction among reported limit windows. Times are file update times in the controller’s time zone. A dash means no current reading. No agent execution, prompts, account details or inference of job status. The XPS panel has its own Plugins tab.

![Plugin panels on a simulated desktop](docs/Deck-Plugins.png)

**Edit** changes the 5 × 3 Desktop on this browser for this host. Select a position, then tap + to replace it or ⇄ to swap with an existing key. Dragging works with a mouse. Remove adjacent keys to make space before enlarging a panel. Use Undo, Done to save or Escape to discard. Reset layout restores defaults. The stopwatch runs in the current tab and resets on reload. The calendar and clock use local time.

![Controller editor](docs/Deck-Edit.png)

**Edit tiles** in the XPS panel sets the shared actions, labels and icon colours for thirteen host slots. This configuration lives in ~/.config/tcballard.deck. The browser can rearrange offered controls. It cannot change the host catalogue or its own permissions.

The playback strip contains one play/pause button. Ten-second seeking requires a known position and duration. The cover is decorative. Drag the speaker slider for master volume and the sun slider to dim Deck in this browser. Both accept arrow keys. Settings contains player volume, browser full screen, System and Disconnect.

## Optional terminal controls

Follow [the trust and pairing instructions](docs/pairing.md) before sharing. Use an actual private host IP. Example host commands follow.

```bash
./deck certificate 192.168.1.34
./deck share 192.168.1.34
./deck pair
./deck open
```

After verifying the certificate, enter the code in the controller and approve its matching request under **Devices**. Run one pair command per controller. See [hardware checks and restoration](docs/hardware.md).

```bash
./deck pause
omarchy plugin disable tcballard.deck
omarchy plugin remove tcballard.deck
```

Disable stops the helper. Remove may keep a timestamped Quattro backup. Layout and host TLS material stay in ~/.config/tcballard.deck until you remove them. Remove browser trust as described in the pairing guide. [Design and upstream references](docs/design.md) · MIT
