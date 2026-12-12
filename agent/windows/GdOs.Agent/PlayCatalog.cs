namespace GdOs.Agent;

public sealed record PlayTile(
    string Id,
    string Name,
    string Group,
    string Blurb,
    bool Installed = true,
    string AccountMode = "own");

public static class PlayCatalog
{
    public static readonly PlayTile[] Apps =
    {
        new("steam", "Steam", "apps", "Library"),
        new("discord", "Discord", "apps", "Chat"),
        new("riot", "Riot", "apps", "Riot Client"),
        new("epic", "Epic", "apps", "Epic Games"),
    };

    public static readonly PlayTile[] Games =
    {
        new("valorant", "Valorant", "games", "Riot"),
        new("gta", "GTA", "games", "Steam"),
        new("cs2", "CS2", "games", "Steam"),
        new("dota2", "Dota 2", "games", "Steam"),
        new("games", "All games", "games", "Steam library"),
    };

    public static IReadOnlyList<PlayTile> TilesFor(string nav, IReadOnlyList<PlayTile>? catalog = null, string? query = null)
    {
        var source = catalog is { Count: > 0 } ? catalog : Apps.Concat(Games).ToArray();
        IEnumerable<PlayTile> items = nav switch
        {
            "apps" => source.Where(item => item.Group == "apps"),
            "games" => source.Where(item => item.Group == "games"),
            _ => source,
        };
        if (!string.IsNullOrWhiteSpace(query))
        {
            items = items.Where(item =>
                item.Name.Contains(query, StringComparison.OrdinalIgnoreCase)
                || item.Id.Contains(query, StringComparison.OrdinalIgnoreCase));
        }
        return items.ToArray();
    }

    public static string HeadingFor(string nav)
    {
        return nav switch
        {
            "apps" => "Apps",
            "games" => "Games",
            _ => "Home",
        };
    }

    public static readonly int[] Warnings = { 15 * 60, 10 * 60, 5 * 60, 60 };

    public static string FormatRemain(int seconds)
    {
        var value = Math.Max(0, seconds);
        var hours = value / 3600;
        var minutes = value % 3600 / 60;
        var secs = value % 60;
        if (hours > 0)
        {
            return $"{hours}h {minutes:00}m";
        }
        return $"{minutes}m {secs:00}s";
    }

    public static WarningTick NextTimeWarning(int remaining, bool playing, IEnumerable<int> seenMarks)
    {
        var seen = new HashSet<int>(seenMarks);
        if (!playing || remaining <= 0 || remaining > Warnings[0])
        {
            return new WarningTick(true, null, Array.Empty<int>());
        }
        foreach (var mark in Warnings)
        {
            if (remaining <= mark && seen.Add(mark))
            {
                return new WarningTick(
                    true,
                    $"{FormatRemain(mark)} left remaining. Recharge at the desk to keep playing.",
                    seen.ToArray());
            }
        }
        return new WarningTick(false, null, seen.ToArray());
    }
}

public readonly record struct WarningTick(bool Replace, string? Text, IReadOnlyList<int> Seen);
