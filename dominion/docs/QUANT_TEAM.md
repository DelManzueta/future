# Crypto Quant and research team

Dominion runs three deterministic roles in order. Data Research checks each market for complete, unique daily candles and valid prices and volume. The Quant models a fully funded portfolio and runs a fixed historical split plus a second evaluation with double the trading costs. Risk Review independently applies the promotion rules to the results. The roles run in a single process and require no credentials.

## Run on Windows

```powershell
git pull
py -m dominion.quant.quant_team --end 2026-12-08
```

The report is JSON. The exclusive end date makes a run reproducible against the same provider history. The contract hash identifies the rules and universe. The historical test can change if the provider revises its candles. Keep the specific Git commit with any report used for review.

## Strategy and evidence

The initial universe is BTC, ETH, SOL, XRP, ADA, DOGE, LINK, AVAX, LTC and DOT, all spot USD pairs. This is a fixed, present-day selection, so its history can have listing and survivorship bias. Every asset must have valid data across the entire window.

Each Monday the Quant ranks trailing 60-day returns and targets 20% each in up to three assets with positive momentum. The rest stays in cash. Signals use completed closes and fill at the opening price two calendar dates later. The weights are targets at rebalance. Price moves can increase the weights before the next rebalance. The model has no leverage, short positions or borrowing. Starting cash is $10,000. Each side assumes 0.90% fees and 0.10% adverse price movement. Marks include estimated liquidation costs. The cash, equal-weight crypto basket, and Bitcoin buy-and-hold benchmarks start with the same cash and use the same execution assumptions.

The historical review shows the year before June 8, 2026 and a separately funded evaluation from that date. Earlier bars provide signal warm-up. The holdout is a retrospective split. Daily candles and modeled fills cannot measure order-book depth, intraday risk, or live profitability.

## Repercussions

| Status | Consequence |
|---|---|
| QUARANTINED | Invalid, missing or unavailable data blocks simulation. Correct the source and rerun the data review. |
| HALTED | If portfolio drawdown reaches 15% at a daily close, cancel pending entries, schedule liquidation at the next eligible open, and block all future entries in that replay. Either cost scenario can block the strategy version. Gaps can produce a larger loss. |
| INSUFFICIENT_EVIDENCE | Fewer than 180 evaluation days or 12 rebalances involving trades blocks promotion. |
| REJECTED | Failing to beat any of the three benchmarks in either cost scenario blocks promotion. Changes to strategy rules need a new version and a fresh evaluation. |
| FRESH_REVIEW_REQUIRED | Historical checks passed. The report still blocks paper promotion pending a prospectively frozen evaluation. |

The Quant is a research candidate. Its halt applies to the paper replay, and the risk report always sets paper promotion to false. The existing BTC cross-exchange recorder addresses a separate market microstructure experiment.

- [Coinbase public candle format](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles)
- [Coinbase Advanced fee announcement](https://www.coinbase.com/blog/were-lowering-fees-for-many-active-traders-on-coinbase-advanced)
