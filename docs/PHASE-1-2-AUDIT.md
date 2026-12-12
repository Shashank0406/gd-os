# Phase 1 and 2 audit

Recorded against GD OS 0.61.0. The café product already has prepaid account time, cashier desk pay, pairing, and a native Windows client. Phases 3–5 (loyalty, in-client shop, booking) are out of scope. QR login and guest day-pass codes are out of scope: a walk-in without a password cannot sign in, and a guest bypass would skip prepaid account time.

Nothing in this list has been proven on a diskless CCBoot PC. Mac pytest and the browser `/play` page are not that proof.

## Already implemented (Mac tests; not a diskless PC)

- Staff and customer tokens stay separate. Passwords are Argon2id. There is no OTP.
- Prepaid PC time, FIFO lots, clock starts after login when time remains, session ends at zero, heartbeat stays LOCK until then.
- Pairing is MAC address plus hardware id. The server chooses LOCK or UNLOCK.
- Cashier recharge, assign, pause, floor lock, move, receipt, and takings. Membership and wallet APIs remain.
- Play-home tiles live in `play_apps`. Office can add, edit, and hide them. `GET /agent/apps` feeds the client.
- A launch is a protocol URI on the next heartbeat (`steam://`, `discord://`, `riotclient://`, Epic).
- Time warnings at 15, 10, 5, and 1 minute are shared by `/play` and the agent.
- `install-startup.ps1` starts the client from the player Startup folder. It is not a Windows service.

## Partially implemented

- Native login is a fullscreen Win32 window in `WindowsPlayScreen.cs`. It posts `/customers/login` and `/agent/play/login`. Errors use the server detail. It is untested on Windows. `/play` is only the Mac check.
- The server play view already includes remaining time, pause, floor lock, holder, and station. `PlayClientApi` keeps only station, remaining seconds, logged-in, and launched app. Wallet and membership are not on the HUD.
- The desktop cover is a topmost window. It hides while the play window is open or the server says UNLOCK. Task Manager and the desktop are not blocked.
- Catalog rows have code, name, group, a short blurb, and a launch URI. There is no art, genre, publisher, native search, or install check. OBS, browsers, Battle.net, and EA are not seeded. `AppCatalog.cs` still hardcodes fallback URIs.
- Any `launch_uri` is passed to `Process.Start`. A tile can start an arbitrary command. There is no executable path, arguments, or working directory.
- Own Account is implicit: the launcher opens and the player signs in there. GD OS does not store launcher passwords.
- Session end returns LOCK. The client can sign out locally. It does not close games or clear a player profile.

## Not implemented

- OS lockdown with an admin recovery path that does not disable Task Manager for the whole machine.
- Configurable session wipe limited to named processes and explicit directories.
- Venue-account pool, encrypted secrets, checkout, staff inventory, and stale checkout recovery. No password injection.
- Process watch that releases a checkout when the game process exits, not when the launcher closes.
- Per-game cloud-save allowlists.

## After 0.62.0

The gaps above are implemented in code and covered by Mac tests. That does not change this audit's hardware result: the cover, launch, cleanup, and kiosk shell are still unchecked on a diskless PC. Just Play does not sign in to Steam, Epic, Riot, Battle.net, or EA. The checklist is `docs/WINDOWS-CCBOOT-CHECKLIST.md`.

## Never run on Windows from this Mac

Cover, native play window, catalog paint, protocol launch, and the startup script. The default `dotnet` on this Mac is SDK 7. SDK 8.0.428 is installed but is not first on PATH.
