# Windows and CCBoot checklist

Mac pytest and `dotnet test` do not mark any line here as passed. Fill these in on the café hardware. Leave a line open until that machine has done it.

## One PC

- [ ] CCBoot boots the image to the player Windows account
- [ ] `gdos-agent.exe` opens from the Startup shortcut, not as a service
- [ ] The PC pairs from Office by MAC address and hardware id
- [ ] The cover shows until a GD account with PC time signs in
- [ ] Wrong password shows the server error
- [ ] An account already on another PC names that PC
- [ ] Home shows PC time, wallet, and membership as separate lines
- [ ] Pause, floor lock, and time warnings match the cashier
- [ ] Search finds a tile by name
- [ ] Steam, Discord, Riot, and Epic open with Own Account
- [ ] A tile whose `.exe` is missing says not installed and does not start
- [ ] Just Play reserves a venue account and the screen says to ask the desk
- [ ] The venue password is not in `gdos-agent.json` and not on screen
- [ ] Closing the game process releases the checkout
- [ ] Session end closes the listed processes, clears only the listed folders, and returns to sign-in
- [ ] A cloud save from this account loads on the next session and is invisible to another account
- [ ] `install-player-shell.ps1 -Apply` was used only on this test PC, then recovered from the local admin

## Two PCs

- [ ] The same GD account cannot be in play on both
- [ ] Moving the session in Office follows the player to the second PC
- [ ] A checkout on PC 1 is not also out on PC 2

## Five PCs

- [ ] Five heartbeats stay LOCK or UNLOCK with the floor
- [ ] One venue account cannot be checked out twice
- [ ] A PC that stops heartbeating releases its checkout after the timeout

## Fifteen PCs

- [ ] The floor still shows the right LOCK or UNLOCK for each paired PC
- [ ] Sign-in, launch, and sign-out on several PCs do not cross saves or venue accounts

## What passed on this Mac

- Backend tests for launch allowlist, checkout races, process-gone release, stale heartbeat release, cleanup path refusal, and save isolation
- Agent tests for HUD lines, search, URI allowlist, missing exe, process-gone detection, and cleanup on session end

## Still unchecked on hardware

Every box above. The Win32 cover, protocol launch, process kill, directory clear, and player-shell sign-in have not been run on a diskless PC from this Mac.
