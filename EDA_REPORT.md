# CancelScope: Hotel Booking Insight Report

Mohamed Ashraf · AMIT Course 2 independent project (c2-t6-ip3) · every number below is printed by `python evidence.py`

## Summary

In 2015-2016, 36.19% of 78,703 bookings were cancelled, with the highest rates among Non Refund deposits (99.19%), Groups (62.30%) and bookings made 366+ days ahead (77.63%), and City Hotel well above Resort Hotel (41.32% against 26.29%). Deposit type is a likely confounder: inside No Deposit bookings the lead-time gap shrinks, and online and offline travel-agent bookings that look identical overall differ by 16.54 percentage points. One finding is VALIDATED on 2017 arrivals: No Deposit bookings made more than 90 days ahead cancelled 20.82 points more often than those made 0-30 days ahead, and every other finding is EXPLORATORY.

## 1. Business Question

- **Owner:** the Revenue Manager of Hotel Insight Group (fictional). Her words: *"Cancellations are hurting us. Fix it!"*
- **Decision:** which kinds of bookings to prioritise next season for a reconfirmation call, a deposit request or a tighter cancellation policy.
- **Metric:** cancellation rate = bookings with `is_canceled` = 1 divided by all bookings in the scope, always with n. `is_canceled` = 1 covers cancellations and no-shows. Second metric: the median lead time of cancelled against non-cancelled bookings.
- **Scope:** questions Q1 to Q5 use arrivals in 2015-2016 (the exploration set, n = 78,703). The 2017 arrivals were used once, for Q6 (`analysis_plan.md`).

## 2. Data

- **Source:** the Hotel Booking Demand data from TidyTuesday 2020-02-11. The data comes from an open hotel booking demand dataset from Antonio, Almeida and Nunes (2019).
- **Contents:** two hotels in Portugal, with arrivals from July 2015 to August 2017; 119,390 rows and 32 columns.
- **Headline rate for the whole file:** 37.04% (n = 119,390) with duplicate rows and 27.49% (n = 87,396) without them.

**Data-quality decisions** (`check_data.py`, `evidence.py` section 1):

| Item | Rows | Decision | Reason |
|---|---|---|---|
| `agent`, `company`, `country`: text NULL | 16,340 / 112,593 / 488 | Keep | NULL means "no agent" or "no company", or an unknown country; these columns are not used as splits |
| `children`: text NA | 4 | Keep row | A real missing value; `children` is not used in any rate |
| Exact duplicate rows | 31,994 | Keep, rate shown both ways | There is no booking ID, and the copies are mostly Groups and Offline TA/TO bookings of identical rooms. Exploration rate 36.19% with them and 24.97% without (n = 55,704) |
| `lead_time` above the upper fence (371 days) | 1,756 | Keep | Bookings up to two years ahead are plausible and part of the question; their rate is 77.56% |
| `adr` of 5,400 | 1 | Keep, shown both ways | Probably an entry error: the median (89) does not move, but the skew drops from 17.59 to 0.98 without it ([fig8](figures/fig8_adr_hist_box.png)) |
| Leakage columns | 6 columns | Exclude | See the list below |
| `market_segment` Undefined | 2 | Flag | Fewer than 100 bookings: not interpreted and left out of the chi-square test |

**Excluded because they record the outcome or happen after it:**

- `reservation_status`: it is the outcome itself.
- `reservation_status_date`: it is the cancellation date for cancelled bookings.
- `assigned_room_type`: the room is assigned at check-in.
- `required_car_parking_spaces`: it is filled in at arrival; none of the 7,416 bookings with a parking space is cancelled.
- `booking_changes` and `total_of_special_requests`: they are counted until check-in or cancellation.

![Booking counts by category](figures/fig7_booking_counts_by_category.png)

## 3. Findings

### Finding 1: City Hotel bookings cancel more often than Resort Hotel bookings in every month

- **Label:** EXPLORATORY
- **Evidence:**
  - **Overall rate:** 36.19% (95% CI 35.85% to 36.52%, n = 78,703).
  - **City Hotel:** 41.32% (40.89% to 41.74%, n = 51,822).
  - **Resort Hotel:** 26.29% (25.77% to 26.82%, n = 26,881).
  - **Interval check:** the Wald intervals were recomputed with the Wilson and exact methods and agree to two decimals.
  - **Every month:** City Hotel is above Resort Hotel in all 12 months.
  - **Summer against winter:** summer arrivals (June to August) cancel at 38.33% (n = 21,592) and winter arrivals (December to February) at 33.01% (n = 12,919).
- **Figures:** [fig6](figures/fig6_cancel_rate_by_hotel_deposit_customer.png), [fig2](figures/fig2_cancel_rate_by_arrival_month.png)
- **Code:** `evidence.py` sections 4 and 7
- **Caveat:** January to June come from 2016 only. The hotels also differ in segment mix, so this is not a hotel effect on its own.

![Cancellation rate by arrival month](figures/fig2_cancel_rate_by_arrival_month.png)
![Cancellation rate by hotel, deposit type and customer type](figures/fig6_cancel_rate_by_hotel_deposit_customer.png)

### Finding 2: Bookings made further ahead cancel more often

- **Label:** EXPLORATORY
- **Evidence:**
  - **By lead-time band:** the rate rises from 9.99% for bookings made 0-7 days ahead (n = 13,925) to 77.63% for bookings made 366+ days ahead (n = 1,784).
  - **Median lead time:** 113 days for cancelled bookings (bootstrap 95% CI 111 to 114, n = 28,479) and 41 days for kept bookings (40 to 42, n = 50,224). The bootstrap used 5,000 resamples and seed 42, and an order-statistic interval gives the same bounds.
  - **Shape:** lead time is right-skewed (median 65, mean 101.3 days, skew 1.28), so the median is used.
- **Figures:** [fig5](figures/fig5_cancel_rate_by_lead_time_band.png), [fig9](figures/fig9_bootstrap_median_lead_time.png), [fig3](figures/fig3_lead_time_hist_box.png), and the interactive version [HTML](figures/cancel_rate_by_lead_band_and_hotel_exploratory.html)
- **Code:** sections 2, 4 and 7
- **Caveat:** part of this gap goes with deposit type (Finding 3). Without duplicate rows the rise is flatter (8.59% to 41.84%).

![Cancellation rate by lead-time band](figures/fig5_cancel_rate_by_lead_time_band.png)
![Bootstrap median lead time](figures/fig9_bootstrap_median_lead_time.png)
![Lead time histogram and box plot](figures/fig3_lead_time_hist_box.png)

### Finding 3: Deposit type is a likely confounder of the lead-time pattern

- **Label:** EXPLORATORY
- **Evidence:**
  - **Non Refund rate:** Non Refund bookings cancel at 99.19% (n = 10,461), against 26.57% for No Deposit (n = 68,107).
  - **Where Non Refund bookings sit:** their share rises from 0.6% of the 0-7 day band to 70.6% of the 366+ band.
  - **Inside No Deposit bookings:** the gap between 181-365 and 0-7 days shrinks from 47.7 to 26.5 pp, and the 366+ band falls from 77.6% to 23.9% (n = 522). The association **shrinks**.
- **Conditional probability:**
  - P(cancel | Non Refund) = 99.19%, but P(Non Refund | cancel) = 36.43% (10,376 of 28,479 cancellations).
  - Almost every Non Refund booking cancels, but Non Refund bookings are only 13.3% of all bookings, so most cancellations still come from the much larger No Deposit group.
- **Figures:** [fig4](figures/fig4_lead_time_by_deposit_type.png), [fig6](figures/fig6_cancel_rate_by_hotel_deposit_customer.png)
- **Code:** sections 5 and 6
- **Caveat:** the data cannot show why Non Refund bookings cancel so often. Refundable (n = 135) is too small to split by band.

![Lead-time bands inside each deposit type](figures/fig4_lead_time_by_deposit_type.png)

### Finding 4: Groups bookings cancel most and the rate depends on market segment

- **Label:** EXPLORATORY
- **Test:** H0 is independence; chi-square test of independence on counts, alpha = 0.05 (written before it ran).
- **Evidence:**
  - **Highest and lowest:** Groups cancel at 62.30% (n = 13,957) and Complementary at 11.72% (n = 529). The difference is 50.6 pp (95% CI 47.7 to 53.4).
  - **Test result:** chi-square = 6541.2, dof = 6, p < 1e-300, Cramer's V = 0.288. The smallest expected count is 46.0.
- **Figure:** [fig1](figures/fig1_cancel_rate_by_market_segment.png)
- **Code:** sections 4 and 8
- **Caveat:** segments also differ in deposit type and lead time. With 78,703 bookings any gap is significant, so the 50.6 pp size is what matters.

![Cancellation rate by market segment](figures/fig1_cancel_rate_by_market_segment.png)

### Finding 5: Online and offline travel-agent bookings cancel alike overall but not inside No Deposit

- **Label:** EXPLORATORY
- **Test:** H0 is equal rates; two-sided two-proportion z-test, alpha = 0.05 (written before it ran).
- **Evidence:**
  - **Overall:** Online TA 33.94% (n = 33,826) against Offline TA/TO 34.48% (n = 18,552). The difference is -0.54 pp (95% CI -1.39 to 0.31), with z = -1.240 and p = 0.2150, so H0 is not rejected.
  - **Cross-checks:** the 2x2 chi-square (correction=False) gives 1.538, which equals z squared. A permutation test with 5,000 shuffles and seed 42 gives p = 0.2166; with seed 7 it gives 0.2272.
  - **Inside No Deposit:** Online TA 33.85% (n = 33,775) against Offline TA/TO 17.31% (n = 14,694), a gap of 16.54 pp (15.74 to 17.33).
  - **Why they look alike overall:** 20.78% of Offline TA/TO bookings are Non Refund, against 0.15% of Online TA bookings.
- **Figure:** [fig11](figures/fig11_online_vs_offline_by_deposit.png)
- **Code:** sections 6 and 8
- **Caveat:** this comparison was found in the same data it is reported on; it has not been checked on new bookings.

![Online and offline agent bookings by deposit type](figures/fig11_online_vs_offline_by_deposit.png)

### Finding 6: No Deposit bookings made more than 90 days ahead cancel more often, confirmed on 2017 arrivals

- **Label:** VALIDATED
- **Hypothesis:** written from 2015-2016 before any 2017 row was used. One-sided two-proportion z-test, alpha = 0.05, with a minimum effect of 5 pp, comparing No Deposit bookings arriving in January to August.
- **Evidence:**
  - **2016, same months:** 30.05% (n = 11,710) against 17.74% (n = 12,332), a gap of 12.31 pp.
  - **2017 holdout:** 39.52% (n = 16,176) against 18.70% (n = 11,954). The gap is 20.82 pp (95% CI 19.79 to 21.85), with z = 37.43 and p = 5.78e-307.
- **Figure:** [fig10](figures/fig10_holdout_2016_vs_2017.png)
- **Code:** section 9
- **Caveat:** 2017 covers January to August only, and the gap grew from 12.31 to 20.82 pp, so its size is not stable between years even though its direction is.

![Holdout result](figures/fig10_holdout_2016_vs_2017.png)

**AI-suggested hypotheses** (`ai_log.md`, `findings_log.csv`):

- The AI assistant suggested five hypotheses from the schema and summary statistics only.
- **Supported:** S1 (lead time) and S5 (hotel and segment).
- **Exploratory, after rewording:** S3 (previous cancellations).
- **Rejected:** S2 (deposits) and S4 (parking and special requests). S2 is contradicted by the 99.19% Non Refund rate. S4 relies on leakage columns.

## 4. Limitations

- **Where and when:** the data is observational, from two hotels in Portugal between 2015 and 2017. It shows which bookings cancel more, not what would change it, and it may not apply to other hotels or today's market.
- **Missing information:** there are no cancellation costs and no guest reasons, so the report cannot say how much cancellations cost or why guests cancel.
- **Duplicates:** with no booking ID, keeping duplicate rows is an assumption. Rates fall when duplicates are dropped (36.19% to 24.97%).
- **Holdout coverage:** the 2017 holdout covers January to August only, so seasonal differences can affect the confirmation.
- **Significance:** with so many bookings almost every gap is significant, so practical importance is judged from the percentage-point differences.
- **Excluded columns:** the six excluded columns may hold useful signals, but they cannot be used without leaking the outcome.

## 5. Next Steps

These are verification steps, not decisions.

1. Ask the hotels for booking IDs to check whether the 31,994 identical rows are separate bookings, and re-run every rate on the corrected file.
2. Ask how Non Refund bookings are recorded (for example group blocks released by tour operators) before using their 99.19% rate in any policy.
3. Ask for cancellation cost data, to turn percentage-point gaps into money and rank booking types by cost, not only by rate.
4. Re-test Findings 1 to 5 on 2017 and later arrivals for the same months. Only results that hold there can move beyond EXPLORATORY.
5. Test a reconfirmation call for No Deposit bookings made more than 90 days ahead on a random half of those bookings, and compare cancellation rates with the other half.

## 6. How to Reproduce

1. In the project folder, create and activate a virtual environment and run `pip install -r requirements.txt` (README.md has the commands for each system).
2. Run `python evidence.py`. This one command runs `check_data.py` first, then regenerates every number in this report and every file in `figures/`, plus `findings_log.csv`. It takes about 20 seconds; every random step uses seed 42.
3. Compare the output with this report, for example: `Definition check: 28479 / 78703 = 36.1854%`, and the holdout label `VALIDATED`.
