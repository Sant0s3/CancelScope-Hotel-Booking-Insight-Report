"""Evidence script for the CancelScope report: tables, tests, figures and the findings log.

Sections are numbered 0 to 13 and run from top to bottom. All reusable
functions live in the toolbox part of section 0.
"""

# %% 0. Setup
import re
import time
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.express as px
import seaborn as sns
from matplotlib.ticker import FuncFormatter
from scipy import stats

from check_data import MONTH_NAMES, read_hotel_data, run_data_check

# ----- Paths -----
PROJECT_DIR = Path(__file__).resolve().parent
PLOT_DIR = PROJECT_DIR / "figures"
PLOT_DIR.mkdir(exist_ok=True)

# ----- Statistical settings -----
MAIN_SEED = 42
CHECK_SEED = 7
SIGNIFICANCE = 0.05
SMALL_GROUP_LIMIT = 100          # smaller groups are flagged, never interpreted
BOOTSTRAP_ROUNDS = 5000
SHUFFLE_ROUNDS = 5000
BAND_EDGES = [-1, 7, 30, 90, 180, 365, np.inf]
BAND_NAMES = ["0-7", "8-30", "31-90", "91-180", "181-365", "366+"]

# ----- Columns that give away the outcome -----
OUTCOME_COLUMNS = {
    "reservation_status": "it is the outcome itself (Canceled or No-Show = is_canceled 1)",
    "reservation_status_date": "it is the date the last status was set, i.e. the cancellation date for cancelled bookings",
    "assigned_room_type": "the room is assigned at check-in, which a cancelled booking never reaches",
    "required_car_parking_spaces": "it is filled in at arrival: no booking with a parking space is cancelled",
    "booking_changes": "it counts changes up to check-in or cancellation, so part of it comes after the outcome",
    "total_of_special_requests": "requests can be added until arrival, so early cancellations had less time to make them",
}

# ----- Colours and display -----
BLUE, ORANGE, GREEN = "#257de0", "#f47230", "#00b894"
GREY, DARK = "#b4b4b4", "#333333"
PALE_BLUE = "#9ec5f0"
BY_HOTEL = {"City Hotel": BLUE, "Resort Hotel": ORANGE}
BY_DEPOSIT = {"No Deposit": BLUE, "Non Refund": ORANGE, "Refundable": GREEN}
PERCENT_AXIS = FuncFormatter(lambda value, _: f"{value:.0%}")

pd.set_option("display.width", 140)
pd.set_option("display.max_columns", 30)
sns.set_theme(style="whitegrid")
plt.rcParams["text.parse_math"] = False


# ----- Toolbox: tables -----
def group_cancellations(frame, keys):
    """Bookings, cancellations and rate per group, with a small-group flag."""
    summary = frame.groupby(keys, observed=True)["is_canceled"].agg(n="count", cancelled="sum", rate="mean")
    summary["small"] = summary["n"] < SMALL_GROUP_LIMIT
    return summary


def print_rates(summary):
    """Print a rate table with the rate in percent."""
    shown = summary.copy()
    shown["rate"] = (shown["rate"] * 100).round(2)
    print(shown.to_string(), "\n")


def add_lead_band(frame):
    """Return a copy with the lead time cut into bands."""
    return frame.assign(lead_band=pd.cut(frame["lead_time"], bins=BAND_EDGES, labels=BAND_NAMES))


# ----- Toolbox: statistics -----
def wald_interval(events, total):
    share = events / total
    margin = 1.96 * np.sqrt(share * (1 - share) / total)
    return share, share - margin, share + margin


def gap_interval(events_a, total_a, events_b, total_b):
    """Difference of two proportions (a minus b) with a 95% interval."""
    share_a, share_b = events_a / total_a, events_b / total_b
    margin = 1.96 * np.sqrt(share_a * (1 - share_a) / total_a + share_b * (1 - share_b) / total_b)
    gap = share_a - share_b
    return gap, gap - margin, gap + margin


def z_test(events_a, total_a, events_b, total_b, alternative="two-sided"):
    """Two-proportion z-test; any other alternative means 'a is greater'."""
    pooled = (events_a + events_b) / (total_a + total_b)
    spread = np.sqrt(pooled * (1 - pooled) * (1 / total_a + 1 / total_b))
    z_score = (events_a / total_a - events_b / total_b) / spread
    p_value = 2 * stats.norm.sf(abs(z_score)) if alternative == "two-sided" else stats.norm.sf(z_score)
    return z_score, p_value


def resample_medians(sample, generator, rounds=BOOTSTRAP_ROUNDS):
    results = np.empty(rounds)
    for turn in range(rounds):
        results[turn] = np.median(generator.choice(sample, size=len(sample), replace=True))
    return results


def rank_interval(sample):
    """Distribution-free interval for the median from binomial order statistics."""
    ranked = np.sort(sample)
    size = len(ranked)
    cut = int(stats.binom.ppf(0.025, size, 0.5))
    return ranked[cut - 1], ranked[size - cut]


def shuffle_p_value(first, second, generator, rounds=SHUFFLE_ROUNDS):
    """Two-sided permutation test for a difference in means."""
    mixed = np.concatenate([first, second])
    real_gap = abs(first.mean() - second.mean())
    extreme = 0
    for _ in range(rounds):
        order = generator.permutation(mixed)
        extreme += abs(order[:len(first)].mean() - order[len(first):].mean()) >= real_gap
    return (extreme + 1) / (rounds + 1)


# ----- Toolbox: figures and profiles -----
def export_figure(figure, filename):
    figure.savefig(PLOT_DIR / filename, dpi=150, bbox_inches="tight")
    plt.close(figure)
    print("saved figures/" + filename)


def describe_numeric(series, label):
    """Print summary statistics and return the 1.5 x IQR fences."""
    first_q, third_q = series.quantile([0.25, 0.75])
    spread = third_q - first_q
    low_fence, high_fence = first_q - 1.5 * spread, third_q + 1.5 * spread
    print(f"--- {label} (n = {len(series)}) ---")
    print(series.describe().round(2).to_string())
    print(f"skew {series.skew():.2f} | Q1 {first_q:g} | Q3 {third_q:g} | IQR {spread:g} | "
          f"fences {low_fence:g} and {high_fence:g}")
    print(f"below the lower fence: {(series < low_fence).sum()} | above the upper fence: {(series > high_fence).sum()}")
    print(f"mean {series.mean():.2f} vs median {series.median()}")
    return low_fence, high_fence


def plot_distribution(series, label, unit, filename, headline):
    """Two histograms and a box plot side by side."""
    figure, panels = plt.subplots(1, 3, figsize=(15, 4.3), gridspec_kw={"width_ratios": [1, 1, 0.8]})
    for panel, bin_count in zip(panels[:2], [20, 80]):
        sns.histplot(x=series, bins=bin_count, color=BLUE, ax=panel)
        panel.axvline(series.median(), color=DARK, linestyle="--", label=f"median {series.median():g}")
        panel.set_title(f"Histogram, {bin_count} bins")
        panel.set_xlabel(f"{label} ({unit})")
        panel.set_ylabel("Number of bookings")
        panel.legend(frameon=False)
    sns.boxplot(x=series, color=BLUE, fill=False, ax=panels[2])
    panels[2].set_title("Box plot (whiskers at 1.5 x IQR)")
    panels[2].set_xlabel(f"{label} ({unit})")
    figure.suptitle(headline, fontsize=13)
    figure.tight_layout()
    export_figure(figure, filename)


def draw_ranked_rates(panel, summary, heading, baseline):
    """Horizontal bars sorted by rate, with a dashed baseline."""
    ranked = summary.sort_values("rate")
    shades = [GREY if flag else BLUE for flag in ranked["small"]]
    drawn = panel.barh(ranked.index.astype(str), ranked["rate"], color=shades)
    notes = [f"{rate:.1%}  (n = {count:,}{', too small' if flag else ''})"
             for rate, count, flag in zip(ranked["rate"], ranked["n"], ranked["small"])]
    panel.bar_label(drawn, labels=notes, padding=4, fontsize=9)
    panel.axvline(baseline, color=DARK, linestyle="--", linewidth=1)
    panel.set_xlim(0, 1.3)
    panel.set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    panel.xaxis.set_major_formatter(PERCENT_AXIS)
    panel.set_xlabel("Cancellation rate (% of bookings)")
    panel.set_title(heading)


generator = np.random.default_rng(MAIN_SEED)   # one seeded generator for every random step
started_at = time.perf_counter()


# %% 1. Data check and data-quality decisions
run_data_check()
raw = read_hotel_data()

decisions = []


def record_decision(item, rows, decision, reason):
    decisions.append({"item": item, "rows": int(rows), "decision": decision, "reason": reason})


record_decision("agent: text NULL", raw["agent"].isna().sum(), "Keep, read as 'no agent'",
                "NULL means not applicable; agent is not used as a split")
record_decision("company: text NULL", raw["company"].isna().sum(), "Keep, read as 'no company'",
                "NULL means not applicable; company is not used")
record_decision("country: text NULL", raw["country"].isna().sum(), "Keep, country unknown", "country is not used")
record_decision("children: text NA", raw["children"].isna().sum(), "Keep row, value left missing",
                "children is not used in any rate")
record_decision("Exact duplicate rows", raw.duplicated().sum(), "Keep, rate shown both ways",
                "no booking ID; copies are mostly Groups and Offline TA/TO bookings of identical rooms")
suspect_price = (raw["adr"] < 0) | (raw["adr"] > 1000)
record_decision("adr below 0 or above 1,000", suspect_price.sum(), "Keep row, adr shown with and without",
                "one negative rate and one rate of 5,400 look like entry errors; adr is not used as a split")
record_decision("Leakage columns", len(OUTCOME_COLUMNS), "Exclude columns", "they record the outcome or happen after it")
record_decision("market_segment Undefined", (raw["market_segment"] == "Undefined").sum(), "Keep, flagged",
                f"fewer than {SMALL_GROUP_LIMIT} bookings: not interpreted and left out of the chi-square test")

repeated_row = raw.duplicated()   # on all 32 columns, before any column is dropped
clean = raw.drop(columns=list(OUTCOME_COLUMNS))
print("\nExcluded columns (they record the outcome or happen after it):")
for name, why in OUTCOME_COLUMNS.items():
    print(f"  {name}: {why}")
print("Columns left for the analysis:", clean.shape[1])

train = add_lead_band(clean[clean["arrival_date_year"] <= 2016])
train["arrival_date_month"] = pd.Categorical(train["arrival_date_month"], categories=MONTH_NAMES, ordered=True)
record_decision("Arrivals in 2017", (clean["arrival_date_year"] == 2017).sum(), "Set aside as holdout",
                "used once, in section 9, to confirm one hypothesis")

print(f"\nExploration set (arrivals 2015-2016): {len(train)} bookings")
train_distinct = train[~repeated_row.loc[train.index]]
print(f"Exploration rate with duplicates:    {train['is_canceled'].mean():.2%} (n = {len(train)})")
print(f"Exploration rate without duplicates: {train_distinct['is_canceled'].mean():.2%} (n = {len(train_distinct)})")

print("\nData-quality decisions:")
with pd.option_context("display.max_colwidth", 90):
    print(pd.DataFrame(decisions).to_string(index=False))


# %% 2. Univariate EDA: numeric variables
# Lead time
lead_days = train["lead_time"]
_, lead_high_fence = describe_numeric(lead_days, "lead_time")
very_early = lead_days > lead_high_fence
print(f"cancellation rate above the fence: {train.loc[very_early, 'is_canceled'].mean():.2%} (n = {very_early.sum()}) "
      f"| at or below: {train.loc[~very_early, 'is_canceled'].mean():.2%} (n = {(~very_early).sum()})")
print(f"median lead time without the above-fence bookings: {lead_days[~very_early].median()}")
print("Decision: keep all lead times. Bookings up to two years ahead are plausible for groups and tour operators,\n"
      "and they are part of the question. Median and IQR are reported because the variable is right-skewed.\n")
plot_distribution(lead_days, "Lead time", "days", "fig3_lead_time_hist_box.png",
                  f"Lead time is right-skewed: median {lead_days.median():g} days, "
                  f"mean {lead_days.mean():.1f} days (n = {len(lead_days):,})")

# Average daily rate
price = train["adr"]
describe_numeric(price, "adr, all rows")
extreme_price = (price < 0) | (price > 1000)
usual_price = price[~extreme_price]
print("rows with adr below 0 or above 1,000:", price[extreme_price].tolist())
describe_numeric(usual_price, "adr without those rows")
print("adr equal to 0:", (price == 0).sum())
print(f"Decision: show both. Without {extreme_price.sum()} suspect row(s) the median ({usual_price.median():g}) "
      f"and IQR stay the same,\n"
      f"but the skew drops from {price.skew():.2f} to {usual_price.skew():.2f}: one entry drives the skew. "
      f"The rows stay in the data\n"
      "because adr is not used to split cancellation rates.\n")
plot_distribution(usual_price, "Average daily rate", "per night, currency as recorded", "fig8_adr_hist_box.png",
                  f"Average daily rate is right-skewed (median {usual_price.median():g}); zoomed view: "
                  f"{extreme_price.sum()} value above 1,000 not drawn (n = {len(usual_price):,})")


# %% 3. Univariate EDA: categorical variables
CATEGORY_COLUMNS = ["hotel", "deposit_type", "market_segment", "customer_type"]
for name in CATEGORY_COLUMNS:
    sizes = train[name].value_counts()
    print(pd.DataFrame({"bookings": sizes, "share": (sizes / len(train)).round(3)}).to_string(), "\n")

figure, panels = plt.subplots(2, 2, figsize=(13, 8))
for panel, name in zip(panels.flat, CATEGORY_COLUMNS):
    sizes = train[name].value_counts()
    sns.countplot(data=train, y=name, order=sizes.index, color=BLUE, ax=panel)
    panel.bar_label(panel.containers[0], fmt="{:,.0f}", padding=3)
    panel.set_xlim(0, sizes.max() * 1.2)
    panel.set_xlabel("Number of bookings")
    panel.set_ylabel("")
    panel.set_title(name)
figure.suptitle(f"Most bookings are City Hotel, No Deposit, Online TA and Transient (n = {len(train):,}, 2015-2016)",
                fontsize=13)
figure.tight_layout()
export_figure(figure, "fig7_booking_counts_by_category.png")


# %% 4. Bivariate EDA: cancellation rate by group
base_rate = train["is_canceled"].mean()
summaries = {}
for name in ["hotel", "lead_band", "deposit_type", "market_segment", "customer_type"]:
    summaries[name] = group_cancellations(train, name)
    print(f"Cancellation rate by {name} (rate in %):")
    print_rates(summaries[name])
    assert summaries[name]["n"].sum() == len(train)

print("Lead-time band inside each hotel (rate in %):")
print_rates(group_cancellations(train, ["hotel", "lead_band"]))

# Market segment
by_segment = summaries["market_segment"]
leading_segment = by_segment[~by_segment["small"]]["rate"].idxmax()
figure, panel = plt.subplots(figsize=(10, 5))
draw_ranked_rates(panel, by_segment,
                  f"{leading_segment} bookings cancel most often "
                  f"({by_segment.loc[leading_segment, 'rate']:.1%}); dashed line = overall {base_rate:.1%}",
                  base_rate)
panel.set_ylabel("Market segment")
figure.text(0.01, -0.03, f"Grey: fewer than {SMALL_GROUP_LIMIT} bookings, not interpreted. Arrivals 2015-2016.",
            fontsize=9)
export_figure(figure, "fig1_cancel_rate_by_market_segment.png")

# Hotel, deposit type and customer type
figure, panels = plt.subplots(1, 3, figsize=(17, 4.2))
for panel, name in zip(panels, ["hotel", "deposit_type", "customer_type"]):
    draw_ranked_rates(panel, summaries[name], f"by {name}", base_rate)
    panel.set_ylabel("")
figure.suptitle(f"Cancellation rate by hotel, deposit type and customer type (n = {len(train):,}, 2015-2016; "
                f"dashed line = overall {base_rate:.1%})", fontsize=13)
figure.tight_layout()
export_figure(figure, "fig6_cancel_rate_by_hotel_deposit_customer.png")

# Lead-time band
by_band = summaries["lead_band"]
figure, panel = plt.subplots(figsize=(10, 5))
columns = panel.bar(by_band.index.astype(str), by_band["rate"], color=BLUE)
panel.bar_label(columns, labels=[f"{rate:.1%}\nn = {count:,}" for rate, count in zip(by_band["rate"], by_band["n"])],
                padding=3, fontsize=9)
panel.set_ylim(0, 1)
panel.yaxis.set_major_formatter(PERCENT_AXIS)
panel.set_xlabel("Lead time band (days between booking and arrival)")
panel.set_ylabel("Cancellation rate (% of bookings)")
panel.set_title(f"The cancellation rate rises from {by_band['rate'].iloc[0]:.1%} (0-7 days) to "
                f"{by_band['rate'].iloc[-1]:.1%} (366+ days) | arrivals 2015-2016")
export_figure(figure, "fig5_cancel_rate_by_lead_time_band.png")

# Arrival month
by_month = group_cancellations(train, ["hotel", "arrival_date_month"]).reset_index()
print("Cancellation rate by arrival month and hotel (rate in %):")
print_rates(by_month.set_index(["hotel", "arrival_date_month"]))
figure, panel = plt.subplots(figsize=(11, 5))
for hotel_name, rows in by_month.groupby("hotel"):
    panel.plot(rows["arrival_date_month"].astype(str).str[:3], rows["rate"], marker="o", linewidth=2,
               color=BY_HOTEL[hotel_name], label=f"{hotel_name} (n = {rows['n'].sum():,})")
panel.set_ylim(0, 0.6)
panel.yaxis.set_major_formatter(PERCENT_AXIS)
panel.set_xlabel("Arrival month (calendar order)")
panel.set_ylabel("Cancellation rate (% of bookings)")
panel.set_title("City Hotel cancels more than Resort Hotel in every arrival month\n"
                "arrivals Jul 2015 - Dec 2016: January-June from 2016 only")
panel.legend(frameon=False)
export_figure(figure, "fig2_cancel_rate_by_arrival_month.png")

city_by_month = by_month[by_month["hotel"] == "City Hotel"].set_index("arrival_date_month")["rate"]
resort_by_month = by_month[by_month["hotel"] == "Resort Hotel"].set_index("arrival_date_month")["rate"]
print("City above Resort in every month:", bool((city_by_month > resort_by_month).all()))
in_summer = train["arrival_date_month"].isin(["June", "July", "August"])
in_winter = train["arrival_date_month"].isin(["December", "January", "February"])
print(f"Summer (Jun-Aug) rate {train.loc[in_summer, 'is_canceled'].mean():.2%} (n = {in_summer.sum()}) | "
      f"winter (Dec-Feb) rate {train.loc[in_winter, 'is_canceled'].mean():.2%} (n = {in_winter.sum()})")


# %% 5. Conditional and reverse conditional probability
FOCUS_DEPOSIT = "Non Refund"
is_focus = train["deposit_type"] == FOCUS_DEPOSIT
is_cancelled = train["is_canceled"] == 1
rate_within_focus = is_cancelled[is_focus].mean()
focus_within_cancelled = is_focus[is_cancelled].mean()
print(f"P(cancel | {FOCUS_DEPOSIT}) = {rate_within_focus:.2%} "
      f"({is_cancelled[is_focus].sum()} of {is_focus.sum()} bookings)")
print(f"P({FOCUS_DEPOSIT} | cancel) = {focus_within_cancelled:.2%} "
      f"({is_focus[is_cancelled].sum()} of {is_cancelled.sum()} cancellations)")
print(f"They differ because {FOCUS_DEPOSIT} bookings are only {is_focus.mean():.1%} of all bookings: almost all of them "
      "cancel, but most cancellations still come from the much larger No Deposit group.")


# %% 6. Confounder check: lead time inside each deposit type
by_deposit_band = group_cancellations(train, ["deposit_type", "lead_band"])
print("Cancellation rate by lead-time band inside each deposit type (rate in %):")
print_rates(by_deposit_band)
print("Share of Non Refund bookings in each lead-time band:")
focus_share = train.groupby("lead_band", observed=True)["deposit_type"].apply(lambda s: (s == FOCUS_DEPOSIT).mean())
print((focus_share * 100).round(1).to_string(), "\n")

no_deposit_rates = by_deposit_band.loc["No Deposit", "rate"]
overall_gap = by_band.loc["181-365", "rate"] - by_band.loc["0-7", "rate"]
inside_gap = no_deposit_rates.loc["181-365"] - no_deposit_rates.loc["0-7"]
print(f"Gap 181-365 vs 0-7 days, all bookings: {overall_gap * 100:.1f} pp | inside No Deposit: {inside_gap * 100:.1f} pp")
print(f"366+ days: all bookings {by_band.loc['366+', 'rate']:.1%} | inside No Deposit {no_deposit_rates.loc['366+']:.1%}")
gap_word = "stays" if inside_gap >= 0.8 * overall_gap else ("shrinks" if inside_gap > 0.05 else "disappears")
print(f"Result: the lead-time association {gap_word} inside No Deposit; deposit type is a likely confounder\n")

figure, panel = plt.subplots(figsize=(11, 5.5))
panel.plot(BAND_NAMES, by_band["rate"], color=DARK, linestyle="--", marker="o",
           label=f"All bookings (n = {len(train):,})")
for deposit, shade in BY_DEPOSIT.items():
    rows = by_deposit_band.loc[deposit].reindex(BAND_NAMES)
    big_enough = rows["n"] >= SMALL_GROUP_LIMIT
    remark = "" if big_enough.any() else f", every cell under {SMALL_GROUP_LIMIT}: not drawn"
    panel.plot(np.array(BAND_NAMES)[big_enough], rows.loc[big_enough, "rate"], color=shade, marker="o", linewidth=2,
               label=f"{deposit} (n = {int(rows['n'].sum()):,}{remark})")
panel.set_ylim(0, 1.05)
panel.yaxis.set_major_formatter(PERCENT_AXIS)
panel.set_xlabel("Lead time band (days between booking and arrival)")
panel.set_ylabel("Cancellation rate (% of bookings)")
panel.set_title(f"Inside No Deposit bookings the lead-time gap {gap_word}: {overall_gap * 100:.1f} pp becomes "
                f"{inside_gap * 100:.1f} pp (181-365 vs 0-7 days)\n"
                f"exploratory | cells under {SMALL_GROUP_LIMIT} bookings not drawn")
panel.legend(frameon=False, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=2)
export_figure(figure, "fig4_lead_time_by_deposit_type.png")

# Travel agents: online against offline
agent_bookings = train[train["market_segment"].isin(["Online TA", "Offline TA/TO"])]
by_agent_deposit = group_cancellations(agent_bookings, ["deposit_type", "market_segment"])
print("Online TA vs Offline TA/TO, overall and inside each deposit type (rate in %):")
print_rates(group_cancellations(agent_bookings, "market_segment"))
print_rates(by_agent_deposit)
online_share, offline_share = (
    (agent_bookings.loc[agent_bookings["market_segment"] == segment, "deposit_type"] == FOCUS_DEPOSIT).mean()
    for segment in ("Online TA", "Offline TA/TO")
)
print("Non Refund share: Online TA", f"{online_share:.2%}", "| Offline TA/TO", f"{offline_share:.2%}")

print("\nSensitivity, lead-time bands without duplicate rows (rate in %):")
print_rates(group_cancellations(train_distinct, "lead_band"))


# %% 7. Uncertainty: confidence intervals and bootstrap
print("95% confidence intervals for the cancellation rate (Wald, checked with Wilson and exact):")
for title, rows in [("Overall", train), ("City Hotel", train[train["hotel"] == "City Hotel"]),
                    ("Resort Hotel", train[train["hotel"] == "Resort Hotel"])]:
    events, total = int(rows["is_canceled"].sum()), len(rows)
    share, low, high = wald_interval(events, total)
    binomial = stats.binomtest(events, total)
    wilson = binomial.proportion_ci(confidence_level=0.95, method="wilson")
    exact = binomial.proportion_ci(confidence_level=0.95, method="exact")
    print(f"  {title}: {share:.2%} (n = {total}) Wald [{low:.2%}, {high:.2%}] | "
          f"Wilson [{wilson.low:.2%}, {wilson.high:.2%}] | exact [{exact.low:.2%}, {exact.high:.2%}]")

OUTCOME_GROUPS = [("cancelled", 1), ("not cancelled", 0)]
lead_by_outcome = {title: train.loc[train["is_canceled"] == flag, "lead_time"].to_numpy()
                   for title, flag in OUTCOME_GROUPS}

resampled = {}
print(f"\nMedian lead time, percentile bootstrap ({BOOTSTRAP_ROUNDS} resamples, seed {MAIN_SEED}) "
      f"and order-statistic check:")
for title, sample in lead_by_outcome.items():
    resampled[title] = resample_medians(sample, generator)
    low, high = np.percentile(resampled[title], [2.5, 97.5])
    rank_low, rank_high = rank_interval(sample)
    print(f"  {title}: median {np.median(sample):g} days (n = {len(sample)}) | bootstrap 95% CI [{low:g}, {high:g}] "
          f"| order-statistic CI [{rank_low:g}, {rank_high:g}]")
median_gap = resampled["cancelled"] - resampled["not cancelled"]
print(f"  difference in medians: bootstrap 95% CI [{np.percentile(median_gap, 2.5):g}, "
      f"{np.percentile(median_gap, 97.5):g}] days")

figure, panels = plt.subplots(1, 2, figsize=(13, 4.3))
for panel, title, shade in zip(panels, ["cancelled", "not cancelled"], [ORANGE, BLUE]):
    medians = resampled[title]
    low, high = np.percentile(medians, [2.5, 97.5])
    panel.hist(medians, bins=np.arange(medians.min() - 0.5, medians.max() + 1.5), color=shade)
    for bound in (low, high):
        panel.axvline(bound, color=DARK, linestyle="--")
    panel.set_title(f"{title.capitalize()}: 95% CI {low:g} to {high:g} days (n = {len(lead_by_outcome[title]):,})")
    panel.set_xlabel("Bootstrap median lead time (days)")
    panel.set_ylabel(f"Resamples (of {BOOTSTRAP_ROUNDS})")
figure.suptitle(f"Cancelled bookings were made much further ahead: median "
                f"{np.median(lead_by_outcome['cancelled']):g} vs {np.median(lead_by_outcome['not cancelled']):g} days "
                f"(seed {MAIN_SEED}) | exploratory", fontsize=13)
figure.tight_layout()
export_figure(figure, "fig9_bootstrap_median_lead_time.png")


# %% 8. Hypothesis tests
# Test 1: two agent segments
print("TEST 1: Online TA vs Offline TA/TO (written before running)")
print("  H0: the two segments have the same cancellation rate")
print("  H1: the rates differ")
print(f"  two-sided, alpha = {SIGNIFICANCE}")
online_flags = train.loc[train["market_segment"] == "Online TA", "is_canceled"].to_numpy()
offline_flags = train.loc[train["market_segment"] == "Offline TA/TO", "is_canceled"].to_numpy()
online_events, online_total = online_flags.sum(), len(online_flags)
offline_events, offline_total = offline_flags.sum(), len(offline_flags)
z_agents, p_agents = z_test(online_events, online_total, offline_events, offline_total)
agent_gap, agent_low, agent_high = gap_interval(online_events, online_total, offline_events, offline_total)
chi_square_pair, p_pair, _, _ = stats.chi2_contingency(
    [[online_events, online_total - online_events], [offline_events, offline_total - offline_events]],
    correction=False)
print(f"  Online TA {online_events / online_total:.2%} (n = {online_total}) vs "
      f"Offline TA/TO {offline_events / offline_total:.2%} (n = {offline_total})")
print(f"  z = {z_agents:.3f}, p = {p_agents:.4f} | difference {agent_gap * 100:.2f} pp, "
      f"95% CI [{agent_low * 100:.2f}, {agent_high * 100:.2f}] pp")
print(f"  2x2 chi-square (correction=False) = {chi_square_pair:.3f}, p = {p_pair:.4f} | "
      f"z squared = {z_agents ** 2:.3f}")
assert np.isclose(chi_square_pair, z_agents ** 2) and np.isclose(p_pair, p_agents)

p_shuffled = shuffle_p_value(online_flags, offline_flags, generator)
print(f"  permutation test ({SHUFFLE_ROUNDS} shuffles, seed {MAIN_SEED}): p = {p_shuffled:.4f} "
      f"vs SciPy/z-test p = {p_agents:.4f}")
print(f"  decision at alpha {SIGNIFICANCE}: {'reject H0' if p_agents < SIGNIFICANCE else 'do not reject H0'}")

nd_web = by_agent_deposit.loc[("No Deposit", "Online TA")]
nd_shop = by_agent_deposit.loc[("No Deposit", "Offline TA/TO")]
nd_gap, nd_low, nd_high = gap_interval(nd_web["cancelled"], nd_web["n"], nd_shop["cancelled"], nd_shop["n"])
print(f"  inside No Deposit: Online TA {nd_web['rate']:.2%} (n = {nd_web['n']}) vs Offline TA/TO "
      f"{nd_shop['rate']:.2%} (n = {nd_shop['n']}) = {nd_gap * 100:.2f} pp, "
      f"95% CI [{nd_low * 100:.2f}, {nd_high * 100:.2f}] pp")

figure, panel = plt.subplots(figsize=(10, 4.5))
comparisons = [
    ("All deposit types", online_events / online_total, online_total, offline_events / offline_total, offline_total),
    ("No Deposit only", nd_web["rate"], nd_web["n"], nd_shop["rate"], nd_shop["n"]),
]
positions = np.arange(len(comparisons))
for shift, (segment, slot, shade) in zip([-0.2, 0.2], [("Online TA", 1, BLUE), ("Offline TA/TO", 3, ORANGE)]):
    drawn = panel.barh(positions + shift, [row[slot] for row in comparisons], height=0.38, color=shade, label=segment)
    panel.bar_label(drawn, labels=[f"{row[slot]:.1%}  (n = {row[slot + 1]:,})" for row in comparisons],
                    padding=4, fontsize=9)
panel.set_yticks(positions, [row[0] for row in comparisons])
panel.invert_yaxis()
panel.set_xlim(0, 0.55)
panel.xaxis.set_major_formatter(PERCENT_AXIS)
panel.set_xlabel("Cancellation rate (% of bookings)")
panel.set_title(f"Online and offline agent bookings cancel alike overall ({agent_gap * 100:+.2f} pp, "
                f"p = {p_agents:.3f}),\n"
                f"but differ by {nd_gap * 100:.1f} pp inside No Deposit bookings | exploratory")
panel.legend(frameon=False, loc="lower right")
export_figure(figure, "fig11_online_vs_offline_by_deposit.png")

# Test 2: all market segments
print("\nTEST 2: market_segment and is_canceled (written before running)")
print("  H0: cancellation is independent of market segment")
print("  H1: the cancellation rate depends on market segment")
print(f"  chi-square test of independence on counts, alpha = {SIGNIFICANCE}; "
      f"segments under {SMALL_GROUP_LIMIT} bookings left out")
usable = by_segment[~by_segment["small"]].index
contingency = pd.crosstab(train.loc[train["market_segment"].isin(usable), "market_segment"], train["is_canceled"])
chi_square, p_segments, freedom, expected_counts = stats.chi2_contingency(contingency)
cramers_v = np.sqrt(chi_square / (contingency.to_numpy().sum() * (min(contingency.shape) - 1)))
print(contingency.to_string())
p_label = "< 1e-300 (SciPy returns 0.0)" if p_segments == 0 else f"= {p_segments:.3g}"
print(f"  chi-square = {chi_square:.1f}, dof = {freedom}, p {p_label}, Cramer's V = {cramers_v:.3f}")
print(f"  smallest expected count = {expected_counts.min():.1f} "
      f"(all at least 5: {bool((expected_counts >= 5).all())})")
top = by_segment.loc[by_segment.loc[usable, "rate"].idxmax()]
bottom = by_segment.loc[by_segment.loc[usable, "rate"].idxmin()]
spread_gap, spread_low, spread_high = gap_interval(top["cancelled"], top["n"], bottom["cancelled"], bottom["n"])
top_name = by_segment.loc[usable, "rate"].idxmax()
bottom_name = by_segment.loc[usable, "rate"].idxmin()
print(f"  effect size: {top_name} {by_segment.loc[top_name, 'rate']:.2%} (n = {by_segment.loc[top_name, 'n']}) vs "
      f"{bottom_name} {by_segment.loc[bottom_name, 'rate']:.2%} (n = {by_segment.loc[bottom_name, 'n']}) = "
      f"{spread_gap * 100:.1f} pp, 95% CI [{spread_low * 100:.1f}, {spread_high * 100:.1f}] pp")
print(f"  decision at alpha {SIGNIFICANCE}: {'reject H0' if p_segments < SIGNIFICANCE else 'do not reject H0'}")

strict_level = SIGNIFICANCE / 3
unchanged = all((p < SIGNIFICANCE) == (p < strict_level) for p in (p_agents, p_segments))
print(f"\nThree planned tests: with Bonferroni alpha {strict_level:.4f} the decisions are "
      f"{'the same' if unchanged else 'different'}")


# %% 9. Holdout confirmation on 2017 arrivals
# The rule below was written from the 2015-2016 results, before 2017 was tested.
HOLDOUT_PLAN = {
    "hypothesis": "Among No Deposit bookings arriving January to August, bookings made more than 90 days ahead "
                  "cancel at a higher rate than bookings made 0-30 days ahead",
    "H0": "rate(more than 90 days) - rate(0-30 days) <= 0",
    "H1": "rate(more than 90 days) - rate(0-30 days) > 0",
    "test": "one-sided two-proportion z-test",
    "alpha": 0.05,
    "min_effect_pp": 5,
}
print("HOLDOUT HYPOTHESIS (written before 2017 is used)")
for field, text in HOLDOUT_PLAN.items():
    print(f"  {field}: {text}")
print(f"  label VALIDATED only if p < {HOLDOUT_PLAN['alpha']} and the difference is at least "
      f"{HOLDOUT_PLAN['min_effect_pp']} pp")

FIRST_EIGHT_MONTHS = MONTH_NAMES[:8]


def split_by_lead(frame):
    """Outcomes of early and late No Deposit bookings, January to August."""
    chosen = frame[(frame["deposit_type"] == "No Deposit") & frame["arrival_date_month"].isin(FIRST_EIGHT_MONTHS)]
    return chosen.loc[chosen["lead_time"] > 90, "is_canceled"], chosen.loc[chosen["lead_time"] <= 30, "is_canceled"]


early_2016, late_2016 = split_by_lead(train[train["arrival_date_year"] == 2016])
gap_2016, _, _ = gap_interval(early_2016.sum(), len(early_2016), late_2016.sum(), len(late_2016))
print(f"\nExploration, same months of 2016: more than 90 days {early_2016.mean():.2%} (n = {len(early_2016)}) | "
      f"0-30 days {late_2016.mean():.2%} (n = {len(late_2016)}) | difference {gap_2016 * 100:.2f} pp")

test_set = clean[clean["arrival_date_year"] == 2017]
print(f"\nHoldout: {len(test_set)} bookings arriving in 2017, "
      f"months: {test_set['arrival_date_month'].unique().tolist()}")
early_2017, late_2017 = split_by_lead(test_set)
z_holdout, p_holdout = z_test(early_2017.sum(), len(early_2017), late_2017.sum(), len(late_2017),
                              alternative="greater")
gap_2017, low_2017, high_2017 = gap_interval(early_2017.sum(), len(early_2017), late_2017.sum(), len(late_2017))
print(f"2017: more than 90 days {early_2017.mean():.2%} (n = {len(early_2017)}) | "
      f"0-30 days {late_2017.mean():.2%} (n = {len(late_2017)})")
print(f"z = {z_holdout:.2f}, one-sided p = {p_holdout:.3g} | difference {gap_2017 * 100:.2f} pp, "
      f"95% CI [{low_2017 * 100:.2f}, {high_2017 * 100:.2f}] pp")
passed = p_holdout < HOLDOUT_PLAN["alpha"] and gap_2017 * 100 >= HOLDOUT_PLAN["min_effect_pp"]
holdout_verdict = "VALIDATED" if passed else "EXPLORATORY"
print("Label:", holdout_verdict)

figure, panel = plt.subplots(figsize=(9, 5))
slots = np.arange(2)
for shift, (title, early, late, shade) in zip([-0.2, 0.2], [
        ("2016 (exploration)", early_2016, late_2016, PALE_BLUE),
        ("2017 (holdout)", early_2017, late_2017, BLUE)]):
    columns = panel.bar(slots + shift, [late.mean(), early.mean()], width=0.38, color=shade, label=title)
    panel.bar_label(columns, labels=[f"{late.mean():.1%}\nn = {len(late):,}",
                                     f"{early.mean():.1%}\nn = {len(early):,}"], padding=3, fontsize=9)
panel.set_xticks(slots, ["Booked 0-30 days ahead", "Booked more than 90 days ahead"])
panel.set_ylim(0, 0.5)
panel.yaxis.set_major_formatter(PERCENT_AXIS)
panel.set_ylabel("Cancellation rate (% of bookings)")
panel.set_xlabel("No Deposit bookings arriving January-August")
panel.set_title(f"The lead-time gap holds on 2017 arrivals: +{gap_2017 * 100:.1f} pp "
                f"(2016: +{gap_2016 * 100:.1f} pp) | {holdout_verdict}"
                if gap_2017 > 0 else f"The lead-time gap does not hold on 2017 arrivals | {holdout_verdict}")
panel.legend(frameon=False)
export_figure(figure, "fig10_holdout_2016_vs_2017.png")


# %% 10. Seed check: one other seed for the bootstrap and the permutation
second_generator = np.random.default_rng(CHECK_SEED)
print(f"Seed check with seed {CHECK_SEED}:")
for title, sample in lead_by_outcome.items():
    low, high = np.percentile(resample_medians(sample, second_generator), [2.5, 97.5])
    print(f"  bootstrap median lead time, {title}: 95% CI [{low:g}, {high:g}]")
p_shuffled_again = shuffle_p_value(online_flags, offline_flags, second_generator)
print(f"  permutation p = {p_shuffled_again:.4f} (seed {MAIN_SEED}: {p_shuffled:.4f})")
print("  conclusions unchanged:", (p_shuffled_again < SIGNIFICANCE) == (p_shuffled < SIGNIFICANCE))


# %% 11. AI-assisted hypotheses: prompt from the schema and describe() only
raw_train = raw[raw["arrival_date_year"] <= 2016]
column_list = "\n".join(f"{name}: {kind}" for name, kind in raw_train.dtypes.astype(str).items())
number_stats = raw_train.describe().T.round(2).to_string()
text_stats = raw_train.select_dtypes(exclude="number").describe().T.to_string()
ai_prompt = (
    "I am exploring a public dataset of hotel bookings (two hotels in Portugal, arrivals July 2015 to December 2016). "
    "One row is one booking. The outcome is is_canceled (1 = cancelled or no-show, 0 = not cancelled). "
    "Use only the columns listed below; do not assume any other column exists.\n\n"
    f"Columns and types:\n{column_list}\n\n"
    f"Summary of numeric columns (describe()):\n{number_stats}\n\n"
    f"Summary of text columns (describe()):\n{text_stats}\n\n"
    "Suggest 5 hypotheses about which kinds of bookings cancel more often. For each one give the exact column "
    "names it needs and one chart that would check it."
)
print("AI PROMPT (schema and summary statistics only, no rows):")
print(ai_prompt)

# Check 1: do the columns exist, and are they allowed?
print("\nThe reply is saved in ai_log.md. Checking each suggestion against the 2015-2016 data:")
SUGGESTION_COLUMNS = {
    "S1": ["lead_time"],
    "S2": ["deposit_type"],
    "S3": ["previous_cancellations", "is_repeated_guest"],
    "S4": ["total_of_special_requests", "required_car_parking_spaces"],
    "S5": ["hotel", "market_segment"],
}
column_checks = {}
for code, wanted in SUGGESTION_COLUMNS.items():
    absent = [name for name in wanted if name not in raw.columns]
    leaked = [name for name in wanted if name in OUTCOME_COLUMNS]
    column_checks[code] = ("pass" if not absent and not leaked else
                           f"fail: {', '.join(absent + leaked)} {'missing' if absent else 'excluded as leakage'}")
    print(f"  {code} check 1: {column_checks[code]}")

# Check 2: numbers behind S3, S4 and S5
by_deposit = summaries["deposit_type"]
has_history = train["previous_cancellations"] > 0
history = train.groupby(has_history)["is_canceled"].agg(["count", "mean"])
history_nd = train[train["deposit_type"] == "No Deposit"].groupby(has_history)["is_canceled"].agg(["count", "mean"])
returning = train.groupby("is_repeated_guest")["is_canceled"].agg(["count", "mean"])
history_focus_share = (train.loc[has_history, "deposit_type"] == FOCUS_DEPOSIT).mean()
print(f"  S3: previous cancellations > 0 {history.loc[True, 'mean']:.2%} (n = {history.loc[True, 'count']}) vs none "
      f"{history.loc[False, 'mean']:.2%} (n = {history.loc[False, 'count']}); "
      f"share Non Refund {history_focus_share:.1%}; "
      f"inside No Deposit {history_nd.loc[True, 'mean']:.2%} (n = {history_nd.loc[True, 'count']}) vs "
      f"{history_nd.loc[False, 'mean']:.2%} (n = {history_nd.loc[False, 'count']})")
print(f"  S3: repeated guests {returning.loc[1, 'mean']:.2%} (n = {returning.loc[1, 'count']}) vs first-time "
      f"{returning.loc[0, 'mean']:.2%} (n = {returning.loc[0, 'count']})")

has_parking = raw_train["required_car_parking_spaces"] > 0
print(f"  S4: bookings with a parking space {has_parking.sum()}, "
      f"cancelled {raw_train.loc[has_parking, 'is_canceled'].sum()}")

by_hotel = summaries["hotel"]
print("  S5: Online TA vs Direct inside each hotel (rate in %):")
print_rates(group_cancellations(train[train["market_segment"].isin(["Online TA", "Direct"])],
                                ["hotel", "market_segment"]))

findings = pd.DataFrame([
    {
        "id": "S1",
        "ai_claim": "Bookings made further in advance cancel more often",
        "check_columns": column_checks["S1"],
        "check_numbers": "pass: the rate rises in every band up to 366+ days; all bands have 100+ bookings",
        "check_wording": "pass: states an association only",
        "evidence": f"0-7 days {by_band.loc['0-7', 'rate']:.2%} (n = {by_band.loc['0-7', 'n']}) to 366+ days "
                    f"{by_band.loc['366+', 'rate']:.2%} (n = {by_band.loc['366+', 'n']}); "
                    f"inside No Deposit the 181-365 vs 0-7 gap "
                    f"shrinks from {overall_gap * 100:.1f} to {inside_gap * 100:.1f} pp; "
                    f"2017 holdout: +{gap_2017 * 100:.2f} pp (n = {len(early_2017) + len(late_2017)}), "
                    f"{holdout_verdict}",
        "verdict": "supported",
    },
    {
        "id": "S2",
        "ai_claim": "Bookings without a deposit cancel more often than bookings with a deposit",
        "check_columns": column_checks["S2"],
        "check_numbers": "fail: Non Refund bookings cancel far more often, not less; "
                         "only the small Refundable group is lower",
        "check_wording": "fail: the reason given (a deposit commits the guest) is not checked by the data",
        "evidence": f"No Deposit {by_deposit.loc['No Deposit', 'rate']:.2%} "
                    f"(n = {by_deposit.loc['No Deposit', 'n']}), "
                    f"Non Refund {by_deposit.loc['Non Refund', 'rate']:.2%} "
                    f"(n = {by_deposit.loc['Non Refund', 'n']}), "
                    f"Refundable {by_deposit.loc['Refundable', 'rate']:.2%} "
                    f"(n = {by_deposit.loc['Refundable', 'n']})",
        "verdict": "rejected",
    },
    {
        "id": "S3",
        "ai_claim": "Guests with previous cancellations cancel again more often; repeat guests cancel less often",
        "check_columns": column_checks["S3"],
        "check_numbers": "pass with a caveat: both gaps are large, "
                         "but most bookings with previous cancellations are Non Refund",
        "check_wording": "reworded: 'guests' to 'bookings' because there is no guest ID to follow a person",
        "evidence": f"previous cancellations > 0: {history.loc[True, 'mean']:.2%} "
                    f"(n = {history.loc[True, 'count']}) vs none "
                    f"{history.loc[False, 'mean']:.2%} (n = {history.loc[False, 'count']}); "
                    f"{history_focus_share:.1%} of them are Non Refund; "
                    f"inside No Deposit {history_nd.loc[True, 'mean']:.2%} "
                    f"(n = {history_nd.loc[True, 'count']}) vs {history_nd.loc[False, 'mean']:.2%} "
                    f"(n = {history_nd.loc[False, 'count']}); "
                    f"repeated guests {returning.loc[1, 'mean']:.2%} (n = {returning.loc[1, 'count']}) vs "
                    f"{returning.loc[0, 'mean']:.2%} (n = {returning.loc[0, 'count']})",
        "verdict": "exploratory",
    },
    {
        "id": "S4",
        "ai_claim": "Guests who make special requests or need parking cancel less often, because they are committed",
        "check_columns": column_checks["S4"],
        "check_numbers": "not tested: the columns are recorded up to arrival, so they partly record the outcome",
        "check_wording": "fail: 'because they are committed' is a causal reason the data cannot show",
        "evidence": f"{has_parking.sum()} bookings in 2015-2016 have a parking space and "
                    f"{raw_train.loc[has_parking, 'is_canceled'].sum()} of them are cancelled (n = {len(raw_train)}), "
                    "which shows the column is filled in at arrival",
        "verdict": "rejected",
    },
    {
        "id": "S5",
        "ai_claim": "City Hotel and Online TA bookings cancel more than Resort Hotel and Direct bookings",
        "check_columns": column_checks["S5"],
        "check_numbers": "pass: both gaps hold, also inside each hotel for Online TA vs Direct",
        "check_wording": "pass: states an association only",
        "evidence": f"City {by_hotel.loc['City Hotel', 'rate']:.2%} (n = {by_hotel.loc['City Hotel', 'n']}) "
                    f"vs Resort {by_hotel.loc['Resort Hotel', 'rate']:.2%} "
                    f"(n = {by_hotel.loc['Resort Hotel', 'n']}); Online TA "
                    f"{by_segment.loc['Online TA', 'rate']:.2%} (n = {by_segment.loc['Online TA', 'n']}) vs Direct "
                    f"{by_segment.loc['Direct', 'rate']:.2%} (n = {by_segment.loc['Direct', 'n']})",
        "verdict": "supported",
    },
])
assert findings["evidence"].str.contains("n = ").all()
assert findings["verdict"].isin(["supported", "exploratory", "not supported", "rejected"]).all()
findings.to_csv(PROJECT_DIR / "findings_log.csv", index=False)
print("saved findings_log.csv | verdicts:", findings["verdict"].value_counts().to_dict())
with pd.option_context("display.max_colwidth", None):
    print(findings[["id", "evidence", "verdict"]].to_string(index=False))


# %% 12. Interactive chart
hotel_bands = group_cancellations(train, ["hotel", "lead_band"]).reset_index()
hotel_bands["rate_pct"] = (hotel_bands["rate"] * 100).round(2)
web_chart = px.bar(
    hotel_bands, x="lead_band", y="rate_pct", color="hotel", barmode="group",
    color_discrete_map=BY_HOTEL,
    hover_data={"n": ":,", "cancelled": ":,", "rate_pct": ":.2f"},
    labels={"lead_band": "Lead time band (days between booking and arrival)",
            "rate_pct": "Cancellation rate (% of bookings)", "hotel": "Hotel", "n": "Bookings (n)",
            "cancelled": "Cancelled"},
    title=f"Exploratory: cancellation rate by lead-time band and hotel, arrivals 2015-2016 (n = {len(train):,})",
)
web_chart.update_yaxes(range=[0, 100])
web_chart_path = PLOT_DIR / "cancel_rate_by_lead_band_and_hotel_exploratory.html"
web_chart.write_html(web_chart_path, div_id="cancel-rate-by-lead-band")
assert "exploratory" in web_chart_path.read_text(encoding="utf-8").lower()
print("saved", web_chart_path.relative_to(PROJECT_DIR))


# %% 13. Final checks
outcome_counts = train["is_canceled"].value_counts()
manual_rate = outcome_counts[1] / outcome_counts.sum()
print(f"Definition check: {outcome_counts[1]} / {outcome_counts.sum()} = {manual_rate:.4%}")
assert np.isclose(manual_rate, base_rate)

columns_in_use = set(train.columns) | set(test_set.columns)
assert not columns_in_use & set(OUTCOME_COLUMNS), "a leakage column is still in the analysis data"
print("Leakage check: none of the excluded columns is in the analysis data")

image_names = sorted(path.name for path in PLOT_DIR.glob("*.png"))
print(f"PNG figures: {len(image_names)} -> {image_names}")
assert len(image_names) >= 6

report_file = PROJECT_DIR / "EDA_REPORT.md"
if report_file.exists():
    links = sorted(set(re.findall(r"figures/[\w\-]+\.(?:png|html)", report_file.read_text(encoding="utf-8"))))
    broken = [link for link in links if not (PROJECT_DIR / link).exists()]
    print("Figures linked in EDA_REPORT.md:", len(links), "| missing:", broken or "none")
    assert not broken

print(f"Total run time: {time.perf_counter() - started_at:.1f} s")
