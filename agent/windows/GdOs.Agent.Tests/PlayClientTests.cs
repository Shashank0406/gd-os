using System.Net;
using System.Text;
using GdOs.Agent;
using Xunit;

namespace GdOs.Agent.Tests;

public sealed class PlayClientTests
{
    [Fact]
    public void Home_mixes_apps_and_games()
    {
        var home = PlayCatalog.TilesFor("home");
        Assert.Equal("Home", PlayCatalog.HeadingFor("home"));
        Assert.Contains(home, tile => tile.Id == "steam");
        Assert.Contains(home, tile => tile.Id == "valorant");
        Assert.Equal(PlayCatalog.Apps, PlayCatalog.TilesFor("apps"));
        Assert.Equal(PlayCatalog.Games, PlayCatalog.TilesFor("games"));
    }

    [Fact]
    public void Play_stays_on_login_until_the_account_has_time()
    {
        var waiting = PlayClientState.Build(new PlayViewSnapshot("PC-01", 0, false, null), false, "", "home", null);
        Assert.Equal("login", waiting.Screen);
        Assert.Equal("PC-01", waiting.Station);

        var recharge = PlayClientState.Build(new PlayViewSnapshot("PC-01", 0, true, null), true, "Asha", "home", null);
        Assert.Equal("recharge", recharge.Screen);

        var home = PlayClientState.Build(new PlayViewSnapshot("PC-01", 3600, true, "steam"), true, "Asha", "home", null);
        Assert.Equal("home", home.Screen);

        var locked = PlayClientState.Build(
            new PlayViewSnapshot("PC-01", 3600, true, "steam", PlayerLocked: true),
            true,
            "Asha",
            "home",
            null);
        Assert.Equal("login", locked.Screen);
        Assert.Empty(locked.Tiles);
        Assert.NotEmpty(home.Tiles);
        Assert.Equal("1h 00m", PlayCatalog.FormatRemain(home.RemainingSeconds));

        var fromCafe = PlayClientState.Build(
            new PlayViewSnapshot("PC-01", 3600, true, null),
            true,
            "Asha",
            "home",
            null,
            new[] { new PlayTile("cs2", "CS2", "games", "Steam") });
        Assert.Equal(new[] { "cs2" }, fromCafe.Tiles.Select(tile => tile.Id));
    }

    [Fact]
    public void Time_warnings_fire_at_fifteen_ten_five_and_one_minute()
    {
        var first = PlayCatalog.NextTimeWarning(16 * 60, true, Array.Empty<int>());
        Assert.True(first.Replace);
        Assert.Null(first.Text);

        var fifteen = PlayCatalog.NextTimeWarning(15 * 60, true, Array.Empty<int>());
        Assert.Equal("15m 00s left remaining. Recharge at the desk to keep playing.", fifteen.Text);

        var ten = PlayCatalog.NextTimeWarning(9 * 60, true, fifteen.Seen);
        Assert.Equal("10m 00s left remaining. Recharge at the desk to keep playing.", ten.Text);

        var keep = PlayCatalog.NextTimeWarning(8 * 60, true, ten.Seen);
        Assert.False(keep.Replace);

        var cleared = PlayCatalog.NextTimeWarning(3600, true, ten.Seen);
        Assert.True(cleared.Replace);
        Assert.Null(cleared.Text);
        Assert.Empty(cleared.Seen);
    }

    [Fact]
    public async Task Catalog_reads_tiles_from_the_cafe_server()
    {
        var port = FreePort();
        using var listener = new HttpListener();
        listener.Prefixes.Add($"http://127.0.0.1:{port}/");
        listener.Start();
        var serve = Task.Run(async () =>
        {
            var context = await listener.GetContextAsync();
            var json = Encoding.UTF8.GetBytes("[{\"code\":\"cs2\",\"name\":\"CS2\",\"group\":\"games\",\"blurb\":\"Steam\"}]");
            context.Response.StatusCode = 200;
            context.Response.ContentType = "application/json";
            await context.Response.OutputStream.WriteAsync(json);
            context.Response.Close();
        });
        try
        {
            using var http = new HttpClient { Timeout = TimeSpan.FromSeconds(5) };
            var api = new PlayClientApi(http, new PlayIdentity($"http://127.0.0.1:{port}", "aa", "bb"));
            var tiles = await api.CatalogAsync(CancellationToken.None);
            await serve;
            Assert.Equal("cs2", tiles[0].Id);
            Assert.Equal("games", tiles[0].Group);
        }
        finally
        {
            listener.Stop();
        }
    }

    [Fact]
    public async Task Login_reads_the_customer_token()
    {
        var port = FreePort();
        using var listener = new HttpListener();
        listener.Prefixes.Add($"http://127.0.0.1:{port}/");
        listener.Start();
        var serve = Task.Run(async () =>
        {
            var context = await listener.GetContextAsync();
            var json = Encoding.UTF8.GetBytes("{\"access_token\":\"tok\",\"customer\":{\"display_name\":\"Asha\"}}");
            context.Response.StatusCode = 200;
            context.Response.ContentType = "application/json";
            await context.Response.OutputStream.WriteAsync(json);
            context.Response.Close();
        });
        try
        {
            using var http = new HttpClient { Timeout = TimeSpan.FromSeconds(5) };
            var api = new PlayClientApi(http, new PlayIdentity($"http://127.0.0.1:{port}", "aa", "bb"));
            var (token, name) = await api.LoginAsync("asha", "secret12", CancellationToken.None);
            await serve;
            Assert.Equal("tok", token);
            Assert.Equal("Asha", name);
        }
        finally
        {
            listener.Stop();
        }
    }

    [Fact]
    public async Task Register_reads_the_customer_token()
    {
        var port = FreePort();
        using var listener = new HttpListener();
        listener.Prefixes.Add($"http://127.0.0.1:{port}/");
        listener.Start();
        string? path = null;
        string? body = null;
        var serve = Task.Run(async () =>
        {
            var context = await listener.GetContextAsync();
            path = context.Request.Url?.AbsolutePath;
            using var reader = new StreamReader(context.Request.InputStream, context.Request.ContentEncoding);
            body = await reader.ReadToEndAsync();
            var json = Encoding.UTF8.GetBytes("{\"access_token\":\"new-tok\",\"customer\":{\"display_name\":\"Neha\"}}");
            context.Response.StatusCode = 201;
            context.Response.ContentType = "application/json";
            await context.Response.OutputStream.WriteAsync(json);
            context.Response.Close();
        });
        try
        {
            using var http = new HttpClient { Timeout = TimeSpan.FromSeconds(5) };
            var api = new PlayClientApi(http, new PlayIdentity($"http://127.0.0.1:{port}", "aa", "bb"));
            var (token, name) = await api.RegisterAsync("neha.play", "secret12", "Neha", "9876500099", "neha@example.test", CancellationToken.None);
            await serve;
            Assert.Equal("/customers/register", path);
            Assert.Contains("\"display_name\":\"Neha\"", body);
            Assert.Contains("\"mobile\":\"9876500099\"", body);
            Assert.Contains("\"email\":\"neha@example.test\"", body);
            Assert.Equal("new-tok", token);
            Assert.Equal("Neha", name);
        }
        finally
        {
            listener.Stop();
        }
    }

    [Fact]
    public void Api_errors_use_the_server_detail()
    {
        Assert.Equal("Invalid credentials", PlayClientApi.DetailFrom("{\"detail\":\"Invalid credentials\"}"));
        Assert.Equal("Request failed.", PlayClientApi.DetailFrom("not-json"));
    }

    private static int FreePort()
    {
        var tcp = new System.Net.Sockets.TcpListener(IPAddress.Loopback, 0);
        tcp.Start();
        var port = ((System.Net.IPEndPoint)tcp.LocalEndpoint).Port;
        tcp.Stop();
        return port;
    }
}
