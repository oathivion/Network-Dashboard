export class NetworkApiClient {
  constructor(endpoint = "/api/network") {
    this.endpoint = endpoint;
  }

  async fetchSnapshot() {
    const response = await fetch(this.endpoint, {
      headers: { Accept: "application/json" },
      cache: "no-store",
    });

    if (!response.ok) {
      throw new Error(`Network inspection failed with status ${response.status}.`);
    }

    return response.json();
  }

  async runSpeedTest() {
    const response = await fetch("/api/speed-test", {
      method: "POST",
      headers: { Accept: "application/json" },
    });
    const result = await response.json();
    if (!response.ok) {
      throw new Error(result.error || `Speed test failed with status ${response.status}.`);
    }
    return result;
  }
}
