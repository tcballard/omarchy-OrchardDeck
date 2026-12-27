# Deck decisions • 27 December 2026

The linked [tcballard/omarchy-OrchardDeck README](https://github.com/tcballard/omarchy-OrchardDeck/tree/565a65073d4c8a4a99bc860581adf1e4bdb9893e) was a title. This local history starts with that content. No installed Omarchy, Hyprland, user configuration, attached Orchard device or existing plugin checkout was available in the build environment.

Reviewed [Quattro](https://github.com/omacom/omarchy/blob/8c3df548a3bf62064230b0df85b74a8016a3729e/docs/omarchy-shell.md), shell/shell.qml, PluginShellApi, PluginRegistry contract, lock service and bin/omarchy-{shell,theme-list,theme-current,theme-set,plugin-validate,plugin-enable,plugin-disable,plugin-remove}. Upstream version file said 4.0.0.alpha. Verify the target with scripts/check-host. Kinds include bar, bar-widget, overlay, menu, service and panel. Use the last two. The panel resolves its own singleton through shell.serviceFor. One helper owns state, the private runtime socket, desktop operations and optional HTTPS. No plugin settings carry secrets. The helper generates the one-time prompt. The private panel pipe carries its transient display and countdown. Session tokens and private keys never enter QML, settings or CLI status. Reload intentionally drops grants.

Built-ins provide theme/lock controls. Marketplace and public repo searches found Elgato control surfaces (riclib/omarchy-elgato-control and thewizster/omadeck, MIT) and Telegram-based voidsecurity404/omaremote-omarchy-plugin (MIT). None supplied this narrow browser protocol. No third-party plugin code taken. Original logic on the Omarchy plugin scaffold. No marketplace or publishing steps.

The theme-set hook is user-owned. Watch the published theme.name, use Hyprland events, and reconcile periodically without replacing hooks. Only safe installed folder IDs from theme list --folders are eligible. Fallback ranks contrast using available background colours. Verify the pair visually on the host. Changing theme runs normal trusted host hooks.

[Orchard J96](https://github.com/OrchardLinux/orchard/blob/main/devices/j96/device.toml) reports touch working. This does not identify the installed browser, available RAM or actual touch mapping on a given mini. Check on device before pairing. A plain browser is the first client. The optional native launcher handles trust before opening Chromium. Hardware support remains unverified.

## Wi-Fi after boot

The optional deck-wifi launcher reuses the private-IP server, certificate generator and browser protocol. The host selects a private wireless address only on explicit request. A Linux controller verifies the host using a source address chosen by the kernel’s Wi-Fi route, then opens an isolated Chromium home. The route check is a point-in-time observation. Nothing changes the routing table or binds Chromium to a device. The launcher never persists pairing codes or grants or modifies the iPad boot sequence.

## Postcard and Reel

The default capture keys are Postcard and Reel. The companion actions are optional. Deck discovers plugin IDs through the shell registry at startup and about once a minute. Restart Deck after installing a plugin to detect it immediately. The host tile picker retains Float and existing custom assignments.

- [Postcard](https://github.com/tcballard/postcard) uses the fixed shell summon for `tahayvr.postcard` with `{"capture":"region"}`. An ok reply acknowledges the request. The XPS user selects the region and decides what to do with the image. No generic screenshot fallback.
- [Reel’s panel](https://github.com/tahadx/reel/blob/main/ui/Panel.qml) owns recording. The host calls only `capture` and `stop` on `io.github.tahadx.reel`. Its installed wrapper supplies `status --json` during reconciliation, before dispatch and after a request. Starting and finalizing are busy states. Requesting a picker does not establish that a recording or a save completed.
- The controller receives a phase label, active flag, local revision number and, for authorised active takes, elapsed seconds when available. Only time spent recording advances the clock. A ticking clock does not invalidate the take. A change of phase or start time invalidates an open confirmation. Before dispatch Deck rechecks the reported take against its prior reading. There is a small race between this check and Reel’s own IPC, which has no take ID parameter. Reel owns the resulting files and may continue recording through a Deck shutdown.

## Read-only btop panel

A separate btop permission enables a read-only subscription over the existing channel. One optional host process is shared across visible subscribers. See the [adapter and data contract](monitor.md).

## Desktop controls and layout

One hosted service, one helper, one host-owned action catalogue. Each controller independently maps the numbered slots and local widgets onto its 5 × 3 Desktop. The only saved browser data is a grid of identifiers and sizes plus the preferred view. The controller cannot pass a plugin name, command, path, coordinate or arbitrary label to the shell. The three decorative windows and two app illustrations use local markup and a bundled WebP sprite.

The native theme action matches [Omarchy’s menu](https://github.com/omacom/omarchy/blob/main/default/omarchy/omarchy-menu.jsonc). A fixed shell summon requests the themes source from omarchy.image-picker. An ok response acknowledges the request only. The displayed selection still comes from theme.name. Launcher uses the matching root route in [omarchy-menu](https://github.com/omacom/omarchy/blob/main/bin/omarchy-menu). Lock calls the shell lock IPC directly to avoid a logout on Tiny. Hyprland commands target a hex window address from a fresh local probe. Replies exclude the address and title. DND, window and workspace changes are read back. Exact dispatcher compatibility needs a live host check.

[Agents](https://github.com/omacom/omarchy/tree/main/shell/plugins/agents) and [Tom’s fork](https://github.com/tcballard/omarchy-plugin-agents) use the same per-provider usage directory. Deck reads supported top-level records in $XDG_STATE_HOME/omarchy/agents/usage or ~/.local/state/omarchy/agents/usage. Only fixed filenames, regular user-owned files up to 1 MiB and a small numeric projection are used. Stale limits and files over an hour old lose the percentage. Counts from earlier days are suppressed. There is no cross-device merging, provider login, network fetch, agent control, or guarantee of complete billing data. Enabled names come from shell listPlugins, refreshed with discovery roughly once a minute. Visible panels sample the local files and Linux counters about every three seconds. Other third-party QML panels require explicit adapters. The stopwatch and date widgets are browser-local. No third-party code imported.
