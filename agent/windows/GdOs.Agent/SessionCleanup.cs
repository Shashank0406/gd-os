namespace GdOs.Agent;

public static class SessionCleanup
{
    private static readonly HashSet<string> Broad = new(StringComparer.OrdinalIgnoreCase)
    {
        "documents",
        "appdata",
        "program files",
        "program files (x86)",
        "windows",
        "users",
        "games",
    };

    public static bool IsBroad(string path)
    {
        if (string.IsNullOrWhiteSpace(path) || path.Contains("..") || path.IndexOfAny(new[] { '*', '?' }) >= 0)
        {
            return true;
        }
        var parts = path.Replace('/', '\\').Split('\\', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length < 4)
        {
            return true;
        }
        return Broad.Contains(parts[^1]);
    }

    public static IReadOnlyList<string> Plan(IEnumerable<string> processes, IEnumerable<string> directories)
    {
        var actions = new List<string>();
        foreach (var process in processes)
        {
            if (!string.IsNullOrWhiteSpace(process))
            {
                actions.Add($"stop {process.Trim()}");
            }
        }
        foreach (var directory in directories)
        {
            actions.Add(IsBroad(directory) ? $"skip {directory}" : $"clear {directory}");
        }
        return actions;
    }
}
