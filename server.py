from __future__ import annotations

import argparse
import ipaddress
import json
import platform
import re
import socket
import subprocess
import time
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent


def run_command(command: list[str], timeout: float = 4.0) -> str:
    try:
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            encoding="utf-8",
            errors="replace",
        )
        return result.stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def primary_ipv4() -> str | None:
    connection = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        connection.connect(("192.0.2.1", 80))
        return connection.getsockname()[0]
    except OSError:
        try:
            return socket.gethostbyname(socket.gethostname())
        except OSError:
            return None
    finally:
        connection.close()


@dataclass
class NetworkDetails:
    interfaceName: str | None = None
    interfaceDescription: str | None = None
    interfaceMac: str | None = None
    ipAddress: str | None = None
    ipv6Addresses: list[str] = field(default_factory=list)
    subnetMask: str | None = None
    cidr: str | None = None
    networkAddress: str | None = None
    broadcastAddress: str | None = None
    usableHostCount: int | None = None
    addressScope: str | None = None
    gateway: str | None = None
    dnsServers: list[str] = field(default_factory=list)
    dnsSuffix: str | None = None
    dhcpEnabled: bool | None = None
    dhcpServer: str | None = None
    leaseObtained: str | None = None
    leaseExpires: str | None = None
    linkSpeedMbps: float | None = None
    wifiSsid: str | None = None
    wifiSignalPercent: int | None = None


class PlatformInspector(ABC):
    @abstractmethod
    def network_details(self) -> NetworkDetails:
        raise NotImplementedError

    @abstractmethod
    def neighbors(self) -> list[dict[str, Any]]:
        raise NotImplementedError

    def gateway_latency(self, gateway: str | None) -> tuple[bool | None, float | None]:
        if not gateway:
            return None, None
        flag = "-n" if platform.system() == "Windows" else "-c"
        timeout_flag = ["-w", "1200"] if platform.system() == "Windows" else ["-W", "1"]
        started = time.perf_counter()
        output = run_command(["ping", flag, "1", *timeout_flag, gateway], timeout=2.5)
        elapsed = round((time.perf_counter() - started) * 1000, 1)
        if not output:
            return False, None
        success = "ttl=" in output.lower() or "1 received" in output.lower()
        latency_match = re.search(r"time[=<]\s*(\d+(?:\.\d+)?)\s*ms", output, re.IGNORECASE)
        latency = float(latency_match.group(1)) if latency_match else elapsed
        return success, latency if success else None

    @staticmethod
    def make_cidr(ip: str | None, mask: str | None) -> str | None:
        if not ip or not mask:
            return None

    @staticmethod
    def enrich_address_details(details: NetworkDetails) -> NetworkDetails:
        try:
            address = ipaddress.ip_address(details.ipAddress) if details.ipAddress else None
            network = (
                ipaddress.IPv4Network(f"{details.ipAddress}/{details.subnetMask}", strict=False)
                if details.ipAddress and details.subnetMask
                else None
            )
            if address:
                details.addressScope = (
                    "Private" if address.is_private else
                    "Loopback" if address.is_loopback else
                    "Link-local" if address.is_link_local else
                    "Public"
                )
            if network:
                details.cidr = str(network)
                details.networkAddress = str(network.network_address)
                details.broadcastAddress = str(network.broadcast_address)
                details.usableHostCount = max(0, network.num_addresses - 2)
        except ValueError:
            pass
        return details
        try:
            return str(ipaddress.IPv4Network(f"{ip}/{mask}", strict=False))
        except ValueError:
            return None


class WindowsInspector(PlatformInspector):
    SCRIPT = """
$config = Get-NetIPConfiguration |
  Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq 'Up' } |
  Select-Object -First 1
$ip = $config.IPv4Address | Select-Object -First 1
$profile = Get-NetIPInterface -InterfaceIndex $config.InterfaceIndex -AddressFamily IPv4
[pscustomobject]@{
  InterfaceName = $config.InterfaceAlias
  IPAddress = $ip.IPAddress
  PrefixLength = $ip.PrefixLength
  Gateway = $config.IPv4DefaultGateway.NextHop
  DNSServers = @($config.DNSServer.ServerAddresses)
  DHCP = $profile.Dhcp -eq 'Enabled'
} | ConvertTo-Json -Compress
"""

    def network_details(self) -> NetworkDetails:
        return self._ipconfig_details()

    def _ipconfig_details(self) -> NetworkDetails:
        output = run_command(["ipconfig", "/all"])
        active_ip = primary_ipv4()
        blocks = re.split(r"\r?\n(?=\S.*adapter .*:)", output, flags=re.IGNORECASE)
        active_block = next(
            (block for block in blocks if active_ip and active_ip in block),
            "",
        )
        if not active_block:
            return NetworkDetails(ipAddress=active_ip)

        heading = active_block.splitlines()[0].strip()
        interface_match = re.match(r".*adapter\s+(.+):", heading, re.IGNORECASE)

        def field(label: str) -> str | None:
            match = re.search(
                rf"^\s*{re.escape(label)}[^:]*:\s*([^\r\n(]+)",
                active_block,
                re.MULTILINE | re.IGNORECASE,
            )
            return match.group(1).strip() if match else None

        dns_servers: list[str] = []
        dns_match = re.search(
            r"^\s*DNS Servers[^:]*:\s*([^\r\n]+)((?:\r?\n\s{20,}\S+[^\r\n]*)*)",
            active_block,
            re.MULTILINE | re.IGNORECASE,
        )
        if dns_match:
            candidates = [dns_match.group(1), *dns_match.group(2).splitlines()]
            dns_servers = [
                candidate.strip()
                for candidate in candidates
                if candidate.strip() and re.match(r"^[0-9a-fA-F:.%]+$", candidate.strip())
            ]

        mask = field("Subnet Mask")
        ipv6_addresses = [
            value.split("%", 1)[0]
            for value in re.findall(
                r"^\s*(?:Link-local )?IPv6 Address[^:]*:\s*([0-9a-fA-F:%]+)",
                active_block,
                re.MULTILINE | re.IGNORECASE,
            )
        ]
        wifi = self._wifi_details()
        details = NetworkDetails(
            interfaceName=interface_match.group(1) if interface_match else None,
            interfaceDescription=field("Description"),
            interfaceMac=(field("Physical Address") or "").replace("-", ":").upper() or None,
            ipAddress=active_ip,
            ipv6Addresses=ipv6_addresses,
            subnetMask=mask,
            gateway=field("Default Gateway"),
            dnsServers=dns_servers,
            dnsSuffix=field("Connection-specific DNS Suffix"),
            dhcpEnabled=(field("DHCP Enabled") or "").lower() == "yes",
            dhcpServer=field("DHCP Server"),
            leaseObtained=field("Lease Obtained"),
            leaseExpires=field("Lease Expires"),
            linkSpeedMbps=wifi.get("linkSpeedMbps"),
            wifiSsid=wifi.get("ssid"),
            wifiSignalPercent=wifi.get("signalPercent"),
        )
        return self.enrich_address_details(details)

    def _wifi_details(self) -> dict[str, Any]:
        output = run_command(["netsh", "wlan", "show", "interfaces"])

        def value(label: str) -> str | None:
            match = re.search(rf"^\s*{re.escape(label)}\s*:\s*(.+)$", output, re.MULTILINE | re.IGNORECASE)
            return match.group(1).strip() if match else None

        receive = value("Receive rate (Mbps)")
        transmit = value("Transmit rate (Mbps)")
        rates = [float(rate) for rate in (receive, transmit) if rate and rate.replace(".", "", 1).isdigit()]
        signal = value("Signal")
        return {
            "ssid": value("SSID"),
            "signalPercent": int(signal.rstrip("%")) if signal and signal.rstrip("%").isdigit() else None,
            "linkSpeedMbps": min(rates) if rates else None,
        }

    def neighbors(self) -> list[dict[str, Any]]:
        output = run_command(["arp", "-a"])
        entries = []
        for ip, mac, kind in re.findall(
            r"^\s*(\d{1,3}(?:\.\d{1,3}){3})\s+([0-9a-fA-F-]{17})\s+(\w+)",
            output,
            re.MULTILINE,
        ):
            try:
                address = ipaddress.ip_address(ip)
            except ValueError:
                continue
            if address.is_multicast or mac.lower() == "ff-ff-ff-ff-ff-ff":
                continue
            entries.append({
                "ip": ip,
                "mac": mac.replace("-", ":").upper(),
                "entryType": kind.capitalize(),
            })
        return entries


class UnixInspector(PlatformInspector):
    def network_details(self) -> NetworkDetails:
        ip = primary_ipv4()
        route_output = run_command(["ip", "route"]) if platform.system() == "Linux" else run_command(["route", "-n", "get", "default"])
        gateway_match = re.search(r"(?:default via|gateway:)\s+(\d{1,3}(?:\.\d{1,3}){3})", route_output)
        interface_match = re.search(r"(?:dev|interface:)\s+([^\s]+)", route_output)
        dns = []
        try:
            resolv = Path("/etc/resolv.conf").read_text(encoding="utf-8", errors="replace")
            dns = re.findall(r"^nameserver\s+(\S+)", resolv, re.MULTILINE)
        except OSError:
            pass
        details = NetworkDetails(
            interfaceName=interface_match.group(1) if interface_match else None,
            ipAddress=ip,
            gateway=gateway_match.group(1) if gateway_match else None,
            dnsServers=dns,
        )
        return self.enrich_address_details(details)

    def neighbors(self) -> list[dict[str, Any]]:
        output = run_command(["ip", "neigh"]) if platform.system() == "Linux" else run_command(["arp", "-an"])
        entries = []
        pattern = r"(\d{1,3}(?:\.\d{1,3}){3}).*?(?:lladdr| at )\s*([0-9a-fA-F:]{17})"
        for ip, mac in re.findall(pattern, output):
            entries.append({"ip": ip, "mac": mac.upper()})
        return entries


class NetworkSnapshotService:
    def __init__(self, inspector: PlatformInspector):
        self.inspector = inspector

    def snapshot(self) -> dict[str, Any]:
        details = self.inspector.network_details()
        reachable, latency = self.inspector.gateway_latency(details.gateway)
        hostname = socket.gethostname()
        devices = [
            {
                "id": f"local-{details.ipAddress}",
                "name": hostname,
                "ipAddress": details.ipAddress,
                "macAddress": details.interfaceMac or "Unavailable",
                "role": "This device",
                "source": "Operating system",
                "status": "observed",
                "isLocal": True,
                **self._address_facts(details.ipAddress, details.interfaceMac, details.cidr),
            }
        ] if details.ipAddress else []

        seen = {details.ipAddress}
        for neighbor in self.inspector.neighbors():
            if neighbor["ip"] in seen:
                continue
            seen.add(neighbor["ip"])
            is_gateway = neighbor["ip"] == details.gateway
            devices.append(
                {
                    "id": f"neighbor-{neighbor['ip']}",
                    "name": "Default gateway" if is_gateway else neighbor["ip"],
                    "ipAddress": neighbor["ip"],
                    "macAddress": neighbor["mac"],
                    "role": "Gateway" if is_gateway else "Network neighbor",
                    "source": "ARP / neighbor cache",
                    "status": "observed",
                    "isLocal": False,
                    "entryType": neighbor.get("entryType", "Neighbor"),
                    **self._address_facts(neighbor["ip"], neighbor["mac"], details.cidr),
                }
            )

        return {
            "snapshotAt": datetime.now(timezone.utc).isoformat(),
            "hostname": hostname,
            "platform": f"{platform.system()} {platform.release()}",
            "network": asdict(details),
            "gatewayReachable": reachable,
            "gatewayLatencyMs": latency,
            "devices": devices,
            "discoveryNote": (
                "Devices are read passively from this computer's ARP/neighbor cache. "
                "Only devices recently contacted by this computer may appear."
            ),
        }

    @staticmethod
    def _address_facts(ip_value: str | None, mac_value: str | None, cidr: str | None) -> dict[str, Any]:
        facts: dict[str, Any] = {
            "ipScope": "Unknown",
            "sameSubnet": None,
            "macAdministration": "Unavailable",
            "macTransmission": "Unavailable",
            "oui": "Unavailable",
        }
        try:
            address = ipaddress.ip_address(ip_value) if ip_value else None
            if address:
                facts["ipScope"] = (
                    "Private" if address.is_private else
                    "Loopback" if address.is_loopback else
                    "Link-local" if address.is_link_local else
                    "Public"
                )
                facts["sameSubnet"] = address in ipaddress.ip_network(cidr) if cidr else None
        except ValueError:
            pass

        if mac_value and re.fullmatch(r"(?:[0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}", mac_value):
            first_octet = int(mac_value.split(":", 1)[0], 16)
            facts["macAdministration"] = "Locally administered" if first_octet & 0b10 else "Universally administered"
            facts["macTransmission"] = "Multicast" if first_octet & 0b1 else "Unicast"
            facts["oui"] = ":".join(mac_value.upper().split(":")[:3])
        return facts


class SpeedTestService:
    DOWNLOAD_URL = "https://speed.cloudflare.com/__down?bytes=10000000"
    UPLOAD_URL = "https://speed.cloudflare.com/__up"
    LATENCY_URL = "https://speed.cloudflare.com/__down?bytes=1"
    PUBLIC_IP_URL = "https://api.ipify.org?format=json"
    HEADERS = {
        "User-Agent": "Network-in-Detail/1.0 local-network-dashboard",
        "Accept": "application/json, application/octet-stream;q=0.9, */*;q=0.8",
    }

    @staticmethod
    def _request(request: urllib.request.Request, timeout: float = 25) -> tuple[bytes, float]:
        started = time.perf_counter()
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read()
        return payload, time.perf_counter() - started

    def run(self) -> dict[str, Any]:
        latency_samples = []
        for _ in range(3):
            started = time.perf_counter()
            with urllib.request.urlopen(
                urllib.request.Request(self.LATENCY_URL, headers=self.HEADERS),
                timeout=6,
            ) as response:
                response.read()
            latency_samples.append((time.perf_counter() - started) * 1000)

        download_payload, download_seconds = self._request(
            urllib.request.Request(
                self.DOWNLOAD_URL,
                headers={**self.HEADERS, "Cache-Control": "no-cache"},
            )
        )
        upload_payload = bytes(2_000_000)
        _, upload_seconds = self._request(
            urllib.request.Request(
                self.UPLOAD_URL,
                data=upload_payload,
                method="POST",
                headers={**self.HEADERS, "Content-Type": "application/octet-stream"},
            )
        )
        public_ip_payload, _ = self._request(
            urllib.request.Request(self.PUBLIC_IP_URL, headers=self.HEADERS),
            timeout=6,
        )
        public_ip = json.loads(public_ip_payload).get("ip")
        return {
            "testedAt": datetime.now(timezone.utc).isoformat(),
            "provider": "Cloudflare Speed Test",
            "downloadMbps": round((len(download_payload) * 8) / download_seconds / 1_000_000, 1),
            "uploadMbps": round((len(upload_payload) * 8) / upload_seconds / 1_000_000, 1),
            "latencyMs": round(min(latency_samples), 1),
            "jitterMs": round(max(latency_samples) - min(latency_samples), 1),
            "publicIp": public_ip,
            "serverLocation": None,
            "bytesTransferred": len(download_payload) + len(upload_payload),
        }


class DashboardHandler(SimpleHTTPRequestHandler):
    service: NetworkSnapshotService
    speed_test_service = SpeedTestService()

    def __init__(self, *args: Any, **kwargs: Any):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def do_GET(self) -> None:
        if self.path.split("?", 1)[0] == "/api/network":
            try:
                payload = json.dumps(self.service.snapshot()).encode("utf-8")
                self.send_response(200)
            except Exception as error:
                payload = json.dumps({"error": str(error)}).encode("utf-8")
                self.send_response(500)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        super().do_GET()

    def do_POST(self) -> None:
        if self.path.split("?", 1)[0] != "/api/speed-test":
            self.send_error(404)
            return
        try:
            payload = json.dumps(self.speed_test_service.run()).encode("utf-8")
            self.send_response(200)
        except (OSError, TimeoutError, urllib.error.URLError, json.JSONDecodeError) as error:
            payload = json.dumps({
                "error": "The internet speed test could not reach its test endpoint.",
                "detail": str(error),
            }).encode("utf-8")
            self.send_response(502)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


def create_inspector() -> PlatformInspector:
    return WindowsInspector() if platform.system() == "Windows" else UnixInspector()


def main() -> None:
    parser = argparse.ArgumentParser(description="Serve the Network in Detail local dashboard.")
    parser.add_argument("--host", default="127.0.0.1", help="Bind address (default: localhost only)")
    parser.add_argument("--port", type=int, default=4173)
    args = parser.parse_args()

    DashboardHandler.service = NetworkSnapshotService(create_inspector())
    server = ThreadingHTTPServer((args.host, args.port), DashboardHandler)
    print(f"Network in Detail is running at http://{args.host}:{args.port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
