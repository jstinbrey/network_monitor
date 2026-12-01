"""Feature 3 (Network Statistics): per-host latency, jitter and packet loss, and a network summary.

These are pure calculations over stored ping results; nothing here touches
the network or the database, which keeps every formula easy to test.
"""
from statistics import mean, pstdev

from netmonitor import config, models
from netmonitor.models import Device, HostStats, NetworkSummary, PingResult, Verdict


def host_stats(device: Device, results: list[PingResult]) -> HostStats:
    """Combine every ping result for one host (oldest first) into one row of statistics."""
    name = device.alias or device.hostname           # a name the admin gave wins
    latest = results[-1] if results else None
    if latest and (not latest.timestamp or latest.timestamp >= device.last_seen):
        status = latest.status
    elif device.replied_icmp:
        status = models.ONLINE
    elif device.last_seen and device.mac:
        status = models.NO_ICMP
    else:
        status = models.NO_DATA
    if not results:
        return HostStats(device.ip, name, 0, None, None, None, None, None, status)
    rtts = [rtt for result in results for rtt in result.rtts_ms]
    sent = sum(result.sent for result in results)
    # Jitter: how much the delay changes from one reply to the next, on average.
    changes = [abs(later - earlier) for earlier, later in zip(rtts, rtts[1:])]
    return HostStats(
        ip=device.ip, hostname=name, samples=len(rtts),
        avg_ms=round(mean(rtts), 1) if rtts else None,
        max_ms=max(rtts, default=None),
        min_ms=min(rtts, default=None),
        jitter_ms=round(mean(changes), 1) if changes else None,
        loss_pct=round((sent - len(rtts)) / sent * 100, 1),   # lost / sent over all runs
        status=status,
        last_tested=latest.timestamp,
    )


def baseline(rtts: list[float]) -> tuple[float, float] | None:
    """(mean, standard deviation) of a host's recent replies, or None until there are enough."""
    recent = rtts[-config.BASELINE_WINDOW:]
    if len(recent) < config.BASELINE_MIN_SAMPLES:
        return None
    return mean(recent), pstdev(recent)


def is_spike(rtt: float, base: tuple[float, float]) -> bool:
    """Above mean + 3σ, and at least 20 ms above the mean: a LAN host with σ = 0.3 ms
    must not call a 3 ms reply a spike."""
    mu, sigma = base
    return rtt > max(mu + config.SPIKE_SIGMAS * sigma, mu + config.SPIKE_FLOOR_MS)


def summary(stats: list[HostStats]) -> NetworkSummary:
    """Network-wide totals over every stored test. The health score is separate: see health()."""
    replied = [s for s in stats if s.avg_ms is not None]
    reachable = sum(s.status in models.REACHABLE_STATUSES for s in stats)
    unreachable = sum(s.status == models.OFFLINE for s in stats)
    network_avg = round(mean(s.avg_ms for s in replied), 1) if replied else None
    return NetworkSummary(
        devices=len(stats), reachable=reachable, unreachable=unreachable,
        network_avg_ms=network_avg,
        best_host=min(replied, key=lambda s: s.avg_ms).ip if replied else None,
        worst_host=max(replied, key=lambda s: s.avg_ms).ip if replied else None,
    )


def health(recent: list[HostStats], verdict: Verdict | None = None) -> tuple[int | None, int]:
    """(0 to 100, or None while too few were tested; devices tested) for the network as it is now.

    recent: one row per device connected now, built from its tests of the last HEALTH_WINDOW_H hours only,
    so devices that left and old problems do not count. verdict: the latest diagnosis, or None.
    Start at 100; subtract 50 x the share of tested devices whose latest test got no reply; subtract the
    average packet loss % of devices that replied (at most 30); subtract (average latency - 50) / 5 above
    50 ms (at most 20); subtract HEALTH_DIAGNOSIS_PENALTY when the diagnosis found the internet or DNS down
    or slow. None until at least half the devices were tested, so a few tests cannot say 100.
    """
    tested = [s for s in recent if s.loss_pct is not None]
    if not tested or len(tested) * 2 < len(recent):
        return None, len(tested)
    replied = [s for s in tested if s.avg_ms is not None]
    score = 100 - 50 * sum(s.status == models.OFFLINE for s in tested) / len(tested)
    if replied:
        score -= min(30, mean(s.loss_pct for s in replied))
        score -= min(20, max(0, mean(s.avg_ms for s in replied) - 50) / 5)
    if verdict and verdict.where in ("ISP", "DNS"):     # router problems already show in the router's own test
        score -= config.HEALTH_DIAGNOSIS_PENALTY.get(verdict.status, 0)
    return max(0, round(score)), len(tested)
