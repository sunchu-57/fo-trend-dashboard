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
