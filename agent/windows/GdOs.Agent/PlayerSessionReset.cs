using System.Diagnostics;
using System.Text.Json;

namespace GdOs.Agent;

public sealed class WindowsGameProbe : IGameProbe
{
    public bool? IsRunning(string? processName)
    {
        if (string.IsNullOrWhiteSpace(processName) || !OperatingSystem.IsWindows())
        {
            return null;
        }
        var names = Process.GetProcesses().Select(process => process.ProcessName);
        return GameProcessWatch.IsRunning(processName, names);
    }
}

public sealed class HttpSessionCleanup : ISessionCleanup
{
    private readonly HttpClient _http;
    private readonly string _baseUrl;

    public HttpSessionCleanup(HttpClient http, string baseUrl)
    {
        _http = http;
        _baseUrl = baseUrl.TrimEnd('/');
    }

    public void Run()
    {
        if (!OperatingSystem.IsWindows())
        {
            return;
        }
        try
        {
            var json = _http.GetStringAsync($"{_baseUrl}/agent/cleanup").GetAwaiter().GetResult();
            using var doc = JsonDocument.Parse(json);
            var processes = Read(doc.RootElement, "processes");
            var directories = Read(doc.RootElement, "directories");
            foreach (var action in SessionCleanup.Plan(processes, directories))
            {
                Console.WriteLine($"CLEANUP {action}");
                if (action.StartsWith("stop ", StringComparison.Ordinal))
                {
                    Stop(action["stop ".Length..]);
                }
                else if (action.StartsWith("clear ", StringComparison.Ordinal))
                {
                    Clear(action["clear ".Length..]);
                }
            }
        }
        catch (Exception ex)
        {
            Console.WriteLine($"CLEANUP failed {ex.Message}");
        }
    }

    private static IReadOnlyList<string> Read(JsonElement root, string name)
    {
        if (!root.TryGetProperty(name, out var value) || value.ValueKind != JsonValueKind.Array)
        {
            return Array.Empty<string>();
        }
        return value.EnumerateArray().Where(item => item.ValueKind == JsonValueKind.String).Select(item => item.GetString() ?? "").ToArray();
    }

    private static void Stop(string processName)
    {
        foreach (var process in Process.GetProcessesByName(Path.GetFileNameWithoutExtension(processName)))
        {
            try
            {
                process.Kill(entireProcessTree: false);
                Console.WriteLine($"CLEANUP stopped {process.ProcessName}");
            }
            catch (Exception ex)
            {
                Console.WriteLine($"CLEANUP stop failed {process.ProcessName} {ex.Message}");
            }
        }
    }

    private static void Clear(string directory)
    {
        if (SessionCleanup.IsBroad(directory) || !Directory.Exists(directory))
        {
            Console.WriteLine($"CLEANUP skip {directory}");
            return;
        }
        foreach (var file in Directory.EnumerateFiles(directory, "*", SearchOption.AllDirectories))
        {
            Console.WriteLine($"CLEANUP file {file}");
            File.Delete(file);
        }
    }
}
