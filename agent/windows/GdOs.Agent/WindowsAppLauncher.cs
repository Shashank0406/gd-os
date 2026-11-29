using System.Diagnostics;

namespace GdOs.Agent;

internal sealed class WindowsAppLauncher : IAppLauncher
{
    public void Launch(string app)
    {
        var uri = AppCatalog.UriFor(app);
        if (string.IsNullOrWhiteSpace(uri))
        {
            Console.WriteLine($"LAUNCH {app}");
            return;
        }
        try
        {
            Process.Start(new ProcessStartInfo { FileName = uri, UseShellExecute = true });
        }
        catch
        {
            Console.WriteLine($"LAUNCH {app}");
        }
    }
}
