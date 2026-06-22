import { NetworkInventory } from "./models/NetworkInventory.js";
import { NetworkApiClient } from "./services/NetworkApiClient.js";
import { DashboardView } from "./ui/DashboardView.js";

class NetworkDashboardApp {
  static REFRESH_INTERVAL_MS = 10_000;

  constructor() {
    this.api = new NetworkApiClient();
    this.view = new DashboardView();
    this.inventory = null;
    this.search = "";
    this.timer = null;
  }

  start() {
    this.view.bindHandlers({
      onSearch: (search) => {
        this.search = search;
        this.render();
      },
      onRefresh: () => this.refresh(true),
      onSpeedTest: () => this.runSpeedTest(),
      onSelectDevice: (id) => {
        const device = this.inventory?.findById(id);
        if (device) this.view.openDrawer(device);
      },
    });

    this.refresh();
    this.timer = window.setInterval(
      () => this.refresh(),
      NetworkDashboardApp.REFRESH_INTERVAL_MS,
    );
  }

  async refresh(showToast = false) {
    this.view.setRefreshing(true);

    try {
      this.inventory = new NetworkInventory(await this.api.fetchSnapshot());
      this.view.clearError();
      this.render();
      if (showToast) this.view.showToast("Network data refreshed.");
    } catch (error) {
      this.view.showError(
        "The local network service is unavailable. Start the dashboard with python server.py.",
      );
      console.error(error);
    } finally {
      this.view.setRefreshing(false);
    }
  }

  render() {
    if (!this.inventory) return;
    this.view.render(this.inventory, this.inventory.query(this.search));
  }

  async runSpeedTest() {
    this.view.setSpeedTesting(true);
    try {
      const result = await this.api.runSpeedTest();
      this.view.renderSpeedTest(result);
    } catch (error) {
      this.view.showToast(error.message);
    } finally {
      this.view.setSpeedTesting(false);
    }
  }
}

new NetworkDashboardApp().start();
