# Dominion historical market replay

Replay US stocks, stock-market ETFs, and crypto one completed day at a time. The default window is the two calendar years ending just before today's UTC date. Python 3.11+ is sufficient. The first run downloads market data. Subsequent runs for the same window use a validated local CSV.

## Run on Windows

From the future repository root:

```sh
git pull
py -m dominion.market_data.market_replay summary --end 2026-12-07
py -m dominion.market_data.market_replay replay --end 2026-12-07 > market-days.jsonl
```

Each line is a JSON object for a single historical date. In older Windows PowerShell, use Git Bash for the redirection above to produce a UTF-8 file. Omit --end for a rolling two-year window. Add --delay 0.25 to watch four days per second, --cache PATH to choose the download folder, or --refresh to replace that window's cache after a successful download. The default cache is .dominion/history in your user home directory. Preserve the CSV for reproducible runs because providers can revise history.

## Market research for the initial window

December 7, 2024 through December 6, 2026 inclusive. December 7, 2024 and December 6, 2026 were weekend days. Equity observations extend from December 9, 2024 through December 4, 2026. Each return compares the first and last observed closes for that asset. Figures are historical benchmarks before fees, slippage and taxes.

| Instrument | Role | Bars | Period return | Worst drawdown | Annualized volatility |
|---|---|---:|---:|---:|---:|
| SPY | S&P 500 ETF | 499 | +23.19% | −18.76% | 17.61% |
| QQQ | Nasdaq-100 ETF | 499 | +26.54% | −22.77% | 23.86% |
| IWM | Russell 2000 small-cap ETF | 499 | +18.47% | −26.09% | 21.22% |
| AAPL | Apple | 499 | +41.29% | −33.36% | 29.11% |
| MSFT | Microsoft | 499 | +2.48% | −34.50% | 29.81% |
| BTC-USD | Bitcoin spot | 730 | −53.58% | −65.50% | 45.74% |
| ETH-USD | Ether spot | 730 | −64.23% | −72.51% | 69.12% |

SPY gained 23.19% despite an 18.76% peak-to-trough decline. Ether experienced the largest daily swings in this basket and the deepest drawdown. Apple and Microsoft had similar volatility and very different returns. For Dominion, keep cash and buy-and-hold benchmarks per asset so that a rise in the market is distinguishable from a strategy's contribution.

## Data and timing

- Yahoo Finance chart history supplies equity daily open, high, low, close, volume and adjusted close. Equity statistics use adjusted closes to account for splits and distributions. Yahoo's chart endpoint can throttle or change. Blank values cause a download failure rather than an invented price. [Adjustment methodology](https://help.yahoo.com/kb/SLN28256.html).
- Coinbase Exchange supplies BTC-USD and ETH-USD daily UTC candles. The downloader requests bounded windows below the per-request limit, checks every calendar date, and keeps prices in USD. [Coinbase candle format](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles).
- The five equities must share the same observed session dates. Weekends contain crypto only. The script checks for suspicious equity gaps but does not maintain an authoritative holiday calendar.
- Each event becomes available at midnight UTC after the bar date. For both markets the replay emits open, high, low, close and volume. Adjusted close is retained for retrospective performance measurement only. Equity OHLC comes from the provider's current historical series and may reflect later split adjustments. Strict point-in-time research requires as-published data.
- Drawdown uses observed closes. Volatility is the sample standard deviation of simple daily returns multiplied by the square root of 252 for equities or 365 for crypto. Volume represents shares for equities and base-asset units for crypto.
- An agent can consume each line and decide using only the observations it has received. A strategy using a closing price must model execution at a later available price. Daily bars cannot resolve intraday price order, bid/ask spreads, or two-exchange arbitrage fills. Dominion's separate live order-book observer serves that experiment.

The basket was selected to illustrate different market behaviors. Its two individual stocks are examples, and its returns do not measure the entire equity or crypto universe.
