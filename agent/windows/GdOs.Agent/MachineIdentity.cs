using System.Management;
using System.Net.NetworkInformation;

namespace GdOs.Agent;

public static class MachineIdentity
{
    public static (string Mac, string Hardware) Resolve(string? configuredMac, string? configuredHardware)
    {
        var mac = string.IsNullOrWhiteSpace(configuredMac) ? ReadMac() : configuredMac.Trim();
        var hardware = string.IsNullOrWhiteSpace(configuredHardware) ? ReadHardware() : configuredHardware.Trim();
        return (mac, hardware);
    }

    private static string ReadMac()
    {
        if (!OperatingSystem.IsWindows())
        {
            throw new InvalidOperationException("This Mac run needs GD_OS_AGENT_MAC and GD_OS_AGENT_HARDWARE.");
        }
        var chosen = ChooseMac(NetworkInterface.GetAllNetworkInterfaces().Select(nic =>
        {
            var bytes = nic.GetPhysicalAddress().GetAddressBytes();
            var mac = bytes.Length == 6 ? string.Join(":", bytes.Select(part => part.ToString("x2"))) : "";
            return new AdapterMac(
                mac,
                nic.OperationalStatus == OperationalStatus.Up,
                nic.NetworkInterfaceType.ToString(),
                nic.Name,
                nic.Description);
        }));
        if (string.IsNullOrWhiteSpace(chosen))
        {
            throw new InvalidOperationException("No network adapter was found.");
        }
        return chosen;
    }

    public static string? ChooseMac(IEnumerable<AdapterMac> adapters)
    {
        var physical = adapters
            .Where(adapter => adapter.Up && adapter.Mac.Length == 17 && IsPhysical(adapter))
            .ToArray();
        return physical.FirstOrDefault(adapter => adapter.Kind == "Ethernet").Mac
            ?? physical.FirstOrDefault(adapter => adapter.Kind is "Wireless80211" or "Wireless").Mac
            ?? physical.Select(adapter => adapter.Mac).FirstOrDefault();
    }

    private static bool IsPhysical(AdapterMac adapter)
    {
        if (adapter.Kind is "Loopback" or "Tunnel" or "Ppp")
        {
            return false;
        }
        var text = $"{adapter.Name} {adapter.Description}";
        string[] virtualMarks =
        [
            "hyper-v",
            "vethernet",
            "wsl",
            "virtual",
            "vmware",
            "virtualbox",
            "tap-windows",
            "vpn",
            "bluetooth",
            "docker",
            "pseudo",
        ];
        return !virtualMarks.Any(mark => text.Contains(mark, StringComparison.OrdinalIgnoreCase));
    }

    private static string ReadHardware()
    {
        if (!OperatingSystem.IsWindows())
        {
            throw new InvalidOperationException("This Mac run needs GD_OS_AGENT_MAC and GD_OS_AGENT_HARDWARE.");
        }
        using var searcher = new ManagementObjectSearcher("SELECT UUID FROM Win32_ComputerSystemProduct");
        foreach (var item in searcher.Get())
        {
            var uuid = item["UUID"]?.ToString();
            if (!string.IsNullOrWhiteSpace(uuid))
            {
                return uuid;
            }
        }
        throw new InvalidOperationException("The hardware id was not found.");
    }
}

public readonly record struct AdapterMac(string Mac, bool Up, string Kind, string Name, string Description);
