import { NetworkDevice } from "./NetworkDevice.js";

export class NetworkInventory {
  constructor(snapshot = {}) {
    this.snapshotAt = new Date(snapshot.snapshotAt || Date.now());
    this.hostname = snapshot.hostname || "This device";
    this.platform = snapshot.platform || "Unknown";
    this.network = snapshot.network || {};
    this.gatewayReachable = snapshot.gatewayReachable ?? null;
    this.gatewayLatencyMs = snapshot.gatewayLatencyMs ?? null;
    this.discoveryNote = snapshot.discoveryNote || "";
    this.devices = (snapshot.devices || []).map((device) => new NetworkDevice(device));
  }

  get totalCount() {
    return this.devices.length;
  }

  get neighborCount() {
    return this.devices.filter((device) => !device.isLocal).length;
  }

  findById(id) {
    return this.devices.find((device) => device.id === id);
  }

  query(search = "") {
    return search ? this.devices.filter((device) => device.matches(search)) : [...this.devices];
  }
}
