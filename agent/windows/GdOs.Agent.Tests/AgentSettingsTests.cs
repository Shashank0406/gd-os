using GdOs.Agent;
using Xunit;

namespace GdOs.Agent.Tests;

public sealed class AgentSettingsTests
{
    [Fact]
    public void A_missing_file_uses_the_loopback_server()
    {
        var dir = Directory.CreateTempSubdirectory();
        var settings = AgentSettings.Load(dir.FullName, _ => null);

        Assert.Equal("http://127.0.0.1:8000", settings.BaseUrl);
        Assert.Equal(5, settings.IntervalSeconds);
        Assert.Null(settings.MacAddress);
    }

    [Fact]
    public void The_json_file_names_the_cafe_server()
    {
        var dir = Directory.CreateTempSubdirectory();
        File.WriteAllText(
            Path.Combine(dir.FullName, "gdos-agent.json"),
            """{"base_url":"http://192.168.1.10:8000/","interval_seconds":8}""");

        var settings = AgentSettings.Load(dir.FullName, _ => null);

        Assert.Equal("http://192.168.1.10:8000", settings.BaseUrl);
        Assert.Equal(8, settings.IntervalSeconds);
    }

    [Fact]
    public void Environment_values_override_the_file()
    {
        var dir = Directory.CreateTempSubdirectory();
        File.WriteAllText(
            Path.Combine(dir.FullName, "gdos-agent.json"),
            """{"base_url":"http://192.168.1.10:8000","mac_address":"aa:bb:cc:dd:ee:01"}""");

        var settings = AgentSettings.Load(dir.FullName, name => name == "GD_OS_AGENT_BASE" ? "http://10.0.0.5:8000" : null);

        Assert.Equal("http://10.0.0.5:8000", settings.BaseUrl);
        Assert.Equal("aa:bb:cc:dd:ee:01", settings.MacAddress);
    }

    [Fact]
    public void A_zero_interval_is_rejected()
    {
        var dir = Directory.CreateTempSubdirectory();
        File.WriteAllText(Path.Combine(dir.FullName, "gdos-agent.json"), """{"interval_seconds":0}""");

        var error = Assert.Throws<InvalidOperationException>(() => AgentSettings.Load(dir.FullName, _ => null));
        Assert.Equal("The heartbeat interval must be at least 1 second.", error.Message);
    }
}
