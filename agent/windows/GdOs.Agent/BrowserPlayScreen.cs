using System.Diagnostics;

namespace GdOs.Agent;

internal sealed class BrowserPlayScreen : IPlayScreen
{
    public void EnsureOpen(string url)
    {
        var browser = KioskBrowser.Find();
        if (browser is not null)
        {
            try
            {
                Process.Start(KioskBrowser.StartInfo(url, browser));
                return;
            }
            catch (Exception ex)
            {
                Console.Error.WriteLine(ex.Message);
            }
        }
        Process.Start(new ProcessStartInfo { FileName = url, UseShellExecute = true });
    }
}
