namespace GdOs.Agent;

public static class AppCatalog
{
    public static string? UriFor(string app)
    {
        return app.Trim().ToLowerInvariant() switch
        {
            "steam" => "steam://open/games",
            "discord" => "discord://",
            "riot" => "riotclient://",
            "valorant" => "riotclient://",
            "epic" => "com.epicgames.launcher://",
            "gta" => "steam://rungameid/271590",
            "cs2" => "steam://rungameid/730",
            "dota2" => "steam://rungameid/570",
            "games" => "steam://open/games",
            _ => null,
        };
    }
}
