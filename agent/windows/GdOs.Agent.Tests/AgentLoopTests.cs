using System.Net;
using System.Net.Sockets;
using System.Text;
using GdOs.Agent;
using Xunit;

namespace GdOs.Agent.Tests;

public sealed class AgentLoopTests
{
    [Fact]
    public async Task Unlock_is_applied_only_when_the_server_says_so()
    {
        var guard = new RecordingGuard();
        var play = new RecordingPlay();
        var loop = new AgentLoop(new FakeHeartbeat("PC-01", "UNLOCK"), guard, play, "http://127.0.0.1:8000");

        var tick = await loop.TickAsync("aa:bb:cc:dd:ee:11", "hardware", CancellationToken.None);

        Assert.Equal("PC-01", tick.StationCode);
        Assert.Equal("UNLOCK", tick.Desired);
        Assert.Equal(new[] { "UNLOCK" }, guard.Actions);
        Assert.Equal(new[] { "http://127.0.0.1:8000/play?mac=aa%3Abb%3Acc%3Add%3Aee%3A11&hardware=hardware" }, play.Urls);
    }

    [Fact]
    public async Task A_lock_opens_play_and_hides_the_cover_so_the_player_can_sign_in()
    {
        var guard = new RecordingGuard();
        var play = new RecordingPlay();
        var loop = new AgentLoop(new FakeHeartbeat("PC-01", "LOCK"), guard, play, "http://127.0.0.1:8000");

        var tick = await loop.TickAsync("aa:bb:cc:dd:ee:11", "hardware", CancellationToken.None);

        Assert.Equal("LOCK", tick.Desired);
        Assert.Equal(new[] { "UNLOCK" }, guard.Actions);
        Assert.Equal(new[] { "http://127.0.0.1:8000/play?mac=aa%3Abb%3Acc%3Add%3Aee%3A11&hardware=hardware" }, play.Urls);
    }

    [Fact]
    public void The_play_link_names_the_cafe_server_and_this_pc()
    {
        var url = PlayUrl.For("http://127.0.0.1:8000/", "aa:bb:cc:dd:ee:11", "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa");
        Assert.True(PlayUrl.TryParse(url, out var pc));
        Assert.Equal("http://127.0.0.1:8000", pc.BaseUrl);
        Assert.Equal("aa:bb:cc:dd:ee:11", pc.MacAddress);
        Assert.Equal("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", pc.HardwareUuid);
        Assert.False(PlayUrl.TryParse("http://127.0.0.1:8000/play", out _));
    }

    [Fact]
    public async Task A_failed_heartbeat_covers_the_desktop()
    {
        var guard = new RecordingGuard();
        var play = new RecordingPlay();
        var loop = new AgentLoop(new BrokenHeartbeat(), guard, play, "http://127.0.0.1:8000");

        await Assert.ThrowsAsync<HttpRequestException>(() => loop.TickAsync("aa", "hardware", CancellationToken.None));

        Assert.Equal(new[] { "LOCK" }, guard.Actions);
        Assert.Empty(play.Urls);
    }

    [Fact]
    public async Task One_missed_heartbeat_keeps_play_open()
    {
        var guard = new RecordingGuard();
        var play = new RecordingPlay();
        var loop = new AgentLoop(new FlakyHeartbeat(), guard, play, "http://127.0.0.1:8000");

        await loop.TickAsync("aa", "hardware", CancellationToken.None);
        await Assert.ThrowsAsync<HttpRequestException>(() => loop.TickAsync("aa", "hardware", CancellationToken.None));

        Assert.Equal(new[] { "UNLOCK" }, guard.Actions);
        Assert.Single(play.Urls);
    }

    [Fact]
    public async Task A_second_missed_heartbeat_covers_the_desktop()
    {
        var guard = new RecordingGuard();
        var play = new RecordingPlay();
        var loop = new AgentLoop(new FlakyHeartbeat(), guard, play, "http://127.0.0.1:8000");

        await loop.TickAsync("aa", "hardware", CancellationToken.None);
        await Assert.ThrowsAsync<HttpRequestException>(() => loop.TickAsync("aa", "hardware", CancellationToken.None));
        await Assert.ThrowsAsync<HttpRequestException>(() => loop.TickAsync("aa", "hardware", CancellationToken.None));

        Assert.Equal(new[] { "UNLOCK", "LOCK" }, guard.Actions);
    }

    [Fact]
    public async Task An_unknown_action_covers_the_desktop()
    {
        var guard = new RecordingGuard();
        var play = new RecordingPlay();
        var loop = new AgentLoop(new FakeHeartbeat("PC-01", "OPEN"), guard, play, "http://127.0.0.1:8000");

        var error = await Assert.ThrowsAsync<InvalidOperationException>(() => loop.TickAsync("aa", "hardware", CancellationToken.None));

        Assert.Equal("The server returned an unknown action.", error.Message);
        Assert.Equal(new[] { "LOCK" }, guard.Actions);
        Assert.Empty(play.Urls);
    }

    [Fact]
    public async Task A_new_launch_seq_starts_the_app_once()
    {
        var guard = new RecordingGuard();
        var play = new RecordingPlay();
        var launcher = new RecordingLauncher();
        var loop = new AgentLoop(
            new FakeHeartbeat("PC-01", "UNLOCK", "steam", 1),
            guard,
            play,
            "http://127.0.0.1:8000",
            launcher);

        await loop.TickAsync("aa:bb:cc:dd:ee:11", "hardware", CancellationToken.None);
        await loop.TickAsync("aa:bb:cc:dd:ee:11", "hardware", CancellationToken.None);

        Assert.Equal(new[] { "steam" }, launcher.Apps);
    }

    [Fact]
    public async Task A_later_seq_starts_the_same_app_again()
    {
        var launcher = new RecordingLauncher();
        var first = new AgentLoop(
            new SequenceHeartbeat(
                new AgentTick("PC-01", "UNLOCK", "steam", 1),
                new AgentTick("PC-01", "UNLOCK", "steam", 2)),
            new RecordingGuard(),
            new RecordingPlay(),
            "http://127.0.0.1:8000",
            launcher);

        await first.TickAsync("aa", "hardware", CancellationToken.None);
        await first.TickAsync("aa", "hardware", CancellationToken.None);

        Assert.Equal(new[] { "steam", "steam" }, launcher.Apps);
    }

    [Fact]
    public async Task A_locked_pc_does_not_start_an_app()
    {
        var launcher = new RecordingLauncher();
        var loop = new AgentLoop(
            new FakeHeartbeat("PC-01", "LOCK", "steam", 1),
            new RecordingGuard(),
            new RecordingPlay(),
            "http://127.0.0.1:8000",
            launcher);

        await loop.TickAsync("aa", "hardware", CancellationToken.None);

        Assert.Empty(launcher.Apps);
    }

    [Fact]
    public void Known_apps_have_a_launch_uri()
    {
        Assert.Equal("steam://open/games", AppCatalog.UriFor("Steam"));
        Assert.Equal("discord://", AppCatalog.UriFor("discord"));
        Assert.Null(AppCatalog.UriFor("notepad"));
    }

    [Fact]
    public async Task A_later_tick_does_not_open_play_again()
    {
        var guard = new RecordingGuard();
        var play = new RecordingPlay();
        var loop = new AgentLoop(new FakeHeartbeat("PC-01", "LOCK"), guard, play, "http://192.168.1.10:8000/");

        await loop.TickAsync("aa:bb:cc:dd:ee:11", "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", CancellationToken.None);
        await loop.TickAsync("aa:bb:cc:dd:ee:11", "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", CancellationToken.None);

        Assert.Equal(
            new[] { "http://192.168.1.10:8000/play?mac=aa%3Abb%3Acc%3Add%3Aee%3A11&hardware=aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa" },
            play.Urls);
    }

    [Fact]
    public void The_play_url_uses_the_same_query_as_office()
    {
        var url = PlayUrl.For("http://127.0.0.1:8000/", "aa:bb:cc:dd:ee:11", "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa");

        Assert.Equal(
            "http://127.0.0.1:8000/play?mac=aa%3Abb%3Acc%3Add%3Aee%3A11&hardware=aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
            url);
    }

    [Fact]
    public void A_mac_run_uses_the_configured_identity()
    {
        var (mac, hardware) = MachineIdentity.Resolve("AA:BB:CC:DD:EE:11", "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa");

        Assert.Equal("AA:BB:CC:DD:EE:11", mac);
        Assert.Equal("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", hardware);
        Assert.Equal(
            "58:11:22:d7:9e:13",
            MachineIdentity.ChooseMac(
            [
                new AdapterMac("00:15:5d:50:55:e8", true, "Ethernet", "vEthernet (WSL)", "Hyper-V Virtual Ethernet Adapter"),
                new AdapterMac("50:5a:65:f7:1e:2d", false, "Wireless80211", "Wi-Fi", "MediaTek Wi-Fi"),
                new AdapterMac("58:11:22:d7:9e:13", true, "Ethernet", "Ethernet", "Realtek PCIe GbE Family Controller"),
            ]));
        if (OperatingSystem.IsWindows())
        {
            var (liveMac, liveHardware) = MachineIdentity.Resolve(null, null);
            Assert.False(string.IsNullOrWhiteSpace(liveMac));
            Assert.False(string.IsNullOrWhiteSpace(liveHardware));
        }
        else
        {
            Assert.Throws<InvalidOperationException>(() => MachineIdentity.Resolve(null, null));
        }
    }

    [Fact]
    public async Task The_client_posts_the_paired_ids_and_reads_the_action()
    {
        var port = FreePort();
        using var listener = new HttpListener();
        listener.Prefixes.Add($"http://127.0.0.1:{port}/");
        listener.Start();
        var seen = new TaskCompletionSource<string>();
        var serve = Task.Run(async () =>
        {
            var context = await listener.GetContextAsync();
            using var reader = new StreamReader(context.Request.InputStream);
            seen.TrySetResult(await reader.ReadToEndAsync());
            var json = Encoding.UTF8.GetBytes("{\"station_code\":\"PC-01\",\"desired\":\"LOCK\",\"session_id\":null,\"server_time_utc\":\"2026-11-22T18:30:00+00:00\"}");
            context.Response.StatusCode = 200;
            context.Response.ContentType = "application/json";
            await context.Response.OutputStream.WriteAsync(json);
            context.Response.Close();
        });
        try
        {
            using var http = CafeHttp.CreateClient();
            var client = new HttpHeartbeatClient(http, $"http://127.0.0.1:{port}");
            var tick = await client.SendAsync("aa:bb:cc:dd:ee:11", "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", CancellationToken.None);
            var body = await seen.Task.WaitAsync(TimeSpan.FromSeconds(5));
            await serve;

            Assert.Equal("PC-01", tick.StationCode);
            Assert.Equal("LOCK", tick.Desired);
            Assert.Contains("aa:bb:cc:dd:ee:11", body);
            Assert.Contains("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", body);
        }
        finally
        {
            listener.Stop();
        }
    }

    private static int FreePort()
    {
        var tcp = new TcpListener(IPAddress.Loopback, 0);
        tcp.Start();
        var port = ((IPEndPoint)tcp.LocalEndpoint).Port;
        tcp.Stop();
        return port;
    }

    private sealed class RecordingLauncher : IAppLauncher
    {
        public List<string> Apps { get; } = new();

        public void Launch(string app, string? uri)
        {
            Apps.Add(app);
        }
    }

    private sealed class SequenceHeartbeat : IHeartbeatClient
    {
        private readonly Queue<AgentTick> _ticks;

        public SequenceHeartbeat(params AgentTick[] ticks)
        {
            _ticks = new Queue<AgentTick>(ticks);
        }

        public Task<AgentTick> SendAsync(string macAddress, string hardwareUuid, CancellationToken cancellationToken, bool? gameRunning = null)
        {
            return Task.FromResult(_ticks.Dequeue());
        }
    }

    private sealed class RecordingPlay : IPlayScreen
    {
        public List<string> Urls { get; } = new();

        public void EnsureOpen(string url)
        {
            Urls.Add(url);
        }
    }

    private sealed class RecordingGuard : ISessionGuard
    {
        public List<string> Actions { get; } = new();

        public void Apply(string desired)
        {
            Actions.Add(desired);
        }
    }

    private sealed class FakeHeartbeat : IHeartbeatClient
    {
        private readonly string _station;
        private readonly string _desired;
        private readonly string? _launch;
        private readonly int _seq;

        public FakeHeartbeat(string station, string desired, string? launch = null, int launchSeq = 0)
        {
            _station = station;
            _desired = desired;
            _launch = launch;
            _seq = launchSeq;
        }

        public Task<AgentTick> SendAsync(string macAddress, string hardwareUuid, CancellationToken cancellationToken, bool? gameRunning = null)
        {
            return Task.FromResult(new AgentTick(_station, _desired, _launch, _seq));
        }
    }

    private sealed class BrokenHeartbeat : IHeartbeatClient
    {
        public Task<AgentTick> SendAsync(string macAddress, string hardwareUuid, CancellationToken cancellationToken, bool? gameRunning = null)
        {
            throw new HttpRequestException("The server did not answer.");
        }
    }

    private sealed class FlakyHeartbeat : IHeartbeatClient
    {
        private int _calls;

        public Task<AgentTick> SendAsync(string macAddress, string hardwareUuid, CancellationToken cancellationToken, bool? gameRunning = null)
        {
            _calls++;
            if (_calls == 1)
            {
                return Task.FromResult(new AgentTick("PC-01", "LOCK"));
            }
            throw new HttpRequestException("The server did not answer.");
        }
    }
}
