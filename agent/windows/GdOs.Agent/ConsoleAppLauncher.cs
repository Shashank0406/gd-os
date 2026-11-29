namespace GdOs.Agent;

internal sealed class ConsoleAppLauncher : IAppLauncher
{
    public void Launch(string app)
    {
        Console.WriteLine($"LAUNCH {app}");
    }
}
