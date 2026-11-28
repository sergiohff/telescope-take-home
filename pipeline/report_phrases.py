"""Plain-word templates that turn raw signal values into partner-readable sentences."""

import math
from typing import Literal, NamedTuple

ValueFormat = Literal["share", "ratio", "percent_change", "stars", "count", "multiple", "rate"]


class Phrase(NamedTuple):
    template: str
    value_format: ValueFormat


# Signal files carry 365d changes as fractions (0.25 means +25%), per the company brief,
# whatever unit Harmonic uses; the company agent converts at the source.
SIGNAL_PHRASES: dict[str, Phrase] = {
    "P1_review_growth_rel": Phrase("Review volume grew {value} as fast as G2 overall", "ratio"),
    "P2_buyer_breadth_growth_rel": Phrase(
        "Distinct buyer companies grew {value} as fast as G2 overall", "ratio"),
    "P3_vendor_traffic_growth": Phrase(
        "Young vendors' web traffic changed a median {value} in a year", "percent_change"),
    "W_top3_share": Phrase("The top 3 vendors hold only {value} of reviews", "share"),
    "W_hhi": Phrase("Review concentration (HHI) is {value}", "rate"),
    "W_leader_rating_decay": Phrase(
        "Incumbents' average rating fell {value} year over year", "stars"),
    "W_leader_direction_no": Phrase(
        "{value} of incumbents' recent reviewers say the product is not heading "
        "in the right direction", "share"),
    "W_leader_net_switch_out": Phrase(
        "Incumbents lose net switchers equal to {value} of their reviews", "share"),
    "A_greenfield_switch_share": Phrase(
        "{value} of switchers came from spreadsheets, email or in-house tools", "share"),
    "A_switch_to_young_share": Phrase("{value} of switchers moved to a young vendor", "share"),
    "E1_young_vendor_share": Phrase(
        "{value} of matched vendors are young (founded 2017 or later, 10-1,000 people)", "share"),
    "E2_new_product_share": Phrase(
        "{value} of active products got their first review in the last 24 months", "share"),
    "E3_early_rounds_per_product": Phrase(
        "{value} pre-seed to Series B rounds per active product in 24 months", "rate"),
    "T1_young_headcount_growth": Phrase(
        "Young vendors' headcount changed a median {value} in a year", "percent_change"),
    "T2_young_eng_growth": Phrase(
        "Young vendors' engineering teams changed a median {value} in a year", "percent_change"),
    "T3_young_churn": Phrase("Young vendors' median employee churn is {value}", "share"),
    "L1_prior_exit_share": Phrase("{value} of young vendors have a leader with a prior exit",
                                  "share"),
    "L2_same_space_leader_share": Phrase(
        "{value} of young vendors have an exec who came from a competitor in this market",
        "share"),
    "B1_mid_ent_share": Phrase(
        "{value} of recent reviews come from mid-market or enterprise buyers", "share"),
    "X1_exit_rate": Phrase(
        "{value} of vendors in the parent category were acquired or went public since 2016",
        "share"),
    "X2_exit_multiple": Phrase(
        "Parent-category exits: median exit price was {value} total funding", "multiple"),
    "X3_distinct_acquirers": Phrase(
        "Parent-category exits: {value} distinct acquirers bought vendors in the parent "
        "category since 2016", "count"),
}

PILLAR_LABELS: dict[str, str] = {
    "whitespace": "Whitespace",
    "pull": "Demand pull",
    "emerging": "Emerging players",
    "exit": "Exits",
    "talent": "Talent",
    "buyer": "Buyer quality",
    "leadership": "Leadership",
}

PILLAR_RISKS: dict[str, str] = {
    "whitespace": "the market looks locked up; leaders are concentrated and keep their users",
    "pull": "demand is not growing much faster than G2 overall",
    "emerging": "few new vendors or early rounds, so the window may not be open yet",
    "exit": "low exit rate in the parent category, so the payoff path is unproven",
    "talent": "young vendors here are not hiring fast",
    "buyer": "buyers skew small, so contract values may stay low",
    "leadership": "few experienced operators are building here yet",
}


def format_value(value: float, value_format: ValueFormat) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "n/a"
    if value_format == "share":
        return f"{value * 100:.0f}%"
    if value_format == "ratio":
        return f"{value:.2f}x"
    if value_format == "percent_change":
        return f"{value * 100:+.0f}%"
    if value_format == "stars":
        return f"{value:.2f} stars"
    if value_format == "count":
        return f"{value:.0f}"
    if value_format == "multiple":
        return f"{value:.1f}x"
    return f"{value:.2f}"


def describe_signal(signal_id: str, value: float) -> str:
    phrase = SIGNAL_PHRASES.get(signal_id)
    if phrase is None:
        return f"{signal_id} = {value}"
    return phrase.template.format(value=format_value(value, phrase.value_format))


def ordinal(number: float) -> str:
    whole = int(round(number))
    if 10 <= whole % 100 <= 20:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(whole % 10, "th")
    return f"{whole}{suffix}"
