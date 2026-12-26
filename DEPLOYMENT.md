# Deployment

## Target

The café server is a Windows PC on the local network. Docker Desktop (WSL2 backend) runs the same `compose.yml` used on the development Mac. The API container and PostgreSQL container are Linux images. Windows is the host, not the language runtime.

Gaming PCs do not run this Compose stack. They boot through CCBoot and, later, run the GD OS Windows agent.

The cashier PC only needs a browser pointed at `http://<server-lan-ip>:8000`. Public internet is not required for that.

## Develop on the Mac

```bash
cp .env.example .env
docker compose up -d --build
curl http://localhost:8000/health
```

Edit `.env` before any real data is stored. `POSTGRES_PASSWORD` and `DATABASE_URL` must match.

## Install on the Windows server

1. Install Docker Desktop for Windows and enable WSL2. Set it to start when Windows signs in.
2. Copy this repository to the server, or clone it. Do not copy a Mac `.venv` or `node_modules`.
3. Copy `.env.example` to `.env` and replace `change-me` with a long password.
4. In PowerShell, from the repository folder:

```powershell
docker compose up -d --build
curl http://localhost:8000/health
```

5. Allow inbound TCP 8000 from the café LAN only. Keep PostgreSQL port 5432 off the public firewall. Other café PCs should reach the database only if an admin tool needs it; the API container already can.
6. Confirm a reboot brings the containers back (`restart: unless-stopped` plus Docker starting with Windows). This reboot test has not been done yet.

## HTTPS play host for Google sign-in

Google sign-in on a café PC needs an HTTPS hostname. Keep `www.thegamersdistrict.com` on the public website. Use a separate name such as `play.thegamersdistrict.com` for GD OS play.

1. In GoDaddy DNS, add an `A` record: host `play`, value the café public IP.
2. On the café router, forward TCP 80 and 443 to the café server.
3. In the server `.env`:

```
CAFE_PLAY_HOST=play.thegamersdistrict.com
PUBLIC_BASE_URL=https://play.thegamersdistrict.com
CAFE_LAN_HOST=192.168.88.10
```

4. Start HTTPS with the rest of the stack:

```powershell
docker compose --profile https up -d --build
```

5. In Google Cloud, add Authorized JavaScript origin `https://play.thegamersdistrict.com`.
6. On each gaming PC, set `gdos-agent.json` to `"base_url": "https://play.thegamersdistrict.com"`. If the café router cannot reach its own public IP from inside the LAN, add this line to `C:\Windows\System32\drivers\etc\hosts` on that PC:

```
192.168.88.10 play.thegamersdistrict.com
```

Caddy serves play, booking, account, and the APIs those pages need. The cashier floor stays on `http://192.168.88.10:8000`.

Relative compose paths are valid on both operating systems. Do not introduce `/Users/...` paths into Compose, scripts, or settings.

## Data

PostgreSQL data lives in the Docker volume `gd_os_pgdata`. Removing the container does not remove that volume. `docker compose down -v` does delete it. Do not use `-v` on the café server.

Take a backup from the repository folder. The dump is a SQL file under `backups/`, which is not committed.

```bash
sh scripts/backup.sh
```

Restoring replaces the target database. It does not delete the Docker volume. The command refuses to run unless the confirmation variable is set. On the café server the target is the live database, so take a fresh backup first.

```bash
GD_OS_RESTORE_CONFIRM=yes sh scripts/restore.sh backups/gdos-YYYYMMDDTHHMMSSZ.sql
```

On the Windows server, from the repository folder in PowerShell:

```powershell
.\scripts\backup.ps1
$env:GD_OS_RESTORE_CONFIRM = "yes"
.\scripts\restore.ps1 backups\gdos-YYYYMMDDTHHMMSSZ.sql
```

Those scripts dump through `cmd` redirection so the SQL file stays UTF-8. WSL can still run `scripts/backup.sh`. A Windows reboot of Docker has still not been tested.

## Windows agent

Publish from a machine with the .NET 8 SDK. The copy of `dotnet` that comes first on this Mac is SDK 7, which cannot build this project.

```bash
cd agent/windows
dotnet publish GdOs.Agent/GdOs.Agent.csproj -c Release -r win-x64 --self-contained -o /tmp/gdos-agent-win
```

That writes `gdos-agent.exe`. Copy the publish folder onto the café PC (or into the CCBoot image). Next to the exe, copy `gdos-agent.example.json` to `gdos-agent.json` and set `base_url` to `http://<server-lan-ip>:8000`. On Windows, MAC and hardware id are read from the machine.

From that folder, in the player account (not a service):

```powershell
.\install-startup.ps1
.\gdos-agent.exe
```

After CCBoot, that account should start the GD client at sign-in. Pair the PC from Office. The published program was built on this Mac. It has not been run on a diskless PC, so the cover is not claimed to work yet.

Keep `interval_seconds` at `5`. The agent closes each heartbeat connection so a 5 second tick does not reuse a socket the café server already closed.

## Second café

Each café runs its own GD OS server. There is no shared cloud tenant.

1. Copy this repository onto that café's Windows server. Do not copy another café's `.env`, database volume, or `gdos-agent.json`.
2. Copy `.env.example` to `.env`. Set a new `POSTGRES_PASSWORD`, `DATABASE_URL`, `JWT_SECRET`, and admin password. `CAFE_TIMEZONE` is the fallback until Office saves the venue timezone. Set `GOOGLE_CLIENT_ID` for Google sign-in, and SMTP values if new emails must be verified.
3. Start the stack with `docker compose up -d --build`. Confirm `GET /health` and `GET /ready`.
4. Open `http://<server-lan-ip>:8000`, sign in as the admin, and in Office save the café name, timezone, currency, payment methods, and LAN address. Players on café Wi-Fi book from `http://<server-lan-ip>:8000/book`, or by scanning the Office QR. Do not scan a localhost QR.
5. Add this café's PCs, PS5s, and simulators from Office if the seed layout is not the floor you have. Pair each gaming PC with its MAC address and hardware id.
6. On each gaming PC, copy `gdos-agent.exe` and `gdos-agent.json` with that café's `base_url`. Run `install-startup.ps1` in the player account.
7. Allow inbound TCP 8000 from that café LAN only. Keep PostgreSQL off the public firewall.

CCBoot still boots the diskless PCs. GD OS starts after Windows.

## One test PC shell

`agent/windows/install-player-shell.ps1` is opt-in. Without `-Apply` it changes nothing. With `-Apply` on a single test PC it creates a standard user, if needed, and sets that user's shell to `gdos-agent.exe`. It does not disable Task Manager, and it does not edit the CCBoot image.

Recovery, from the separate local admin account:

1. Sign in as the local admin. The player shell does not apply to that account.
2. Open Registry Editor at `HKEY_USERS\<player sid>\Software\Microsoft\Windows NT\CurrentVersion\Winlogon`.
3. Set `Shell` back to `explorer.exe`.
4. Sign out of the player account, or restart that session.

Do not point the machine-wide Winlogon shell at the agent. Do not run this script against the production image until the test PC has been signed in, recovered, and signed in again.

## Not verified from this Mac

- Docker Desktop auto-start after a Windows reboot
- Windows firewall rules
- A diskless PC talking to the server
- CCBoot image behaviour with an agent installed
