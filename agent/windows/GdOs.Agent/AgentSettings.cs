using System.Text.Json;

namespace GdOs.Agent;

public sealed record AgentSettings(string BaseUrl, int IntervalSeconds, string? MacAddress, string? HardwareUuid)
{
    public static AgentSettings Load(string directory, Func<string, string?>? env = null, string fileName = "gdos-agent.json")
    {
        env ??= Environment.GetEnvironmentVariable;
        var file = ReadFile(Path.Combine(directory, fileName));
        var baseUrl = First(env("GD_OS_AGENT_BASE"), file?.base_url, "http://127.0.0.1:8000").Trim().TrimEnd('/');
        if (string.IsNullOrWhiteSpace(baseUrl))
        {
            throw new InvalidOperationException("The café server URL is missing.");
        }
        var intervalText = First(env("GD_OS_AGENT_INTERVAL_SECONDS"), file?.interval_seconds?.ToString(), "5");
        if (!int.TryParse(intervalText, out var interval) || interval < 1)
        {
            throw new InvalidOperationException("The heartbeat interval must be at least 1 second.");
        }
        var mac = EmptyToNull(First(env("GD_OS_AGENT_MAC"), file?.mac_address, ""));
        var hardware = EmptyToNull(First(env("GD_OS_AGENT_HARDWARE"), file?.hardware_uuid, ""));
        return new AgentSettings(baseUrl, interval, mac, hardware);
    }

    private static FileDto? ReadFile(string path)
    {
        if (!File.Exists(path))
        {
            return null;
        }
        var parsed = JsonSerializer.Deserialize<FileDto>(File.ReadAllText(path));
        if (parsed is null)
        {
            throw new InvalidOperationException("gdos-agent.json is empty.");
        }
        return parsed;
    }

    private static string First(params string?[] values)
    {
        foreach (var value in values)
        {
            if (!string.IsNullOrWhiteSpace(value))
            {
                return value.Trim();
            }
        }
        return "";
    }

    private static string? EmptyToNull(string value)
    {
        return string.IsNullOrWhiteSpace(value) ? null : value;
    }

    private sealed class FileDto
    {
        public string? base_url { get; set; }
        public int? interval_seconds { get; set; }
        public string? mac_address { get; set; }
        public string? hardware_uuid { get; set; }
    }
}
