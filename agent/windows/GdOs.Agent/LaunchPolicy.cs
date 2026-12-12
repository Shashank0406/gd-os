namespace GdOs.Agent;

public static class LaunchPolicy
{
    private static readonly string[] Protocols =
    {
        "steam://",
        "discord://",
        "riotclient://",
        "com.epicgames.launcher://",
    };

    public static string? Reject(string? target, bool fileExists)
    {
        if (string.IsNullOrWhiteSpace(target))
        {
            return "missing";
        }
        if (target.IndexOfAny(new[] { '&', '|', ';', '`', '$', '<', '>', '\n', '\r' }) >= 0)
        {
            return "blocked";
        }
        foreach (var protocol in Protocols)
        {
            if (target.StartsWith(protocol, StringComparison.OrdinalIgnoreCase))
            {
                return null;
            }
        }
        var name = Path.GetFileName(target.Trim().Trim('"')).ToLowerInvariant();
        if (name is "cmd.exe" or "powershell.exe" or "pwsh.exe" or "cmd" or "powershell")
        {
            return "blocked";
        }
        if (!name.EndsWith(".exe", StringComparison.OrdinalIgnoreCase) || target.Contains(".."))
        {
            return "blocked";
        }
        return fileExists ? null : "missing";
    }
}
