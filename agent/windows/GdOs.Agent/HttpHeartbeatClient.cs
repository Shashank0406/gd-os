using System.Net.Http.Json;

namespace GdOs.Agent;

public sealed class HttpHeartbeatClient : IHeartbeatClient
{
    private readonly HttpClient _http;
    private readonly string _baseUrl;

    public HttpHeartbeatClient(HttpClient http, string baseUrl)
    {
        _http = http;
        _baseUrl = baseUrl.TrimEnd('/');
    }

    public async Task<AgentTick> SendAsync(
        string macAddress,
        string hardwareUuid,
        CancellationToken cancellationToken,
        bool? gameRunning = null)
    {
        try
        {
            return await SendOnce(macAddress, hardwareUuid, cancellationToken, gameRunning);
        }
        catch (HttpRequestException)
        {
            return await SendOnce(macAddress, hardwareUuid, cancellationToken, gameRunning);
        }
        catch (TaskCanceledException) when (!cancellationToken.IsCancellationRequested)
        {
            return await SendOnce(macAddress, hardwareUuid, cancellationToken, gameRunning);
        }
    }

    private async Task<AgentTick> SendOnce(
        string macAddress,
        string hardwareUuid,
        CancellationToken cancellationToken,
        bool? gameRunning)
    {
        var body = new HeartbeatRequest(macAddress, hardwareUuid, gameRunning);
        using var request = new HttpRequestMessage(HttpMethod.Post, $"{_baseUrl}/agent/heartbeat")
        {
            Content = JsonContent.Create(body),
        };
        request.Headers.ConnectionClose = true;
        using var response = await _http.SendAsync(request, cancellationToken);
        if (!response.IsSuccessStatusCode)
        {
            var text = await response.Content.ReadAsStringAsync(cancellationToken);
            throw new InvalidOperationException(string.IsNullOrWhiteSpace(text)
                ? $"Heartbeat failed {(int)response.StatusCode}."
                : text);
        }
        var parsed = await response.Content.ReadFromJsonAsync<HeartbeatResponse>(cancellationToken);
        if (parsed is null || string.IsNullOrWhiteSpace(parsed.station_code) || string.IsNullOrWhiteSpace(parsed.desired))
        {
            throw new InvalidOperationException("The server returned an empty heartbeat.");
        }
        return new AgentTick(
            parsed.station_code,
            parsed.desired,
            parsed.launch,
            parsed.launch_seq,
            parsed.launch_uri,
            parsed.process_name);
    }

    private sealed record HeartbeatRequest(string mac_address, string hardware_uuid, bool? game_running);

    private sealed class HeartbeatResponse
    {
        public string station_code { get; set; } = "";
        public string desired { get; set; } = "";
        public string? launch { get; set; }
        public int launch_seq { get; set; }
        public string? launch_uri { get; set; }
        public string? process_name { get; set; }
    }
}
