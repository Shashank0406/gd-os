namespace GdOs.Agent;

public static class PlayUrl
{
    public static string For(string baseUrl, string macAddress, string hardwareUuid)
    {
        var root = baseUrl.TrimEnd('/');
        return $"{root}/play?mac={Uri.EscapeDataString(macAddress)}&hardware={Uri.EscapeDataString(hardwareUuid)}";
    }
}
