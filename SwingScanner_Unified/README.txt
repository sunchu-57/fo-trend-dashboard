Unified 4.9.1 | 29 December 2026

The main board requires the current IST date, current completed 5m and 15m slots and at least 80% coverage in each. The first full scan begins just after 09:30 IST. A stale scan is retried after 60 seconds or at the next scheduled slot. The independent opening panel runs earlier. Use Last saved session for historical review. At 15:30 the main board switches to review only when the closing scan arrives. /automation reports local worker status and the last saved success. /api also identifies the selected source. Laptop pairing is optional and never transfers credentials.

Opening Momentum links load the independent 1m chart. Click a row in the signal history or scalp replay for a timestamped chart. Charts require matching candles from Yahoo. The opening feed may differ from the chart provider.

Scalp research sample | Yahoo Finance 5m candles, IST
22 December warm-up. Evaluated 23, 24, 28 and 29 December 2026. The strict version had zero eligible setups because 09:15 volume was zero for all five stocks and NIFTYBEES in each session. Missing volume does not establish an absence of opportunities.

The separate experiment below excludes the first five minutes from VWAP and the rolling volume baseline. NIFTY uses NIFTYBEES for both. Stocks use their own volume. This experiment never changes production alerts.
The signal requires the existing NIFTY structure, trend and 0.10% clearance checks, a body of at least 60% of range, a leading wick of at most 20%, volume at least 1.5 times the prior 20 eligible bars, the prior close on the correct side of anchored VWAP, and a directional EMA9 beyond VWAP.
The next bar opens at the signal time. Assume immediate entry at that open and exit at the signal extreme if touched, otherwise five minutes later. A gap through the stop skips entry. Only the exit bar end is known for stops. Each trigger is independent. Opposite entries require the full opposite rule. P/L is gross per share or index points. No costs, spread, latency, options pricing or slippage. A flat or negative result counts as false. These are in-sample observations. No probability forecast is implied.
A pullback closed against the reference while holding the stop and avoiding an adverse candle body. Deterioration means both the reference and entry moved against the position at the next close. These describe that candle only.

Instrument    Trades   False   Gross
BHARTIARTL         2       0    2.20
HDFCBANK           4       1    0.60
INFY              11       7    0.70
RELIANCE           3       1    0.30
SBIN               5       4   -3.60
NIFTY              1       0    9.15

Date       IST   Instrument  Side       Ref     Entry      Stop   End      Exit     P/L  Outcome
2026-12-23 10:15 INFY        SELL   1104.40   1104.60   1107.80 10:20   1106.20   -1.60  Trend deterioration
2026-12-23 11:05 INFY        SELL   1101.40   1101.80   1104.60 11:10   1102.40   -0.60  Trend deterioration
2026-12-23 14:20 HDFCBANK    BUY     865.10    865.10    861.55 14:25    864.50   -0.60  Trend deterioration
2026-12-23 14:20 NIFTY       BUY   25494.90  25494.00  25456.75 14:25  25503.15    9.15  Five-minute close
2026-12-23 14:20 RELIANCE    BUY    1230.70   1230.60   1229.40 14:25   1230.50   -0.10  Trend deterioration
2026-12-23 14:30 SBIN        BUY    1091.00   1090.90   1088.40 14:35   1089.40   -1.50  Trend deterioration
2026-12-24 11:30 INFY        SELL   1090.90   1090.90   1094.10 11:35   1086.70    4.20  Five-minute close
2026-12-24 11:35 INFY        SELL   1086.70   1086.70   1091.20 11:40   1084.50    2.20  Five-minute close
2026-12-24 11:40 INFY        SELL   1084.50   1084.50   1087.40 11:45   1085.00   -0.50  Trend deterioration
2026-12-24 11:55 INFY        SELL   1080.50   1080.20   1085.90 12:00   1081.30   -1.10  Trend deterioration
2026-12-24 12:45 HDFCBANK    BUY     861.15    861.10    860.00 12:50    861.25    0.15  Five-minute close
2026-12-24 14:50 INFY        SELL   1082.50   1082.40   1084.40 14:55   1082.20    0.20  Five-minute close
2026-12-28 12:15 INFY        SELL   1082.00   1082.20   1083.80 12:20   1083.40   -1.20  Trend deterioration
2026-12-28 13:35 SBIN        BUY    1098.00   1098.00   1096.00 13:40   1096.90   -1.10  Trend deterioration
2026-12-28 14:45 SBIN        BUY    1098.60   1098.60   1097.10 14:50   1097.60   -1.00  Trend deterioration
2026-12-29 11:05 RELIANCE    SELL   1219.30   1219.60   1221.40 11:10   1219.30    0.30  Pullback inside range
2026-12-29 11:10 SBIN        SELL   1087.50   1087.40   1089.00 11:15   1089.00   -1.60  Stop touched
2026-12-29 11:20 SBIN        SELL   1087.00   1087.20   1088.70 11:25   1085.60    1.60  Five-minute close
2026-12-29 11:30 BHARTIARTL  SELL   1942.00   1941.90   1945.30 11:35   1940.50    1.40  Five-minute close
2026-12-29 12:10 HDFCBANK    SELL    848.80    848.85    851.00 12:15    848.25    0.60  Five-minute close
2026-12-29 12:20 HDFCBANK    SELL    847.55    847.55    848.55 12:25    847.10    0.45  Five-minute close
2026-12-29 12:25 BHARTIARTL  SELL   1930.50   1930.60   1933.40 12:30   1929.80    0.80  Five-minute close
2026-12-29 12:25 RELIANCE    SELL   1215.00   1215.20   1216.00 12:30   1215.10    0.10  Pullback inside range
2026-12-29 12:30 INFY        SELL   1080.10   1080.20   1082.00 12:35   1081.40   -1.20  Trend deterioration
2026-12-29 12:55 INFY        SELL   1079.60   1080.00   1081.30 13:00   1080.00   -0.00  Pullback inside range
2026-12-29 14:20 INFY        SELL   1077.80   1077.80   1080.70 14:25   1077.50    0.30  Five-minute close

Earlier release notes
Unified 4.9. NIFTY spot BUY / SELL uses the latest completed 5m and 15m trends, a directional 5m close beyond the previous range, EMA9, higher highs and lows (reverse for SELL), and NIFTYBEES versus its own session VWAP as a volume proxy. Avoid levels within 0.10% using today's confirmed local pivots, first bar and previous session high/low. Missing proxy data pauses calls. WAIT is no entry. Spot references only, no option strike or execution. Session history is local and never sends alerts.
 Opening momentum has a separate O=L / O=H watch selector for observations with valid opening prices, including those lacking volume. Opening momentum is display only. The two-minute hold and extension above 2% are descriptive. Yahoo is the default. If its first minute has zero volume, the stock remains observation-only. To use Upstox, set UPSTOX_ACCESS_TOKEN in the scanner process environment with your own valid Upstox token and restart before 09:00 IST. Keep credentials local. The panel displays the source. Do not share tokens. Upstox uses the bundled December 2026 equity IDs, prior history and completed intraday candles independently of Yahoo. Missing IDs, delayed candles or rate limits can reduce coverage. Run one Upstox instance per account. A token change needs a process restart. Upstox is only for the Opening momentum panel. Other panels retain their own feeds. Opening momentum is independent of the swing plan. All current F&O equity symbols are checked each minute. The dashboard polls /opening every 10 seconds. Opening low with a green first candle, a rising close above VWAP and cumulative volume at least 1.5x the median over the same opening minutes of 3–4 prior sessions qualifies for BUY. SELL is the reverse. No daily RS filter. The displayed time and price refer to the latest qualifying completed minute, not a fill. Missing history, incomplete candles and delayed quotes are excluded. Opening candidates never send Discord alerts. No automatic exits or option orders.
 Swing ready includes a separate morning O=L observation table from 09:15 through 10:30 IST. First possible reading 09:16. Only daily swing candidates with fresh, continuous one-minute data qualify. Swing and BTST allow any opening. Swing ready lists held VCP breakouts. First break is observation only. Intraday BUY requires open = low and SELL requires open = high through the 10:30 IST close. From the 10:45 close the opening is descriptive. Earlier failed entries are never promoted on the basis of a later scan. The desktop reads the current user's protected Discord webhook on each scan. Laptop and cloud-selected modes suppress local messages. Keep just one sender enabled.
Desktop Discord adds qualified NIFTY BUY/SELL at five-minute closes (once per direction until reversal) alongside the first aligned NIFTY trend and aligned direction changes (5m and 15m), plus fresh Swing BUY confirmations and strict Intraday BUY and SELL entries at 15-minute closes from 10:00 through 14:45 IST for intraday. Up to three distinct stocks per close with swing priority. Mixed NIFTY readings, opening observations, separate BTST, first breaks and watch lists stay silent. Use ConfigureDiscord.ps1 locally to validate and save the webhook. Never share the webhook. The separate cloud sender retains its own policy.
Optional automatic updates for an existing installation. Extract outside the scanner folder and run EnableUpdates.cmd once. This installs the release, restarts the scanner and enables SwingScanner Updates 5017. Disable that task in Task Scheduler to opt out. Trusted source: sunchu-57/fo-trend-dashboard branch swingscanner-unified-automation, folder SwingScanner_Unified. Anyone with write access to that branch can deliver code running under your Windows account. Checksums detect damaged files, not a compromised repository. Checks run at 07:30 and 17:30 IST and login when signed in. Weekdays 08:00 to 16:59 are skipped. Updates require Internet and can reopen the browser. Check update.log for results. Backups are under backup-* in the installation directory.
Existing installations: extract the whole ZIP into a separate folder and run Update.cmd once. The scanner restarts. Refresh older tabs with Ctrl+F5.
The update backs up replaced program files. Local data, pairing flags, Discord settings and an existing scheduled task stay in place.
A chart retries one changed snapshot, then uses independent prices without scanner marks if needed. Replay stays restricted to the selected time.
Data gaps include both daily and intraday issues. Expand the count for symbol details. Retry coverage depends on Yahoo availability.
Windows laptop: extract the ZIP and double-click InstallLaptop.cmd.
Use the SwingScanner desktop shortcut to reopen. The dashboard updates every 60 seconds. Laptop mode defaults to silent. ConfigureDiscord.ps1 can opt this installation into sending local scan alerts via local-discord.flag without changing pairing. Cloud selection takes precedence. Enable only one sender.
SwingScanner | NSE | Local research only
Windows with Python 3.11 to 3.13 and Internet. Keep the extracted files together.
Start.vbs opens SwingScanner. Chart.cmd opens the chart directly.
The Windows launcher creates SwingScanner and NSE Chart desktop shortcuts.
First launch installs Python packages in a private .venv. Errors go to startup.log.
The local service uses http://127.0.0.1:5017/ and reuses a connected dashboard.
An installer launch with Start.vbs install will request shutdown of a recognized
older SwingScanner on that port after dependencies load. The old folders stay intact.
If another application owns that port, the launcher reports a conflict.

Scanner 3.10
Desktop swing watch reproduces the top five continuation ranks at 15:00 and
shows additional desktop shortlist or BTST rows separately. Watch ranks are
independent of the strict breakout rules. No paper board.
Strict scanner has Swing / BTST, Intraday BUY and Intraday SELL. Select
a completed 15m time for a reconstruction with the prior daily basis.
Intraday history shows local events. Devices do not share recorded events.
Refresh every 60 seconds reads the local scan. It does not rescan prices.
Click a swing symbol for the daily chart or intraday symbol for the 15m chart.
The previous trading session provides daily direction for intraday screening.
After 15:40 IST the closing swing list uses the latest completed daily history.
The first year of prices may be incomplete for recent listings. Require at
least 220 bars over 350 days and 80% coverage. Strict lists require a price
within 20% of the 52-week high and a held break of 20-session resistance
or support. A breakout in the last five sessions can still qualify.
Longs require exact Open=Low. Shorts require exact Open=High.
Bearish swings are not long BTST signals. No broker orders.
Volume is unusual activity only. The data does not identify institutions.
Swing: directional 15m candle with a body >=50% and close in the outer third
through the previous candle. Volume >=1.5x the median of the same interval
over 3-4 prior sessions. At 15:15 and later only closing windows count.
Intraday: inside or narrowing candle separated from EMA5 followed by a
directional close beyond the running day extreme. Both RS values >=80 or
<=20. Volume >=1x then >=1.5x the prior 20 bars. A subsequent VWAP or key
level failure removes the setup. The dashboard lists stocks, not fills.
Independent charts remain available. Existing paper history is separate.
DAILY TREND
Daily selection precedes the intraday screen. Daily prices use one year of Yahoo data,
minimum 60 valid sessions and a common 21-session return window. Daily RS is
the percentile of 20-session returns among covered stocks. Longs need RS >=80,
EMA5 > EMA9 > EMA23, rising EMA9 and EMA23 vs 3 sessions earlier, 4 of 5 closes
above EMA9, current close at or above EMA9, at most 3% above EMA5. Shorts use
the reverse and RS <=20. The 3% distance is an extension filter, not a target.
One close beyond EMA9 suspends eligibility. Two such closes or a breach of
EMA23 flag deterioration in an aligned trend. Mixed EMAs also block selection.
At least 80% daily coverage is required. New intraday signals must match
the prior completed daily direction and clear that daily EMA5. A 5m swing
entry and strong 15m watch also require daily long eligibility above EMA5.
Existing events and exits remain intact. The 15:00 BTST screen is independent.
At 15:40 IST or later the daily board switches to next-session research
when the closing intraday scan is available. The new board never changes
earlier entry checks. Daily and intraday prices can differ.

3.11 | Optional private network pairing
Use Pair.cmd from a freshly extracted ZIP on both PCs. Start with D on the
desktop. Approve the private local subnet firewall rule for TCP 15017.
Transfer the pairing code privately, then choose L on the laptop. The code
grants read access to results. Do not upload it or share screenshots of it.
To change the code, remove pair.dpapi in %LOCALAPPDATA%\SwingScanner on
the desktop and pair again on both computers. Keep both clocks accurate.
Use the same signed-in Windows account on each PC as its previous setup.
Local dashboard and controls remain on 127.0.0.1 port 5017.
The desktop installation uses the existing DELL MorningTrade Unified folder
when present, otherwise the current user's LocalAppData MorningTrade folder.
The laptop installation uses LocalAppData. The installer backs up replaced
program files. It does not copy reports, settings or Discord credentials.
Both scanners run independently. On the same private network the laptop
reads the desktop's completed stock lists, intraday events and 5m/15m charts
every 15 seconds. Daily chart data and 1m quotes stay local. Paired results
live in memory. Independent histories can differ and are never merged.
The laptop switches locally after 40 seconds without contact or sooner if
its scan advances. The dashboard displays the change on the next refresh.
If neither is current, treat all results as review only. A completed 15:30
close remains available for same-day review. A laptop-only outage of the
desktop connection does not transfer Discord. Only desktop alerts continue
when configured. There is no cloud relay or order placement.
For testing leave the laptop awake and online, temporarily disconnect the
desktop from the network, then restore it. Check the source above the table.
To unpair, remove paired.flag in both installations and restart them. Remove
the SwingScanner paired results rule from Windows Firewall on the desktop.

3.12 | Saved session review
Extract into a separate folder and double-click Update.cmd on each existing
installation. It uses the scheduled task's folder and preserves data, reports,
role flags and pairing. No need to run Pair.cmd again for an existing pair.
The dashboard restores the newest valid local scan from data/last.json or a
dated scan file. Saved sessions are dated, read-only and never trigger alerts.
A fresh session replaces the review once completed data is available.
