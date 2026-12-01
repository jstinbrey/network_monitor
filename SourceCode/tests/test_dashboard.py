"""Dashboard presentation regressions for device names on the latency chart."""
from netmonitor.gui.views.dashboard import chart_device_labels
from netmonitor.models import HostStats, ONLINE


def test_chart_names_keep_their_suffix_and_fall_back_to_addresses_for_duplicates():
    names = ["Campus Lab Computer 01", "Campus Lab Computer 02", "Printer", "Printer"]
    stats = [HostStats(f"192.168.1.{i}", name, 4, 1, 1, 1, 0, 0, ONLINE) for i, name in enumerate(names, 1)]
    labels = chart_device_labels(stats)
    assert labels[0].endswith("01") and labels[1].endswith("02")
    assert labels[2:] == ["192.168.1.3", "192.168.1.4"]


def test_unscanned_network_shows_connected_devices_and_diagnose_keeps_the_router_test(tmp_path, monkeypatch):
    from netmonitor import config, services
    from netmonitor.core import pinger
    from netmonitor.models import NetworkInfo
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "t.db")
    info = NetworkInfo("pc", "192.168.1.6", "255.255.255.0", "192.168.1.0/24", "192.168.1.1", "192.168.1.254",
                       "192.168.1.1", 254)
    snapshot = services._Network(info, "net", {"192.168.1.1": "aa-aa-aa-aa-aa-aa"})   # only the router in ARP
    monkeypatch.setattr(services, "_network_snapshot", lambda: snapshot)
    monkeypatch.setattr(services, "wifi_link", lambda: (None, services.NOT_CONNECTED))
    monkeypatch.setattr(services.netinfo, "get_adapter", lambda ip: None)
    monkeypatch.setattr(services.netinfo, "get_mac", lambda ip: "bb-bb-bb-bb-bb-bb")
    monkeypatch.setattr(services.diagnosis, "dns_query", lambda server: 20.0)          # no packet leaves the test
    monkeypatch.setattr(services.pinger, "ping_many",
                        lambda ips, count=4: [pinger.build_result(ip, count, [2.0] * count) for ip in ips])

    summary, stats, _, _ = services.dashboard()                   # no scan, so no saved devices
    assert summary.devices == 2 and summary.reachable == 1        # the router (not tested yet) and this PC
    services.diagnose()
    summary, stats, _, _ = services.dashboard()
    assert summary.reachable == 2 and next(s for s in stats if s.ip == "192.168.1.1").avg_ms == 2.0


def test_health_ignores_old_tests_and_devices_that_left(tmp_path, monkeypatch):
    from datetime import datetime, timedelta
    from netmonitor import config, services, store
    from netmonitor.core import pinger
    from netmonitor.models import Device, NetworkInfo
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "t.db")
    info = NetworkInfo("pc", "192.168.1.6", "255.255.255.0", "192.168.1.0/24", "192.168.1.1", "192.168.1.254",
                       "192.168.1.1", 254)
    monkeypatch.setattr(services, "_network_snapshot",
                        lambda: services._Network(info, "net", {"192.168.1.1": "aa-aa-aa-aa-aa-aa"}))
    monkeypatch.setattr(services, "wifi_link", lambda: (None, services.NOT_CONNECTED))
    monkeypatch.setattr(services.netinfo, "get_mac", lambda ip: "bb-bb-bb-bb-bb-bb")
    monkeypatch.setattr(services, "_last_verdict", None)
    seen = "2026-11-01T00:00:00"
    store.save_scan([Device("192.168.1.1", "aa-aa-aa-aa-aa-aa", "router", is_gateway=True, last_seen=seen),
                     Device("192.168.1.5", "cc-cc-cc-cc-cc-cc", "phone", last_seen=seen)], "net")
    old = pinger.build_result("192.168.1.1", 4, [])                       # the router failed two days ago...
    old.timestamp = (datetime.now() - timedelta(days=2)).isoformat(timespec="seconds")
    for result in (old, pinger.build_result("192.168.1.1", 4, [2.0] * 4),  # ...and answers now
                   pinger.build_result("192.168.1.5", 4, [])):             # the phone left the network
        store.save_ping(result, "net")

    summary, stats, _, _ = services.dashboard()
    assert (summary.health_score, summary.health_tested, summary.health_devices) == (100, 1, 2)  # router and PC
    assert next(s for s in stats if s.ip == "192.168.1.1").loss_pct == 50.0    # Statistics keep every test
    assert summary.unreachable == 1                                           # the phone still shows as left
