# Testing

Evidence for the current milestone only. A passing health check is not production readiness.

## Passed

| Check | Result | Evidence |
|---|---|---|
| Café PC client login and home | Passed on this Windows PC, 13 Dec 2026. `gdos-agent.exe` opened a fullscreen Gamers District window on PC-01. Login showed username, password, Log in, and Create account, with PC-01 at the bottom. `pcregister` signed in. Home filled the screen with Home / Games / Apps, remaining time, PC Register, Valorant, Play now, recent titles, and PC time left. Games listed Steam, Discord, Riot, Epic, Valorant, GTA, CS2, Dota 2, and All games. Play now started Valorant. The floor showed PC-01 IN SESSION · PC Register. Frontend tests: 32 passed. `dotnet test`: 30 passed. | `gdos-agent.exe`, `http://localhost:8000/play`, `http://localhost:8000`, `frontend/src/playCatalog.test.js`, `agent/windows/GdOs.Agent.Tests` |
| Play needs a GD account; walk-in accounts are refused | Passed on this Windows PC, 13 Dec 2026. `/play` on PC-01 asked for a GD account and offered Create account with name, mobile, username, and password. `pcregister` signed in and Home opened. PC-02 had no walk-in form. A miss search said they need to create a GD account on the PC. Search for `pcregister` found PC Register. `POST /customers` returned 422. `pytest`: 108 passed. | `http://localhost:8000`, `http://localhost:8000/play`, `backend/tests/test_customers.py` |
| Client login opens recharge on the floor | Passed on this Windows PC, 13 Dec 2026. `pcregister` signed in on paired PC-01. Within a few seconds the floor opened PC-01. Add time listed PC 1 hour, 3 hours, 5 hours, 8 hours, 25 hour bank, and 100 hour bank. Cash, UPI, and Card were on that panel with Take recharge. Play Home showed PC Register with time left. Frontend tests: 32 passed. | `http://localhost:8000`, `http://localhost:8000/play` |
| Open PC panel recharges the signed-in GD account | Passed on this Windows PC, 13 Dec 2026. PC-01 ACCOUNT TIME showed Take recharge with Cash, UPI, and Card. Pause and Resume did not ask for cash or UPI. After the hour was on the account, the clock ran: play Home counted down, the floor showed Unlock and time left. `pytest` time, play, and agent: 20 passed. | `http://localhost:8000`, `http://localhost:8000/play`, `backend/tests/test_time.py` |
| Play client creates a GD account, signs it in, and the floor shows that PC | Passed on this Windows PC, 13 Dec 2026. `/play` on paired PC-01 created `pcregister` / PC Register. The play screen showed Recharge. The floor showed PC-01 IN SESSION · PC Register · Recharge. Signing that account in again worked. Duplicate mobile returned 409. `pytest` play and customer tests passed. `dotnet test`: 29 passed. | `http://localhost:8000/play`, `backend/tests/test_play.py`, `agent/windows/GdOs.Agent.Tests/PlayClientTests.cs` |
| Windows play client loads tiles from GET /agent/apps | Passed on the Mac, 29 Nov 2026. Agent tests cover catalog JSON and home tiles from the café list. `dotnet test` was not run: this Mac has no .NET 8 SDK on PATH. | `agent/windows/GdOs.Agent.Tests/PlayClientTests.cs` |
| Play home tiles come from the café catalog | Passed on the Mac, 29 Nov 2026. `pytest` 8 passed for play apps, catalog seed, and launch URI. `npm test`: 24 passed. Live `GET /agent/apps` lists Steam, Epic, CS2, Dota 2. PC-01 pairing was not changed. | `backend/tests/test_play_apps.py`, `GET /agent/apps` |
| Agent reads gdos-agent.json and env overrides | Passed on the Mac, 29 Nov 2026. Tests are in `AgentSettingsTests`. `dotnet test` was not run: this Mac has no .NET 8 SDK on PATH. | `agent/windows/GdOs.Agent.Tests/AgentSettingsTests.cs` |
| Café floor has no booking hold or membership sale | Passed on the Mac, 29 Nov 2026. `npm test`: 23 passed. Built cashier JS has Assign PC and Take recharge, and does not contain Reserve 30 min, memberships, or Stripe. Live pairing was not changed. | `frontend/src/App.jsx`, `http://localhost:8000` |
| Windows play is native GD client software, not a browser | Passed on the Mac, 29 Nov 2026. Agent tests cover login, home tiles, and play-link identity. `dotnet test` was not run: this Mac has no .NET 8 SDK on PATH. Live PC-01 pairing was not changed. | `agent/windows/GdOs.Agent.Tests/PlayClientTests.cs`, `agent/windows/GdOs.Agent/WindowsPlayScreen.cs` |
| After boot, play is a fullscreen GD client (Home / Games / Apps) | Passed on the Mac, 29 Nov 2026. `npm test`: 23 passed. Live `/play` on PC-01 showed Sign in with your GD account, GAMERS DISTRICT, and PC-01. Pairing was not changed. `dotnet test` was not run: this Mac has no .NET 8 SDK. | `frontend/src/playCatalog.test.js`, `http://localhost:8000/play`, `agent/windows/GdOs.Agent.Tests/AgentLoopTests.cs` |
| Agent heartbeat names a play-home launch; a locked PC does not | Passed on the Mac, 29 Nov 2026. `pytest`: 92 passed. Live alembic `0016_session_launch_seq`. Simulator printed `PC-01 LOCK`. `dotnet test` was not run: this Mac has no .NET 8 SDK. | `backend/tests/test_agent.py`, `agent/simulator.py` |
| Prepaid GD account time, refuse guest/postpaid, PS5 package no overtime, walk-up Recharge, 60s leaves 3540s | Passed on the Mac, 29 Nov 2026. `pytest`: 91 passed. `npm test`: 22 passed. | `backend/tests/test_time.py`, `backend/tests/test_sessions.py`, `frontend/src/floorTile.test.js` |
| Live 0015 catalog and cashier UI | Passed on the Mac, 29 Nov 2026. Alembic `0015_prepaid_account_time`. Live PC/PS5 ₹200.00, six PC time products, `PC-01` still paired LOCK. Floor Assign PC at ₹200.00. Office PC time, no Membership heading. `/play` shows GD sign-in. | `docker compose up -d --build` without `down -v` |
| `GET /health` returns GD OS identity and a UTC timestamp | Passed on the Mac, 19 Nov 2026. | `backend/tests/test_health.py` |
| Docker Compose health on this Mac | Passed on 19 Nov 2026. | Local Docker Desktop 29.8. This does not prove a Windows reboot. |
| Catalog seed, cashier exclusion, single default price, edited price kept, pricing API reads the database | Passed on the Mac, 22 Nov 2026. `pytest`: 7 passed. | `backend/tests/test_catalog.py` against database `gdos_test` |
| Live API catalog after container start | Passed on the Mac, 22 Nov 2026. `/ready` connected. `/stations` returned 21 stations and `CASHIER-01` was not billable. | `docker compose up -d --build` |
| Prices stored and returned in rupees | Passed on the Mac, 22 Nov 2026. Live `/pricing` returned `150.00`, `250.00`, and `800.00`. Existing rows were converted by migration `0002_prices_in_rupees`. | `backend/tests/test_catalog.py` and `GET /pricing` |
| Staff login, hashed passwords, cashier price block, admin price audit, manager staff block, rate limit, placeholder JWT secret | Passed on the Mac, 22 Nov 2026. `pytest`: 16 passed. | `backend/tests/test_auth.py` |
| Customer register, login, duplicate mobile, cashier walk-in search, customer and staff tokens stay separate | Passed on the Mac, 22 Nov 2026. `pytest`: 20 passed. | `backend/tests/test_customers.py` |
| Billing rounding, price snapshot, double start, cashier station, package overtime, prepaid extension, free play, one customer per session, API minimum charge | Passed on the Mac, 22 Nov 2026. `pytest`: 34 passed. | `backend/tests/test_billing.py`, `backend/tests/test_sessions.py` |
| Live API postpaid start and immediate end on PC-15 | Passed on the Mac, 22 Nov 2026. Saved rate `150.00`, local offset `+05:30`, final and paid `2.50`. | Docker API on `http://localhost:8000` |
| Amount due before a session ends | Passed on the Mac, 22 Nov 2026. `pytest`: 35 passed. | `backend/tests/test_sessions.py` |
| Cashier screen money preview | Passed on the Mac, 22 Nov 2026. `npm test`: 4 passed. | `frontend/src/money.test.js` |
| Cashier screen: sign in, postpaid start, extend, end and take ₹2.50; prepaid hour shows due now ₹150.00 and early end keeps the paid amount | Passed on the Mac, 22 Nov 2026, in the browser at `http://localhost:8000`. `CASHIER-01` stays disabled. | Cashier screen served by the API |
| Agent pairing, heartbeat lock, unlock only during a session, cashier blocked from pairing, mismatched MAC and hardware id | Passed on the Mac, 22 Nov 2026. `pytest`: 39 passed. | `backend/tests/test_agent.py` |
| Cashier floor and Mac simulator for PC-01: No agent, then Lock, Unlock while a session is open, Lock again after payment | Passed on the Mac, 22 Nov 2026. The simulator printed `PC-01 LOCK`, then `PC-01 UNLOCK`, then `PC-01 LOCK`. This does not lock a Windows PC. | `http://localhost:8000` and `agent/simulator.py` |
| Takings follow the Kolkata midnight, split cash and UPI, and reject a customer token | Passed on the Mac, 22 Nov 2026. `pytest`: 41 passed. | `backend/tests/test_reports.py` |
| Cashier floor today total rises when a session is paid | Passed on the Mac, 22 Nov 2026. The floor moved from `Today ₹157.50` to `Today ₹160.00` after a ₹2.50 cash payment on PC-03. | `http://localhost:8000` |
| Backup, refused restore, and restore into a separate database | Passed on the Mac, 22 Nov 2026. The copy had 21 stations and the PC rate `150.00`. The live database was not replaced. | `scripts/test_backup.sh` |
| Reservation overlap, future hold does not block play now, cashier station rejected, customer token rejected, start consumes the hold | Passed on the Mac, 22 Nov 2026. `pytest`: 44 passed. | `backend/tests/test_reservations.py` |
| Cashier reserves PC-14, a second hold is rejected, then the session starts from that hold and is closed | Passed on the Mac, 22 Nov 2026. The screen showed "Reserved now for Hold check" and "already reserved", then the session closed. | `http://localhost:8000` |
| Closed session receipt, open session rejected, customer token rejected | Passed on the Mac, 22 Nov 2026. `pytest`: 46 passed. | `backend/tests/test_receipts.py` |
| Cashier screen shows the receipt after closing PC-13 | Passed on the Mac, 22 Nov 2026. The panel showed Receipt, Receipt check, cash ₹2.50, and the final ₹2.50. PC-13 was free again. | `http://localhost:8000` |
| Maintenance blocks play and a new reservation, an open session blocks the change, and a cashier is refused | Passed on the Mac, 23 Nov 2026. `pytest`: 49 passed. | `backend/tests/test_maintenance.py` |
| Manager marks PC-15 as maintenance, then returns it to the floor | Passed on the Mac, 23 Nov 2026. The tile showed MAINTENANCE and "Fan check", the start panel was gone, and Return to floor made PC-15 available again. | `http://localhost:8000` |
| Windows agent applies unlock only when the server says so, covers on failure, and reads a heartbeat | Passed on the Mac, 23 Nov 2026. `dotnet test`: 5 passed. `gdos-agent.exe` published as a 64-bit Windows program. One live heartbeat printed `PC-01 LOCK`. The Mac run did not cover a desktop. | `agent/windows` |
| Peak window prices a new session, off-peak keeps the plan rate, overlap is rejected, and a cashier cannot add a window | Passed on the Mac, 23 Nov 2026. `pytest`: 52 passed. One peak minute of ₹200.00 was ₹3.33. | `backend/tests/test_schedules.py` |
| Admin saves a weekday 18:00–23:00 window, the current rate stays ₹150.00, then the window is removed | Passed on the Mac, 23 Nov 2026. The panel listed Weekday peak at ₹200.00 and the start price stayed ₹150.00. Remove cleared it, so the live floor was not left on the peak rate. | `http://localhost:8000` |
| Station use follows the clock, splits at Kolkata midnight, bills the 60-second minimum separately, and hides the cashier | Passed on the Mac, 23 Nov 2026. `pytest`: 53 passed. Thirty seconds on PC-07 was 30 occupied seconds and a ₹2.50 bill. | `backend/tests/test_reports.py` |
| Floor shows today's use, and PC-15 moves off zero after a short session | Passed on the Mac, 23 Nov 2026. PC-15 showed Used today 0m 00s, then 0m 09s, while the bill stayed ₹2.50. PC-15 was free again. | `http://localhost:8000` |
| Cashier cannot open staff or audit, manager reads them, package price change applies to new sessions only | Passed on the Mac, 29 Nov 2026. `pytest`: 57 passed. | `backend/tests/test_office.py` |
| Super admin opens Office, sees rates, staff, and the audit log | Passed on the Mac, 29 Nov 2026. Office showed Gaming PC default ₹150.00, Super Admin · admin, and an Asia/Kolkata login line. No staff account or live price was changed. | `http://localhost:8000` |
| New minimum is 120 seconds and ₹5.00, an open session keeps ₹2.50, cashier is refused | Passed on the Mac, 29 Nov 2026. `pytest`: 58 passed. | `backend/tests/test_office.py` |
| Office shows 60-second increment and minimum, saves 120, then restores 60 | Passed on the Mac, 29 Nov 2026. The PC plan fields were 60, a save to 120 showed "Price saved", then 60 was saved again so the live café stayed on one minute. | `http://localhost:8000` |
| Deactivated cashier cannot log in or use an old token, manager is refused, own account cannot be turned off | Passed on the Mac, 29 Nov 2026. `pytest`: 59 passed. | `backend/tests/test_office.py` |
| Office lists admin as Active and does not offer Deactivate on that row | Passed on the Mac, 29 Nov 2026. Staff showed Super Admin · admin · SUPER ADMIN · Active, with no Deactivate button. Live staff accounts were not changed. | `http://localhost:8000` |
| Station override ₹180.00 bills ₹3.00 on that PC only, an open session keeps ₹2.50, cashier and CASHIER-01 are refused | Passed on the Mac, 29 Nov 2026. `pytest`: 60 passed. | `backend/tests/test_office.py` |
| Office sets PC-15 to ₹180.00, then Use default restores the café default | Passed on the Mac, 29 Nov 2026. Audit showed pricing.override_set PC-15: 180.00, then PC-15 uses the default rate again. Live PC-15 is not left on 180. | `http://localhost:8000` |
| Office adds a weekday peak then removes it; the floor has no peak form | Passed on the Mac, 29 Nov 2026. PC-15 on the floor showed ₹150.00 / hour and no peak panel. Office listed Weekday peak · 18:00–23:00 · ₹200.00, then Remove left no window. | `http://localhost:8000` |
| A customer sees only their open session; staff and another customer cannot | Passed on the Mac, 29 Nov 2026. `pytest`: 61 passed. Postpaid on PC-12 showed due ₹2.50. | `backend/tests/test_play.py` |
| `/play` is a customer sign-in, not the cashier floor | Passed on the Mac, 29 Nov 2026. The page title was GD OS Play, with Username, Password, and Sign in. No station tiles. | `http://localhost:8000/play` |
| Station play waits, then shows a guest session, then waits again | Passed on the Mac, 29 Nov 2026. `pytest`: 62 passed. PC-01 showed Waiting, then Play guest ₹2.50 pay at the end, then Waiting after cash close. | `http://localhost:8000/play` and `backend/tests/test_play.py` |
| GET /stations returns the paired MAC on PC-01, cashier cannot pair | Passed on the Mac, 29 Nov 2026. `pytest`: 62 passed. | `backend/tests/test_agent.py` |
| Office lists PC-01 as paired with a Play link, and PC-02 as no agent | Passed on the Mac, 29 Nov 2026. PC agents showed PC-01 · lock with Play, and PC-02 · no agent. Live pairing was not changed. | `http://localhost:8000` |
| Agent opens play once after a successful heartbeat, not after a failed one | Passed on the Mac, 29 Nov 2026. `dotnet test`: 7 passed. | `agent/windows` |
| One live heartbeat prints the play URL and PC-01 LOCK | Passed on the Mac, 29 Nov 2026. The Mac run printed the `/play` URL, then `PC-01 LOCK`. It did not open a browser. Live pairing was not changed. | `dotnet run --project GdOs.Agent -- --once` |
| Play waits when the café server is down, and a kiosk link cannot change PC | Passed on the Mac, 29 Nov 2026. `npm test`: 8 passed. PC-01 showed Waiting with no Change PC. After `docker compose stop api` it still waited and showed unreachable. After `docker compose start api` it waited again without unreachable. Postgres was not removed. | `http://localhost:8000/play` and `frontend/src/playState.test.js` |
| A session keeps its rate when moved; busy and PS5 targets are refused | Passed on the Mac, 29 Nov 2026. `pytest`: 65 passed. One minute after the move still billed ₹2.50. | `backend/tests/test_sessions.py` |
| Floor moves PC-15 onto PC-14, then cash close | Passed on the Mac, 29 Nov 2026. PC-15 went IN SESSION, Move session sent it to PC-14, receipt PC-14 · Move check cash ₹2.50. Both PCs were free again. | `http://localhost:8000` |
| Active sessions name the guest and the customer | Passed on the Mac, 29 Nov 2026. `pytest`: 66 passed. | `backend/tests/test_sessions.py` |
| Floor tile shows the guest name, then clears it after close | Passed on the Mac, 29 Nov 2026. PC-15 showed IN SESSION · No agent · Tile name, then AVAILABLE · No agent after cash close. | `http://localhost:8000` |
| Postpaid remaining is null; prepaid remaining is the unused package time | Passed on the Mac, 29 Nov 2026. `pytest`: 67 passed. `npm test`: 11 passed. | `backend/tests/test_sessions.py` and `frontend/src/floorTile.test.js` |
| Floor tile shows elapsed time on a postpaid session | Passed on the Mac, 29 Nov 2026. PC-15 showed IN SESSION · No agent · Clock check · 0m 10s, then cash close ₹2.50. | `http://localhost:8000` |
| A 60-second pause in three minutes of wall time bills ₹5.00 | Passed on the Mac, 29 Nov 2026. `pytest`: 69 passed. `npm test`: 13 passed. | `backend/tests/test_sessions.py` |
| Floor pauses PC-15, then resume, then cash close | Passed on the Mac, 29 Nov 2026. The tile showed Pause check · Paused · 0m 00s and Resume. After Resume it showed 0m 06s and Pause. Cash close ₹2.50. PC-15 was free. | `http://localhost:8000` |
| Cashier note is stored, trimmed, and rejected when too long | Passed on the Mac, 29 Nov 2026. `pytest`: 70 passed. | `backend/tests/test_sessions.py` and `backend/tests/test_play.py` |
| Play on PC-01 shows the cashier note, then the session closes | Passed on the Mac, 29 Nov 2026. Play showed Come to the desk. and Desk note. Cash close ₹2.50. Live pairing was not changed. | `http://localhost:8000/play` |
| Cashier finds a customer by name or username, and a miss is an empty list | Passed on the Mac, 29 Nov 2026. `pytest`: 71 passed. | `backend/tests/test_customers.py` |
| Floor Find customer by name lists Search check | Passed on the Mac, 29 Nov 2026. Customer search for Search showed Search check. No session was started. | `http://localhost:8000` |
| Prepaid remaining is zero after the package start is in the past | Passed on the Mac, 29 Nov 2026. `pytest`: 72 passed. `npm test`: 14 passed. | `backend/tests/test_sessions.py` and `frontend/src/floorTile.test.js` |
| Active sessions include the amount due | Passed on the Mac, 29 Nov 2026. `pytest`: 73 passed. `npm test`: 14 passed. | `backend/tests/test_sessions.py` and `frontend/src/floorTile.test.js` |
| Floor tile shows the amount due, then cash close | Passed on the Mac, 29 Nov 2026. PC-15 showed IN SESSION · No agent · Due tile · 0m 57s · ₹2.50, then ₹5.00 after the second minute. Receipt PC-15 · Due tile cash ₹5.00. PC-15 was free. | `http://localhost:8000` |
| Tile due steps with the billing increment on the session clock | Passed on the Mac, 29 Nov 2026. `pytest`: 73 passed. `npm test`: 16 passed. | `frontend/src/floorTile.test.js` and `frontend/src/money.test.js` |
| Floor tile steps from ₹2.50 to ₹5.00 on the clock, then cash close | Passed on the Mac, 29 Nov 2026. PC-15 showed Tick due · 0m 01s · ₹2.50, then 1m 11s · ₹5.00 without waiting for a new poll. Cash close ₹5.00. PC-15 was free. | `http://localhost:8000` |
| Floor finder matches a station code or a player name | Passed on the Mac, 29 Nov 2026. `pytest`: 73 passed. `npm test`: 17 passed. | `frontend/src/floorTile.test.js` |
| Floor Find on floor keeps matching tiles bright | Passed on the Mac, 29 Nov 2026. Search PC-15 left PC-15 bright and PC-01 dim. Search Floor with guest Floor find left only PC-15 bright. Cash close ₹2.50. PC-15 was free. | `http://localhost:8000` |
| Floor occupancy and filters hide tiles that do not match | Passed on the Mac, 29 Nov 2026. `pytest`: 73 passed. `npm test`: 18 passed. | `frontend/src/floorTile.test.js` |
| Floor occupancy and In session / Free filters | Passed on the Mac, 29 Nov 2026. Empty In session showed No stations in this view. After starting PC-15 it showed In session 1 of 20 and only PC-15. Free hid PC-15. Cash close ₹2.50. Occupancy returned to 0 of 20. | `http://localhost:8000` |
| Session panel End and take uses the session clock | Passed on the Mac, 29 Nov 2026. `pytest`: 73 passed. `npm test`: 18 passed. | `frontend/src/floorTile.test.js` |
| Session panel End and take is ready immediately | Passed on the Mac, 29 Nov 2026. PC-15 Panel due at 0m 04s showed Due ₹2.50 of ₹2.50 and End and take ₹2.50 without waiting for a due poll. Receipt cash ₹2.50. PC-15 was free. | `http://localhost:8000` |
| Play follows the session clock for overtime and due | Passed on the Mac, 29 Nov 2026. `pytest`: 73 passed. `npm test`: 19 passed. | `backend/tests/test_play.py` and `frontend/src/floorTile.test.js` |
| Paired play shows due on the session clock, then waits | Passed on the Mac, 29 Nov 2026. PC-01 play showed Play clock, Pay at the end, ₹2.50. After cash close ₹2.50 it showed Waiting for the cashier. Live pairing was not changed. | `http://localhost:8000/play` |
| Cashier can rename a walk-in or assign a customer on an open session | Passed on the Mac, 29 Nov 2026. `pytest`: 74 passed. `npm test`: 19 passed. | `backend/tests/test_sessions.py` |
| Floor rename updates the tile, then cash close | Passed on the Mac, 29 Nov 2026. PC-15 started as Old name, then showed New name. Panel had Save name and Assign customer. Receipt PC-15 · New name cash ₹2.50. PC-15 was free. | `http://localhost:8000` |
| Unique floor search selects that station | Passed on the Mac, 29 Nov 2026. `pytest`: 74 passed. `npm test`: 19 passed. | `frontend/src/floorTile.test.js` |
| Find on floor PC-15 opens the PC-15 start panel | Passed on the Mac, 29 Nov 2026. Typing PC-15 selected that tile and showed Start session for PC-15. No session was started. | `http://localhost:8000` |
| A paused tile uses a distinct stripe | Passed on the Mac, 29 Nov 2026. `pytest`: 74 passed. `npm test`: 20 passed. | `frontend/src/floorTile.test.js` |
| Floor PC-15 pause uses the blue stripe, then cash close | Passed on the Mac, 29 Nov 2026. PC-15 class was `tile IN_SESSION selected paused` with inset `rgb(108, 180, 212)`. Receipt cash ₹2.50. PC-15 was free. | `http://localhost:8000` |
| Overtime chime fires once when prepaid time runs out | Passed on the Mac, 29 Nov 2026. `pytest`: 74 passed. `npm test`: 21 passed. | `frontend/src/floorTile.test.js` |
| Floor names PC-15 overtime after a one-minute prepaid, then cash close | Passed on the Mac, 29 Nov 2026. After 60 purchased seconds the tile showed Overtime and the notice PC-15 overtime. Close paid ₹5.00. PC-15 was free. | `http://localhost:8000` |
| Cashier lock covers a PC without pausing | Passed on the Mac, 29 Nov 2026. `pytest`: 76 passed. `npm test`: 23 passed. | `backend/tests/test_sessions.py` and `backend/tests/test_agent.py` |
| Floor locks PC-01, heartbeat stays LOCK, then unlock and cash close | Passed on the Mac, 29 Nov 2026. Tile showed Locked and 0m 19s with Unlock PC. Heartbeat LOCK while billed, UNLOCK after Unlock PC, LOCK after close ₹2.50. Live pairing was not changed. | `http://localhost:8000` |
| Utilisation splits occupied time across a move | Passed on the Mac, 29 Nov 2026. `pytest`: 77 passed. `npm test`: 23 passed. Forty seconds on PC-05 and sixty on PC-06. | `backend/tests/test_reports.py` |
| Floor move PC-15 to PC-14 splits use, then cash close | Passed on the Mac, 29 Nov 2026. Stays were PC-15 13s and PC-14 13s. Close paid ₹2.50. Both PCs were free. Live pairing was not changed. | `http://localhost:8000` |
| Member PC sessions use the saved member rate | Passed on the Mac, 29 Nov 2026. `pytest`: 81 passed. `npm test`: 23 passed. Guest still ₹2.50. Member PC minute ₹2.00. Cashier cannot patch the plan. | `backend/tests/test_memberships.py` |
| Floor sells Member and bills PC-15 at ₹120 / hour | Passed on the Mac, 29 Nov 2026. Membership ₹999.00 cash. PC-15 member session closed ₹2.00. Office listed Member · 30 days · ₹999.00 · PC ₹120.00 / hour. Live café rates and pairing were not changed. | `http://localhost:8000` |
| Renewing a membership extends from the current end | Passed on the Mac, 29 Nov 2026. `pytest`: 83 passed. `npm test`: 23 passed. A second sale starts when the current membership ends. An expired membership starts from now. | `backend/tests/test_memberships.py` |
| Floor renews Member for Member live | Passed on the Mac, 29 Nov 2026. Notice Renewed Member to Member live for ₹999.00. Today became ₹2052.50 cash. Coverage end 28 Jan 2027. PC-15 stayed free. Live café rates and pairing were not changed. | `http://localhost:8000` |
| Office membership plan change applies to new sales only | Passed on the Mac, 29 Nov 2026. `pytest`: 84 passed. `npm test`: 23 passed. New sale uses the new plan. Already sold memberships keep ₹999.00 and ₹120.00. Cashier and manager cannot patch. | `backend/tests/test_memberships.py` |
| Office saves Member then restores ₹999.00 | Passed on the Mac, 29 Nov 2026. Saved ₹888.00, then ₹999.00. Audit showed price 999.00 -> 888.00 and 888.00 -> 999.00. Days 30, PC ₹120.00, increment 60, PC-01 pairing unchanged. | `http://localhost:8000` |
| Wallet top-up is takings and session spend is not | Passed on the Mac, 29 Nov 2026. `pytest`: 86 passed. `npm test`: 23 passed. Top-up ₹100.00 cash. Prepaid minute from wallet ₹2.50. Takings count the top-up, not the spend. Guest cannot use wallet. | `backend/tests/test_wallet.py` |
| Floor tops up Wallet live and closes PC-15 from the wallet | Passed on the Mac, 29 Nov 2026. Top-up ₹100.00 cash. Close ₹2.50 from wallet. Balance ₹97.50. Today ₹2152.50 cash. WALLET takings line ₹100.00. No WALLET session line. PC-15 free. Pairing unchanged. | `http://localhost:8000` |
| Member PS5 and sim sessions use the saved member rates | Passed on the Mac, 29 Nov 2026. `pytest`: 87 passed. `npm test`: 24 passed. Member PS5 minute ₹3.33. Member sim minute ₹10.67. Guest PS5 ₹4.17. Guest sim ₹13.33. | `backend/tests/test_memberships.py` |
| Floor shows member PS5 rate and live Member play bills it | Passed on the Mac, 29 Nov 2026. Start panel showed ₹200.00 / hour · Member. Closed PS5-01 ₹3.33, SIM-01 ₹10.67, guest PS5-02 ₹4.17. Office Member 30 / ₹999.00 / PC ₹120 / PS5 ₹200 / sim ₹640. Saved 180/720 then restored. Today ₹2170.67 cash. Pairing unchanged. | `http://localhost:8000` |

## Not run

- Billing calculations
- Pricing snapshots
- Double-session prevention
- Server restart recovery
- Database restore
- Offline operation
- Physical diskless PC lock/unlock
- 8–12 hour stability

## How to run

From `backend/` with the virtualenv installed:

```bash
pytest
```

The health test uses FastAPI's in-process client. It does not need Docker or Windows.
| Live staff login | Passed on the Mac, 22 Nov 2026. `/pricing` without a token returned 401. Login as `admin` returned `SUPER_ADMIN`. The same token read the PC rate `150.00`. |
| Live customer registration | Passed on the Mac, 22 Nov 2026. `POST /customers/register` returned 201. `GET /customers/me` returned mobile `9988776655`. `POST /customers/otp/request` returned 404. |
