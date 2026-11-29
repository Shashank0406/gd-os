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
