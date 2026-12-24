"""Café LAN address for phones. localhost on the server is not reachable from Wi-Fi."""

from ipaddress import AddressValueError, IPv4Address, IPv4Network

LAN_NETS = (IPv4Network("192.168.0.0/16"), IPv4Network("10.0.0.0/8"))

LOOPBACK = {"localhost", "127.0.0.1", "::1", "[::1]"}


def hostname_of(value: str) -> str:
    host = value.split(",")[0].strip()
    if host.startswith("["):
        end = host.find("]")
        return host[1:end].lower() if end != -1 else host.lower()
    if host.count(":") == 1:
        return host.rsplit(":", 1)[0].lower()
    return host.lower()


def port_of(value: str, default: str = "8000") -> str:
    host = value.split(",")[0].strip()
    if host.startswith("["):
        end = host.find("]")
        rest = host[end + 1 :] if end != -1 else ""
        return rest[1:] if rest.startswith(":") and rest[1:] else default
    if host.count(":") == 1:
        return host.rsplit(":", 1)[1] or default
    return default


def is_loopback(value: str) -> bool:
    return hostname_of(value) in LOOPBACK


def is_lan_ipv4(value: str) -> bool:
    host = hostname_of(value)
    try:
        address = IPv4Address(host)
    except AddressValueError:
        return False
    return any(address in network for network in LAN_NETS)


def normalize_lan_host(value: str) -> str:
    host = hostname_of(value.strip())
    if not host:
        return ""
    if is_loopback(host):
        raise ValueError("Use the café server LAN address, not localhost")
    if len(host) > 80:
        raise ValueError("LAN address is too long")
    return host


def book_url(*, scheme: str, request_host: str, lan_host: str) -> str:
    port = port_of(request_host)
    host = lan_host if is_loopback(request_host) and lan_host else (hostname_of(request_host) or "localhost")
    if port in {"", "80"} and scheme == "http":
        return f"{scheme}://{host}/book"
    if port == "443" and scheme == "https":
        return f"{scheme}://{host}/book"
    return f"{scheme}://{host}:{port}/book"
