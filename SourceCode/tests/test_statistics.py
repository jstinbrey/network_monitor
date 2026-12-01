"""Tests for core/statistics.py (Feature 3). Expected values are worked out by hand."""
from netmonitor import models
from netmonitor.core import pinger, statistics
from netmonitor.models import Device

PHONE = Device(ip="192.168.1.5", hostname="phone")


def runs(*reply_times):
    """One 4-packet ping result per list of reply times."""
    return [pinger.build_result(PHONE.ip, 4, rtts) for rtts in reply_times]


def host(ip, avg, loss=0.0, status=models.ONLINE):
    return models.HostStats(ip, "pc", 4, avg, avg, avg, 0.0, loss, status)


def test_average_max_min_and_jitter():
    s = statistics.host_stats(PHONE, runs([10.0, 14.0, 12.0, 12.0]))
    # jitter: |14-10| + |12-14| + |12-12| = 6, over 3 gaps = 2.0
    assert (s.avg_ms, s.max_ms, s.min_ms, s.jitter_ms, s.loss_pct, s.samples) == (12.0, 14.0, 10.0, 2.0, 0.0, 4)
    assert s.hostname == "phone"


def test_loss_is_counted_across_runs():
    s = statistics.host_stats(PHONE, runs([1.0, 2.0, 3.0, 4.0], [1.0, 2.0]))   # 6 of 8 received
    assert s.loss_pct == 25.0
    assert s.status == models.DEGRADED          # the latest run lost packets


def test_never_pinged_host_has_no_data():
    s = statistics.host_stats(PHONE, [])
    assert (s.status, s.avg_ms, s.loss_pct, s.jitter_ms) == (models.NO_DATA, None, None, None)


def test_host_that_never_replied():
    s = statistics.host_stats(PHONE, runs([]))
    assert (s.avg_ms, s.max_ms, s.jitter_ms, s.loss_pct, s.status) == (None, None, None, 100.0, models.OFFLINE)


def test_summary_with_one_unreachable_host():
    s = statistics.summary([host("192.168.1.1", 10.0), host("192.168.1.2", 20.0),
                            host("192.168.1.3", None, 100.0, models.OFFLINE)])
    assert (s.devices, s.reachable, s.unreachable, s.network_avg_ms) == (3, 2, 1, 15.0)
    assert (s.best_host, s.worst_host) == ("192.168.1.1", "192.168.1.2")
    assert s.health_score is None               # the health score is health()'s, from recent tests only


def test_health_score_penalties():
    assert statistics.health([host("192.168.1.1", 10.0)]) == (100, 1)
    assert statistics.health([host("192.168.1.1", 150.0)]) == (80, 1)            # latency: (150-50)/5 = 20
    assert statistics.health([host("192.168.1.1", 10.0, loss=25.0)]) == (75, 1)  # loss: 25
    assert statistics.health([host("192.168.1.1", 10.0), host("192.168.1.2", 20.0),
                              host("192.168.1.3", None, 100.0, models.OFFLINE)]) == (83, 3)   # 100 - 50 * 1/3


def test_health_needs_half_the_devices_tested():
    untested = models.HostStats("192.168.1.9", "tv", 0, None, None, None, None, None, models.NO_DATA)
    assert statistics.health([host("192.168.1.1", 2.0), untested]) == (100, 1)                  # 1 of 2: enough
    assert statistics.health([host("192.168.1.1", 2.0), untested, untested]) == (None, 1)       # 1 of 3: not
    assert statistics.health([]) == (None, 0)


def test_health_counts_the_diagnosis_internet_and_dns_problems_only():
    def found(status, where):
        return models.Verdict(status, where, "", [], "", "")
    router = [host("192.168.1.1", 2.0)]
    assert statistics.health(router, found("bad", "ISP"))[0] == 60          # internet down: -40
    assert statistics.health(router, found("warn", "DNS"))[0] == 85         # slow DNS: -15
    assert statistics.health(router, found("bad", "Router"))[0] == 100      # shows in the router's own test
    assert statistics.health(router, found("good", "None"))[0] == 100


def test_summary_of_nothing():
    s = statistics.summary([])
    assert (s.devices, s.network_avg_ms, s.best_host, s.health_score) == (0, None, None, None)


def test_discovery_reports_reachability_without_a_health_score():
    discovered = models.Device("192.168.1.5", replied_icmp=True)
    seen_only = models.Device("192.168.1.6", mac="aa-bb", last_seen="2026-11-28T12:00:00")
    unknown = models.Device("192.168.1.7")
    stats = [statistics.host_stats(device, []) for device in (discovered, seen_only, unknown)]
    assert [s.status for s in stats] == [models.ONLINE, models.NO_ICMP, models.NO_DATA]
    summary = statistics.summary(stats)
    assert (summary.devices, summary.reachable, summary.unreachable, summary.health_score) == (3, 2, 0, None)


def test_status_uses_newer_discovery_or_ping_evidence():
    device = models.Device(PHONE.ip, replied_icmp=True, last_seen="2026-11-28T12:01:00")
    [ping] = runs([])
    ping.timestamp = "2026-11-28T12:00:00"
    stats = statistics.host_stats(device, [ping])
    assert stats.status == models.ONLINE and stats.last_tested == ping.timestamp
    ping.timestamp = "2026-11-28T12:02:00"
    assert statistics.host_stats(device, [ping]).status == models.OFFLINE
