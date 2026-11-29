namespace GdOs.Agent;

public sealed record PlayViewSnapshot(
    string StationCode,
    int RemainingSeconds,
    bool PlayerLoggedIn,
    string? LaunchedApp);

public sealed record PlayClientState(
    string Screen,
    string Nav,
    string Station,
    string PlayerName,
    int RemainingSeconds,
    string? Error,
    string? LaunchedApp,
    IReadOnlyList<PlayTile> Tiles)
{
    public static PlayClientState Build(
        PlayViewSnapshot? view,
        bool signedIn,
        string playerName,
        string nav,
        string? error,
        IReadOnlyList<PlayTile>? catalog = null)
    {
        var station = string.IsNullOrWhiteSpace(view?.StationCode) ? "PC" : view!.StationCode;
        var remaining = view?.RemainingSeconds ?? 0;
        var loggedIn = signedIn && (view?.PlayerLoggedIn ?? false);
        if (!loggedIn)
        {
            return new("login", nav, station, playerName, remaining, error, view?.LaunchedApp, Array.Empty<PlayTile>());
        }
        if (remaining <= 0)
        {
            return new("recharge", nav, station, playerName, remaining, error, view?.LaunchedApp, Array.Empty<PlayTile>());
        }
        return new("home", nav, station, playerName, remaining, error, view?.LaunchedApp, PlayCatalog.TilesFor(nav, catalog));
    }
}
