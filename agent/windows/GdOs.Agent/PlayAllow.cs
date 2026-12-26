namespace GdOs.Agent;

public static class PlayAllow
{
    public static bool Allows(string playUrl, string target)
    {
        if (!Uri.TryCreate(target, UriKind.Absolute, out var uri))
        {
            return false;
        }
        if (uri.Scheme == "about" || uri.Scheme == "data")
        {
            return true;
        }
        if (IsGoogle(uri))
        {
            return true;
        }
        if (!Uri.TryCreate(playUrl, UriKind.Absolute, out var home))
        {
            return false;
        }
        return uri.Scheme == home.Scheme && uri.Host == home.Host && uri.Port == home.Port;
    }

    public static bool IsGoogle(string target)
    {
        return Uri.TryCreate(target, UriKind.Absolute, out var uri) && IsGoogle(uri);
    }

    public static bool IsGoogle(Uri uri)
    {
        if (!string.Equals(uri.Scheme, "https", StringComparison.OrdinalIgnoreCase))
        {
            return false;
        }
        var host = uri.Host;
        return host.Equals("accounts.google.com", StringComparison.OrdinalIgnoreCase)
            || host.Equals("accounts.youtube.com", StringComparison.OrdinalIgnoreCase)
            || host.EndsWith(".google.com", StringComparison.OrdinalIgnoreCase)
            || host.EndsWith(".gstatic.com", StringComparison.OrdinalIgnoreCase)
            || host.EndsWith(".googleapis.com", StringComparison.OrdinalIgnoreCase)
            || host.EndsWith(".googleusercontent.com", StringComparison.OrdinalIgnoreCase)
            || host.EndsWith(".youtube.com", StringComparison.OrdinalIgnoreCase);
    }
}
