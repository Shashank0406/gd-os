using System.Diagnostics;

namespace GdOs.Agent;

internal sealed class WindowsAppLauncher : IAppLauncher
{
    public void Launch(string app, string? uri)
    {
        uri = string.IsNullOrWhiteSpace(uri) ? AppCatalog.UriFor(app) : uri;
        var exists = !string.IsNullOrWhiteSpace(uri) && File.Exists(uri);
        var rejected = LaunchPolicy.Reject(uri, exists);
        if (rejected is not null)
        {
            Console.WriteLine($"LAUNCH {app} {rejected}");
            return;
        }
        try
        {
            Process.Start(new ProcessStartInfo { FileName = uri, UseShellExecute = true });
            Console.WriteLine($"LAUNCH {app} ok");
        }
        catch
        {
            Console.WriteLine($"LAUNCH {app} failed");
        }
    }
}
