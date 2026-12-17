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
and 15-minute intraday tabs for scanner events. Candle references are not fills.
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
no alerts. No startup, intraday or five-minute alerts. Only qualified 15m and BTST summaries
with both coverages >=80%, fresh bars and a configured webhook.
Intraday SELL is a bearish entry. Swing and BTST SELL close long exposure.
15:30 review is excluded. No paper fills or historical replays are sent.
Delivery errors are shown in the header. Timeouts may leave delivery uncertain.
The webhook is encrypted for the Windows user in %LOCALAPPDATA%\SwingScanner\hook.dpapi.
To replace or remove it, delete that file and rerun Setup.ps1. Never commit it.
The optional Publish.ps1 pushes only release files to a separate public branch
of sunchu-57/fo-trend-dashboard. It requires Git for Windows and authorized sign-in.
The branch is a code backup. It runs no trading jobs. Tests: python -m unittest test_automation

QUIET ALERTS
At most one group of three names on the first qualifying candle from 11:15
through 14:45 IST, ranked by RS then 15m relative volume. Strong rating,
confirmed hour, open equal low, price above watch, RS >=90, 15m volume >=1.5x,
confirmed EMA and volume alignment, distance <=1.5 ATR above EMA9.
This is a watchlist only. At 15:00 up to three actual BTST entries on existing
rules. At 15:15 only actual exits for those notified names. No closing review
notification. Filtering affects notifications only. The first group is selected
without knowing future candles. No performance guarantee.
One alert source at a time. Keep the same Windows data directory for deduplication.

OPTIONAL GITHUB HOSTING
Publish.ps1 creates a review branch. Review the changes and merge into main to
activate the schedule. Requires permission to push GitHub workflow files.
Keep repo secrets in GitHub Settings / Secrets and variables / Actions.
Add secret SCANNER_DISCORD using a dedicated Discord webhook only if you want
hosted delivery. Never paste secrets into source, issues, logs, or chat.
Create cloud-alerts.flag in the local scanner directory and restart the app
before enabling hosted delivery. Delete that flag and restart to return to local.
To show the latest filtered list publicly, set Actions variable PUBLIC_SHORTLIST
to yes. This creates a separate swingscanner-results branch with README.md;
its history will remain public. Does not change the existing Pages site.
https://github.com/sunchu-57/fo-trend-dashboard/blob/swingscanner-results/README.md
GitHub starts a weekday job at 10:53 IST, checks 15m candles from 11:15
through 15:15, and stops by 15:20 IST under normal conditions. Delays, blocked
Yahoo access or missed jobs can leave gaps. Always check the date and time.
One scheduled job per session. Avoid manual runs in the same session because
the hosted deduplication ledger lives only for the duration of the runner.

BTST + SWING
The dashboard includes a separate top-five continuation watchlist from 11:15
to 15:00. Screening uses only closed bars. After 15:00 watch levels stay fixed
while the trend continues to update. Missing or invalid quotes are excluded.
Compare 15m candle volume with cumulative session volume relative to the median
at the same time over 3 to 4 prior valid sessions. Click Swing watch or search
a ticker on BTST + Swing for exclusions. Watch names never create orders, alerts
or simulated entries. Strict BTST and Discord rules are unchanged.

INTRADAY 15m (3.4)
Use three consecutive completed 15m candles in one session. The middle
candle must be inside or narrower than the first. Its entire range must
be strictly above its EMA5 for a long or below for a short. Either colour
is allowed. The last candle must close green above both the middle high
and earlier day high with Open=Low, or red below both lows with Open=High.
On the setup and breakout candles RS must stay >=80 for longs or <=20
for shorts. Volume must reach 1x on setup and 1.5x on breakout, each
against its preceding 20 completed 15m bars. First possible 10:00,
last 14:45 IST. One per stock daily. Existing events remain in the ledger.
5m ATR stops, 5m exits and next-bar paper fills continue as before.
