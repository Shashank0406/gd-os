# GD OS

Gamers District Operating System. Local gaming-café software for station control, sessions, and billing.

Development happens on macOS. The café installation runs on Windows. Docker Compose is the server runtime in both places, so the API and PostgreSQL do not depend on macOS.

## What runs where

| Piece | Development (Mac) | Café (Windows) |
|---|---|---|
| API and PostgreSQL | Docker Desktop | Docker Desktop with WSL2, same `compose.yml` |
| Admin and cashier UI | Browser on the Mac | Browser on the cashier PC and admin PC |
| Gaming PC agent | Prints the server action. It does not cover this Mac. | `gdos-agent.exe` in the player session on each diskless PC |
| CCBoot | Not involved | PXE boot, images, write-back. GD OS does not replace it |

## Current status

Working now:

- `GET /health` and `GET /ready`
- PostgreSQL catalog for stations, hourly rates, and packages
- Seed data for the 15 PCs, 3 PS5s, 2 simulators, and the cashier workstation
- Prices stored in rupees (`200.00` PC/PS5) and read back from the database
- Staff login with Argon2id passwords, roles, and an audit log
- Customer registration and username login. Play needs a GD account. The desk does not create a walk-in or temporary account
- Session start, extension, and end, with rupee charges calculated on the server
- Cashier screen for the floor, session start, extension, and payment at the end
- PC pairing and a heartbeat that returns lock or unlock from the server
- Daily takings in rupees, using the café timezone day, on the cashier floor
- Database backup and a confirmed restore that leaves the Docker volume in place
- Desk recharge in cash, UPI, or card (no Stripe, no internet booking portal, no membership perks)
- A player on café Wi-Fi can book a station at `/book`. Office shows the QR for that LAN page
- A receipt for each closed session, shown after payment
- Maintenance and disabled stations, which stay out of play until a manager returns them
- A Windows PC agent that covers the desktop when the server says lock, and hides that cover when a session is active
- Peak and off-peak hourly rates for new sessions, set from Office, in the café timezone
- Station use for the Asia/Kolkata day, separate from the amount billed
- An office screen for staff, prices, and the audit log
- Billing increment and minimum duration, changed from Office for new sessions only
- Staff accounts can be turned off from Office so they cannot sign in
- After CCBoot, `gdos-agent.exe` is the fullscreen GD play client on that PC: sign-in, then Home / Games / Apps from the café catalog. It reads `gdos-agent.json` and can start from the Windows Startup folder.
- A paired PC play view follows the cashier session, including guests
- A manager pairs a gaming PC from Office and gets the play link for that station
- The Windows agent is that play client after the first successful heartbeat. It does not open a web browser.
- If the café server cannot be reached, play waits and the floor keeps the last tiles
- A cashier can move an open session to another free station of the same kind
- Floor tiles show the guest or customer name on an open session
- Floor tiles show elapsed time, or time left on a prepaid session
- A cashier can pause a session so billable time stops and the PC locks
- A cashier can send a short note to the play screen on that PC
- A cashier finds a customer by mobile, name, or username before starting a session
- Prepaid overtime is labelled on the floor tile and on play
- Floor tiles show the amount still due on an open session
- That due amount steps with the billing increment as time passes
- The cashier finds a player or station on the floor by name or code
- The floor shows occupancy and can filter to in session, free, or attention
- The session panel due amount steps with the clock, and End and take is ready immediately
- The play screen updates time left and due from the same session clock
- A cashier can assign a GD account on an open session. A player with no account creates one on the PC
- A unique Find on floor match selects that station
- A paused floor tile uses a distinct stripe from a running or overtime session
- The floor chimes once when a prepaid session goes into overtime
- A cashier can lock a paired PC from the floor without pausing the bill
- Station use splits across the old and new station when a session moves
- A cashier can sell a membership. New PS5 and sim sessions for that customer use the saved member hourly rate. PC play stays prepaid account time.
- A cashier can renew a membership. Extra days start when the current membership ends
- Super admin sets the Member sale price and PC, PS5, and sim rates from Office. New sales use it
- A cashier tops up a customer wallet. Wallet is not used to start PC time-bank play
- One station can use its own hourly rate from Office, without changing the default
- PC play uses prepaid GD account time. Cashier recharge or walk-up login. Countdown starts after sign-in when time remains. Play is a GD client home; heartbeat UNLOCK only while the clock is running
- A play-home pick is sent on the next heartbeat so the Windows agent can start Steam, Discord, Riot, or a game
- Signing in on a paired PC starts that station's session. Signing out ends it
- A player can create a GD account from the play client on that PC. Sign-in needs that account. New accounts can use email, and Google sign-in is available on `/play` and `/book` when it is configured. Café PCs need an HTTPS play host such as `https://play.thegamersdistrict.com` for Google
- After sign-in, Account shows personal details, cash balance, time wallet, orders, password change, and Google linking. Membership is not on that page yet
- The café PC client is a fullscreen kiosk: log in or create a GD account, then a top bar for Home / Games / Apps, time to logout, a featured game, CS2 and the other game covers, Steam, All games, Discord, Riot, and Epic on the same cover tiles
- The open PC panel recharges that account. It does not extend the session as a paid hour
- After a player signs in on a paired PC, the floor opens that station with every recharge offer and cash, UPI, or card
- The floor Add time list shows the current PC time price, including happy hour
- Office sets the café name, timezone, currency, and payment methods. Those values brand sign-in, the floor, and the play client
- A manager can add stations from Office instead of relying only on the seed layout
- The cashier floor and Office use a black and ice-blue desk layout
- Office shows a day report for occupancy, revenue by hour and pack, and staff actions
- The floor can hold a station for a guest and start that hold from the desk
- Office shows server version, database readiness, and Windows backup steps
- The desk can sell snacks and drinks at the counter or onto an open session
- A player on café Wi-Fi can hold a station from `/book` after signing in with a GD account
- The Windows agent keeps play open after one missed heartbeat, closes idle HTTP connections, and retries the next tick

The Windows cover has not been tried on a diskless PC. The Mac build prints `LOCK`, `UNLOCK`, and `LAUNCH`. Loyalty is later.

A second café installs the same self-hosted stack on its own server. Steps are in [DEPLOYMENT.md](DEPLOYMENT.md).

## Run the health check on this Mac

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

To start the containers:

```bash
cp .env.example .env
docker compose up -d --build
curl http://localhost:8000/health
```

The cashier screen is `http://localhost:8000` after the containers are up. Sign in with the staff username from `.env`. On this Mac, `http://localhost:8000/play` is a browser check of the same flow. `http://localhost:8000/book` is the LAN booking page. Café PCs run `gdos-agent.exe` as the play client.

Windows production steps are in [DEPLOYMENT.md](DEPLOYMENT.md).

## Layout

```
backend/     FastAPI service
frontend/    Cashier screen
agent/       PC heartbeat. Mac simulator, and the Windows agent project
compose.yml  API + PostgreSQL
```

Documentation: [ARCHITECTURE.md](ARCHITECTURE.md), [DATABASE.md](DATABASE.md), [API_DOCUMENTATION.md](API_DOCUMENTATION.md), [TESTING.md](TESTING.md), [DEPLOYMENT.md](DEPLOYMENT.md), [SECURITY.md](SECURITY.md), [CHANGELOG.md](CHANGELOG.md).
