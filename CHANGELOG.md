# Changelog

## 0.84.0 — HTTPS play host for Google sign-in

- Café PCs can open play on an HTTPS hostname such as `https://play.thegamersdistrict.com`. Google sign-in needs that kind of origin.
- Optional Caddy serves that hostname and keeps the cashier floor on LAN port 8000.
- The Windows client allows Google sign-in pages and popups.

## 0.83.0 — Email and Google sign-in

- A GD account can store an email. New play and booking sign-up asks for that email.
- When SMTP is set, a new email account must open the verification link before sign-in.
- `/play` and `/book` can sign in with Google when `GOOGLE_CLIENT_ID` is set. A new Google account still needs a mobile number.
- Username and password still work if the café internet is down.
- After sign-in, `/play` shows a welcome card, a Circuit-style top bar, and an account menu with wallet, time, station, and log out. Home tiles stay as covers, and the selected tile still plays the temp clip behind them.
- PC Settings can lock the PC for a break. The account stays signed in, the clock keeps running, and the same password unlocks play again.
- The lock screen shows the signed-in username and asks only for the password or Google sign-in.
- Account on `/play` and `/account` shows personal details, cash balance, time wallet, orders, password change, and Google linking. Membership stays later.

## 0.82.2 — Play home after login

- After a GD account with PC time signs in, Home opens. The café name is passed into that screen, so the client does not go blank.

## 0.82.1 — Booking QR uses the café LAN address

- A phone scan of the Office QR opens the café LAN `/book` page. localhost is rewritten to the saved LAN address.
- Office can save that LAN address. Opening Office once as the LAN IP also remembers it.

## 0.82.0 — LAN booking and QR

- A player on café Wi-Fi can open `/book`, sign in with a GD account, and hold a station. The floor lists that hold.
- Office shows a QR for the LAN booking page. The QR is drawn on this server.
- A player can cancel only their own upcoming hold. Two upcoming holds per account is the limit.

## 0.81.0 — Desk snacks and drinks

- Office can keep a snack and drink list. The seed starts with water, cola, tea, and chips.
- The floor can sell those items at the counter or onto an open session. A session sale does not change the play bill.
- Cash, UPI, card, and a GD wallet can pay. Cash sales count in today’s takings and the day report.

## 0.80.0 — Desk holds and café server ops

- The floor can hold a free station for a guest, list upcoming holds, and start that hold from the station panel.
- A GD account booked onto a station can start that hold by signing in. Another account is still refused.
- Office shows API version, database readiness, Windows backup commands, and reboot recovery notes.
- `scripts/backup.ps1` and `scripts/restore.ps1` dump and restore the café database from Windows without UTF-16 redirection.

## 0.79.0 — Manager day report

- Office shows one café-day report: occupancy, takings, revenue by hour, revenue by pack, and staff actions. A manager can download that day as CSV.
- `GET /reports/day` is for managers and the owner. A cashier still sees today’s takings on the floor.

## 0.78.0 — Café desk, venue settings, and a quieter agent heartbeat

- The cashier floor and Office use a black and ice-blue desk: occupancy chips, station tiles, and a session panel on the right. Sign-in, the floor header, and the play client show the café name from venue settings.
- Office can save café name, timezone, currency, and payment methods, and can add stations after the seed layout.
- Floor Add time lists the current PC pack price, including happy hour.
- New PS5 and sim member sessions use the saved member hourly rate. PC play stays prepaid account time.
- The Windows agent closes idle HTTP connections, retries one failed heartbeat, and covers the desktop only after a second miss.

## 0.77.0 — Game tiles show cover art

- Home and Games show the CS2, Valorant, GTA, and Dota 2 covers. The featured game uses that game's wide art. Cloud save stays under the library so the tiles stay on screen.
- Steam and All games use the same portrait cover tiles.
- Discord, Riot, and Epic use the same portrait cover tiles on Home, Games, and Apps.

## 0.76.0 — Play client follows the café kiosk home

- The paired PC login is a cinematic screen: venue mark at the top, GD account form in the center, station and clock along the bottom.
- After login the client uses a top bar: Home, Games, and Apps, with the player, time to logout, and an account menu. Home shows a cover strip, a featured game with Play now, and a right column for welcome, time, and apps. Games opens with launcher tiles, recent titles, and tag filters. Apps is a separate grid.

## 0.75.0 — Moving background on the play client

- Login and Home show a moving café background, glass panels, and hover glow on games and launchers.

## 0.74.0 — Launcher icons on the play client

- Home, Games, and Apps show Steam, Discord, Riot, and Epic icons on the launcher cards.

## 0.73.0 — Café PC client looks like a game home

- The paired PC opens a fullscreen play client. Login and create account sit on a dark centre panel with the station name at the bottom. After login, Home / Games / Apps sit in the top bar, with remaining time and the player name. Home shows the featured game, Play now, recent titles, and the account time. The Windows agent draws that same screen inside its own window.

## 0.72.0 — Play needs a GD account

- A player signs in with a GD account. If they do not have one, they create it on the PC. The desk does not open a walk-in or temporary account. The floor searches only accounts that can sign in.

## 0.71.0 — Recharge as soon as the player signs in

- When a player signs in on a paired PC, the floor opens that station. Add time lists every recharge offer. Cash, UPI, and card sit on that panel so the cashier can take the recharge immediately.

## 0.70.0 — Recharge from the open PC panel

- On an ACCOUNT TIME PC session, the floor sells a time pack to that GD account. Cash, UPI, or card is chosen only when that pack is sold. Adding session time is refused. Pause, lock, resume, and end with nothing due do not ask for a payment. A recharge while the player is signed in starts the clock.

## 0.69.0 — Register a GD account on the play client

- A player can create a GD account from the play client on a paired PC. The same form is on `/play` and in `gdos-agent.exe`. After create, that account is signed in on the PC. PC time is still added at the desk.

## 0.68.0 — Play sign-in starts the PC session

- Signing in on a paired PC starts that station's session if none is open. Signing out ends it, so the floor shows the PC free again.

## 0.67.0 — Continue stays on a game

- The large Home button uses the last game this account launched. Opening Steam or the All games library does not take that button. Those tiles still appear under Recently.

## 0.66.0 — Home continues the last launch

- The large button on Home opens the last tile this GD account launched. A missing install is skipped. With no launches yet, it stays the first game.

## 0.65.0 — Home shows what this account launched

- Each launch is remembered for that GD account. Home lists the latest tiles first. Another account does not see them.

## 0.64.0 — A launched game can keep a cloud save

- After a launch, `/play` can store and load a file in the folders named on that tile. CS2 uses `saves` until Office sets another list. The file stays on that GD account.

## 0.63.0 — Play preview shows the server HUD

- `/play` shows pause, floor lock, the desk note, wallet, and membership apart from PC time. A tile says Own Account, Just Play, or Not installed. A missing executable does not launch.

## 0.62.0 — Phase 1 shell and Phase 2 launcher foundations

- The native client reads pause, floor lock, wallet, membership, and cloud-save status from the server play view. Remaining PC time still comes only from the server.
- Play tiles can store genre, publisher, a cover reference, an executable path, a process name, and Own Account or Just Play. Office edits them. OBS, Chrome, Battle.net, and EA are seeded inactive until a real path is set.
- Launch targets are limited to Steam, Discord, Riot, and Epic protocol links, or an `.exe` path. `cmd.exe` and shell characters are rejected. A missing executable is not installed.
- Just Play checks out an encrypted venue account and tells the player to ask the desk. The secret is not sent to the PC and not written into the agent config. A checkout ends when the game process is gone, or when the PC stops heartbeating. Releasing twice does nothing.
- Session cleanup is an explicit list of process names and directories. Documents, AppData, and other broad folders are refused. `install-player-shell.ps1` can set the agent as the shell for one test user. It does not disable Task Manager and it does not change the CCBoot image.
- Cloud saves are per game, under that customer's id, and only in folders named on the tile. Another account cannot read them.
- Mac tests cover these rules. A diskless Windows PC has not been tested. See `docs/WINDOWS-CCBOOT-CHECKLIST.md`.

## 0.61.0 — Sim 30 min uses happy hour on its own

- Starting SIM-30 during the PC-1H happy-hour window stores SIM-30-HH at ₹400. Outside the window, SIM-30-HH is sold as SIM-30. The floor hides the extra SKU and shows the price in force.

## 0.60.0 — Office sets PC happy hour

- Super admin sets the PC-1H happy-hour price, days, and Asia/Kolkata window from Office. A cashier cannot. A recharge inside that window uses the happy-hour price; outside it uses the usual price. Remove clears the window.

## 0.59.0 — Play warns before PC time runs out

- Home shows a desk recharge warning at 15, 10, 5, and 1 minute left. A recharge above 15 minutes clears it. The Windows client uses the same marks as `/play`.
- `/play` home uses a sidebar and posters for games and apps. Café PCs still use the native client, not this browser layout.

## 0.58.0 — Office manages play-home tiles

- Super admin can add, edit, or hide Home / Games / Apps tiles in Office. A new Steam title does not need a code deploy. Hidden tiles stay in the catalog so old launches still resolve.

## 0.57.0 — Windows play client uses the café catalog

- After login, `gdos-agent.exe` loads Home / Games / Apps from `GET /agent/apps`. A game added on the server appears on the PC without rebuilding the agent.

## 0.56.0 — Play home comes from the café catalog

- Home / Games / Apps tiles are stored on the server. Seed includes Steam, Discord, Riot, Epic, Valorant, GTA, CS2, Dota 2, and the Steam library.
- A launch heartbeat includes the protocol URI so the Windows agent can start that app.

## 0.55.0 — Agent starts after Windows sign-in

- The Windows agent reads `gdos-agent.json` next to the exe for the café server URL. Environment variables still override that file.
- `install-startup.ps1` puts the client in the player account Startup folder so it opens after CCBoot sign-in. It is not a Windows service.

## 0.54.0 — Basic café after CCBoot

- The café product is CCBoot boot, then the GD client (sign-in, games, apps), plus desk recharge in cash, UPI, or card.
- Stripe, a public booking portal, and membership perks are out of scope. The floor no longer offers a 30-minute hold or a membership sale.

## 0.53.0 — Native Windows play client

- After CCBoot, `gdos-agent.exe` is the play software on the PC. It is a fullscreen Gamers District client (sign-in, then Home / Games / Apps), not Chrome or Edge.
- `/play` in a browser remains for checking from Office or this Mac. Café PCs do not open a web browser for play.

## 0.52.0 — Fullscreen play client after boot

- After CCBoot, the Windows agent opens `/play` as a fullscreen app window. The player signs in on that client, then uses Home / Games / Apps tiles. It is branded Gamers District, not a cashier form.
- The desktop cover stays down while play is open so login is usable. A failed heartbeat still covers the desktop.

## 0.51.0 — Agent starts the chosen app

- After a player picks Steam, Discord, Riot, or a game on play, the next heartbeat names that launch.
- The Windows agent starts the app with a protocol URI. If the app is not installed, it prints `LAUNCH`. The Mac simulator prints `LAUNCH` and does not start a process.
- A later pick, including the same app again, is a new launch. A locked or covered PC does not start an app.

## 0.50.0 — Prepaid GD account time

- Play is paid when a GD account is recharged. Close amount on PC time-bank play is ₹0.00. Guests and postpaid starts are refused.
- A player sits at a free PC and signs in, or the cashier assigns the account. The countdown starts only after login when remaining PC time is above zero.
- Heartbeat stays LOCK until then. At zero remaining the session ends and the PC locks, unless they recharge.
- Rate card: PC ₹200/h with happy-hour ₹150 Mon–Thu 11:00–16:00 IST on `PC-1H`; same-day 3/5/8 hour packs; 25h and 100h banks; PS5 ₹200/hour package; sim 15/30/60 min packages.
- Play after login is a GD client home (Home / Games / Apps) with Steam, Discord, Riot, and games. Floor shows waiting, Recharge, or time left.

## 0.49.0 — Member PS5 and sim rates

- A membership saves PC, PS5, and racing simulator hourly rates. New sessions on those stations use the saved member rate.
- Super admin sets those rates from Office. Guests and already open sessions keep the café rate. Seed Member is ₹200.00 / hour PS5 and ₹640.00 / hour sim.

## 0.48.0 — Customer wallet

- A cashier tops up a customer wallet with cash, UPI, or card. That money is in today's takings.
- Prepaid play and the remaining bill can use the wallet. Spending from the wallet is not a second sale. A guest has no wallet.

## 0.47.0 — Membership plan from Office

- Super admin saves the Member sale price, days, and PC hourly rate from Office. New sales use those values.
- A cashier cannot change the plan. Memberships already sold keep the price and PC rate they saved.

## 0.46.0 — Renew a membership

- A cashier can sell Member again. Time is added from the current end. Today's takings include that sale.
- An expired membership starts from now. A PC session still uses the membership that covers the start.

## 0.45.0 — Member PC rate

- Office lists the Member plan. A cashier sells it to a customer for cash, UPI, or card. That sale is in today's takings.
- A new PC session for that customer uses the saved member hourly rate. Guests and an already open session keep the café rate. A cashier cannot change the plan.

## 0.44.0 — Use splits when a session moves

- Occupied time stays on the station that was in use. After a move, later time counts on the new station.
- The bill and the saved rate do not change. `CASHIER-01` is still omitted.

## 0.43.0 — Lock a PC from the floor

- A cashier locks a gaming PC on an open session. The agent covers that desktop. Billable time keeps running.
- Unlock returns the session to the player. Pause still stops the clock. A PS5 or simulator cannot be locked this way.

## 0.42.0 — Overtime sounds on the floor

- When prepaid time runs out, the floor plays a short chime and names the station.
- The chime does not repeat for that session. A paused overtime session stays quiet until it is running again.

## 0.41.0 — Paused tiles use a distinct stripe

- A paused floor tile uses a blue stripe, separate from in-session gold and overtime red.
- Pause still wins if a prepaid session is also in overtime. Ending still uses the server amount.

## 0.40.0 — Unique floor search selects the station

- When Find on floor matches one billable station, that tile is selected and the panel opens.
- Several matches still only dim the rest. A blank search does not change the selection.

## 0.39.0 — Change who is playing

- A cashier can rename a walk-in on an open session, or assign a customer, without ending the session.
- The bill, start time, and saved rate stay the same. A customer who is already playing cannot be assigned.

## 0.38.0 — Play follows the session clock

- `/play` updates time left, overtime, and the amount due from the saved session clock.
- A customer account session does the same. The cashier still closes the bill on the server.

## 0.37.0 — Due ticks in the session panel

- The open session panel updates the amount due with the same clock as the floor tile.
- End and take is ready as soon as the session is selected. Closing still uses the server amount.

## 0.36.0 — Floor occupancy and filters

- The floor shows how many billable stations are in session.
- All, In session, Free, and Attention hide tiles that do not match. Attention is a paused or overtime session.
- The cashier workstation is not counted in occupancy.

## 0.35.0 — Find a player on the floor

- The cashier types a name or station code on the floor. Matching tiles stay bright. The rest dim.
- A blank search shows every station. This does not start or move a session.

## 0.34.0 — Due ticks on the tile

- The floor tile updates the amount due with the session clock, using the rate and increment saved on that session.
- The cashier does not wait for the next server poll to see the next billed minute. Closing still uses the server amount.

## 0.33.0 — Due on the floor tile

- An open session includes the amount still due.
- The floor tile shows that rupee amount, so the cashier can see the bill without opening the panel.
- A prepaid package that is still inside purchased time shows ₹0.00. Postpaid shows the running bill, including the minimum.

## 0.32.0 — Overtime on the floor

- When prepaid time is used up, the floor tile and play screen show Overtime instead of zero time left.
- The bill still uses the saved rate for extra time. Postpaid play is unchanged.

## 0.31.0 — Find a customer by name

- A cashier finds a customer by mobile number, name, or username.
- Several matches are listed. The cashier picks one. A walk-in still needs a 10-digit mobile.

## 0.30.0 — Note on the PC

- A cashier sends a short note to the open session. The paired play screen shows it.
- An empty note clears it. The note is not a price and does not change the bill.

## 0.29.0 — Pause a session

- A cashier pauses an open session. Billable time stops. The PC locks. Play shows that the session is paused.
- Resume starts the clock again. Ending while paused still charges only the time that was played.
- A session cannot be paused twice.

## 0.28.0 — Time on the floor tile

- A postpaid tile shows elapsed time. A prepaid tile shows time left.
- The clock on the floor updates every second. Open sessions also return remaining seconds from the API.

## 0.27.0 — Name on the floor tile

- An open session includes the guest or customer name.
- The floor tile shows that name, so the cashier can see who is on each station without opening the panel.

## 0.26.0 — Move a session

- A cashier moves an open session to another free station of the same kind. The start time and saved rate stay the same.
- The old station locks. The new station unlocks. A PC cannot move onto a PS5, a busy station, or the cashier workstation.
- Use on reports follows the station the session is on now.

## 0.25.0 — Café server unreachable

- If the API cannot be reached, a paired PC play screen stays on waiting and does not keep an open session on screen.
- A play link from Office is a kiosk: the player cannot change PC.
- The cashier floor keeps the last station list and shows that the café server is unreachable. The agent still covers on a failed heartbeat.

## 0.24.0 — Agent opens play

- After the first successful heartbeat, the Windows agent opens `/play` with the same MAC address and hardware id used to pair that PC.
- A later heartbeat does not open another window. A failed heartbeat, or an unknown action, does not open play.
- On this Mac the agent prints that URL and does not open a browser.

## 0.23.0 — Pair PCs from Office

- A manager or super admin pairs a gaming PC from Office with its MAC address and hardware id.
- The floor still shows No agent, Lock, or Unlock. Office also shows the play link for that PC.
- A cashier cannot pair a PC.

## 0.22.0 — Station play view

- A paired gaming PC opens `/play` and follows the cashier session on that station, including a guest with no login.
- With no session the screen waits. When the cashier starts play it shows the station, name, and amount due. When the session ends it waits again.
- The PC identifies itself the same way as the agent. It cannot choose lock or the amount to charge.

## 0.21.0 — Player screen

- A customer signs in at `/play` and sees their open session: station, rate, time left, and the amount due.
- A walk-in with no password cannot use that screen. A guest session does not appear there.
- The customer cannot start, extend, or end the session. A staff token cannot read `/sessions/mine`.

## 0.20.0 — Peak windows in Office

- Super admin adds and removes peak rate windows from Office, not from the floor.
- A cashier on the floor still starts sessions. They cannot change a peak window.
- A new session uses the window only while it is open. Clearing it leaves the live café on the default rate.

## 0.19.0 — Station rates

- Super admin can set an hourly rate for one station from Office. Other stations keep the default.
- A session that has already started keeps the rate it started with. Clearing the override puts new sessions back on the default.
- The cashier workstation cannot have a rate. A cashier cannot set one.

## 0.18.0 — Staff deactivate

- Super admin can deactivate a cashier or manager from Office. That person cannot sign in, and an old token stops working.
- A super admin cannot deactivate their own account or the last super admin. A manager cannot deactivate staff.
- Super admin can turn the account back on. The change is written to the audit log.

## 0.17.0 — Billing increment and minimum

- Super admin can change how often a session is billed, and the minimum duration, from Office.
- A session that has already started keeps the increment and minimum it started with.
- A cashier cannot change those values.

## 0.16.0 — Office screen

- A manager or super admin can open Office from the floor.
- Super admin can add cashiers and managers, change hourly rates and package prices, and read the audit log.
- A manager can read staff and the audit log, but cannot change a price or add staff.
- A cashier stays on the floor. A package price change applies to new sessions only.

## 0.15.0 — Station use

- A café day report shows how long each billable station was occupied, in Asia/Kolkata.
- Time is the clock, not the billed duration. A session that crosses midnight is split between the two days.
- `CASHIER-01` is left out. The floor shows today's total and the selected station.

## 0.14.0 — Peak and off-peak rates

- An admin can add a weekday, weekend, or all-week rate window in Asia/Kolkata time.
- A new session uses that rate only while the window is open. An open session keeps the rate it started with.
- A package price does not change. Overlapping windows are rejected. A cashier cannot add one.

## 0.13.0 — Windows PC agent

- The PC agent asks the server on each heartbeat and applies only `LOCK` or `UNLOCK`.
- On Windows it covers the player desktop for `LOCK` and hides that cover for `UNLOCK`. A failed heartbeat keeps the cover up.
- On this Mac it prints the server action and does not cover the desktop. A physical diskless PC has not been tested.

## 0.12.0 — Station maintenance

- A manager can mark a station as maintenance or disabled, with a reason. A cashier cannot.
- That station cannot start a session or take a new reservation until it is returned to the floor.
- An open session has to be closed first. Closing a session does not clear maintenance.

## 0.11.0 — Session receipt

- A closed session has a receipt: station, guest, Kolkata times, rate, payments, and the final rupee amount.
- An open session does not have a receipt. A customer token cannot read one.
- The cashier screen shows the receipt after the session is closed.

## 0.10.0 — Station reservations

- A cashier can hold a station for a guest for 30 minutes to 12 hours.
- A second booking that overlaps that window is rejected. The next booking can start when the first one ends.
- Starting play during the hold uses that reservation. A future hold does not block play now.
- `CASHIER-01` cannot be reserved.

## 0.9.0 — Database backup

- `scripts/backup.sh` writes a SQL dump of the café database without stopping the API.
- `scripts/restore.sh` refuses to replace a database unless `GD_OS_RESTORE_CONFIRM=yes`.
- Restore does not remove the Docker volume. `docker compose down -v` is still unsafe.

## 0.8.0 — Daily takings

- Payments are totaled for the Asia/Kolkata calendar day.
- Cash, UPI, card, and free play are listed separately.
- The cashier floor shows today's total. A customer token cannot read it.

## 0.7.0 — PC agent protocol

- A manager pairs a gaming PC by MAC address and hardware id. The mapping stays on the server.
- The PC asks the server what to do. An active session means unlock. Anything else means lock.
- A Mac simulator speaks the same heartbeat. It does not lock a Windows desktop.
- The cashier floor shows No agent, Lock, or Unlock for each PC.

## 0.6.0 — Cashier screen

- Staff sign in and see the floor. The cashier workstation cannot be billed.
- A session can be started for a guest, an existing customer, or a new walk-in.
- The screen shows the amount due from the server before cash, UPI, or card is taken.
- Prepaid time can be added from the same screen. The API stores the charge.

## 0.5.0 — Session and billing engine

- One session engine covers PCs, PS5s, and simulators.
- Postpaid, prepaid hourly, prepaid packages, and free play are calculated in rupees on the server clock.
- A running session keeps the price from when it started.
- A station and a customer can each have only one active session. The cashier workstation cannot be billed.
- Ending early does not refund a prepaid package. Time past the purchased block is billed from the saved hourly rate.

## 0.4.0 — Customer accounts

- Customers register and sign in with a username and password. There is no OTP login.
- Mobile numbers are stored as 10 digits so a cashier can find a customer.
- A cashier can register a walk-in without a password.
- A customer token cannot call staff routes, and a staff token cannot open the customer profile.

## 0.3.0 — Staff login and permissions

- Staff sign in with a username and an Argon2id password hash.
- Super admin, manager, and cashier roles are stored as permissions.
- Cashiers can read stations and prices. They cannot change a price or create staff.
- Price edits record the old and new rupee amounts and an audit row.
- Login failures are rate-limited, and the placeholder `JWT_SECRET` cannot issue a token.

## 0.2.1 — Prices stored in rupees

- Hourly rates and package prices are rupees with two decimal places. ₹150 is `150.00`.
- Existing paise amounts are divided by 100 during migration `0002_prices_in_rupees`.

## 0.2.0 — Station and price catalog

- Added the PostgreSQL catalog: stations, hourly plans, packages, optional schedules, and a price change log.
- Seeded PC-01–PC-15, PS5-01–PS5-03, SIM-01, SIM-02, and CASHIER-01.
- Stored default rates in the price tables. A second seed does not overwrite an edited rate.
- The database rejects a billable cashier station and a second active default plan for the same device type.

## 0.1.0 — Day 1 foundation

- Created the GD OS repository.
- Added Docker Compose for PostgreSQL 16 and the FastAPI service, using relative paths so the same file runs on macOS and Windows.
- Added `GET /health`.
- Documented that development is on Mac and the café host is Windows.
- No schema, billing, authentication, or Windows agent yet.
