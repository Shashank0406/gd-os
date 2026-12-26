# API documentation

Base URL in development: `http://localhost:8000`

## GET /health

Liveness probe. It does not check PostgreSQL. The screens use this LAN; if the request does not reach the API they show that the café server is unreachable.

Response `200`:

```json
{
  "status": "ok",
  "service": "gd-os",
  "product": "Gamers District Operating System",
  "time_utc": "2026-11-19T05:30:00+00:00"
}
```

`time_utc` is the server clock in UTC.

## GET /ready

Checks that PostgreSQL accepts a query.

```json
{"status": "ok", "database": "connected"}
```

## POST /auth/login

Staff username and password. Returns a bearer token. The password is checked with Argon2id. Unknown users and wrong passwords return the same `401` message. After 5 failures from the same address within 5 minutes, the route returns `429`.

`JWT_SECRET` must be set to a value other than `change-me`. A shift token lasts 12 hours.

## POST /customers/register

Public on the café LAN. Body: `username`, `password`, `display_name`, `mobile`, and optional `email`. The password is hashed with Argon2id. When SMTP is configured and an email is stored, the response is `needs_verification` and no token is issued until `POST /customers/verify-email`. Otherwise the response includes a customer token.

## POST /customers/login

Username or email, plus password, for a GD account. Play needs that account. An account with no username or password cannot sign in. Unknown users and wrong passwords return the same `401`. An unverified email returns `403` when SMTP is configured.

## GET /customers/auth-options

Public. Tells the play and booking screens whether Google sign-in and email verification are configured.

## POST /customers/google

Body: Google `id_token`, and `mobile` when this Google account is new. Returns a customer token. A new Google account without a mobile returns `needs_mobile`.

## POST /customers/verify-email

Body: `token` from the email link. Marks the email verified and returns a customer token.

## POST /customers/verify-email/resend

Body: `email`. Sends another verification link when that account still needs one.

## GET /customers/me

Requires a customer token. A staff token is rejected. The row includes username, name, mobile, email, wallet, remaining PC time, and member-since time.

## PATCH /customers/me

Requires a customer token. Body may include `display_name`, `mobile`, and `email`. A mobile or email already on another account is refused. Changing email clears verification until the new address is confirmed.

## POST /customers/me/password

Requires a customer token. Body: `new_password` and, when the account already has a password, `current_password`. A Google-only account can set a password while signed in.

## GET /customers/me/time

Requires a customer token. Returns remaining PC time plus active and past time packs.

## GET /customers/me/orders

Requires a customer token. Lists that account's time purchases, wallet top-ups and spends, and snack or drink sales.

## POST /customers/me/google

Requires a customer token. Body: Google `id_token`. Links that Google account when the Google email matches this GD account, or when this account has no email yet.

## POST /customers/me/verify-email/resend

Requires a customer token. Sends another verification link when this account still needs one.

## POST /customers

Requires `customers.write`. Walk-in and temporary accounts are refused. A player creates a GD account with `POST /customers/register`.

## GET /customers/search

Requires `customers.read`. Query `q` or `mobile`. A 10-digit Indian mobile (including `+91`) returns that GD account when it can sign in. Any other query matches display name or username, up to eight active accounts that have a username and password. No match is an empty list, not 404. Each row includes an active membership name and member PC, PS5, and sim rates when one is in force. The end date is the last queued day when the cashier has already renewed. Each row includes the wallet balance.

## GET /memberships

Requires `pricing.read`. Lists active membership plans, including the monthly price and the member PC, PS5, and sim hourly rates.

## PATCH /memberships/{id}

Requires `pricing.write`. Body may include `price_rupees`, `pc_hourly_rate_rupees`, `ps5_hourly_rate_rupees`, `sim_hourly_rate_rupees`, and `duration_days`. Super admin can save this from Office. A cashier or manager is refused. Already sold memberships and open sessions keep the rates they saved.

## POST /customers/{id}/memberships

Requires `customers.write`. Body: `plan_code` and `payment_method`. Starts now and lasts the plan days. If the customer already has a membership, the new days start when that membership ends. An expired membership starts from now. Each sale is recorded in daily takings.

## POST /customers/{id}/wallet

Requires `customers.write`. Body: `amount_rupees` and `payment_method` as cash, UPI, or card. Adds that amount to the wallet. The top-up is in daily takings as station code `WALLET`. Zero or a guest is refused.

## GET /sessions/mine

Requires a customer token. Returns the customer's open session, the amount due, and prepaid time left when there is a purchased duration. The row includes the saved increment and start time so `/play` can step the clock. No open session returns `404`. A staff token is rejected. The customer cannot start or end the session from this route.

## POST /sessions

Requires `sessions.operate`. Starts a session on an available customer station. `CASHIER-01` is rejected. `billing_mode` is `POSTPAID`, `PREPAID`, or `FREE_PLAY`. Prepaid hourly needs `duration_seconds` and a payment method. A package needs `package_code`. `payment_method` may be `WALLET` when a customer has enough balance. A guest cannot use the wallet. If a reservation covers the start time, `reservation_id` is required unless the signed-in GD account is the customer on that hold. The response includes the saved hourly rate and the start time in UTC and Asia/Kolkata.

## GET /sessions/{id}/due

Requires `sessions.read`. Returns the current bill, the amount already paid, and the balance still to collect. This does not close the session. Times use the server clock. The local time is Asia/Kolkata.

## GET /sessions/{id}/receipt

Requires `sessions.read`. Returns the station, guest or customer, local start and end, hourly rate, each payment, and the final amount. An open session returns 409.

## POST /sessions/{id}/move

Requires `sessions.operate`. Moves an open session to another free billable station of the same device type. The start time and saved rate do not change. A reserved, busy, or cashier station is rejected.

## POST /sessions/{id}/pause

Requires `sessions.operate`. Stops billable time and locks that PC. Play shows that the session is paused. A second pause is rejected.

## POST /sessions/{id}/resume

Requires `sessions.operate`. Starts billable time again and unlocks the PC if that station has this session.

## POST /sessions/{id}/lock

Requires `sessions.operate`. Covers that gaming PC while the session stays open and billable. A second lock, a closed session, or a PS5 or simulator is rejected.

## POST /sessions/{id}/unlock

Requires `sessions.operate`. Removes the floor lock. The PC unlocks if the session is still open and not paused.

## POST /sessions/{id}/message

Requires `sessions.operate`. Sets a short note on the open session, shown on `/play` for that PC. Whitespace is trimmed. Empty text clears the note. More than 200 characters is rejected.

## POST /sessions/{id}/player

Requires `sessions.operate`. Sets who is playing on an open session. Send either `guest_label` or `customer_id`, not both. The start time and saved rate do not change. A customer who already has an open session is rejected.

## POST /sessions/{id}/extend

Adds time on a prepaid or postpaid session. A prepaid extension is charged immediately from the saved hourly rate. A postpaid extension only moves the planned end. An ACCOUNT TIME PC session is refused. That player is recharged with `POST /customers/{id}/time`.

## POST /sessions/{id}/end

Closes the session using the server clock. The final rupee amount uses the price saved at the start. The balance is recorded as cash, UPI, or card.

## GET /sessions/active

Requires `sessions.read`. Lists sessions that are still open. Each row includes `holder_name` for the guest or the customer, and `customer_id` when a GD account is on that session. `remaining_seconds` is set on prepaid play and is null on postpaid. Zero remaining time is overtime; extra play is billed from the saved rate. `balance_rupees` is the amount still due at the server clock, using the same rules as `GET /sessions/{id}/due`. Open rows also include the saved `billing_increment_seconds`, `minimum_duration_seconds`, and `package_price_rupees` so the floor tile can step the due amount with the clock. The amount stored at close still comes from the server. After a player signs in on a paired PC, that row is the open ACCOUNT TIME session the cashier recharges with `POST /customers/{id}/time`.

## POST /stations/{code}/status

Requires `stations.manage`. Body: `status` of `MAINTENANCE`, `DISABLED`, or `AVAILABLE`. Maintenance and disabled need a `reason`. An open session returns 409. `CASHIER-01` returns 422. A cashier returns 403. Returning a station to `AVAILABLE` clears the reason.

## GET /auth/me

Requires a staff token. Returns the username and role.

## POST /stations/{code}/agent

Requires `stations.manage`. A manager pairs a gaming PC from Office. PS5s, simulators, and `CASHIER-01` are rejected. The MAC address and hardware id must not already belong to another station. `GET /stations` includes those values for a paired PC.

## POST /agent/heartbeat

No staff token. The body is the PC's MAC address and hardware id. The response is `LOCK` or `UNLOCK`. `UNLOCK` means that station has an active session that is not paused and not locked from the floor. When the player has started an app on play, `launch`, `launch_seq`, and `launch_uri` name that pick so the agent can start it. A PC cannot send the amount to charge or the action it wants. After this succeeds, the Windows agent opens the native play client with the same identity. It does not start a web browser.

## POST /agent/play

No staff token. Same body as the heartbeat. Returns `LOCK` with no session, or `UNLOCK` with the holder name, holder username, and remaining PC time for the session on that paired PC. An open session includes the saved increment and start time so `/play` can step the clock. A mismatched MAC and hardware id is rejected. The PC cannot choose the amount.

## POST /agent/play/login

Customer token. Body is the paired MAC and hardware id. If that PC has no open session, this starts one for the signed-in GD account. The countdown starts when the account has PC time. An account already on another PC is refused.

## POST /agent/play/lock

Customer token. Body is the paired MAC and hardware id. Locks that PC for the signed-in account. The session stays open, time keeps running, and the agent covers play until unlock.

## POST /agent/play/unlock

Customer token. Body is the paired MAC and hardware id. Clears a player lock when the token belongs to the account on that PC. Another account is refused.

## POST /agent/play/logout

Customer token. Body is the paired MAC and hardware id. Ends the open session on that PC when it belongs to the signed-in account. The station returns to available. Signing out with no open session is accepted. Another account's session is refused. A player-locked PC refuses sign-out until it is unlocked.

## POST /agent/play/launch

Customer token. Body is the paired MAC, hardware id, and `app` from `GET /agent/apps`. The next heartbeat includes that launch and its URI. Without remaining PC time this returns 409.

## GET /agent/apps

No staff token. The active Home / Games / Apps tiles for the PC client.

## GET /booking/link

No token. Returns the café name and the LAN `/book` URL for this server. If the request host is localhost, the URL uses the saved café LAN address.

## GET /booking/qr.svg

No token. SVG QR for the LAN `/book` URL.

## GET /booking/stations

Customer token. Billable stations that can be held.

## GET /booking/mine

Customer token. Upcoming holds for that GD account.

## POST /booking

Customer token. Holds a station on that account. `starts_at` is an ISO time. `duration_seconds` is from 1800 to 43200. Two upcoming holds per account is the limit.

## POST /booking/{id}/cancel

Customer token. Cancels that account's scheduled hold.

## POST /reservations

Requires `sessions.operate`. Holds a billable station for a guest or customer. `starts_at` is an ISO time. `duration_seconds` is from 1800 to 43200. Overlapping holds on the same station return 409. The cashier workstation is rejected.

## GET /reservations

Requires `sessions.read`. Lists scheduled holds that have not ended, through the next two days. Times are UTC and Asia/Kolkata.

## POST /reservations/{id}/cancel

Requires `sessions.operate`. Cancels a scheduled hold.

## GET /reports/utilisation

Requires `sessions.read`. Optional `date` is `YYYY-MM-DD` in Asia/Kolkata. Each billable station has `occupied_seconds` for that day. An open session is counted up to the server clock. A session that crosses midnight is split. A move splits occupied time across the stations that were used. `CASHIER-01` is omitted. Occupied time is not the billed duration.

## GET /reports/day

Requires `audit.read`. Managers and the owner can open it. A cashier receives `403`. Optional `date` is `YYYY-MM-DD` in the café timezone. The body has the day’s takings, occupancy percent against elapsed billable station time, revenue for each local hour, revenue grouped by time pack, membership, wallet top-up, snack or drink, or station session, and staff audit actions for that day.

## GET /reports/takings

Requires `sessions.read`. Optional `date` is `YYYY-MM-DD`. When it is omitted, the date is today in Asia/Kolkata. The total is the sum of session payments, membership sales, wallet top-ups, PC time packs, and snack or drink sales recorded on that local day. A payment just before midnight stays on that day, and one at midnight belongs to the next day. Membership sales use station code `MEMBER`. Wallet top-ups use station code `WALLET`. Spending from a wallet is not counted again.

## GET /pos/items

Requires `pricing.read`. Active snacks and drinks. The owner also sees hidden items.

## POST /pos/items

Requires `pricing.write`. Body: `code`, `name`, `category` (`SNACK` or `DRINK`), and `price_rupees`.

## PATCH /pos/items/{id}

Requires `pricing.write`. Can change name, category, price, or hide the item.

## POST /pos/sales

Requires `sessions.operate`. Body: `item_code`, `quantity` from 1 to 20, `payment_method`, and optional `session_id` or `customer_id`. A session sale copies that session’s GD account when one is present. Wallet needs that account. The play bill is unchanged. Cash, UPI, and card count in takings. A wallet sale does not count again.

## GET /venue

Public on the café LAN so sign-in and the play client can show the café name. Returns `cafe_name`, `timezone`, `currency_code`, `currency_symbol`, and `payment_methods`.

## PATCH /venue

Requires `pricing.write`. Super admin can change café name, timezone, currency, symbol, and payment methods. A cashier or manager receives `403`. Unknown timezones are refused.

## POST /stations

Requires `stations.manage`. Body: `code`, `display_name`, and `device_type` (`PC`, `PS5`, `RACING_SIMULATOR`, or `ADMIN_WORKSTATION`). A duplicate code returns `409`. A new gaming station is billable. An admin workstation is not.

## GET /stations

Requires a staff token with `stations.read`. Returns the café stations, including any added from Office. `CASHIER-01` has `is_billable: false` and `is_customer_station: false`.

## GET /time-products

Requires `pricing.read`. Each PC time pack includes `price_rupees`, `current_price_rupees`, and `happy_hour_open`. The floor Add time list uses the current price.

## GET /pricing

Requires `pricing.read`. `hourly_rate_rupees` and `price_rupees` are rupee strings with two decimal places, such as `"150.00"`. `happy_hour_open` follows the café timezone.

## POST /pricing/plans/{id}/schedules

Requires `pricing.write`. Body: `label`, `days_of_week` as Monday `1` through Sunday `7`, `start_local_time`, `end_local_time`, and `hourly_rate_rupees`. Times are Asia/Kolkata and the end is exclusive. An overlap on the same plan returns 409. A cashier returns 403. Super admin sets these from Office.

A new session uses the matching schedule rate. Outside every window it uses the plan rate. A session that has already started keeps its saved rate. Package prices are unchanged.

## POST /pricing/schedules/{id}/deactivate

Requires `pricing.write`. The window stops applying to new sessions.

## PATCH /pricing/plans/{id}

Requires `pricing.write`. Body may include `hourly_rate_rupees`, `billing_increment_seconds`, and `minimum_duration_seconds`. A change applies to new sessions only. Previous values are stored in `price_change_log` and `audit_logs`. A cashier token receives `403`.

## PATCH /pricing/packages/{id}

Requires `pricing.write`. Body: `{"price_rupees": "275.00"}`. New sessions use the new package price. A session that already started keeps the saved package price. A cashier or manager receives `403`.

## POST /pricing/stations/{id}/override

Requires `pricing.write`. Body: `{"hourly_rate_rupees": "180.00"}`. That station uses this rate for new sessions. Other stations keep the default. `CASHIER-01` is rejected. A cashier or manager receives `403`.

## POST /pricing/stations/{id}/override/clear

Requires `pricing.write`. New sessions on that station use the default rate again.

## GET /staff

Requires `staff.read`. Super admins and managers can list staff. Cashiers cannot. The response does not include passwords.

## POST /staff

Requires `staff.write`, which only the super admin role has. Creates a manager or cashier. Only a super admin can create another super admin. The response does not include the password.

## POST /staff/{id}/deactivate

Requires `staff.write`. Sets `is_active` to false. That person cannot sign in, and an existing token is rejected. You cannot deactivate your own account or the last super admin. A cashier or manager receives `403`.

## POST /staff/{id}/reactivate

Requires `staff.write`. Turns the account back on. You cannot change your own account.

## GET /audit

Requires `audit.read`. Super admins and managers can read it. Cashiers cannot. Times are UTC and the café timezone (`created_at_local`).
