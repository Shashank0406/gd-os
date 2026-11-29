using System.Diagnostics;

namespace GdOs.Agent;

internal sealed class BrowserPlayScreen : IPlayScreen
{
    public void EnsureOpen(string url)
    {
        Process.Start(new ProcessStartInfo { FileName = url, UseShellExecute = true });
    }
}
