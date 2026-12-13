using System.Net.Http.Json;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace GdOs.Agent;

public interface ISaveSync
{
    void Restore(string macAddress, string hardwareUuid);
    void Backup(string macAddress, string hardwareUuid);
}

public static class CloudSavePaths
{
    public static bool IsLocalRoot(string path)
    {
        if (string.IsNullOrWhiteSpace(path) || path.Contains("..") || path.IndexOfAny(new[] { '*', '?' }) >= 0)
        {
            return false;
        }
        return Path.IsPathRooted(path) && !SessionCleanup.IsBroad(path);
    }

    public static bool KeepFile(string gameCode, string root, string relative)
    {
        if (string.IsNullOrWhiteSpace(relative) || relative.Contains(".."))
        {
            return false;
        }
        if (!string.Equals(gameCode, "cs2", StringComparison.OrdinalIgnoreCase))
        {
            return true;
        }
        var leaf = Path.GetFileName(root.TrimEnd('\\', '/'));
        if (!string.Equals(leaf, "userdata", StringComparison.OrdinalIgnoreCase))
        {
            return true;
        }
        return relative.Replace('\\', '/').Split('/', StringSplitOptions.RemoveEmptyEntries).Contains("730");
    }

    public static string LocalFile(string root, string relative)
    {
        var parts = relative.Replace('\\', '/').Split('/', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length > 1 && int.TryParse(parts[0], out _))
        {
            parts = parts[1..];
        }
        return Path.GetFullPath(Path.Combine(new[] { root }.Concat(parts).ToArray()));
    }

    public static string StorePath(int rootIndex, string relative)
    {
        return $"{rootIndex}/{relative.Replace('\\', '/').Trim('/')}";
    }
}

public sealed class HttpSaveSync : ISaveSync
{
    private readonly HttpClient _http;
    private readonly string _baseUrl;

    public HttpSaveSync(HttpClient http, string baseUrl)
    {
        _http = http;
        _baseUrl = baseUrl.TrimEnd('/');
    }

    public void Restore(string macAddress, string hardwareUuid)
    {
        if (!OperatingSystem.IsWindows())
        {
            return;
        }
        try
        {
            var bundle = Post<SavePullResponse>("/agent/saves/pull", new StationBody(macAddress, hardwareUuid));
            if (bundle is null)
            {
                return;
            }
            foreach (var file in bundle.files ?? Array.Empty<SaveFileBody>())
            {
                WriteFile(bundle.roots ?? Array.Empty<SaveRootBody>(), file);
            }
            Console.WriteLine($"SAVES restored {bundle.files?.Length ?? 0}");
        }
        catch (Exception ex)
        {
            Console.WriteLine($"SAVES restore failed {ex.Message}");
        }
    }

    public void Backup(string macAddress, string hardwareUuid)
    {
        if (!OperatingSystem.IsWindows())
        {
            return;
        }
        try
        {
            var bundle = Post<SavePullResponse>("/agent/saves/pull", new StationBody(macAddress, hardwareUuid));
            var files = Collect(bundle?.roots ?? Array.Empty<SaveRootBody>());
            Post<SaveOutBody[]>("/agent/saves/push", new SavePushBody(macAddress, hardwareUuid, files));
            Console.WriteLine($"SAVES backed up {files.Length}");
        }
        catch (Exception ex)
        {
            Console.WriteLine($"SAVES backup failed {ex.Message}");
        }
    }

    private T? Post<T>(string path, object body)
    {
        using var response = _http.PostAsJsonAsync($"{_baseUrl}{path}", body).GetAwaiter().GetResult();
        var text = response.Content.ReadAsStringAsync().GetAwaiter().GetResult();
        if (!response.IsSuccessStatusCode)
        {
            throw new InvalidOperationException(text);
        }
        return JsonSerializer.Deserialize<T>(text, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
    }

    private static void WriteFile(IReadOnlyList<SaveRootBody> roots, SaveFileBody file)
    {
        var match = MatchRoot(roots, file.game_code, file.relative_path);
        if (match is null || !CloudSavePaths.IsLocalRoot(match.local_path))
        {
            return;
        }
        var destination = CloudSavePaths.LocalFile(match.local_path, file.relative_path);
        var rootFull = Path.GetFullPath(match.local_path).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
        var prefix = rootFull + Path.DirectorySeparatorChar;
        if (!destination.StartsWith(prefix, StringComparison.OrdinalIgnoreCase)
            && !string.Equals(destination, rootFull, StringComparison.OrdinalIgnoreCase))
        {
            return;
        }
        Directory.CreateDirectory(Path.GetDirectoryName(destination)!);
        File.WriteAllBytes(destination, Convert.FromBase64String(file.content_base64 ?? ""));
    }

    private static SaveRootBody? MatchRoot(IReadOnlyList<SaveRootBody> roots, string gameCode, string relative)
    {
        var gameRoots = roots.Where(item => string.Equals(item.game_code, gameCode, StringComparison.OrdinalIgnoreCase)).ToArray();
        var parts = relative.Replace('\\', '/').Split('/', StringSplitOptions.RemoveEmptyEntries);
        if (parts.Length > 1 && int.TryParse(parts[0], out var index) && index >= 0 && index < gameRoots.Length)
        {
            return gameRoots[index];
        }
        return gameRoots.FirstOrDefault();
    }

    private static SaveFileBody[] Collect(IReadOnlyList<SaveRootBody> roots)
    {
        var files = new List<SaveFileBody>();
        for (var index = 0; index < roots.Count; index++)
        {
            var root = roots[index];
            if (!CloudSavePaths.IsLocalRoot(root.local_path) || !Directory.Exists(root.local_path))
            {
                continue;
            }
            var gameIndex = roots.Take(index).Count(item => string.Equals(item.game_code, root.game_code, StringComparison.OrdinalIgnoreCase));
            foreach (var path in Directory.EnumerateFiles(root.local_path, "*", SearchOption.AllDirectories))
            {
                var relative = Path.GetRelativePath(root.local_path, path);
                if (!CloudSavePaths.KeepFile(root.game_code, root.local_path, relative))
                {
                    continue;
                }
                var info = new FileInfo(path);
                if (info.Length <= 0 || info.Length > 16_000_000)
                {
                    continue;
                }
                files.Add(new SaveFileBody
                {
                    game_code = root.game_code,
                    relative_path = CloudSavePaths.StorePath(gameIndex, relative),
                    content_base64 = Convert.ToBase64String(File.ReadAllBytes(path)),
                });
            }
        }
        return files.ToArray();
    }

    private sealed record StationBody(string mac_address, string hardware_uuid);

    private sealed record SavePushBody(string mac_address, string hardware_uuid, SaveFileBody[] files);

    private sealed class SavePullResponse
    {
        public SaveRootBody[]? roots { get; set; }
        public SaveFileBody[]? files { get; set; }
    }

    private sealed class SaveRootBody
    {
        public string game_code { get; set; } = "";
        public string local_path { get; set; } = "";
    }

    private sealed class SaveFileBody
    {
        public string game_code { get; set; } = "";
        public string relative_path { get; set; } = "";
        public string content_base64 { get; set; } = "";
    }

    private sealed class SaveOutBody
    {
        [JsonPropertyName("game_code")]
        public string game_code { get; set; } = "";
    }
}
