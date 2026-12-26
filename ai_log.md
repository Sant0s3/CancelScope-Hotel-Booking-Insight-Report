# AI log: hypotheses from an AI assistant, checked against the data

## Summary

A general-purpose AI chat assistant suggested five hypotheses about which hotel bookings cancel more often. It saw only the column names, types and `describe()` summaries printed by `evidence.py` (section 11), and no booking rows. Each suggestion was recomputed in `evidence.py` (sections 4 to 11) before it got a verdict, and the script saves the verdicts in `findings_log.csv`.

| ID | Suggestion | Verdict |
|---|---|---|
| S1 | Bookings made further in advance cancel more often | **supported** |
| S2 | Bookings without a deposit cancel more often than bookings with a deposit | **rejected** |
| S3 | Previous cancellers cancel again; repeat guests cancel less | **exploratory** |
| S4 | Special requests or parking go with fewer cancellations, because these guests are committed | **rejected** |
| S5 | City Hotel and Online TA bookings cancel more than Resort Hotel and Direct bookings | **supported** |

The assistant warned that deposit type and market segment may be related. That turned out to matter, and it is the confounder check in section 6 of `evidence.py`. No sentence from the reply went into `EDA_REPORT.md` without being recomputed first.

## How each suggestion was checked

1. **Columns:** do they exist, and are they allowed? A column that records the outcome cannot explain it.
2. **Numbers:** do my own rates and group sizes support it?
3. **Wording:** does it claim more than the data can show?

Numbers come from the 2015–2016 exploration set (n = 78,703) unless stated otherwise.

## Results

### S1. Lead time: supported

- **Columns:** pass.
- **Numbers:** the cancellation rate is 9.99% at 0–7 days (n = 13,925) and 77.63% at 366+ days (n = 1,784). Inside No Deposit, the gap between 181–365 and 0–7 days shrinks from 47.7 to 26.5 pp. Confirmed on the 2017 holdout: +20.82 pp (n = 28,130).
- **Wording:** pass, association only.

### S2. Deposit type: rejected

- **Columns:** pass.
- **Numbers:** fail. The main deposit type cancels far more, not less.

  | Deposit type | n | Cancellation rate |
  |---|---|---|
  | No Deposit | 68,107 | 26.57% |
  | Non Refund | 10,461 | 99.19% |
  | Refundable | 135 | 7.41% |

- **Wording:** fail. "A deposit gives a reason to keep the booking" is a reason the data cannot check.

### S3. Booking history: exploratory

- **Columns:** pass.
- **Numbers:**

  | Group | n | Cancellation rate |
  |---|---|---|
  | Previous cancellations > 0 | 6,206 | 94.97% |
  | No previous cancellations | 72,497 | 31.15% |
  | Previous cancellations > 0, No Deposit only | 2,560 | 87.81% |
  | No previous cancellations, No Deposit only | 65,547 | 24.17% |
  | Repeated guest | 2,419 | 20.13% |
  | Not a repeated guest | 76,284 | 36.69% |

  58.7% of bookings with previous cancellations are Non Refund.
- **Wording:** reworded. "Guests" became "bookings", because there is no guest ID to follow a person.

### S4. Special requests and parking: rejected

- **Columns:** fail. Both columns are excluded as leakage.
- **Numbers:** not tested as an explanation. 5,210 bookings have a parking space and none of them is cancelled (n = 78,703), which shows the column is filled in at arrival.
- **Wording:** fail. "Because they are committed" is causal.

### S5. Hotel and market segment: supported

- **Columns:** pass.
- **Numbers:**

  | Comparison | Higher group | Lower group |
  |---|---|---|
  | Hotel | City 41.32% (n = 51,822) | Resort 26.29% (n = 26,881) |
  | Segment | Online TA 33.94% (n = 33,826) | Direct 15.27% (n = 7,977) |
  | Segment, inside City Hotel | Online TA 34.82% | Direct 18.19% |
  | Segment, inside Resort Hotel | Online TA 32.15% | Direct 12.75% |

- **Wording:** pass, association only.

## Appendix A: prompt

Exactly as built and printed by `evidence.py`, section 11.

```text
I am exploring a public dataset of hotel bookings (two hotels in Portugal, arrivals July 2015 to December 2016). One row is one booking. The outcome is is_canceled (1 = cancelled or no-show, 0 = not cancelled). Use only the columns listed below; do not assume any other column exists.

Columns and types:
hotel: object
is_canceled: int64
lead_time: int64
arrival_date_year: int64
arrival_date_month: object
arrival_date_week_number: int64
arrival_date_day_of_month: int64
stays_in_weekend_nights: int64
stays_in_week_nights: int64
adults: int64
children: float64
babies: int64
meal: object
country: object
market_segment: object
distribution_channel: object
is_repeated_guest: int64
previous_cancellations: int64
previous_bookings_not_canceled: int64
reserved_room_type: object
assigned_room_type: object
booking_changes: int64
deposit_type: object
agent: float64
company: float64
days_in_waiting_list: int64
customer_type: object
adr: float64
required_car_parking_spaces: int64
total_of_special_requests: int64
reservation_status: object
reservation_status_date: object

Summary of numeric columns (describe()):
                                  count     mean     std     min     25%     50%     75%     max
is_canceled                     78703.0     0.36    0.48     0.0     0.0     0.0     1.0     1.0
lead_time                       78703.0   101.30  106.20     0.0    16.0    65.0   158.0   737.0
arrival_date_year               78703.0  2015.72    0.45  2015.0  2015.0  2016.0  2016.0  2016.0
arrival_date_week_number        78703.0    31.58   13.33     1.0    21.0    34.0    42.0    53.0
arrival_date_day_of_month       78703.0    15.84    8.78     1.0     8.0    16.0    23.0    31.0
stays_in_weekend_nights         78703.0     0.90    0.99     0.0     0.0     1.0     2.0    19.0
stays_in_week_nights            78703.0     2.45    1.87     0.0     1.0     2.0     3.0    50.0
adults                          78703.0     1.85    0.62     0.0     2.0     2.0     2.0    55.0
children                        78699.0     0.09    0.38     0.0     0.0     0.0     0.0    10.0
babies                          78703.0     0.01    0.10     0.0     0.0     0.0     0.0    10.0
is_repeated_guest               78703.0     0.03    0.17     0.0     0.0     0.0     0.0     1.0
previous_cancellations          78703.0     0.13    1.03     0.0     0.0     0.0     0.0    26.0
previous_bookings_not_canceled  78703.0     0.12    1.34     0.0     0.0     0.0     0.0    58.0
booking_changes                 78703.0     0.21    0.64     0.0     0.0     0.0     0.0    21.0
agent                           68027.0    81.46  104.94     1.0     9.0    14.0   185.0   481.0
company                          4487.0   163.30  113.75     6.0    45.0   154.0   223.0   499.0
days_in_waiting_list            78703.0     3.40   21.35     0.0     0.0     0.0     0.0   391.0
adr                             78703.0    95.21   48.31     0.0    65.0    89.0   117.3  5400.0
required_car_parking_spaces     78703.0     0.07    0.25     0.0     0.0     0.0     0.0     3.0
total_of_special_requests       78703.0     0.52    0.76     0.0     0.0     0.0     1.0     5.0

Summary of text columns (describe()):
                         count unique         top   freq
hotel                    78703      2  City Hotel  51822
arrival_date_month       78703     12     October  11160
meal                     78703      5          BB  61786
country                  78298    159         PRT  35628
market_segment           78703      8   Online TA  33826
distribution_channel     78703      5       TA/TO  64253
reserved_room_type       78703     10           A  58438
assigned_room_type       78703     12           A  49131
deposit_type             78703      3  No Deposit  68107
customer_type            78703      4   Transient  55822
reservation_status       78703      3   Check-Out  50224
reservation_status_date  78703    683  2015-10-21   1240

Suggest 5 hypotheses about which kinds of bookings cancel more often. For each one give the exact column names it needs and one chart that would check it.
```

## Appendix B: reply

Copied without edits.

Here are five hypotheses you can check with the columns listed.

**1. Bookings made further in advance cancel more often.**
Columns: `lead_time`, `is_canceled`.
Chart: cancellation rate by lead-time bins (for example 0-7, 8-30, 31-90, 91-180, 181-365, 365+ days) as a bar chart. With a median lead time of 65 days and a maximum of 737, there is a wide range to compare.

**2. Bookings without a deposit cancel more often than bookings with a deposit.**
Columns: `deposit_type`, `is_canceled`.
Chart: bar chart of the cancellation rate for No Deposit, Non Refund and Refundable. A deposit, especially a non-refundable one, gives the guest a financial reason to keep the booking.

**3. Guests with a history of cancelling are more likely to cancel again, and repeat guests are less likely to cancel.**
Columns: `previous_cancellations`, `is_repeated_guest`, `is_canceled`.
Chart: cancellation rate for bookings with 0 previous cancellations against 1 or more, and for repeated against first-time guests, side by side.

**4. Guests who make special requests or need a parking space cancel less often, because these requests show they are committed to the stay.**
Columns: `total_of_special_requests`, `required_car_parking_spaces`, `is_canceled`.
Chart: cancellation rate by number of special requests (0, 1, 2, 3+), and by whether a parking space was requested.

**5. City Hotel bookings and Online TA bookings cancel more than Resort Hotel bookings and Direct bookings.**
Columns: `hotel`, `market_segment`, `is_canceled`.
Chart: grouped bar chart of the cancellation rate by `market_segment`, with one bar per hotel.

Keep in mind that these are associations in historical data: compare the rates with the group sizes, and check whether one pattern is explained by another (for example, deposit type and market segment may be related).
