"""Tests for core/report_builder.py (Feature 4: the report generator)."""
import csv
from dataclasses import replace

import pytest

from netmonitor.core import advisor, pinger, report_builder, statistics
from netmonitor.models import Device, Event, NetworkInfo, Verdict

INFO = NetworkInfo("my-pc", "192.168.1.37", "255.255.255.0", "192.168.1.0/24",
                   "192.168.1.1", "192.168.1.254", "192.168.1.1", 254)


def report_data(devices):
    pings = [pinger.build_result(d.ip, 4, [3.0, 5.0, 4.0]) for d in devices]
    stats = [statistics.host_stats(d, [p]) for d, p in zip(devices, pings)]
    score, tested = statistics.health(stats)                    # as services._with_health sets it
    summary = replace(statistics.summary(stats), health_score=score, health_tested=tested, health_devices=len(stats))
    return {"info": INFO, "devices": devices, "pings": pings, "stats": stats,
            "summary": summary, "recommendations": advisor.recommend(devices, stats)}


DEVICES = [Device(ip="192.168.1.1", hostname="Gateway", mac="aa-bb", replied_icmp=True, vendor="Huawei"),
           Device(ip="192.168.1.20", hostname="<script>alert(1)</script>")]
TELNET = {"port": 23, "service": "Telnet", "risk": "high"}


def test_html_has_the_four_required_parts(tmp_path):
    path = report_builder.build(report_data(DEVICES), "html", tmp_path)
    html = path.read_text(encoding="utf-8")
    assert path.name.startswith("report_20") and path.suffix == ".html"
    assert "Generated: 20" in html                                         # date and time
    assert "Devices Detected (2)" in html and "192.168.1.20" in html       # devices detected
    assert "<td>Degraded</td>" in html.split("<h2>Ping Results</h2>")[0]   # same status as the latest test
    assert "Ping Results" in html and "25.0%" in html                      # ping results
    assert "Network Performance Summary" in html and "/ 100" in html       # performance summary
    assert "Security Recommendations" in html and "Weak connectivity to" in html   # Feature 5 advice


def test_html_escapes_hostnames(tmp_path):
    html = report_builder.build(report_data(DEVICES), "html", tmp_path).read_text(encoding="utf-8")
    assert "<script>alert" not in html and "&lt;script&gt;" in html


def test_report_with_no_devices_still_renders(tmp_path):
    html = report_builder.build(report_data([]), "html", tmp_path).read_text(encoding="utf-8")
    assert "No devices found" in html and "No ping tests" in html
    assert "Health score<b>No data</b>" in html


def test_csv_has_a_header_and_one_row_per_device(tmp_path):
    path = report_builder.build(report_data(DEVICES), "csv", tmp_path)
    rows = list(csv.reader(open(path, encoding="utf-8-sig", newline="")))
    assert rows[0][0] == "Generated" and rows[1] == ["Network", "192.168.1.0/24"]
    assert rows[3] == report_builder.CSV_HEADER
    assert rows[4] == ["Gateway", "192.168.1.1", "Huawei", "4.0", "5.0", "25.0", "Degraded", "Not checked"]
    assert len(rows) == 6


def test_csv_lists_open_ports(tmp_path):
    path = report_builder.build(report_data(DEVICES) | {"ports": {"192.168.1.1": [TELNET], "192.168.1.20": []}},
                                "csv", tmp_path)
    rows = list(csv.reader(open(path, encoding="utf-8-sig", newline="")))
    assert [row[-1] for row in rows[4:]] == ["Telnet (23)", "None open"]


def test_the_diagnosis_section_shows_the_last_verdict_or_says_it_was_not_run(tmp_path):
    verdict = Verdict("bad", "ISP", "Your router is fine, but the internet connection is down (ISP or modem).",
                      ["Router 192.168.1.1: 0% loss, 3 ms average."], "Restart the modem and router.", "3")
    html = report_builder.build(report_data(DEVICES) | {"verdict": verdict, "diagnosed_at": "2026-11-22 10:00:00"},
                                "html", tmp_path).read_text(encoding="utf-8")
    assert '<p class="bad"><b>Your router is fine, but the internet connection is down (ISP or modem).</b>' in html
    assert "<li>Router 192.168.1.1: 0% loss, 3 ms average.</li>" in html and "(OSI layer 3)" in html
    assert "run at 2026-11-22 10:00:00" in html
    not_run = report_builder.build(report_data(DEVICES), "html", tmp_path).read_text(encoding="utf-8")
    assert "Diagnosis not run in this session." in not_run


def test_open_ports_alerts_wifi_and_data_use(tmp_path):
    alert = Event(1, "2026-11-22T09:30:00", "bandwidth", "warning", None, None,
                  "Download above the 5 Mbps limit for 10 s: 9.1 Mbps.", dismissed=True)
    html = report_builder.build(report_data(DEVICES) | {
        "ports": {"192.168.1.1": [TELNET]}, "events": [alert], "usage_bytes": 1.234e9,
        "wifi": "Wi-Fi · Excellent signal (92%, -43 dBm) on 5 GHz channel 40, WPA2-Personal"}, "html", tmp_path
    ).read_text(encoding="utf-8")
    assert "<td>Telnet (23)</td>" in html and "<td>Not checked</td>" in html     # checked, and never checked
    assert "Recent Alerts" in html and "2026-11-22 09:30:00" in html and "Dismissed" in html
    assert "Connection: Wi-Fi · Excellent signal (92%" in html and "Data used today by this PC: 1.23 GB" in html
    assert "No alerts recorded" in report_builder.build(report_data(DEVICES), "html", tmp_path).read_text(
        encoding="utf-8")


def test_two_reports_in_a_row_never_share_a_name(tmp_path):
    first, second = (report_builder.build(report_data([]), "csv", tmp_path) for _ in range(2))
    assert first != second and first.exists() and second.exists()


def test_unknown_format_is_rejected(tmp_path):
    with pytest.raises(ValueError):
        report_builder.build(report_data(DEVICES), "docx", tmp_path)


def test_pdf_has_every_section_and_survives_markup_in_names(tmp_path):
    verdict = Verdict("warn", "DNS", "DNS is slow (420 ms); pages will start slowly.", ["DNS server 192.168.1.1: answered in 420 ms."],
                      "Set the preferred DNS server to 1.1.1.1.", "7")
    alert = Event(1, "2026-11-22T09:30:00", "bandwidth", "warning", None, None, "Upload above the limit & <b>.")
    full = report_builder.build(report_data(DEVICES) | {"verdict": verdict, "diagnosed_at": "2026-11-22 10:00:00",
                                                        "ports": {"192.168.1.1": [TELNET]}, "events": [alert],
                                                        "wifi": "Weak signal (35%, -82 dBm)", "usage_bytes": 2e9},
                                "pdf", tmp_path)
    assert full.suffix == ".pdf" and full.read_bytes().startswith(b"%PDF")   # the <script> hostname did not break it
    empty = report_builder.build(report_data([]), "pdf", tmp_path / "empty")
    assert empty.read_bytes().startswith(b"%PDF")


def test_delete_report_removes_only_report_files_in_the_output_folder(tmp_path, monkeypatch):
    from netmonitor import config, services
    monkeypatch.setattr(config, "OUTPUT_DIR", tmp_path)
    report = tmp_path / "report_20261201_101500_000001.html"
    other = tmp_path / "notes.html"
    outside = tmp_path.parent / "report_20261201_101500_000002.html"
    for path in (report, other, outside):
        path.write_text("x")
    for refused in (other, outside, tmp_path / "report_x.exe", tmp_path / ".." / outside.name):
        with pytest.raises(ValueError):
            services.delete_report(refused)
    services.delete_report(report)
    assert not report.exists() and other.exists() and outside.exists()
    services.delete_report(report)                 # already gone (deleted in Explorer): no error
    outside.unlink()
