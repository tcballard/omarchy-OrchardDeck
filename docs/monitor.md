# Read-only btop display

The per-device btop grant permits the monitor only. Other permissions remain independent. The grant includes totals, logical CPU activity, memory and swap use, root filesystem capacity, aggregate transfer rates, uptime, load and grouped same-user process counts, CPU and RAM. Treat this as private information. The process list can reveal which supported applications are running.

## Host adapter

Deck starts one copy of [btop](https://github.com/aristocratos/btop) (Apache 2.0, separate optional host installation) while a subscriber is viewing the page or a pinned monitor. The controller can subscribe and unsubscribe on its existing approved WebSocket. No new socket, port or credential is needed. The installed helper always uses /usr/bin/btop with no arguments in a private temporary home. It does not change personal btop settings. Its private pseudo-terminal has no controller input path. The CPU-only frame parser recognises English CPU and C0 through C63 percentages with a Load avg marker. Only numbers leave this parser. The helper discards the rest of the frame.

If the program is absent, exits, cannot use a terminal or supplies no recognised frame for four seconds, Linux CPU counters are used instead. Try revisiting the page after fixing the dependency. Unusual layouts, newer versions or large CPU counts may require a parser update. No terminal stream or arbitrary shell access is provided.

## Reading the display

- About one sample per second. Charts retain up to 60 readings on the controller. They reset on disconnect. Reading times can vary under load. The CPU chart uses 0–100%. Network scales to the largest reading in the current history. Down is received, up is transmitted. Non-loopback interfaces are summed, so tunnels or bridges can count traffic twice.
- Load averages are for 1, 5 and 15 minutes. Used RAM is total less available. Disk is the root filesystem only. Zero swap capacity displays Off.
- Process groups cover up to 4096 readable processes owned by the helper user. CPU is their share of total CPU ticks. RSS is summed per group, which can count shared pages more than once. Values may differ from btop's own process sorting. Labels are selected from a fixed table. Unrecognised names are combined under Other. No PIDs, free-form names, arguments, addresses, paths or account information are sent.
- Lock, revocation, disable or loss of the last subscriber cancels sampling, closes the terminal and reaps the child. Brief network loss may take until connection expiry to detect. The browser requests no permanent background work.

## Test on the XPS

Verify the installed version with `/usr/bin/btop -V`. Run `./demo/run --headless-btop` from the source checkout after installing the test dependencies. The test requires the native source indication. For a full history capture run `python3 tests/browser.py --native-btop /usr/bin/btop --history`. Only this test entry point accepts an alternative executable path. Treat screenshots as private.

With the installed helper, pair a monitor-only controller and a second device with no btop grant. Compare totals with a local btop session over several samples. Confirm the second device sees no readings. On the XPS, compare `pgrep -u "$USER" -x btop` before and after opening, leaving, locking and revoking. Allow for btop instances you started separately. The Deck instance should disappear when the last monitor closes. Do not change Orchard boot settings or detach a storage cable.
