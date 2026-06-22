export class NetworkDevice {
  constructor({
    id,
    name,
    ipAddress,
    macAddress = "Unavailable",
    role = "Neighbor",
    source = "Neighbor cache",
    status = "observed",
    isLocal = false,
    ipScope = "Unknown",
    sameSubnet = null,
    macAdministration = "Unavailable",
    macTransmission = "Unavailable",
    oui = "Unavailable",
    entryType = "Observed",
  }) {
    if (!id || !ipAddress) {
      throw new Error("A discovered device requires an id and IP address.");
    }

    this.id = id;
    this.name = name || ipAddress;
    this.ipAddress = ipAddress;
    this.macAddress = macAddress;
    this.role = role;
    this.source = source;
    this.status = status;
    this.isLocal = isLocal;
    this.ipScope = ipScope;
    this.sameSubnet = sameSubnet;
    this.macAdministration = macAdministration;
    this.macTransmission = macTransmission;
    this.oui = oui;
    this.entryType = entryType;
  }

  get type() {
    if (this.role === "Gateway") return "router";
    if (this.isLocal) return "computer";
    return "iot";
  }

  get icon() {
    return this.role === "Gateway" ? "GW" : this.isLocal ? "PC" : "IP";
  }

  matches(query) {
    const value = query.trim().toLowerCase();
    return [
      this.name,
      this.ipAddress,
      this.macAddress,
      this.role,
      this.source,
      this.ipScope,
      this.macAdministration,
      this.macTransmission,
      this.oui,
      this.entryType,
    ]
      .join(" ")
      .toLowerCase()
      .includes(value);
  }
}
