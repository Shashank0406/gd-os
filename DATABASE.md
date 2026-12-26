# Database

PostgreSQL 16 is the system of record. It runs in Docker on the development Mac and on the café Windows server. The data directory is the named volume `gd_os_pgdata`, which survives a container restart.

The API container runs `alembic upgrade head` and the seed on startup.

Migrations:

- `0001_stations_and_pricing` creates the catalog tables.
- `0002_prices_in_rupees` stores amounts as rupees.
- `0003_staff_auth` adds roles, permissions, users, and audit logs.
- `0004_customers` adds customer accounts. Login is username and password. Mobile is stored for cashier lookup.
- `0005_sessions` adds sessions, extensions, and payments. Active sessions are unique per station and per customer. A cashier may change `station_id` on an open session when moving play to another station of the same kind.
- `0006_station_agents` pairs one gaming PC to a MAC address and a hardware id. A manager sets that pair from Office. `GET /stations` returns those values for a paired PC.
- `0007_reservations` holds a station for a time range. Scheduled holds on one station cannot overlap.
- `0008_session_pause` adds `pause_seconds` and `paused_at` on a session. Billable time is wall time minus pause.
- `0009_session_message` stores one cashier note on the open session for the play screen.
- `0010_session_screen_lock` stores `screen_locked` on a session. The agent covers that PC while the bill keeps running.
- `0011_session_stays` records each station a session occupied. A move closes the old stay and opens a new one.
- `0012_memberships` stores membership plans and sold memberships. Seed `MEMBER` is 30 days, ₹999.00, PC ₹120.00 / hour.
- `0013_wallets` stores `customers.wallet_balance_rupees` and `wallet_entries`. A top-up is takings. A spend is not.
- `0014_member_device_rates` adds PS5 and sim hourly rates on the plan and on each sold membership. Seed is ₹200.00 / hour PS5 and ₹640.00 / hour sim.
- `0015_prepaid_account_time` stores PC time products and account time lots.
- `0016_session_launch_seq` counts play-home picks so the agent can start the same app twice.
- `0017_play_apps` stores the café play catalog.
- `0018_launcher_phase` and `0019_play_recents` store launcher tiles and recent play-home picks.
- `0020_venue_settings` stores one café row: name, timezone, currency, symbol, and payment methods. Seed is Gamers District, Asia/Kolkata, INR, ₹, and cash, UPI, and card.
- `0021_pos` stores snack and drink items and sales. A sale can attach to a session. Seed is water ₹20, cola ₹40, tea ₹25, and chips ₹30.
- `0022_customer_booking` lets a GD account hold a station without a staff actor. `reservations.staff_user_id` can be empty on that self-booked hold.
- `0023_venue_lan_host` stores the café LAN address used when a booking QR would otherwise say localhost.
- `0024_customer_email_google` stores customer email, verification time, Google subject, and email verification tokens.
- `0025_session_player_lock` stores `player_locked` on a session. The player stays signed in, time keeps running, and the password unlocks the PC.

Tables in this migration:

- `stations`
- `pricing_plans`
- `packages`
- `pricing_schedules` stores peak, off-peak, weekday, or weekend rates, set from Office. Days are Monday `1` through Sunday `7`. The clock is Asia/Kolkata. A new session copies the matching rate. An open session is not repriced.
- `price_change_log`

Amounts are `numeric(12,2)` rupees. Seeded once, and not overwritten if you run the seed again:

| Code | Type | Billable | Default hourly rate |
|---|---|---|---|
| PC-01 … PC-15 | PC | yes | ₹200.00 |
| PS5-01 … PS5-03 | PS5 | yes | ₹200.00 |
| SIM-01, SIM-02 | Racing simulator | yes | ₹800.00 |
| CASHIER-01 | Admin workstation | no | none |

PC time is sold as `time_products` lots on the GD account (`PC-1H` through `PC-100H`). PS5 is `PS5-1H` ₹200. Sim packages are 15/30/60 minutes plus a happy-hour 30 minute SKU. Session close for PC lots is ₹0.00; money is the recharge line (`TIME` in takings). `sessions.launch_seq` counts play-home picks so the agent can start the same app twice.

`CASHIER-01` fails a database check if it is marked billable or as a customer station. A pricing plan cannot use the admin workstation device type. Each device type has one active default plan. A station may have one override plan, set from Office. Clearing it sets `is_active` false so new sessions read the default again.

Staff roles are `SUPER_ADMIN`, `MANAGER`, and `CASHIER`. A user has one role. Permissions are rows, so a manager can read staff and audit records without changing prices. `users.is_active` is set false when a super admin deactivates an account. Login and staff tokens check that flag. The last active super admin cannot be turned off.

Takings are not a separate table. They are the `payments` rows for one café local calendar day. Session timestamps are `timestamptz` in UTC.

A receipt is not a separate table. It is a closed session plus the payments recorded for it.

`MAINTENANCE` and `DISABLED` are station statuses. They are set by a manager and stored on `stations`, with `maintenance_reason`. Ending a session sets the station back to `AVAILABLE` only when it is still `IN_SESSION`, so a station taken out of play stays that way. The seed does not change an existing station's status.
