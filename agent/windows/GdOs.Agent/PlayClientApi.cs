using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;

namespace GdOs.Agent;

public sealed class PlayClientApi
{
    private readonly HttpClient _http;
    private readonly PlayIdentity _pc;

    public PlayClientApi(HttpClient http, PlayIdentity pc)
    {
        _http = http;
        _pc = pc;
    }

    public Task<PlayViewSnapshot> StatusAsync(CancellationToken cancellationToken)
    {
        return SendPlayAsync("play", null, cancellationToken);
    }

    public Task<(string Token, string DisplayName)> LoginAsync(string username, string password, CancellationToken cancellationToken)
    {
        return AuthenticateAsync("login", new LoginRequest(username, password), cancellationToken);
    }

    public Task<(string Token, string DisplayName)> RegisterAsync(
        string username,
        string password,
        string displayName,
        string mobile,
        string email,
        CancellationToken cancellationToken)
    {
        return AuthenticateAsync("register", new RegisterRequest(username, password, displayName, mobile, email), cancellationToken);
    }

    private async Task<(string Token, string DisplayName)> AuthenticateAsync(string path, object body, CancellationToken cancellationToken)
    {
        using var response = await _http.PostAsJsonAsync($"{_pc.BaseUrl}/customers/{path}", body, cancellationToken);
        await EnsureOk(response, cancellationToken);
        var parsed = await response.Content.ReadFromJsonAsync<LoginResponse>(cancellationToken);
        if (parsed?.needs_verification == true)
        {
            throw new InvalidOperationException("Check your email for a verification link, then sign in.");
        }
        if (parsed is null || string.IsNullOrWhiteSpace(parsed.access_token) || parsed.customer is null)
        {
            throw new InvalidOperationException("The server returned an empty login.");
        }
        return (parsed.access_token, parsed.customer.display_name);
    }

    public Task<PlayViewSnapshot> ClaimAsync(string token, CancellationToken cancellationToken)
    {
        return SendPlayAsync("play/login", token, cancellationToken);
    }

    public Task<PlayViewSnapshot> LockAsync(string token, CancellationToken cancellationToken)
    {
        return SendPlayAsync("play/lock", token, cancellationToken);
    }

    public Task<PlayViewSnapshot> UnlockAsync(string token, CancellationToken cancellationToken)
    {
        return SendPlayAsync("play/unlock", token, cancellationToken);
    }

    public Task<PlayViewSnapshot> LogoutAsync(string token, CancellationToken cancellationToken)
    {
        return SendPlayAsync("play/logout", token, cancellationToken);
    }

    public Task<PlayViewSnapshot> LaunchAsync(string token, string app, CancellationToken cancellationToken)
    {
        return SendPlayAsync("play/launch", token, cancellationToken, app);
    }

    public async Task<IReadOnlyList<PlayTile>> CatalogAsync(CancellationToken cancellationToken)
    {
        using var response = await _http.GetAsync($"{_pc.BaseUrl}/agent/apps", cancellationToken);
        await EnsureOk(response, cancellationToken);
        var rows = await response.Content.ReadFromJsonAsync<List<AppRow>>(cancellationToken);
        if (rows is null)
        {
            return Array.Empty<PlayTile>();
        }
        return rows.Select(row => new PlayTile(
            row.code,
            row.name,
            row.group,
            row.blurb ?? "",
            Installed(row),
            string.IsNullOrWhiteSpace(row.account_mode) ? "own" : row.account_mode)).ToArray();
    }

    public static string DetailFrom(string json)
    {
        try
        {
            using var doc = JsonDocument.Parse(json);
            if (doc.RootElement.TryGetProperty("detail", out var detail) && detail.ValueKind == JsonValueKind.String)
            {
                return detail.GetString() ?? "Request failed.";
            }
        }
        catch (JsonException)
        {
        }
        return "Request failed.";
    }

    private async Task<PlayViewSnapshot> SendPlayAsync(string path, string? token, CancellationToken cancellationToken, string? app = null)
    {
        using var request = new HttpRequestMessage(HttpMethod.Post, $"{_pc.BaseUrl}/agent/{path}");
        if (!string.IsNullOrWhiteSpace(token))
        {
            request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
        }
        request.Content = JsonContent.Create(new PlayRequest(_pc.MacAddress, _pc.HardwareUuid, app));
        using var response = await _http.SendAsync(request, cancellationToken);
        await EnsureOk(response, cancellationToken);
        var parsed = await response.Content.ReadFromJsonAsync<PlayResponse>(cancellationToken);
        if (parsed is null || string.IsNullOrWhiteSpace(parsed.station_code))
        {
            throw new InvalidOperationException("The server returned an empty play view.");
        }
        return new PlayViewSnapshot(
            parsed.station_code,
            parsed.remaining_seconds ?? 0,
            parsed.player_logged_in,
            parsed.launched_app,
            parsed.paused,
            parsed.screen_locked,
            parsed.player_locked,
            parsed.player_message,
            parsed.clock_started,
            string.IsNullOrWhiteSpace(parsed.desired) ? "LOCK" : parsed.desired,
            parsed.wallet_balance_rupees,
            parsed.membership_name,
            parsed.membership_ends_at_utc,
            parsed.just_play_message,
            parsed.save_status,
            HolderUsername: parsed.holder_username);
    }

    private static async Task EnsureOk(HttpResponseMessage response, CancellationToken cancellationToken)
    {
        if (response.IsSuccessStatusCode)
        {
            return;
        }
        var body = await response.Content.ReadAsStringAsync(cancellationToken);
        throw new InvalidOperationException(DetailFrom(body));
    }

    private sealed record LoginRequest(string username, string password);

    private sealed record RegisterRequest(string username, string password, string display_name, string mobile, string email);

    private sealed class LoginResponse
    {
        public string access_token { get; set; } = "";
        public bool needs_verification { get; set; }
        public CustomerResponse? customer { get; set; }
    }

    private sealed class CustomerResponse
    {
        public string display_name { get; set; } = "";
    }

    private sealed class AppRow
    {
        public string code { get; set; } = "";
        public string name { get; set; } = "";
        public string group { get; set; } = "";
        public string? blurb { get; set; }
        public string? launch_kind { get; set; }
        public string? executable_path { get; set; }
        public string? account_mode { get; set; }
    }

    private static bool Installed(AppRow row)
    {
        if (!string.Equals(row.launch_kind, "executable", StringComparison.OrdinalIgnoreCase))
        {
            return true;
        }
        return !string.IsNullOrWhiteSpace(row.executable_path) && File.Exists(row.executable_path);
    }

    private sealed record PlayRequest(string mac_address, string hardware_uuid, string? app);

    private sealed class PlayResponse
    {
        public string station_code { get; set; } = "";
        public int? remaining_seconds { get; set; }
        public bool player_logged_in { get; set; }
        public string? launched_app { get; set; }
        public bool paused { get; set; }
        public bool screen_locked { get; set; }
        public bool player_locked { get; set; }
        public string? player_message { get; set; }
        public bool clock_started { get; set; }
        public string? desired { get; set; }
        public string? wallet_balance_rupees { get; set; }
        public string? membership_name { get; set; }
        public string? membership_ends_at_utc { get; set; }
        public string? just_play_message { get; set; }
        public string? save_status { get; set; }
        public string? holder_username { get; set; }
    }
}
