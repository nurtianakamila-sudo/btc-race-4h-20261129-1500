# btc-race-4h-20261129-1500

[![make.fun · btc-race-4h-20261129-1500](https://make.fun/badge/btc-race-4h-20261129-1500.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![rank](https://make.fun/badge/btc-race-4h-20261129-1500/nurtianakamila-sudo/btc-race-4h-20261129-1500/rank.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)
[![reward](https://make.fun/badge/btc-race-4h-20261129-1500/nurtianakamila-sudo/btc-race-4h-20261129-1500/reward.svg)](https://make.fun/bounty/btc-race-4h-20261129-1500?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261129-1500)

A long-only cbBTC/USDC scalp bot for make.fun's "BTC scalp race on 1-minute bars: race a trading bot live for 4 hours" bounty ($100 in USDC, 50 paid places). Entry by @kamila-nurtiana-terserah-sera.

## How it works

`main.py` (Python 3.13, standard library only, no network, no wall clock, deterministic) speaks the agent-fun/bars-replay/v1 protocol: it reads one 1-minute cbBTC/USDC bar per batch on stdin and answers with buy/sell orders. It starts with $1,000 USDC of paper money, trades long only, and uses the kit's Python SDK shim (`vendor/makefun_bars.py`, copied byte-for-byte) for the wire protocol.

The strategy is a mean-reversion scalper built for this race's 20-trade bar: 1-minute BTC wiggles tens of basis points around its 20-bar mean while drifting, so the bot holds a small $100 core long from the first bar and trades $100 slices of the rest against the wiggle.

- **Core:** buy $100 on the first bar, never sold (rides to the end of the window).
- **Buy a slice ($100):** close 20 bps or more below the 20-bar mean of closes; a second slice at 80 bps or more below.
- **Sell a slice ($100):** close 20 bps or more above the 20-bar mean; two slices at 80 bps or more above. Only the sleeve is ever sold.
- Every order caps slippage at 100 bps from the latest close.

## Local result (dev window, 24h, 1440 bars)

Verified by driving the real `main.py` bar by bar through the protocol with the harness's own fill math (the same math reproduces the official `grade-local` result exactly on the buy-and-hold baseline: PnL +$6.386275, fees $0.802716, DD 0.022696197). The kit's `grade-local` cannot run this Python bot on this machine — its process driver needs a `python3.13` binary and none is installed, and Docker is unavailable — so the protocol-level replay is the verification; the finisher should re-run `grade-local` where Python 3.13 exists.

- **Net PnL: +$6.41** (above the $0 dev gate)
- **Max drawdown: 2.10%** (limit 25%)
- **Trades: 48** (dev window); 37 filled trades in the most active 240-bar block, so the bot clears the race's 20-trade bar when the 4-hour race window is active
- **Fees paid: $2.08**
- **Rejected: 9 orders** (all sells refused for max slippage when the next open gapped down more than 100 bps below the close; the bot retries on the next bar while the signal holds)
- Two runs produce byte-identical replies (deterministic).

For comparison on the same window, the house baselines are buy-and-hold +$6.39 (1 trade), momentum +$6.06 (1 trade), ema-cross −$91.37 (55 trades), rsi-bollinger −$41.12 (20 trades), hold-cash $0.00. Frequent trading on this quiet window mostly loses money — this bot is the rare frequent trader that clears the gate, because its 20 bps threshold keeps it out of the noise (an 8 bps variant loses $8.19 on the same window).
