namespace GdOs.Agent;

public sealed record PlayViewSnapshot(
    string StationCode,
    int RemainingSeconds,
    bool PlayerLoggedIn,
    string? LaunchedApp,
    bool Paused = false,
    bool ScreenLocked = false,
    bool PlayerLocked = false,
    string? PlayerMessage = null,
    bool ClockStarted = false,
    string Desired = "LOCK",
    string? WalletRupees = null,
    string? MembershipName = null,
    string? MembershipEndsAt = null,
    string? JustPlayMessage = null,
    string? SaveStatus = null,
    bool Unreachable = false,
    string? HolderUsername = null);

public sealed record PlayClientState(
    string Screen,
    string Nav,
    string Station,
    string PlayerName,
    int RemainingSeconds,
    string? Error,
    string? LaunchedApp,
    IReadOnlyList<PlayTile> Tiles,
    bool Paused = false,
    bool ScreenLocked = false,
    string? PlayerMessage = null,
    string? WalletRupees = null,
    string? MembershipName = null,
    string? JustPlayMessage = null,
    string? SaveStatus = null,
    bool Unreachable = false)
{
    public static PlayClientState Build(
        PlayViewSnapshot? view,
        bool signedIn,
        string playerName,
        string nav,
        string? error,
        IReadOnlyList<PlayTile>? catalog = null,
        string? query = null)
    {
        var station = string.IsNullOrWhiteSpace(view?.StationCode) ? "PC" : view!.StationCode;
        var remaining = view?.RemainingSeconds ?? 0;
        var loggedIn = signedIn && (view?.PlayerLoggedIn ?? false) && !(view?.PlayerLocked ?? false);
        var tiles = loggedIn && remaining > 0 ? PlayCatalog.TilesFor(nav, catalog, query) : Array.Empty<PlayTile>();
        var screen = (view?.PlayerLocked ?? false) || !loggedIn ? "login" : remaining <= 0 ? "recharge" : "home";
        return new(
            screen,
            nav,
            station,
            playerName,
            remaining,
            error,
            view?.LaunchedApp,
            tiles,
            view?.Paused ?? false,
            view?.ScreenLocked ?? false,
            view?.PlayerMessage,
            view?.WalletRupees,
            view?.MembershipName,
            view?.JustPlayMessage,
            view?.SaveStatus,
            view?.Unreachable ?? false);
    }
}
