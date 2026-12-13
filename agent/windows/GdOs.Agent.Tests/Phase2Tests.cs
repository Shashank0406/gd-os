using GdOs.Agent;
using Xunit;

namespace GdOs.Agent.Tests;

public sealed class Phase2Tests
{
    [Fact]
    public void Hud_shows_pause_wallet_and_membership_apart_from_pc_time()
    {
        var view = new PlayViewSnapshot(
            "PC-01",
            600,
            true,
            null,
            Paused: true,
            ScreenLocked: true,
            PlayerMessage: "Come to the desk.",
            WalletRupees: "50.00",
            MembershipName: "Monthly",
            JustPlayMessage: "Ask the desk. A venue account is reserved for this PC.",
            SaveStatus: "saved");
        var state = PlayClientState.Build(view, true, "Asha", "home", null);
        var lines = PlayHud.Lines(state);
        Assert.Contains("Paused", lines);
        Assert.Contains("Floor lock", lines);
        Assert.Contains("Wallet ₹50.00", lines);
        Assert.Contains("Membership Monthly", lines);
        Assert.Contains("Saves kept on this account", lines);
        Assert.Equal(600, state.RemainingSeconds);
    }

    [Fact]
    public void Search_filters_home_tiles()
    {
        var hits = PlayCatalog.TilesFor("home", null, "val");
        Assert.Equal(new[] { "valorant" }, hits.Select(tile => tile.Id));
    }

    [Fact]
    public void Launch_policy_allows_protocols_and_rejects_shell_and_missing_exe()
    {
        Assert.Null(LaunchPolicy.Reject("steam://open/games", false));
        Assert.Null(LaunchPolicy.Reject("discord://", false));
        Assert.Equal("blocked", LaunchPolicy.Reject("cmd.exe", true));
        Assert.Equal("blocked", LaunchPolicy.Reject("steam://open/games & calc", false));
        Assert.Equal("missing", LaunchPolicy.Reject(@"C:\Games\CS2\cs2.exe", false));
        Assert.Null(LaunchPolicy.Reject(@"C:\Games\CS2\cs2.exe", true));
    }

    [Fact]
    public void Process_watch_releases_only_when_the_game_process_is_gone()
    {
        Assert.True(GameProcessWatch.IsRunning("cs2", new[] { "steam", "cs2" }));
        Assert.False(GameProcessWatch.IsRunning("cs2", new[] { "steam" }));
        Assert.Null(GameProcessWatch.IsRunning(null, new[] { "cs2" }));
    }

    [Fact]
    public void Cleanup_plan_skips_broad_folders()
    {
        var plan = SessionCleanup.Plan(
            new[] { "chrome" },
            new[] { @"C:\Users\Player\Documents", @"C:\Users\Player\AppData\Local\Temp\gdos" });
        Assert.Contains("stop chrome", plan);
        Assert.Contains(@"skip C:\Users\Player\Documents", plan);
        Assert.Contains(@"clear C:\Users\Player\AppData\Local\Temp\gdos", plan);
    }

    [Fact]
    public async Task Session_end_runs_cleanup_once()
    {
        var heartbeats = new Queue<AgentTick>();
        heartbeats.Enqueue(new AgentTick("PC-01", "UNLOCK", ProcessName: "cs2"));
        heartbeats.Enqueue(new AgentTick("PC-01", "LOCK"));
        var cleanup = new CountingCleanup();
        var saves = new CountingSaves();
        var loop = new AgentLoop(
            new ScriptedHeartbeat(heartbeats),
            new RecordingGuard(),
            new RecordingPlay(),
            "http://127.0.0.1:8000",
            probe: new NamedProbe(),
            cleanup: cleanup,
            saves: saves);
        await loop.TickAsync("aa:bb:cc:dd:ee:11", "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", CancellationToken.None);
        await loop.TickAsync("aa:bb:cc:dd:ee:11", "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", CancellationToken.None);
        Assert.Equal(1, cleanup.Runs);
        Assert.Equal(1, saves.Restores);
        Assert.Equal(1, saves.Backups);
        Assert.False(cleanup.SawGame);
    }

    [Fact]
    public void Cs2_userdata_keeps_only_app_730_files()
    {
        Assert.True(CloudSavePaths.KeepFile("cs2", @"C:\Program Files (x86)\Steam\userdata", @"1510\730\local\cfg\cs2_video.txt"));
        Assert.False(CloudSavePaths.KeepFile("cs2", @"C:\Program Files (x86)\Steam\userdata", @"1510\570\remote\save.dat"));
        Assert.Equal(@"C:\saves\730\cfg\video.txt", CloudSavePaths.LocalFile(@"C:\saves", "0/730/cfg/video.txt"));
    }

    private sealed class CountingCleanup : ISessionCleanup
    {
        public int Runs { get; private set; }
        public bool SawGame { get; private set; }
        public void Run() => Runs++;
    }

    private sealed class CountingSaves : ISaveSync
    {
        public int Restores { get; private set; }
        public int Backups { get; private set; }
        public void Restore(string macAddress, string hardwareUuid) => Restores++;
        public void Backup(string macAddress, string hardwareUuid) => Backups++;
    }

    private sealed class NamedProbe : IGameProbe
    {
        public bool? IsRunning(string? processName) => processName == "cs2" ? false : null;
    }

    private sealed class ScriptedHeartbeat : IHeartbeatClient
    {
        private readonly Queue<AgentTick> _ticks;
        public ScriptedHeartbeat(Queue<AgentTick> ticks) => _ticks = ticks;
        public Task<AgentTick> SendAsync(string macAddress, string hardwareUuid, CancellationToken cancellationToken, bool? gameRunning = null)
        {
            return Task.FromResult(_ticks.Dequeue());
        }
    }

    private sealed class RecordingGuard : ISessionGuard
    {
        public void Apply(string desired) { }
    }

    private sealed class RecordingPlay : IPlayScreen
    {
        public void EnsureOpen(string url) { }
    }
}
