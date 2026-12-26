using GdOs.Agent;
using Xunit;

namespace GdOs.Agent.Tests;

public sealed class PlayAllowTests
{
    [Fact]
    public void Play_stays_on_the_cafe_host_and_allows_google_sign_in()
    {
        const string play = "https://play.thegamersdistrict.com/play?mac=aa&hardware=bb";
        Assert.True(PlayAllow.Allows(play, "https://play.thegamersdistrict.com/play"));
        Assert.True(PlayAllow.Allows(play, "https://accounts.google.com/gsi/client"));
        Assert.True(PlayAllow.IsGoogle("https://accounts.google.com/o/oauth2/v2/auth"));
        Assert.False(PlayAllow.Allows(play, "https://www.thegamersdistrict.com/"));
        Assert.False(PlayAllow.Allows(play, "http://192.168.88.10:8000/play"));
        Assert.False(PlayAllow.IsGoogle("https://example.com/"));
    }
}
