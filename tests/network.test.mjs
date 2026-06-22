import test from "node:test";
import assert from "node:assert/strict";
import { NetworkDevice } from "../src/models/NetworkDevice.js";
import { NetworkInventory } from "../src/models/NetworkInventory.js";

const snapshot = {
  snapshotAt: "2026-06-22T00:00:00Z",
  hostname: "workstation",
  platform: "Test OS",
  network: {
    ipAddress: "192.168.1.10",
    gateway: "192.168.1.1",
    interfaceMac: "00:11:22:33:44:55",
    networkAddress: "192.168.1.0",
    broadcastAddress: "192.168.1.255",
    usableHostCount: 254,
  },
  devices: [
    {
      id: "local",
      name: "workstation",
      ipAddress: "192.168.1.10",
      role: "This device",
      isLocal: true,
    },
    {
      id: "gateway",
      name: "Default gateway",
      ipAddress: "192.168.1.1",
      macAddress: "AA:BB:CC:DD:EE:FF",
      role: "Gateway",
      ipScope: "Private",
      sameSubnet: true,
      macAdministration: "Locally administered",
      macTransmission: "Unicast",
      oui: "AA:BB:CC",
      entryType: "Dynamic",
    },
  ],
};

test("inventory represents a real point-in-time snapshot", () => {
  const inventory = new NetworkInventory(snapshot);
  assert.equal(inventory.totalCount, 2);
  assert.equal(inventory.neighborCount, 1);
  assert.equal(inventory.network.gateway, "192.168.1.1");
  assert.equal(inventory.network.usableHostCount, 254);
});

test("inventory searches observed device fields", () => {
  const inventory = new NetworkInventory(snapshot);
  assert.deepEqual(inventory.query("gateway").map(({ id }) => id), ["gateway"]);
  assert.deepEqual(inventory.query("AA:BB").map(({ id }) => id), ["gateway"]);
});

test("device role determines its presentation without inferred telemetry", () => {
  const gateway = new NetworkDevice(snapshot.devices[1]);
  assert.equal(gateway.type, "router");
  assert.equal(gateway.icon, "GW");
  assert.equal("trafficMbps" in gateway, false);
  assert.equal(gateway.ipScope, "Private");
  assert.equal(gateway.sameSubnet, true);
  assert.equal(gateway.oui, "AA:BB:CC");
});
