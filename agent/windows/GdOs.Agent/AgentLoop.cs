namespace GdOs.Agent;

public sealed record AgentTick(
    string StationCode,
    string Desired,
    string? Launch = null,
    int LaunchSeq = 0,
    string? LaunchUri = null,
    string? ProcessName = null);

public interface IHeartbeatClient
{
    Task<AgentTick> SendAsync(
        string macAddress,
        string hardwareUuid,
        CancellationToken cancellationToken,
        bool? gameRunning = null);
}

public interface IGameProbe
{
    bool? IsRunning(string? processName);
}

public interface ISessionCleanup
{
    void Run();
}

public interface ISessionGuard
{
    void Apply(string desired);
}

public sealed class AgentLoop
{
    private readonly IHeartbeatClient _client;
    private readonly ISessionGuard _guard;
    private readonly IPlayScreen _play;
    private readonly IAppLauncher _launcher;
    private readonly IGameProbe? _probe;
    private readonly ISessionCleanup? _cleanup;
    private readonly string _baseUrl;
    private bool _playOpened;
    private int _launchSeq;
    private string? _processName;
    private string _lastDesired = "LOCK";
    private int _missedHeartbeats;

    public AgentLoop(
        IHeartbeatClient client,
        ISessionGuard guard,
        IPlayScreen play,
        string baseUrl,
        IAppLauncher? launcher = null,
        IGameProbe? probe = null,
        ISessionCleanup? cleanup = null)
    {
        _client = client;
        _guard = guard;
        _play = play;
        _launcher = launcher ?? new ConsoleAppLauncher();
        _probe = probe;
        _cleanup = cleanup;
        _baseUrl = baseUrl;
    }

    public async Task<AgentTick> TickAsync(string macAddress, string hardwareUuid, CancellationToken cancellationToken)
    {
        try
        {
            var running = _probe?.IsRunning(_processName);
            var tick = await _client.SendAsync(macAddress, hardwareUuid, cancellationToken, running);
            var desired = RequireKnown(tick.Desired);
            if (_lastDesired == "UNLOCK" && desired == "LOCK")
            {
                _cleanup?.Run();
            }
            _lastDesired = desired;
            _processName = tick.ProcessName;
            _missedHeartbeats = 0;
            OpenPlay(macAddress, hardwareUuid);
            // The play client is the lock screen (sign-in). Cover the desktop only when
            // play is not open. One missed heartbeat keeps play up; a second miss covers.
            _guard.Apply(desired == "UNLOCK" || _playOpened ? "UNLOCK" : "LOCK");
            if (desired == "UNLOCK")
            {
                StartApp(tick);
            }
            return tick with { Desired = desired };
        }
        catch (Exception) when (cancellationToken.IsCancellationRequested)
        {
            throw;
        }
        catch
        {
            _missedHeartbeats++;
            if (!_playOpened || _missedHeartbeats >= 2)
            {
                _guard.Apply("LOCK");
            }
            throw;
        }
    }

    public static string RequireKnown(string desired)
    {
        if (desired is "LOCK" or "UNLOCK")
        {
            return desired;
        }
        throw new InvalidOperationException("The server returned an unknown action.");
    }

    private void OpenPlay(string macAddress, string hardwareUuid)
    {
        if (_playOpened)
        {
            return;
        }
        _play.EnsureOpen(PlayUrl.For(_baseUrl, macAddress, hardwareUuid));
        _playOpened = true;
    }

    private void StartApp(AgentTick tick)
    {
        if (tick.LaunchSeq <= _launchSeq || string.IsNullOrWhiteSpace(tick.Launch))
        {
            return;
        }
        _launcher.Launch(tick.Launch, tick.LaunchUri);
        _launchSeq = tick.LaunchSeq;
    }
}
