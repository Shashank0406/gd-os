namespace GdOs.Agent;

public static class CafeHttp
{
    public static HttpClient CreateClient()
    {
        var handler = new SocketsHttpHandler
        {
            PooledConnectionIdleTimeout = TimeSpan.FromSeconds(2),
            PooledConnectionLifetime = TimeSpan.FromSeconds(4),
        };
        return new HttpClient(handler) { Timeout = TimeSpan.FromSeconds(5) };
    }

    public static string Describe(Exception error)
    {
        var text = error.Message;
        var inner = error.InnerException;
        while (inner != null)
        {
            if (!string.IsNullOrWhiteSpace(inner.Message) && !text.Contains(inner.Message, StringComparison.Ordinal))
            {
                text += " " + inner.Message;
            }
            inner = inner.InnerException;
        }
        return text;
    }
}
