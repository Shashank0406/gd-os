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
            "gta" => "steam://rungameid/271590",
            "games" => "steam://open/games",
            _ => null,
        };
    }
}
