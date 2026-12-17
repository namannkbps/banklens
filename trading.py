"""Trading rules for the Algo Trading page: each one turns daily prices into buy (1) or sell (0) signals.

Every rule returns its signal plus the lines worth drawing: `over` lines sit on the price chart,
`panel` lines get a small chart of their own, with `levels` as dashed guides.
"""
import numpy as np
import pandas as pd

# Rule name: (family, standard settings). Families group the rules in the picker.
RULES = {
    "SMA crossover": ("Trend", {"fast": 12, "slow": 26}),
    "EMA crossover": ("Trend", {"fast": 12, "slow": 26}),
    "Golden cross": ("Trend", {}),
    "MACD": ("Trend", {}),
    "TRIX": ("Trend", {"period": 15}),
    "ADX": ("Trend", {"period": 14, "level": 20}),
    "Parabolic SAR": ("Trend", {}),
    "Supertrend": ("Trend", {"period": 10, "mult": 3.0}),
    "Ichimoku": ("Trend", {}),
    "Aroon": ("Trend", {"period": 25}),
    "Momentum": ("Trend", {"lookback": 20}),
    "RSI": ("Overbought / oversold", {"low": 30, "high": 70}),
    "Stochastic": ("Overbought / oversold", {"period": 14, "low": 20, "high": 80}),
    "Williams %R": ("Overbought / oversold", {"period": 14, "low": -80, "high": -20}),
    "Bollinger Bands": ("Overbought / oversold", {"width": 2.0}),
    "Donchian breakout": ("Breakout", {"period": 20}),
    "CCI": ("Breakout", {"period": 20, "level": 100}),
    "On-Balance Volume": ("Volume", {"period": 20}),
    "Money Flow Index": ("Volume", {"period": 14, "low": 20, "high": 80}),
    "Chaikin Money Flow": ("Volume", {"period": 20}),
    "VWAP": ("Volume", {"period": 20}),
}
FAMILIES = ["Trend", "Overbought / oversold", "Breakout", "Volume"]


def settings(strategy, **mine):
    """The rule's standard settings, with any of the visitor's own on top."""
    return {**RULES[strategy][1], **{k: v for k, v in mine.items() if k in RULES[strategy][1]}}


def _hold(buy, sell, index):
    """Buy on `buy` days, sell on `sell` days, keep the last signal in between."""
    return pd.Series(np.select([buy, sell], [1, 0], np.nan), index=index).ffill()


def _state(condition, ready):
    return condition.astype(int).where(ready)


def _atr(high, low, close, n):
    true_range = pd.concat([high - low, (high - close.shift()).abs(), (low - close.shift()).abs()], axis=1).max(axis=1)
    return true_range.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def _ema(s, n):
    return s.ewm(span=n, adjust=False, min_periods=n).mean()


def _rsi_like(up, down, n):
    gain = up.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    loss = down.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
    return 100 - 100 / (1 + gain / loss)


def _sar(high, low, step=0.02, top=0.2):
    """Parabolic SAR: a stop that trails the price and speeds up as the trend runs."""
    h, l = high.to_numpy(float), low.to_numpy(float)
    sar, up = np.full(len(h), np.nan), np.zeros(len(h), bool)
    if len(h) < 3:
        return pd.Series(sar, high.index), pd.Series(up, high.index)
    rising, af, extreme, stop = h[1] >= h[0], step, max(h[0], h[1]), min(l[0], l[1])
    if not rising:
        extreme, stop = min(l[0], l[1]), max(h[0], h[1])
    for i in range(2, len(h)):
        stop = stop + af * (extreme - stop)
        if rising:
            stop = min(stop, l[i - 1], l[i - 2])
            if l[i] < stop:  # trend flips down
                rising, stop, extreme, af = False, extreme, l[i], step
            elif h[i] > extreme:
                extreme, af = h[i], min(af + step, top)
        else:
            stop = max(stop, h[i - 1], h[i - 2])
            if h[i] > stop:  # trend flips up
                rising, stop, extreme, af = True, extreme, h[i], step
            elif l[i] < extreme:
                extreme, af = l[i], min(af + step, top)
        sar[i], up[i] = stop, rising
    return pd.Series(sar, high.index), pd.Series(up, high.index)


def _supertrend(high, low, close, n, mult):
    atr = _atr(high, low, close, n).to_numpy()
    middle = ((high + low) / 2).to_numpy()
    upper0, lower0, c = middle + mult * atr, middle - mult * atr, close.to_numpy()
    upper, lower = upper0.copy(), lower0.copy()
    line, up = np.full(len(c), np.nan), np.zeros(len(c), bool)
    for i in range(1, len(c)):
        if np.isnan(atr[i]):
            continue
        if not np.isnan(upper[i - 1]):
            upper[i] = upper0[i] if upper0[i] < upper[i - 1] or c[i - 1] > upper[i - 1] else upper[i - 1]
            lower[i] = lower0[i] if lower0[i] > lower[i - 1] or c[i - 1] < lower[i - 1] else lower[i - 1]
        was_up = up[i - 1] if not np.isnan(line[i - 1]) else True
        up[i] = c[i] >= lower[i] if was_up else c[i] > upper[i]
        line[i] = lower[i] if up[i] else upper[i]
    return pd.Series(line, close.index), pd.Series(up, close.index).where(~np.isnan(line))


def signal(strategy, close, highs=None, lows=None, volume=None, **mine):
    """(buy/sell signal, lines over the price, panel lines, dashed levels) for one rule."""
    p = settings(strategy, **mine)
    # The day's highs and lows (settings called low and high are buy/sell thresholds)
    high = close if highs is None else highs.reindex(close.index).fillna(close)
    low = close if lows is None else lows.reindex(close.index).fillna(close)
    volume = pd.Series(0.0, close.index) if volume is None else volume.reindex(close.index).fillna(0)
    typical = (high + low + close) / 3
    over, panel, levels = {}, {}, []
    n = p.get("period")

    if strategy in ("SMA crossover", "Golden cross"):
        fast, slow = (50, 200) if strategy == "Golden cross" else (p["fast"], p["slow"])
        a, b = close.rolling(fast).mean(), close.rolling(slow).mean()
        over = {f"{fast}-day average": a, f"{slow}-day average": b}
        sig = _state(a >= b, b.notna())
    elif strategy == "EMA crossover":
        a, b = _ema(close, p["fast"]), _ema(close, p["slow"])
        over = {f"{p['fast']}-day EMA": a, f"{p['slow']}-day EMA": b}
        sig = _state(a >= b, b.notna())
    elif strategy == "MACD":
        macd = close.ewm(span=12, adjust=False).mean() - close.ewm(span=26, adjust=False).mean()
        line = macd.ewm(span=9, adjust=False).mean()
        panel = {"MACD": macd, "Signal line": line}
        sig = _state(macd >= line, macd.notna())
    elif strategy == "TRIX":
        triple = _ema(_ema(_ema(close, n), n), n)
        trix = triple.pct_change() * 100
        line = trix.ewm(span=9, adjust=False).mean()
        panel, levels = {"TRIX": trix, "Signal line": line}, [0]
        sig = _state(trix >= line, trix.notna())
    elif strategy == "ADX":
        move_up, move_down = high.diff(), -low.diff()
        plus = move_up.where((move_up > move_down) & (move_up > 0), 0.0)
        minus = move_down.where((move_down > move_up) & (move_down > 0), 0.0)
        atr = _atr(high, low, close, n)
        plus_di = 100 * plus.ewm(alpha=1 / n, adjust=False, min_periods=n).mean() / atr
        minus_di = 100 * minus.ewm(alpha=1 / n, adjust=False, min_periods=n).mean() / atr
        dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di)
        adx = dx.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()
        panel, levels = {"+DI (buyers)": plus_di, "−DI (sellers)": minus_di, "ADX (trend strength)": adx}, [p["level"]]
        strong = adx > p["level"]
        sig = _hold(strong & (plus_di > minus_di), strong & (minus_di > plus_di), close.index)
    elif strategy == "Parabolic SAR":
        sar, up = _sar(high, low)
        over = {"Parabolic SAR": sar}
        sig = _state(up, sar.notna())
    elif strategy == "Supertrend":
        line, up = _supertrend(high, low, close, n, p["mult"])
        over = {"Supertrend": line}
        sig = up.astype(float)
    elif strategy == "Ichimoku":
        tenkan = (high.rolling(9).max() + low.rolling(9).min()) / 2
        kijun = (high.rolling(26).max() + low.rolling(26).min()) / 2
        over = {"Conversion line (9 days)": tenkan, "Base line (26 days)": kijun}
        sig = _state(tenkan >= kijun, kijun.notna())
    elif strategy == "Aroon":
        since_high = high.rolling(n + 1).apply(lambda x: n - x.argmax(), raw=True)
        since_low = low.rolling(n + 1).apply(lambda x: n - x.argmin(), raw=True)
        aroon_up, aroon_down = 100 * (n - since_high) / n, 100 * (n - since_low) / n
        panel = {"Aroon up": aroon_up, "Aroon down": aroon_down}
        sig = _state(aroon_up > aroon_down, aroon_up.notna())
    elif strategy == "Momentum":
        momentum = close / close.shift(p["lookback"]) - 1
        panel, levels = {f"Change over {p['lookback']} days (%)": momentum * 100}, [0]
        sig = _state(momentum > 0, momentum.notna())
    elif strategy == "RSI":
        change = close.diff()
        rsi = _rsi_like(change.clip(lower=0), -change.clip(upper=0), 14)
        panel, levels = {"RSI": rsi}, [p["low"], p["high"]]
        sig = _hold(rsi < p["low"], rsi > p["high"], close.index)
    elif strategy in ("Stochastic", "Williams %R"):
        top, bottom = high.rolling(n).max(), low.rolling(n).min()
        if strategy == "Stochastic":
            k = 100 * (close - bottom) / (top - bottom)
            panel = {"%K": k, "%D (3-day average)": k.rolling(3).mean()}
        else:
            k = -100 * (top - close) / (top - bottom)
            panel = {"Williams %R": k}
        levels = [p["low"], p["high"]]
        sig = _hold(k < p["low"], k > p["high"], close.index)
    elif strategy == "Bollinger Bands":
        middle, spread = close.rolling(20).mean(), close.rolling(20).std()
        upper, lower = middle + p["width"] * spread, middle - p["width"] * spread
        over = {"Upper band": upper, "Lower band": lower}
        sig = _hold(close < lower, close > upper, close.index)
    elif strategy == "Donchian breakout":
        top, bottom = high.rolling(n).max().shift(), low.rolling(n).min().shift()
        over = {f"{n}-day high": top, f"{n}-day low": bottom}
        sig = _hold(close > top, close < bottom, close.index)
    elif strategy == "CCI":
        mean = typical.rolling(n).mean()
        spread = typical.rolling(n).apply(lambda x: np.abs(x - x.mean()).mean(), raw=True)
        cci = (typical - mean) / (0.015 * spread)
        panel, levels = {"CCI": cci}, [-p["level"], p["level"]]
        sig = _hold(cci > p["level"], cci < -p["level"], close.index)
    elif strategy == "On-Balance Volume":
        obv = (np.sign(close.diff()).fillna(0) * volume).cumsum()
        average = obv.rolling(n).mean()
        panel = {"On-balance volume": obv, f"{n}-day average": average}
        sig = _state(obv > average, average.notna())
    elif strategy == "Money Flow Index":
        flow = typical * volume
        rising = typical.diff()
        mfi = _rsi_like(flow.where(rising > 0, 0.0), flow.where(rising < 0, 0.0), n)
        panel, levels = {"Money Flow Index": mfi}, [p["low"], p["high"]]
        sig = _hold(mfi < p["low"], mfi > p["high"], close.index)
    elif strategy == "Chaikin Money Flow":
        width = (high - low).replace(0, np.nan)
        push = (((close - low) - (high - close)) / width).fillna(0) * volume
        cmf = push.rolling(n).sum() / volume.rolling(n).sum().replace(0, np.nan)
        panel, levels = {"Chaikin Money Flow": cmf}, [0]
        sig = _state(cmf > 0, cmf.notna())
    elif strategy == "VWAP":
        vwap = (typical * volume).rolling(n).sum() / volume.rolling(n).sum().replace(0, np.nan)
        over = {f"{n}-day VWAP": vwap}
        sig = _state(close > vwap, vwap.notna())
    else:
        raise ValueError(f"Unknown rule: {strategy}")
    return sig, over, panel, levels
