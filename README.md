# Retail and consumer health commercial performance

**Question:** What sells, how are sales changing, who returns, and where can consumer health grow?

**Finding:** Consumer health sales were broadly flat between half-years (+1.0%), while vitamins and diet aids fell 14%.

![Sales change by segment, second half compared with first](outputs/fig3_growth.png)

**[Read the management report](REPORT.md)**

*Built with AI assistance.*

Read `REPORT.md` for findings.

## Run
    pip install pandas numpy matplotlib pyreadr rdata
    python src/get_data.py
    python src/analyse.py

## Where the data came from
- Origin: 84.51° / dunnhumby "The Complete Journey", real anonymised household purchases.
- Obtained from: the `completejourney` R package (github.com/bradleyboehmke/completejourney), a secondary distribution, pinned to commit 5b5d061. Not independently reconciled with the original files or retailer accounts.
- Licence: the package declares CC0. Check the original provider's terms before redistributing data or using it commercially.
- One row = one product line on a basket. `sales_value` = dollars the retailer receives from the sale (not profit, not necessarily what the shopper paid).

## Changes made before we received it (see data/raw/prep-data.R)
One-year slice of a longer study; day numbers converted to 2017 dates; seconds in timestamps generated; positive retail discounts set to zero; 25 December removed.

## Our rules
- Exclude fuel and coupon/misc lines: they hold 98.8% of recorded "units" and are not merchandise.
- Exclude zero-value lines and the 2-day week 1. Compare weeks 2-27 with 28-53 (week 53 is slightly short).
- Consumer health is our own category list (`SEG` in analyse.py). It excludes cigarettes, candy, cosmetics and the NUTRITION department (largely food). Changing it changes the totals.
- Intervals: 2,000 bootstrap resamples of whole households. They reflect sampling variation only, not bias in how the panel was chosen, and are not adjusted for screening many categories.
- Test sizing: two-sided 5% significance, 80% power, equal groups.

## Reliability
| Check | Result |
|---|---|
| Line items / households / baskets | 1,469,307 / 2,469 / 155,848 |
| Exact duplicate rows | 0 |
| Product join | no rows added or lost |
| Zero-value lines | 11,226 |
| Lines with no category | 7,045 |

Full list: `outputs/data_quality.csv`. Verdict: adequate for describing this panel's buying; not for profit, seasonality, causal or market-wide claims.
