namespace GdOs.Agent;

public sealed record AgentTick(string StationCode, string Desired, string? Launch = null, int LaunchSeq = 0);

public interface IHeartbeatClient
{
    Task<AgentTick> SendAsync(string macAddress, string hardwareUuid, CancellationToken cancellationToken);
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
    private readonly string _baseUrl;
    private bool _playOpened;
    private int _launchSeq;

    public AgentLoop(IHeartbeatClient client, ISessionGuard guard, IPlayScreen play, string baseUrl, IAppLauncher? launcher = null)
    {
        _client = client;
        _guard = guard;
        _play = play;
        _launcher = launcher ?? new ConsoleAppLauncher();
        _baseUrl = baseUrl;
    }

    public async Task<AgentTick> TickAsync(string macAddress, string hardwareUuid, CancellationToken cancellationToken)
    {
        try
        {
            var tick = await _client.SendAsync(macAddress, hardwareUuid, cancellationToken);
            var desired = RequireKnown(tick.Desired);
            OpenPlay(macAddress, hardwareUuid);
            _guard.Apply(desired);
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
            _guard.Apply("LOCK");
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
        _launcher.Launch(tick.Launch);
        _launchSeq = tick.LaunchSeq;
    }
}
