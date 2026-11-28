"""The signal registry from contracts/signal-output.md, as typed code.

The contract is the source of truth; this module mirrors it so scoring and validation
never re-parse markdown.
"""

from typing import Literal, NamedTuple

Pillar = Literal["pull", "whitespace", "emerging", "talent", "leadership", "buyer", "exit"]
Owner = Literal["demand", "company", "capital", "revelio"]
Direction = Literal["+", "-"]
Kind = Literal["score", "gate", "annotation"]

PILLARS: tuple[Pillar, ...] = (
    "whitespace", "pull", "emerging", "exit", "talent", "buyer", "leadership",
)
OWNERS: tuple[Owner, ...] = ("demand", "company", "capital", "revelio")


class Signal(NamedTuple):
    signal_id: str
    pillar: Pillar
    owner: Owner
    direction: Direction
    kind: Kind
    n_basis: str
    definition: str


SIGNALS: tuple[Signal, ...] = (
    Signal("P1_review_growth_rel", "pull", "demand", "+", "score", "reviews recent",
           "(R_recent / R_prior) for the market / the same ratio for all of G2"),
    Signal("P2_buyer_breadth_growth_rel", "pull", "demand", "+", "score",
           "distinct buyer companies recent",
           "Distinct reviewer companies, recent / prior, divided by the G2-wide ratio"),
    Signal("P3_vendor_traffic_growth", "pull", "company", "+", "score", "young vendors",
           "Median 365d web traffic % change of young vendors"),
    Signal("W_top3_share", "whitespace", "demand", "-", "score", "reviews last24",
           "Share of attributed last24 reviews held by the top 3 vendors"),
    Signal("W_hhi", "whitespace", "demand", "-", "annotation", "vendors",
           "Sum of squared vendor review shares, last24 (shown only)"),
    Signal("W_leader_rating_decay", "whitespace", "demand", "+", "score", "incumbent reviews",
           "Incumbents' mean stars, prior minus recent"),
    Signal("W_leader_direction_no", "whitespace", "demand", "+", "score",
           "incumbent reviews recent",
           "Share of incumbents' recent reviews answering No on going in the right direction"),
    Signal("W_leader_net_switch_out", "whitespace", "demand", "+", "score",
           "incumbent reviews last24",
           "(switch-ins naming an incumbent as previous product - incumbent reviews that "
           "switched in) / incumbent reviews"),
    Signal("A_greenfield_switch_share", "whitespace", "demand", "+", "annotation",
           "switch reviews", "Share of switch reviews whose previous solution is greenfield"),
    Signal("A_switch_to_young_share", "whitespace", "demand", "+", "annotation",
           "switch reviews", "Share of switch reviews landing on a young vendor"),
    Signal("E1_young_vendor_share", "emerging", "company", "+", "score", "matched vendors",
           "Young vendors / matched vendors"),
    Signal("E2_new_product_share", "emerging", "demand", "+", "score", "active products",
           "Products whose first review is in last24 / products active in last24"),
    Signal("E3_early_rounds_per_product", "emerging", "capital", "+", "score",
           "active products",
           "Pre-seed to Series B rounds in last24 among the market's vendors / active products"),
    Signal("T1_young_headcount_growth", "talent", "company", "+", "score", "young vendors",
           "Median 365d headcount % change of young vendors"),
    Signal("T2_young_eng_growth", "talent", "company", "+", "score", "young vendors",
           "Median 365d engineering headcount % change of young vendors"),
    Signal("T3_young_churn", "talent", "revelio", "-", "annotation", "young vendors",
           "Median Revelio churn of young vendors (top 30 markets only)"),
    Signal("L1_prior_exit_share", "leadership", "company", "+", "score", "young vendors",
           "Share of young vendors with a Prior Exit (or equivalent) leadership highlight"),
    Signal("L2_same_space_leader_share", "leadership", "capital", "+", "score",
           "young vendors",
           "Share of young vendors with a current exec who previously worked at another "
           "vendor in the same market"),
    Signal("B1_mid_ent_share", "buyer", "demand", "+", "score", "reviews recent",
           "Share of recent reviews from Mid-Market or Enterprise buyers"),
    Signal("G3_solo_share", "buyer", "demand", "-", "gate", "reviews recent",
           "Share of recent reviews with company size Myself Only"),
    Signal("G3_b2b_vendor_share", "buyer", "company", "+", "gate", "matched vendors",
           "Share of matched vendors with customer type B2B"),
    Signal("G4_software_vendor_share", "buyer", "company", "+", "gate", "matched vendors",
           "Share of matched vendors with technology type in Software, Data Analytics or AI"),
    Signal("X1_exit_rate", "exit", "capital", "+", "score", "parent vendors",
           "Parent-level vendors acquired or IPO'd in exit_window / parent vendors"),
    Signal("X2_exit_multiple", "exit", "capital", "+", "score", "disclosed prices",
           "Median price_usd / total funding, for acquirees that raised >= $5M; "
           "null if fewer than 3"),
    Signal("X3_distinct_acquirers", "exit", "capital", "+", "score", "parent acquisitions",
           "Distinct acquirers of parent-level vendors in exit_window"),
)

BY_ID: dict[str, Signal] = {signal.signal_id: signal for signal in SIGNALS}

FRAGMENTATION_SIGNAL = "W_top3_share"
COMPLACENCY_SIGNALS: tuple[str, ...] = (
    "W_leader_rating_decay", "W_leader_direction_no", "W_leader_net_switch_out",
)


def scored_signals(pillar: Pillar | None = None) -> tuple[Signal, ...]:
    """Signals of kind `score`, optionally restricted to one pillar."""
    return tuple(
        signal for signal in SIGNALS
        if signal.kind == "score" and (pillar is None or signal.pillar == pillar)
    )


def signals_owned_by(owner: str) -> tuple[Signal, ...]:
    return tuple(signal for signal in SIGNALS if signal.owner == owner)
