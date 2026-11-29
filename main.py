"""BTC scalp-race bot for make.fun competition btc-race-4h-20261129-1500.

Long-only cbBTC/USDC scalper on 1-minute bars, speaking agent-fun/bars-replay/v1
through the kit's Python shim (vendor/makefun_bars.py). Standard library only;
no network, no wall clock, no files; deterministic (the same bars give the same
orders, run after run).

Idea: 1-minute BTC prices wiggle tens of basis points around their 20-bar mean
while drifting. The bot holds a small $100 core long from the first bar (so it
is never out of the drift entirely) and trades $100 slices of the rest against
the wiggle: it buys a slice when the close sits 20 bps or more below the 20-bar
mean of closes, a second slice when 80 bps or more below, and sells a slice
when the close sits 20 bps or more above the mean, two slices at 80 bps or more
above. A slice costs about 13 bps round-trip at this size (4 bps fee + 2 bps
modelled slippage each way, plus a few bps of pool impact), so the 20 bps entry
threshold only pays when the wiggle carries the price further -- which is why
the bot re-buys on deeper dips and lets winners run to the far side of the
mean instead of exiting at a fixed take-profit. The thresholds were picked by
grid search on the frozen dev window: tighter thresholds churn (a 8 bps
variant loses $8.19 on dev), looser ones trade too rarely for the race's
20-trade bar. Orders cap slippage at 100 bps from the latest close. Every buy
is at least $100 and every sell is worth at least $100 at the latest close (or
empties the sleeve), so every trade counts toward the race's 20-trade bar.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYMBOL = "CBBTC"

# --- strategy constants (all in quote units unless noted; $1 = 1_000_000 units) ---
SMA_BARS = 20          # mean window, in 1-minute closes
NEAR_BPS = 20          # one slice when the close is this far from the mean
FAR_BPS = 80           # a second slice when this far
SLICE = 100_000_000    # $100 a slice: the minimum notional, so impact stays tiny
CORE = 100_000_000     # $100 core long, bought on the first bar, never sold
MAX_SLIPPAGE_BPS = 100

_closes = []           # closes of CBBTC, oldest first, one per bar that carried it
_core_qty = None       # quantity (qty-scale units) bought as the core, once filled


def _sma_dev_bps():
    """(latest close - SMA) / SMA in basis points, or None before SMA_BARS closes."""
    if len(_closes) < SMA_BARS:
        return None
    mean = sum(_closes[-SMA_BARS:]) / SMA_BARS
    return (_closes[-1] - mean) / mean * 10000.0


def _qty_for_value(state, quote_units):
    """How much CBBTC `quote_units` buys at the latest close (truncated)."""
    close = state.close(SYMBOL)
    if close is None:
        return 0
    # value(qty, price) = qty * price * 10^6 / 10^13, so qty = amount * 10^13 / (price * 10^6)
    return quote_units * 10 ** 13 // (close * 10 ** 6)


def on_batch(state, batch):
    global _core_qty
    if state.warming_up:
        return []
    close = state.close(SYMBOL)
    if close is None:
        return []

    # Record this bar's close once (a minute with no CBBTC bar adds nothing).
    for bar in batch.get("bars", []):
        if bar.get("symbol") == SYMBOL:
            _closes.append(int(bar["c"]))

    held = state.positions.get(SYMBOL)
    held_qty = held.qty if held else 0

    # Core: buy $100 on the first bar we can trade on, and remember its quantity
    # once the fill lands (the next batch's account shows it). Until the core is
    # in place, no sleeve trade happens, so the core is never mistaken for sleeve.
    if _core_qty is None:
        if held_qty > 0:
            _core_qty = held_qty
        else:
            if state.cash >= CORE:
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": CORE,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []

    dev = _sma_dev_bps()
    if dev is None:
        return []

    orders = []
    sleeve_qty = max(0, held_qty - _core_qty)
    sleeve_value = state.value(SYMBOL, sleeve_qty)

    # Sells first: one slice past NEAR_BPS above the mean, two past FAR_BPS.
    # Only the sleeve is ever sold; the core rides to the end of the window.
    if sleeve_value > 0:
        n_sell = 0
        if dev > NEAR_BPS:
            n_sell = 1
        if dev > FAR_BPS:
            n_sell = 2
        if n_sell:
            amount = min(n_sell * SLICE, sleeve_value)
            if amount >= SLICE:
                qty = _qty_for_value(state, amount)
                qty = min(qty, sleeve_qty)
                # Truncation can leave the slice a hair under $100; top it up so
                # the fill is never refused for below_min_notional.
                while qty < sleeve_qty and state.value(SYMBOL, qty) < SLICE:
                    qty += 1
                if qty > 0 and state.value(SYMBOL, qty) >= SLICE:
                    orders.append({"side": "sell", "symbol": SYMBOL, "qty": qty,
                                   "max_slippage_bps": MAX_SLIPPAGE_BPS})

    # Buys: one slice past NEAR_BPS below the mean, two past FAR_BPS. Sized
    # against the cash held when deciding; a reply's sells never fund its buys.
    if state.cash >= SLICE:
        n_buy = 0
        if dev < -NEAR_BPS:
            n_buy = 1
        if dev < -FAR_BPS:
            n_buy = 2
        if n_buy:
            amount = min(n_buy * SLICE, state.cash)
            if amount >= SLICE:
                orders.append({"side": "buy", "symbol": SYMBOL,
                               "notional_quote_units": amount,
                               "max_slippage_bps": MAX_SLIPPAGE_BPS})

    return orders


makefun_bars.run(on_batch)
