namespace GdOs.Agent;

internal sealed class ConsoleAppLauncher : IAppLauncher
{
    public void Launch(string app, string? uri)
    {
        Console.WriteLine($"LAUNCH {app}");
    }
}
