# CancelScope: Hotel Booking Insight Report

An analysis of about 119,000 hotel bookings for the Revenue Manager of Hotel Insight Group, a fictional company. Her request was "Cancellations are hurting us. Fix it!"

This is the independent project of AMIT Course 2, Topic 6 (c2-t6-ip3), on a real public dataset. **The findings are in [EDA_REPORT.md](EDA_REPORT.md).**

## What the project does

- Turns the request into a cancellation-rate metric.
- Compares rates across booking types, with their group sizes.
- Checks for a likely confounder.
- Quantifies uncertainty with confidence intervals, a bootstrap and hypothesis tests.
- Confirms one finding on held-out 2017 bookings.
- Checks AI-suggested hypotheses against the data before using any of them.

## Quick start

Run these from the project folder.

1. Create and activate a virtual environment:

```bash
# Windows
python -m venv .venv
.venv\Scripts\activate

# macOS and Linux
python3 -m venv .venv
source .venv/bin/activate
```

2. Install the exact package versions:

```bash
pip install -r requirements.txt
```

3. Regenerate every number and figure:

```bash
python evidence.py
```

| | |
|---|---|
| **Runs** | The data check from `check_data.py`, then the whole analysis |
| **Writes** | Every file in `figures/`, and `findings_log.csv` |
| **Takes** | About 20 seconds |
| **Randomness** | Every random step is seeded; the main seed is 42, and seed 7 is used for the seed check |

The scripts are split into `# %%` cells, so they also run cell by cell in VS Code. To run only the data check, use `python check_data.py`.

## Project layout

```text
hotel_cancellations/
├── README.md            what the project is and how to run it
├── analysis_plan.md     problem, decision, metrics, questions, hypotheses and data check (committed first)
├── check_data.py        data check: shape, dtypes, missing values, duplicates, dates, cancellation rates
├── evidence.py          the full analysis; regenerates every number and figure in the report
├── EDA_REPORT.md        the Insight Report
├── ai_log.md            the AI prompt, the AI reply and the three checks for each suggestion
├── findings_log.csv     each AI suggestion with its checks, evidence and verdict (written by evidence.py)
├── requirements.txt     exact package versions
├── .gitignore
├── data/
│   └── hotels.csv       the TidyTuesday 2020-02-11 file, unchanged
└── figures/
    ├── fig1_cancel_rate_by_market_segment.png
    ├── fig2_cancel_rate_by_arrival_month.png
    ├── fig3_lead_time_hist_box.png
    ├── fig4_lead_time_by_deposit_type.png
    ├── fig5_cancel_rate_by_lead_time_band.png
    ├── fig6_cancel_rate_by_hotel_deposit_customer.png
    ├── fig7_booking_counts_by_category.png
    ├── fig8_adr_hist_box.png
    ├── fig9_bootstrap_median_lead_time.png
    ├── fig10_holdout_2016_vs_2017.png
    ├── fig11_online_vs_offline_by_deposit.png
    └── cancel_rate_by_lead_band_and_hotel_exploratory.html   interactive Plotly chart
```

## Requirements

The final run used Python 3.13 with these packages, pinned in `requirements.txt`:

| Package | Version |
|---|---|
| pandas | 2.2.3 |
| numpy | 2.2.6 |
| scipy | 1.18.1 |
| matplotlib | 3.11.2 |
| seaborn | 0.13.2 |
| plotly | 7.2.0 |

## Data

The file is included as `data/hotels.csv`, and the scripts read it from there. To download it again, use the [TidyTuesday 2020-02-11 page](https://github.com/rfordatascience/tidytuesday/tree/main/data/2020/2020-02-11) or the [direct link](https://raw.githubusercontent.com/rfordatascience/tidytuesday/main/data/2020/2020-02-11/hotels.csv), and save it under that name.

As given on the TidyTuesday page: *"The data this week comes from an open hotel booking demand dataset from Antonio, Almeida and Nunes, 2019."*

**Citation:** Antonio, N., de Almeida, A., & Nunes, L. (2019). Hotel booking demand datasets. *Data in Brief*, 22, 41-49. <https://doi.org/10.1016/j.dib.2018.11.126>

- The article is open access under the CC BY 4.0 licence.
- The authors removed hotel and customer identification, so the file has no booking or guest IDs.
- The company and the Revenue Manager in this project are fictional; the data is real and public.

## Submitted version

The submitted version is the latest commit on the `main` branch.