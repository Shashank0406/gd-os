# Architecture

## Runtime decision

GD OS is developed on a Mac and deployed on a Windows machine on the café LAN.

The server is a Linux container image (`python:3.12-slim` and `postgres:16`), started by Docker Compose. That image is built the same way on macOS and on Windows. Application code uses relative paths, UTC timestamps, and environment variables. It does not call macOS-only APIs.

The cashier screen is a browser application served with the API. On launch day it opens on Windows. During development it opens on the Mac against the same API. A manager or super admin can open Office from the same app for staff, prices, peak windows, and the audit log. The floor does not change prices.

The gaming-PC agent is a Windows program that runs in the player session. It is compiled for `win-x64` and is not part of the Docker stack. A simulator exercises the heartbeat. The desktop cover has not been tested on a diskless PC.

CCBoot remains responsible for PXE, disk images, and write-back. GD OS starts after Windows has booted.

## Process map

```
Cashier browser (Windows)  --LAN-->  GD OS API (Docker on the Windows server)
Admin browser              --LAN-->  GD OS API
Customer / PC UI `/play`   --LAN-->  GD OS API
Windows agent on PC-01..15 --LAN-->  GD OS API
GD OS API                  ------->  PostgreSQL (Docker volume)
CCBoot                     ------->  diskless boot only
```

A manager pairs a gaming PC from Office. After CCBoot boots Windows, `gdos-agent.exe` is the play software on that PC: GD account sign-in, then a kiosk with a top bar for Home / Games / Apps, time to logout, featured game, portrait covers, and Steam, Discord, Riot, and Epic launcher icons. The agent draws that fullscreen client in its own window. Money is taken at the desk in cash, UPI, or card. There is no Stripe POS, no internet booking portal, and no membership perks. A player on café Wi-Fi can hold a station at `/book` with a GD account. Office shows the QR for that LAN page. The same MAC address and hardware id identify the station. A guest cannot start play. A GD account can sign in with username or email and password. Google sign-in is available on `/play` and `/book` when the café configures it. Café PCs open that Google origin on an HTTPS play host. When SMTP is set, a new email account verifies that email before sign-in. After sign-in, Account on `/play` and `/account` shows personal details, cash balance, time wallet, orders, password change, and Google linking. Membership is not on that page yet. `/play` in a browser is only for checking from Office or a Mac. A registered customer can still sign in on `/play` from another browser. The cashier finds that customer by mobile, name, or username. Staff still start, move, pause, and end every session. A cashier can assign a GD account on an open session without changing the bill. A player with no account creates one on the PC. Pause stops billable time and locks the PC. A cashier can lock a gaming PC from the floor without pausing the bill; the agent then covers that desktop until Unlock PC. A cashier note on an open session appears on that PC's play screen. The floor tile shows the guest or customer name, elapsed time, prepaid time left, Overtime after a package runs out, and the amount still due. A paused tile uses a distinct stripe from a running or overtime session. The floor chimes once when prepaid time runs out. The due figure on the tile, in the session panel, and on `/play` follows the saved increment on the session clock. Closing still uses the server amount. The cashier can type a name or station code on the floor to keep matching tiles bright. One match selects that station. Occupancy counts billable stations in session. Filters can hide free, busy, or attention tiles. A cashier can hold a free station for a guest and start that hold from the desk. Office shows the café-day occupancy, revenue by hour and pack, and staff actions. A move keeps the saved rate and start time, and splits occupied time across those stations. If the API is unreachable, play waits, the floor keeps its last tiles, and the agent covers the desktop. The cover has not been tested on a diskless PC.

PS5 consoles and racing simulators have no agent. Staff start and end those sessions from the cashier UI. The software does not power them off.

## Money and time

Money is stored in rupees with two decimal places (`numeric(12,2)`). ₹150 is `150.00`. Decimal arithmetic is used so amounts are not binary floats. A session copies the hourly rate, increment, minimum, and package price at start.

Office stores one venue row: café name, timezone, currency, symbol, and payment methods. The default timezone is Asia/Kolkata. Happy hour, peak windows, takings, and the displayed local clock use that timezone.

- A price edit affects new sessions only. A station override does the same for that station only. A peak or off-peak window does the same: the rate is chosen from café local time at the start, then copied onto the session.
- PC time packs show `current_price_rupees` on the floor. Happy hour uses the venue timezone.
- New PS5 and sim sessions for a member snapshot that membership's hourly rate. PC sessions stay on prepaid account time.
- `started_at` and `ended_at` come from the server clock in UTC.
- Screens show the café timezone.
- Postpaid amount is computed once at the end: round elapsed time up to the billing increment, apply the minimum duration, then round half-up to `0.01` rupee.
- A prepaid package is charged at its saved price. Ending early does not refund it. Time beyond the package is charged from the saved hourly rate.
- Daily takings sum the payments recorded on the Asia/Kolkata calendar day.

## Station rule

`CASHIER-01` is an admin workstation. It is not a billable gaming station and is excluded from utilisation. Utilisation is occupied time on the café local day, not the billed amount. A move splits that occupied time across the stations the session actually used. Office can add more stations after the seed layout.

## Boundaries for later modules

A sold membership is a customer record with a start and end. Selling again while it is still in force starts the new days at the current end. An expired membership starts from now. Super admin can change the plan from Office; that change applies to new sales only. New PS5 and sim sessions for that customer snapshot the member hourly rate from the membership that covers the start. PC play stays prepaid account time. Guests and sessions that already started keep the café rate. Membership sales are takings on the café local day. A customer wallet holds rupees from a cashier top-up. That top-up is takings. Paying a session from the wallet reduces the balance and is not counted again.

The desk can sell snacks and drinks from a café list. A sale can attach to an open session and does not change the play bill. A player on café Wi-Fi can book a station onto their GD account. The QR for that page is drawn on this café server. Loyalty is later.

The server identifies a diskless PC by MAC and hardware id on every heartbeat, because a shared CCBoot image cannot store a unique secret per PC and write-back is discarded on reboot. The server returns lock or unlock. An active session is the only unlock. The agent closes each heartbeat connection, retries one failed tick, and keeps play up through one missed heartbeat. A second miss covers the desktop. Lock and unlock on a physical PC stay unverified until one diskless PC test passes.
