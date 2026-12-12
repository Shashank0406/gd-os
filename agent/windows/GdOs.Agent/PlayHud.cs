namespace GdOs.Agent;

public static class PlayHud
{
    public static IReadOnlyList<string> Lines(PlayClientState state)
    {
        var lines = new List<string>();
        if (state.Paused)
        {
            lines.Add("Paused");
        }
        if (state.ScreenLocked)
        {
            lines.Add("Floor lock");
        }
        if (!string.IsNullOrWhiteSpace(state.PlayerMessage))
        {
            lines.Add(state.PlayerMessage!);
        }
        if (!string.IsNullOrWhiteSpace(state.JustPlayMessage))
        {
            lines.Add(state.JustPlayMessage!);
        }
        if (state.Unreachable)
        {
            lines.Add("Cannot reach the café server");
        }
        if (!string.IsNullOrWhiteSpace(state.WalletRupees))
        {
            lines.Add($"Wallet ₹{state.WalletRupees}");
        }
        if (!string.IsNullOrWhiteSpace(state.MembershipName))
        {
            lines.Add($"Membership {state.MembershipName}");
        }
        if (state.SaveStatus == "saved")
        {
            lines.Add("Cloud save on this account");
        }
        return lines;
    }
}
