export class DashboardView {
  constructor() {
    this.elements = {
      list: document.querySelector("#device-list"),
      search: document.querySelector("#device-search"),
      empty: document.querySelector("#empty-state"),
      refresh: document.querySelector("#refresh-button"),
      drawer: document.querySelector("#device-drawer"),
      drawerContent: document.querySelector("#drawer-content"),
      drawerBackdrop: document.querySelector("#drawer-backdrop"),
      drawerClose: document.querySelector("#drawer-close"),
      toast: document.querySelector("#toast"),
      error: document.querySelector("#service-error"),
      mobileMenu: document.querySelector("#mobile-menu"),
      sidebar: document.querySelector(".sidebar"),
      speedTest: document.querySelector("#speed-test-button"),
    };
    this.toastTimer = null;
  }

  bindHandlers({ onSearch, onRefresh, onSpeedTest, onSelectDevice }) {
    this.elements.search.addEventListener("input", (event) => onSearch(event.target.value));
    this.elements.refresh.addEventListener("click", onRefresh);
    this.elements.speedTest.addEventListener("click", onSpeedTest);
    this.elements.list.addEventListener("click", (event) => {
      const row = event.target.closest("[data-device-id]");
      if (row) onSelectDevice(row.dataset.deviceId);
    });
    this.elements.list.addEventListener("keydown", (event) => {
      const row = event.target.closest("[data-device-id]");
      if (row && (event.key === "Enter" || event.key === " ")) {
        event.preventDefault();
        onSelectDevice(row.dataset.deviceId);
      }
    });
    this.elements.drawerClose.addEventListener("click", () => this.closeDrawer());
    this.elements.drawerBackdrop.addEventListener("click", () => this.closeDrawer());
    this.elements.mobileMenu.addEventListener("click", () => this.elements.sidebar.classList.toggle("open"));
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") this.closeDrawer();
    });
  }

  render(inventory, devices) {
    const network = inventory.network;
    this.setText("#network-name", network.interfaceName || "Active network");
    this.setText("#sidebar-network", network.interfaceName || "Active network");
    this.setText("#sidebar-subnet", network.cidr || network.ipAddress || "Not detected");
    this.setText("#sidebar-device-count", inventory.totalCount);
    this.setText("#stat-devices", inventory.totalCount);
    this.setText("#stat-interface", network.interfaceName || "Unknown");
    this.setText("#stat-ip", network.ipAddress || "Unavailable");
    this.setText("#stat-gateway", network.gateway || "Unavailable");
    this.setText("#last-updated", this.formatTime(inventory.snapshotAt));
    this.setText("#host-name", inventory.hostname);
    this.setText("#host-platform", inventory.platform);
    this.setText("#detail-ip", network.ipAddress || "Unavailable");
    this.setText("#detail-mask", network.subnetMask || "Unavailable");
    this.setText("#detail-cidr", network.cidr || "Unavailable");
    this.setText("#detail-gateway", network.gateway || "Unavailable");
    this.setText("#detail-dns", (network.dnsServers || []).join(", ") || "Unavailable");
    this.setText("#detail-dhcp", this.formatBoolean(network.dhcpEnabled));
    this.setText("#detail-mac", network.interfaceMac || "Unavailable");
    this.setText("#detail-ipv6", (network.ipv6Addresses || []).join(", ") || "Unavailable");
    this.setText("#detail-network", network.networkAddress || "Unavailable");
    this.setText("#detail-broadcast", network.broadcastAddress || "Unavailable");
    this.setText("#detail-hosts", network.usableHostCount ?? "Unavailable");
    this.setText("#detail-dhcp-server", network.dhcpServer || "Unavailable");
    this.setText("#detail-dns-suffix", network.dnsSuffix || "Unavailable");
    this.setText("#detail-link-speed", network.linkSpeedMbps ? `${network.linkSpeedMbps} Mbps` : "Unavailable");
    this.setText("#host-adapter", network.interfaceDescription || network.interfaceName || "Adapter unavailable");
    this.setText("#host-mac", network.interfaceMac || "MAC unavailable");
    this.setText("#host-wifi", network.wifiSsid ? `${network.wifiSsid}${network.wifiSignalPercent !== null ? ` · ${network.wifiSignalPercent}% signal` : ""}` : "Not a detected Wi-Fi connection");
    this.setText("#lease-obtained", network.leaseObtained || "Unavailable");
    this.setText("#lease-expires", network.leaseExpires || "Unavailable");
    this.setText("#discovery-note", inventory.discoveryNote);

    const gatewayStatus = document.querySelector("#gateway-status");
    gatewayStatus.className = `gateway-state ${inventory.gatewayReachable === true ? "reachable" : inventory.gatewayReachable === false ? "unreachable" : "unknown"}`;
    gatewayStatus.textContent =
      inventory.gatewayReachable === true
        ? `Reachable${inventory.gatewayLatencyMs !== null ? ` · ${inventory.gatewayLatencyMs} ms` : ""}`
        : inventory.gatewayReachable === false
          ? "No ping response"
          : "Not tested";

    this.elements.list.innerHTML = devices.map((device) => this.deviceRow(device)).join("");
    this.elements.empty.hidden = devices.length > 0;
  }

  deviceRow(device) {
    return `
      <tr data-device-id="${this.escape(device.id)}" tabindex="0" aria-label="View ${this.escape(device.name)} details">
        <td>
          <div class="device-cell">
            <span class="device-avatar ${device.type}">${device.icon}</span>
            <span class="device-info">
              <strong>${this.escape(device.name)}</strong>
              <span>${this.escape(device.role)}</span>
            </span>
          </div>
        </td>
        <td><span class="status-pill observed">Observed</span></td>
        <td><span class="mono">${this.escape(device.ipAddress)}</span></td>
        <td><span class="mono">${this.escape(device.macAddress)}</span></td>
        <td>${this.escape(device.source)}</td>
        <td><button class="icon-button row-menu" aria-label="Open ${this.escape(device.name)}">•••</button></td>
      </tr>`;
  }

  openDrawer(device) {
    this.elements.drawerContent.innerHTML = `
      <div class="drawer-hero">
        <span class="device-avatar ${device.type}">${device.icon}</span>
        <div><h2>${this.escape(device.name)}</h2><p>${this.escape(device.role)}</p></div>
      </div>
      <section class="drawer-section">
        <h3>Observed network identity</h3>
        <div class="detail-grid">
          <div class="detail-item"><span>IP address</span><strong>${this.escape(device.ipAddress)}</strong></div>
          <div class="detail-item"><span>MAC address</span><strong>${this.escape(device.macAddress)}</strong></div>
          <div class="detail-item"><span>Role</span><strong>${this.escape(device.role)}</strong></div>
          <div class="detail-item"><span>Source</span><strong>${this.escape(device.source)}</strong></div>
          <div class="detail-item"><span>IP scope</span><strong>${this.escape(device.ipScope)}</strong></div>
          <div class="detail-item"><span>Local subnet</span><strong>${device.sameSubnet === true ? "Yes" : device.sameSubnet === false ? "No" : "Unknown"}</strong></div>
          <div class="detail-item"><span>MAC assignment</span><strong>${this.escape(device.macAdministration)}</strong></div>
          <div class="detail-item"><span>MAC delivery</span><strong>${this.escape(device.macTransmission)}</strong></div>
          <div class="detail-item"><span>OUI prefix</span><strong>${this.escape(device.oui)}</strong></div>
          <div class="detail-item"><span>Cache entry</span><strong>${this.escape(device.entryType)}</strong></div>
        </div>
      </section>
      <p class="drawer-note">This entry comes from the operating system’s local neighbor cache. It confirms recent layer-2 communication, not continuous availability.</p>`;
    this.elements.drawerBackdrop.hidden = false;
    this.elements.drawer.setAttribute("aria-hidden", "false");
    requestAnimationFrame(() => this.elements.drawer.classList.add("open"));
  }

  closeDrawer() {
    this.elements.drawer.classList.remove("open");
    this.elements.drawer.setAttribute("aria-hidden", "true");
    setTimeout(() => { this.elements.drawerBackdrop.hidden = true; }, 280);
  }

  setRefreshing(isRefreshing) {
    this.elements.refresh.classList.toggle("refreshing", isRefreshing);
    this.elements.refresh.disabled = isRefreshing;
  }

  setSpeedTesting(isTesting) {
    this.elements.speedTest.disabled = isTesting;
    this.elements.speedTest.classList.toggle("testing", isTesting);
    this.elements.speedTest.querySelector("span").textContent = isTesting ? "Testing…" : "Run speed test";
    document.querySelector("#speed-test-status").textContent = isTesting
      ? "Downloading and uploading test data…"
      : "Test runs only when requested";
  }

  renderSpeedTest(result) {
    this.setText("#speed-download", result.downloadMbps);
    this.setText("#speed-upload", result.uploadMbps);
    this.setText("#speed-latency", result.latencyMs);
    this.setText("#speed-jitter", result.jitterMs);
    this.setText("#speed-public-ip", result.publicIp || "Unavailable");
    this.setText("#speed-server", [result.provider, result.serverLocation].filter(Boolean).join(" · "));
    document.querySelector("#speed-results").hidden = false;
    document.querySelector("#speed-test-status").textContent =
      `${(result.bytesTransferred / 1_000_000).toFixed(0)} MB transferred for this test`;
  }

  showError(message) {
    this.elements.error.textContent = message;
    this.elements.error.hidden = false;
  }

  clearError() {
    this.elements.error.hidden = true;
  }

  showToast(message) {
    clearTimeout(this.toastTimer);
    this.elements.toast.textContent = message;
    this.elements.toast.classList.add("show");
    this.toastTimer = setTimeout(() => this.elements.toast.classList.remove("show"), 2400);
  }

  setText(selector, value) {
    document.querySelector(selector).textContent = value;
  }

  formatTime(date) {
    return new Intl.DateTimeFormat(undefined, {
      hour: "numeric",
      minute: "2-digit",
      second: "2-digit",
    }).format(date);
  }

  formatBoolean(value) {
    if (value === true) return "Enabled";
    if (value === false) return "Disabled";
    return "Unavailable";
  }

  escape(value) {
    const element = document.createElement("span");
    element.textContent = String(value);
    return element.innerHTML;
  }
}
