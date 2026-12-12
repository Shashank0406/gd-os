namespace GdOs.Agent;

public static class GameProcessWatch
{
    public static bool? IsRunning(string? processName, IEnumerable<string>? running)
    {
        if (string.IsNullOrWhiteSpace(processName) || running is null)
        {
            return null;
        }
        return running.Any(name => string.Equals(name, processName, StringComparison.OrdinalIgnoreCase));
    }
}
