using GdOs.Agent;

var once = args.Contains("--once");
var settings = AgentSettings.Load(AppContext.BaseDirectory);
var intervalSeconds = settings.IntervalSeconds;
var baseUrl = settings.BaseUrl;
var (mac, hardware) = MachineIdentity.Resolve(settings.MacAddress, settings.HardwareUuid);

using var http = new HttpClient { Timeout = TimeSpan.FromSeconds(5) };
using var saveHttp = new HttpClient { Timeout = TimeSpan.FromSeconds(60) };
var loop = new AgentLoop(
    new HttpHeartbeatClient(http, baseUrl),
    Guard(),
    PlayScreen(),
    baseUrl,
    AppLauncher(),
    new WindowsGameProbe(),
    new HttpSessionCleanup(http, baseUrl),
    new HttpSaveSync(saveHttp, baseUrl));
if (once)
{
    try
    {
        var tick = await loop.TickAsync(mac, hardware, CancellationToken.None);
        PrintTick(tick);
        return 0;
    }
    catch (Exception ex)
    {
        Console.Error.WriteLine(ex.Message);
        return 1;
    }
}

using var stopping = new CancellationTokenSource();
Console.CancelKeyPress += (_, eventArgs) =>
{
    eventArgs.Cancel = true;
    stopping.Cancel();
};
while (!stopping.IsCancellationRequested)
{
    try
    {
        var tick = await loop.TickAsync(mac, hardware, stopping.Token);
        PrintTick(tick);
    }
    catch (OperationCanceledException)
    {
        break;
    }
    catch (Exception ex)
    {
        Console.Error.WriteLine(ex.Message);
    }
    try
    {
        await Task.Delay(TimeSpan.FromSeconds(intervalSeconds), stopping.Token);
    }
    catch (OperationCanceledException)
    {
        break;
    }
}
return 0;

static ISessionGuard Guard()
{
    return OperatingSystem.IsWindows() ? new WindowsSessionGuard() : new ConsoleGuard();
}

static IPlayScreen PlayScreen()
{
    return OperatingSystem.IsWindows() ? new WindowsPlayScreen() : new ConsolePlayScreen();
}

static IAppLauncher AppLauncher()
{
    return OperatingSystem.IsWindows() ? new WindowsAppLauncher() : new ConsoleAppLauncher();
}

static void PrintTick(AgentTick tick)
{
    if (string.IsNullOrWhiteSpace(tick.Launch) || tick.LaunchSeq <= 0)
    {
        Console.WriteLine($"{tick.StationCode} {tick.Desired}");
        return;
    }
    Console.WriteLine($"{tick.StationCode} {tick.Desired} LAUNCH {tick.Launch}");
}
