SwingScanner | NSE | Local research only
Windows with Python 3.11 to 3.13 and Internet. Keep the extracted files together.
Start.vbs opens SwingScanner. Chart.cmd opens the chart directly.
The Windows launcher creates SwingScanner and NSE Chart desktop shortcuts.
First launch installs Python packages in a private .venv. Errors go to startup.log.
The local service uses http://127.0.0.1:5017/ and reuses a connected dashboard.
An installer launch with Start.vbs install will request shutdown of a recognized
older SwingScanner on that port after dependencies load. The old folders stay intact.
If another application owns that port, the launcher reports a conflict.

Scanner
Click a stock in a results table to inspect scanner markers. Use the signal log
and 5-minute intraday tabs for scanner events. Candle references are not fills.
The 1-minute quotes are informational. Decisions use completed 5m and 15m bars.
The scanner checks coverage at 80% and labels delayed readings. Check the date
and candle time before interpreting results. Yahoo can delay or omit quotes.
BTST uses the 15:00 screen. Paper reports are secondary. No brokerage or Discord.
No settings, accounts, old scans or paper books are included.

Any NSE chart
Type an exact NSE ticker such as SUZLON, M&M, SBILIFE, or NIFTY and press Enter.
Suggestions are a bundled list. Other Yahoo-supported NSE symbols can be typed.
5m and 15m use five days of Yahoo 5-minute history, daily uses one year.
Timestamps show IST candle end times. Incomplete 15m groups are skipped.
VWAP resets each session using 5m typical price and volume. It may be unavailable
for indices. Historical gaps can affect indicators. Hover, zoom or use the slider.
Automatic refresh runs every minute while visible at the latest bar.
Standalone charts do not calculate scanner signals or F&O ranks.
Chart mode starts no scan when launched by itself. If the scanner already runs,
it continues in the background. Start scanner returns to the dashboard.
Closing a tab leaves the local service running. Use Stop on the dashboard to exit.

WINDOWS AUTOMATION
Run Setup.ps1 from the installed folder with its full path as the Root parameter.
Windows India Standard Time, interactive signed-in account, weekdays 09:00-15:30.
Wake timers depend on the Windows power plan. An offline or powered-down PC cannot
scan. The logon trigger catches late starts. The five-minute task checks the local
service, starts it if absent and requests dashboard display once each morning.
It does not guarantee recovery of a frozen process or network outage.
The scanner stays open after close. Disabling the task stops automated restarts.
Disable in Task Scheduler under SwingScanner Unified 5017 before manually stopping.
The scheduler checks weekdays, including exchange holidays. No fresh bars means
no alerts. A daily online alert and current intraday, 5m swing and BTST events
require both coverages >=80%, completed current bars and a configured webhook.
Intraday SELL is a bearish entry. Swing and BTST SELL close long exposure.
15:30 review is excluded. No paper fills or historical replays are sent.
Delivery errors are shown in the header. Timeouts may leave delivery uncertain.
The webhook is encrypted for the Windows user in %LOCALAPPDATA%\SwingScanner\hook.dpapi.
To replace or remove it, delete that file and rerun Setup.ps1. Never commit it.
The optional Publish.ps1 pushes only release files to a separate public branch
of sunchu-57/fo-trend-dashboard. It requires Git for Windows and authorized sign-in.
The branch is a code backup. It runs no trading jobs. Tests: python -m unittest test_automation
