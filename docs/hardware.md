# XPS and iPad mini 4 validation

No physical run has been recorded. Use the [Wi-Fi handoff](wifi.md) after the usual Orchard boot. Keep cables attached if root storage is remote or uncertain. Record only non-sensitive observations.

1. Run the host and controller checks in [pairing](pairing.md). Record Omarchy version, browser version, available RAM, touch response and the actual IP route privately. Confirm that Quattro reports the plugin enabled with `omarchy plugin list --json`. Do not edit system files, change boot settings or download themes.
2. Save the original state in one XPS terminal and keep it open. Use a standard positive numbered workspace. Stop before any changes if the theme is not installed or the workspace is special.

   ```bash
   original=$(cat "$HOME/.local/state/omarchy/current/theme.name")
   workspace=$(hyprctl -j activeworkspace | jq -er '.id | select(. > 0)')
   omarchy-theme-list --folders | grep -Fx -- "$original"
   printf 'Restore %s on workspace %s\n' "$original" "$workspace"
   ./deck open
   ```
3. Inspect the first tile. If Tokyo Night is already active, start from a different installed theme using Omarchy. If Tokyo Night is missing, Deck prefers a different installed theme with a contrasting background where colour data is available. Inspect the actual pair, adjust the picker if needed and record both names. With only one usable theme stop the theme test. Use the host panel to apply and tap again to restore. Check the screen and `omarchy theme current` after each change. Change theme using the laptop's own picker and confirm the panel updates.
4. Pair the iPad and a second client as described. Rotate the iPad, try touch, keyboard and mouse, then use Quick to tap the target theme twice. On Desktop, tap Themes and verify the native theme picker opens on the XPS. Choose a theme on the host and check the name appears below Themes. Check the XPS and both authorised browsers after each tap. Switch workspaces and confirm using `hyprctl -j activeworkspace | jq .id`. Test the reverse direction by changing theme on the XPS. Check real media and mute state if available. Restore audio and playback if changed.
5. Approve plugins on one client only. Compare usage percentages and times against the XPS Agents panel and confirm the other client gets no records. Resize the Agents panel, save, reload and check the other client’s layout is unchanged. Verify the host’s current keyboard focus before testing Float and Full screen on a disposable window. Undo each change. Toggle Focus twice. Close Launcher with Escape. Assign Float through Edit tiles if needed. Never capture pairing details.
   - On a non-sensitive desktop, grant Postcard alone. Confirm the Postcard key opens the XPS region picker and cancel it. Check that Reel stays unavailable.
   - Pair again with Reel approved. Check the XPS Reel preferences first and turn off audio and webcam for the test. Cancel a picker and verify the idle state. Start a short test take from Deck, choose a region on the XPS and check the red Stop key. Compare Postcard, Reel and Agents with their default bar marks. Pause from Reel on the XPS and check the label updates and the timer stops advancing. Stop from Deck, check the saved clip on the XPS. Start another take from the XPS and stop it there. Confirm the controller follows. Always stop any remaining recording in Reel before leaving.
6. Use browser Disconnect, attempt a tap, then reconnect. Nothing should run later. Revoke one client, verify the other still works. Lock the host using the normal lock action. Check the controller disconnects, unlock, verify sharing stays off. Repeat through disable and re-enable to exercise the actual shell lifecycle. Check no listener remains with `ss -ltn 'sport = :8743'` and no helper remains after disable with `pgrep -af '[t]cballard.deck/helper'`.
7. Restore the original state from the same XPS terminal even if the test failed.

   ```bash
   ./deck pause
   omarchy-theme-set "$original"
   hyprctl dispatch workspace "$workspace"
   test "$(cat "$HOME/.local/state/omarchy/current/theme.name")" = "$original"
   test "$(hyprctl -j activeworkspace | jq -r .id)" = "$workspace"
   ```

If the plugin is already disabled the pause command is unnecessary. Do not continue past an unexpected state change, a certificate warning or a lock check failure.
