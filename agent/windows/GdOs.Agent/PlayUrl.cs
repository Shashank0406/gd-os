namespace GdOs.Agent;

public sealed record PlayIdentity(string BaseUrl, string MacAddress, string HardwareUuid);

public static class PlayUrl
{
    public static string For(string baseUrl, string macAddress, string hardwareUuid)
    {
        var root = baseUrl.TrimEnd('/');
        return $"{root}/play?mac={Uri.EscapeDataString(macAddress)}&hardware={Uri.EscapeDataString(hardwareUuid)}";
    }

    public static bool TryParse(string url, out PlayIdentity identity)
    {
        identity = null!;
        if (!Uri.TryCreate(url, UriKind.Absolute, out var uri))
        {
            return false;
        }
        var mac = "";
        var hardware = "";
        var query = uri.Query.TrimStart('?').Split('&', StringSplitOptions.RemoveEmptyEntries);
        foreach (var part in query)
        {
            var split = part.IndexOf('=');
            if (split < 0)
            {
                continue;
            }
            var key = part[..split];
            var value = Uri.UnescapeDataString(part[(split + 1)..].Replace('+', ' '));
            if (key == "mac")
            {
                mac = value;
            }
            else if (key == "hardware")
            {
                hardware = value;
            }
        }
        if (string.IsNullOrWhiteSpace(mac) || string.IsNullOrWhiteSpace(hardware))
        {
            return false;
        }
        identity = new PlayIdentity($"{uri.Scheme}://{uri.Authority}", mac, hardware);
        return true;
    }
}
