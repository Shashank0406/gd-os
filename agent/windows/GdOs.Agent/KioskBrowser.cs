namespace GdOs.Agent;

public static class KioskBrowser
{
    public static ProcessStartInfo StartInfo(string url, string browserPath)
    {
        var info = new ProcessStartInfo
        {
            FileName = browserPath,
            UseShellExecute = false,
        };
        info.ArgumentList.Add($"--app={url}");
        info.ArgumentList.Add("--start-fullscreen");
        info.ArgumentList.Add("--no-first-run");
        info.ArgumentList.Add("--disable-session-crashed-bubble");
        return info;
    }

    public static IEnumerable<string> Candidates()
    {
        var pf = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles);
        var pf86 = Environment.GetFolderPath(Environment.SpecialFolder.ProgramFilesX86);
        var local = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        yield return Path.Combine(pf, "Microsoft", "Edge", "Application", "msedge.exe");
        yield return Path.Combine(pf86, "Microsoft", "Edge", "Application", "msedge.exe");
        yield return Path.Combine(pf, "Google", "Chrome", "Application", "chrome.exe");
        yield return Path.Combine(pf86, "Google", "Chrome", "Application", "chrome.exe");
        yield return Path.Combine(local, "Google", "Chrome", "Application", "chrome.exe");
    }

    public static string? Find()
    {
        return Candidates().FirstOrDefault(File.Exists);
    }
}
