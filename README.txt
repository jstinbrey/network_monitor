NETMONITOR
Network Monitoring and Performance Analysis System


Course : CCS 234 - Communications and Networking
School : West Visayas State University, CICT
Date   : December 2026


1. DESCRIPTION
--------------
NetMonitor is a Windows desktop application written in Python. It finds
the devices on the local network, tests their connectivity with ping,
measures latency and packet loss, keeps a history of the results, writes
a summary report, and gives basic security recommendations. Diagnose
network tests this PC, the router, the internet and DNS, then explains
where a problem starts and what to check next.


2. REQUIREMENTS
---------------
- Windows 10 or Windows 11
- Python 3.13 (the version the application was developed, tested and
  released with)
- A wired or Wi-Fi connection to a local network

Windows administrator rights are not needed.


3. INSTALLATION
---------------
Open PowerShell in the SourceCode folder and run:

    python -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt

Packages installed from requirements.txt: customtkinter, matplotlib,
psutil, jinja2, reportlab, pytest, and their dependencies.


4. RUNNING THE APPLICATION
--------------------------
Option A: the ready-to-run build, no installation needed. Double-click
          Application\NetMonitor\NetMonitor.exe. Python and the
          packages are included. Windows SmartScreen may warn because the
          file is not signed: choose "More info", then "Run anyway".
          The same build is published as NetMonitor-v1.0.0-windows.zip at
          https://github.com/jstinbrey/network_monitor/releases/tag/v1.0.0

Option B: double-click SourceCode\run.bat
          On the first run it creates the virtual environment and
          installs the packages by itself, then opens the application.

Option C: from PowerShell in the SourceCode folder, after the
          installation in section 3:

    .\.venv\Scripts\python.exe main.py

Where the data is kept:
  - From source: SourceCode\data\netmonitor.db (history) and
    SourceCode\output (reports).
  - Release build: %LOCALAPPDATA%\NetMonitor, so a newer release finds
    the same history and reports.

Suggested first use:
  1. NetMonitor opens as a guest and offers to diagnose the network.
     Click "Diagnose network" to check this PC, the router, the
     internet and DNS.
  2. Click "Admin sign in" in the sidebar and create the first
     administrator account (at least 8 characters, different from the
     username). Devices, Statistics and Admin appear in the sidebar.
  3. Open Devices and click "Scan network" (about 10 to 15 seconds).
  4. Tick one or more devices and click "Ping" in the selection bar, or
     double-click a device to open its details.
  5. Open Statistics and click "Re-test devices".
  6. Open Reports, choose HTML, CSV or PDF, and click
     "Generate report". Click "Open" when the file is ready.
  7. Open Security to read the recommendations.


5. ACCOUNTS AND ROLES
---------------------
Signing in is optional. The accounts are managed inside NetMonitor;
they are not Windows accounts.

Guest or User
  Dashboard, Map, Ping, Traceroute, Connection, Reports and Security.
  Can run diagnosis, ping and traceroute, open a device's details from
  the Map, and generate reports.

Administrator
  Everything above, plus the Devices, Statistics and Admin views. Can
  scan the network, check ports, rename devices, mark devices as known
  and turn on Watch. Admin manages accounts, sets bandwidth limits and
  the watch interval, and clears the current network's history.

Five wrong passwords in a row pause sign-in for 30 seconds. Passwords
are stored only as salted PBKDF2-SHA256 hashes.


6. FEATURES
-----------
Feature 1 - Network Discovery (Devices view, Administrator)
  Detects the local IP address, subnet mask, network range and default
  gateway ("Network details"), then lists the active devices with IP
  address, hostname, MAC address and vendor. Uses a parallel ICMP ping
  sweep, the ARP table and reverse DNS. Search by name, IP or vendor,
  and filter by All, Online, Issues or New.

Feature 2 - Connectivity Testing (Ping view)
  Pings one device or several selected devices over IPv4 or IPv6.
  Shows each reply time, the minimum, average and maximum, and the
  packet loss percentage. Continuous mode pings until Stop, charts each
  reply live, and reports packet loss, jitter and the longest outage.

Feature 3 - Network Statistics (Statistics view, Administrator)
  For every device: hostname, IP address, average latency, maximum
  latency, packet loss, jitter, replies and status, computed from all
  stored ping results. Selecting a device charts its history.

Feature 4 - Network Report Generator (Reports view)
  Writes a report with the date and time, the last diagnosis, the
  devices detected and their open ports, the latest ping results, the
  network performance summary and health score, the security
  recommendations and recent alerts. Formats: HTML, CSV and PDF.
  Saved reports can be opened or deleted from the same view.

Feature 5 - Security Recommendations (Security view)
  Weak connectivity alerts, unreachable hosts, an unstable or
  unreachable gateway, new devices that were not in the first scan,
  risky open ports, weak Wi-Fi security or signal, possible ARP
  spoofing, and firewall and password reminders, ordered by severity.
  An administrator can mark a new device as known.

Additional features
  - Graphical interface built with CustomTkinter (Tkinter).
  - Dashboard: device count, reachable devices, average latency,
    Wi-Fi signal, a 0 to 100 health score (tests of the last 24 hours
    from the devices connected now), a latency chart, recent alerts and
    the findings that need attention.
  - Map: the devices connected now, linked to the router and coloured
    by status and latency. IPv6 neighbours are grouped with their IPv4
    device by MAC address.
  - Traceroute: the IPv4 or IPv6 path to an address or hostname, as a
    hop picture or a table, with a verdict on where delay starts.
  - Connection: Wi-Fi signal, channel, security and nearby networks (or
    the Ethernet link speed), live download and upload rates, and this
    PC's data use today.
  - Port check (Administrator): ten common TCP ports on one device.
  - Watch (Administrator): rescans every few minutes and raises an
    alert when a device joins, goes offline or comes back, or when the
    router's MAC address changes.
  - A device that does not answer ping but answers ARP is reported as
    "Up, no ping reply" instead of offline.
  - Results are stored in an SQLite database, so they remain after the
    application is closed.


7. RUNNING THE TESTS
--------------------
From PowerShell in the SourceCode folder:

    .\.venv\Scripts\python.exe -m pytest -v

The 215 tests cover address and gateway detection, ping, ARP and
traceroute parsing, statistics, storage, report generation, the
recommendation rules, accounts and roles, and keyboard focus. They use
saved command output instead of the live network.


8. FOLDER CONTENTS
------------------
README.txt            this file
SourceCode\
  main.py             entry point
  run.bat             installs on first run, then starts the application
  requirements.txt    pinned package versions
  pytest.ini          test settings
  netmonitor\
    config.py         timeouts, thresholds and file locations
    models.py         records shared by all layers
    store.py          SQLite storage
    services.py       the only module the interface calls
    core\             networking logic: netinfo, discovery, pinger,
                      statistics, report_builder, advisor, tracer,
                      diagnosis, ports, wifi, bandwidth, watch, vendor,
                      router_clients, auth
    gui\              main window, views and widgets
    resources\        theme, fonts, icons and the IEEE MAC vendor list
    templates\        HTML report template
  tests\              pytest test files and saved command output
  data\               netmonitor.db is created here on first use
  output\             generated reports
Application\
  NetMonitor\         ready-to-run build of v1.0.0 (NetMonitor.exe),
                      made with PyInstaller from this source code
Presentation\         presentation slides
VideoDemo\            demonstration video

The Documentation folder is submitted separately through Teams.


9. KNOWN LIMITATIONS
--------------------
- Windows only. The application reads the output of the Windows ping,
  arp, route, tracert and netsh commands. Wi-Fi details depend on
  English netsh output.
- Discovery starts from the IPv4 network. A scan covers at most 254
  addresses (a /24); on a larger network only the /24 that contains
  this PC is scanned. IPv6 devices come from the adapter's neighbour
  cache, and the port check uses IPv4.
- Hostnames are not always available. Many phones do not answer reverse
  DNS and are listed as "Unknown".
- Some networks, such as school or public Wi-Fi, block devices from
  seeing each other. A scan there may find only the gateway.
- Phones that use a randomized MAC address can be flagged as new
  devices.
- Connection measures only this PC's traffic, and only while
  NetMonitor is running.
- If Connection asks for Location access, allow desktop apps to use
  Location in Windows Settings so the Wi-Fi details can be shown.
- Scan, check ports and use Watch only on networks that you own or are
  allowed to test.
