# Network in Detail

Network in Detail is a local, read-only network details dashboard. It displays
real values reported by the computer running it—never seeded or simulated data.

## Run locally

```powershell
python server.py
```

Open `http://127.0.0.1:4173`.

The server binds to localhost by default, requires no account, and does not send
network information to a cloud service.

## What it shows

- Active interface and local IPv4 address
- Subnet mask and CIDR network range
- Default gateway and measured gateway ping result
- DNS resolvers and DHCP state when exposed by the operating system
- Interface MAC, IPv6, DHCP lease, DNS suffix, Wi-Fi signal, and link rate
- Calculated network/broadcast addresses and usable IPv4 host capacity
- MAC unicast/multicast and universal/local-administration characteristics
- MAC organizational prefixes (OUIs) without transmitting MAC addresses externally
- This computer and devices in its current ARP/neighbor cache
- An explicit, on-demand internet speed test using Cloudflare's test endpoint
- Plain-language explanations of each networking concept

Neighbor discovery is intentionally passive. An ARP/neighbor cache only contains
devices this computer has communicated with recently, so it is not a complete
inventory of every device connected to the router.

The speed test is never automatic. Starting one transfers approximately 12 MB
to and from Cloudflare and returns download, upload, latency, jitter, public IP,
and test-server location.

## Architecture

- `server.py` contains platform-specific inspector classes and a read-only JSON API.
- `NetworkDevice` models a real neighbor-cache entry.
- `NetworkInventory` models a point-in-time operating-system snapshot.
- `NetworkApiClient` retrieves snapshots from the local service.
- `DashboardView` owns rendering and browser interactions.
- `NetworkDashboardApp` coordinates loading and automatic 10-second refreshes.

No third-party dependencies or build step are required.
