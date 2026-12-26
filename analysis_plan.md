# Analysis plan: CancelScope Hotel Booking Insight Report

## Summary

- **Owner:** the Revenue Manager of Hotel Insight Group, a fictional company that runs a city hotel and a resort hotel.
- **Problem, in her words:** "Cancellations are hurting us. Fix it!" This does not say which bookings, which measure of "cancellations", or what she can change. She does not want a prediction model.
- **Decision to support:** which kinds of bookings to prioritise next season for a reconfirmation call, a deposit request or a tighter cancellation policy.
- **Output:** booking types ranked by how often they cancel, with how many bookings each covers and how sure we are.

## Metrics and scopes

| Metric | Definition |
|---|---|
| Cancellation rate (main) | Bookings with `is_canceled` = 1 divided by all bookings in the stated scope, as a percentage, always with n. `is_canceled` = 1 covers cancellations and no-shows |
| Median lead time | Median of `lead_time` (days between entering the booking and arrival) for cancelled and non-cancelled bookings, each with a 95% percentile bootstrap interval |
| Share of cancellations | P(group \| cancelled): cancelled bookings in a group divided by all cancelled bookings in the scope. It is the reverse of the group's cancellation rate, P(cancelled \| group) |
| Effect size | Difference between two cancellation rates in percentage points (pp), with a 95% confidence interval (CI) |

| Scope | Bookings | Used for |
|---|---|---|
| Exploration set | Arrivals in 2015 and 2016 (July 2015 to December 2016) | Q1 to Q5 |
| Holdout set | Arrivals in 2017 (January to August) | Q6 only, used once |
| Data check | Whole file | Checking the data |

## Questions and hypotheses

Every hypothesis is **exploratory**: a guess to check, not a conclusion.

| Question | Metric | Comparison | Hypothesis |
|---|---|---|---|
| **Q1.** What is the cancellation rate overall and for each hotel? | Rate with n and 95% CI | City Hotel against Resort Hotel | **H1:** City Hotel bookings cancel at a higher rate than Resort Hotel bookings |
| **Q2.** How does the rate change with how far ahead the booking was made? | Rate with n per lead-time band (0-7, 8-30, 31-90, 91-180, 181-365, 366+ days, made with `pd.cut`); median lead time of cancelled and non-cancelled bookings | Across bands, then inside each hotel | **H2:** the rate rises with lead time, and cancelled bookings have a longer median lead time than kept ones |
| **Q3.** Which deposit types and market segments cancel most, and does the lead-time pattern stay inside one deposit type? | Rate with n by `deposit_type` and by `market_segment`; groups under 100 bookings are flagged and not interpreted | Across groups, then lead-time bands inside each deposit type (confounder check) | **H3:** bookings with a deposit (Non Refund or Refundable) cancel less often than bookings with none |
| **Q4.** Do Online TA and Offline TA/TO (travel agents and tour operators) bookings cancel at different rates? | Difference in pp with 95% CI, in these two segments only | Online TA against Offline TA/TO, overall and inside each deposit type | **H4:** Online TA bookings cancel more often |
| **Q5.** How does the rate vary by arrival month and customer type? | Rate with n per arrival month (calendar order) and per `customer_type` | Across months for each hotel, and across customer types | **H5:** rates are higher for summer arrivals than for winter arrivals |
| **Q6.** Does one pattern from the exploration hold on later bookings? | Difference in pp for the chosen pattern | The pattern in 2017 against the same months of 2016 | Written in `evidence.py`, with its alpha, from the 2015-2016 results before any 2017 row is used |

## Planned hypothesis tests

Only these tests are run. Each has H0, H1, the sidedness and alpha written in `evidence.py` before it runs.

| Test | Method | Checks |
|---|---|---|
| Online TA against Offline TA/TO (Q4) | Two-sided two-proportion z-test, alpha = 0.05 | 2x2 chi-square test (`correction=False`), whose statistic must equal z squared; permutation test of the p-value (5,000 shuffles, seed 42) |
| `market_segment` and `is_canceled` (Q3) | Chi-square test of independence on the counts, alpha = 0.05 | Segments under 100 bookings are left out; expected counts are checked |
| Holdout confirmation (Q6) | One-sided two-proportion z-test on 2017 arrivals | Alpha written before the test |

Every result reports the statistic, p-value, effect size in pp and a CI. With so many bookings, almost any difference is significant, so whether a difference matters is judged from its size in pp, not from the p-value.

## Data check

Run `python check_data.py`. It loads `data/hotels.csv` and prints the numbers below.

### What is available

- **Size:** 119,390 bookings and 32 columns, with arrivals from July 2015 to August 2017.
- **Bookings per arrival year:** 21,996 in 2015, 56,707 in 2016 and 40,687 in 2017.
- **Outcome:** `is_canceled` (1 = cancelled or no-show). 44,224 bookings are cancelled, 37.04% of the file.
- **Columns used to split the rate:** `hotel`, `lead_time`, `deposit_type`, `market_segment`, `customer_type` and `arrival_date_month`.
- **Numeric variables profiled:** `adr` and `lead_time`.

### Placeholders and missing values

| Column | What pandas read | Meaning and treatment |
|---|---|---|
| `agent` | 16,340 missing, from the text `NULL` | Not applicable: no travel agent. Kept, not used as a split |
| `company` | 112,593 missing, from the text `NULL` | Not applicable: no company paid. Kept, not used |
| `country` | 488 missing, from the text `NULL` | Country unknown. Kept, not used |
| `children` | 4 missing, from the text `NA` | Real missing value. Rows kept, as `children` is not used in any rate |
| `meal` | 1,169 `Undefined` | The data dictionary treats it as SC (no meal package). Kept, not used |

### Duplicate rows

There is no booking ID, and 31,994 rows (26.8%) are exact copies of another row.

| Headline rate | n | Cancellation rate |
|---|---|---|
| With copies | 119,390 | 37.04% |
| Without copies | 87,396 | 27.49% |

**Decision:** keep all rows. 78.8% of the copies are Groups or Offline TA/TO bookings, where several identical rooms booked together produce identical rows, so a copy can be a separate booking. This is an assumption, so key results are also shown without duplicates.

### Excluded columns

These record the outcome or are filled in after it.

| Column | Reason |
|---|---|
| `reservation_status` | It is the outcome itself: Canceled and No-Show are exactly the rows with `is_canceled` = 1, and Check-Out is the rows with 0 |
| `reservation_status_date` | The date the last status was set, so for a cancelled booking it is the cancellation date |
| `assigned_room_type` | Assigned at check-in, which a cancelled booking never reaches (5.38% of moved bookings cancel against 41.56% of the others) |
| `required_car_parking_spaces` | Filled in at arrival: none of the 7,416 bookings with a parking space is cancelled |
| `booking_changes` | Counts changes up to check-in or cancellation, so part of it is recorded after the outcome |
| `total_of_special_requests` | Requests can be added until arrival, so a booking cancelled early has had less time to collect them |

### Missing columns that matter

- Cancellation cost or lost revenue.
- The guest's reason for cancelling.
- The date the booking was cancelled, other than the excluded status date.
- Any record of a reconfirmation call or deposit request.
- A booking ID.

### Sample-size limits

- Groups with fewer than 100 bookings are flagged and not interpreted: `market_segment` Undefined has 2 bookings.
- 2015 covers only July to December and the 2017 holdout only January to August, so month comparisons use the same months in both years.
- Some deposit-type and lead-time cells are small. Refundable has 162 bookings in the whole file, so most of its lead-time cells are under 100.

## Questions this data cannot answer

| Question | Why not |
|---|---|
| How much money do cancellations cost? | There is no cost, lost-revenue or rebooking column, and `adr` is only the booked daily rate |
| Why do guests cancel? | The file records no reasons and no guest communication |
| Would a reconfirmation call, a deposit or a stricter policy reduce cancellations? | The data is observational: no booking was randomly given a call or a deposit, so it shows which bookings cancel more, not what would change that |
| Is a repeated row the same booking entered twice? | There is no booking ID, so identical rows cannot be confirmed as true duplicates |
| Do the patterns hold for other hotels, countries or years? | The data covers only two hotels in Portugal, with arrivals from July 2015 to August 2017 |
