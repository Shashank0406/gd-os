# GD OS PC agent

The server protocol is in place. A gaming PC is paired by MAC address and hardware id. On each heartbeat the server returns `LOCK` or `UNLOCK`. Unlock is returned only while that PC has an active session that is not paused and not locked from the floor.

`simulator.py` sends one heartbeat from this Mac:

```bash
python3 agent/simulator.py --mac aa:bb:cc:dd:ee:01 --hardware 11111111-1111-4111-8111-111111111111
```

The simulator does not cover a Windows desktop.

`agent/windows` is the .NET 8 agent. It posts the same heartbeat. After the first successful heartbeat it opens a fullscreen play window in the same program (sign-in with a GD account, or create that account, then Home / Games / Apps from `GET /agent/apps`). That window shows the café play screen and the café name from `GET /venue`. It does not start Chrome or Edge. The PC needs the Microsoft Edge WebView2 runtime. The desktop cover stays down while that client is open so the player can sign in. `UNLOCK` still hides the cover so a launched game can sit in front. The agent does not call the Windows lock screen, because it cannot dismiss that screen when a session starts. Each heartbeat uses a short-lived HTTP connection and retries once. One missed heartbeat keeps play open. A second miss, or an action other than `LOCK` or `UNLOCK`, covers the desktop. On this Mac the same program prints the action and the play URL. It does not open a window.

It needs the .NET 8 SDK. This machine's older `dotnet` on `PATH` is SDK 7, so use a .NET 8 install:

```bash
cd agent/windows
dotnet test
GD_OS_AGENT_MAC=aa:bb:cc:dd:ee:11 GD_OS_AGENT_HARDWARE=aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa dotnet run --project GdOs.Agent -- --once
```

Publish a 64-bit Windows program from the Mac:

```bash
dotnet publish GdOs.Agent/GdOs.Agent.csproj -c Release -r win-x64 --self-contained -o /tmp/gdos-agent-win
```

On Windows, put `gdos-agent.json` next to the exe with the café play URL. Use the HTTPS play host when Google sign-in is on:

```json
{ "base_url": "https://play.thegamersdistrict.com", "interval_seconds": 5 }
```

`GD_OS_AGENT_BASE` still overrides that file. Run `install-startup.ps1` once in the player account so the client starts at sign-in. Do not run it as a Windows service. A service in session 0 cannot cover the player desktop. Copying it into a CCBoot image, and checking the cover on one physical PC, is still to do.
