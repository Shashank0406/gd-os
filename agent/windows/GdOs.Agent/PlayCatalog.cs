namespace GdOs.Agent;

public sealed record PlayTile(string Id, string Name, string Group, string Blurb);

public static class PlayCatalog
{
    public static readonly PlayTile[] Apps =
    {
        new("steam", "Steam", "apps", "Library"),
        new("discord", "Discord", "apps", "Chat"),
        new("riot", "Riot", "apps", "Riot Client"),
    };

    public static readonly PlayTile[] Games =
    {
        new("valorant", "Valorant", "games", "Riot"),
        new("gta", "GTA", "games", "Steam"),
        new("games", "All games", "games", "Steam library"),
    };

    public static IReadOnlyList<PlayTile> TilesFor(string nav)
    {
        return nav switch
        {
            "apps" => Apps,
            "games" => Games,
            _ => Apps.Concat(Games).ToArray(),
        };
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
}
