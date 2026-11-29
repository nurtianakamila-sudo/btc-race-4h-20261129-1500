# Strategy note — BTC scalp-race bot

Long-only cbBTC/USDC scalper on 1-minute bars, $1,000 paper, built for a race
that ranks bots making at least 20 trades of $100 or more on a 4-hour window.

## What the dev window looks like

The frozen 24h dev window (1,440 bars, BTC $59,284 -> $59,900, +1.04%) is
quiet: 1-minute returns have a 5.7 bps standard deviation and 30% of bars are
flat. The edge is thin and lumpy: most of the window barely moves (240-bar
blocks with only a 25-57 bps range), and the tradeable moves sit in two
blocks — a slow grind up at the start and a recovery rally at the end
($58,598 -> $59,900). Conditional stats show why naive scalping fails here:
RSI extremes have no forward edge (RSI<20 forwards are ~0 bps), 1-bar
returns are slightly momentumy (+1.8 bps after a +4 bps bar), and a dip 30 bps
below the 20-bar mean only reverts +11 bps over the next 10 bars on average.
A $100 round trip costs ~13 bps (4 bps fee + 2 bps slippage each way, plus
pool impact), so most signals are below cost. The house baselines prove it:
ema-cross makes 55 trades and loses $91.37; rsi-bollinger makes 20 trades
and loses $41.12; only buy-and-hold (+$6.39, 1 trade) clears the gate.

## The design

A mean-reversion ladder around the 20-bar mean of closes, in $100 slices
(the minimum notional, so pool impact stays near 1 bp a leg):

- Core: buy $100 on the first bar, never sold. It keeps the bot in the
  drift and guarantees the bot is never flat while waiting for a signal.
- Buy one slice when the close is 20 bps or more below the mean, a second
  slice at 80 bps or more below. The 20 bps bar is high enough to stay out
  of the noise: an 8 bps variant of the same ladder loses $8.19 on dev.
- Sell one slice when the close is 20 bps or more above the mean, two
  slices at 80 bps or more above. Only the sleeve is sold, so the core is
  never touched.
- No fixed take-profit or stop: exits happen on the far side of the mean,
  which is what lets the big recovery rally pay for the churn.
- All orders cap slippage at 100 bps from the latest close. A sell refused
  for max slippage (the next open gapped down) is simply retried while the
  signal holds.

## Why this threshold, and the trade-count trade-off

The dev gate only needs PnL > $0; the race's 20-trade bar is the binding
constraint, and it is decided on an unseen 240-bar window. No strategy can
profitably make 20 trades in the dev window's quiet blocks (their whole
range is 25-57 bps), so the design targets the active regime instead: it
makes 37 filled trades in the dev window's most active 240-bar block and
48 on the full window, while keeping dev PnL at +$6.41. Neighbouring
thresholds (18/19/22/25 bps) all clear the gate too (+$2.86 to +$14.00),
so the choice is a plateau, not a knife-edge; 20 bps was picked for the
best combination of gate margin and active-window trade count (37 in the
active block, the highest of the neighbours). A pace-based "force 20
trades" controller was considered and rejected: the bot cannot tell the
1440-bar dev window from the 240-bar race window without using the window's
absolute time, and forcing trades on the dev window would fail the gate.

## Dev window (24h, 1440 bars, protocol-level replay of the real main.py)

- Net PnL +$6.41 (dev gate passes), max drawdown 2.10%, 48 trades,
  fees $2.08, 9 orders rejected (max slippage on gap-down opens).
- Deterministic: two full runs produce byte-identical replies.
- Baselines on the same window: buy-and-hold +$6.39, momentum +$6.06,
  ema-cross -$91.37, rsi-bollinger -$41.12, hold-cash $0.00.
