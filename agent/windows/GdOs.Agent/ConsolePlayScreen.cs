namespace GdOs.Agent;

internal sealed class ConsolePlayScreen : IPlayScreen
{
    public void EnsureOpen(string url)
    {
        Console.WriteLine(url);
    }
}
