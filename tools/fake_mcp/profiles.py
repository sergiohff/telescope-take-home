"""Vendor firmographics: one profile per G2 vendor, later projected onto Harmonic and Crunchbase."""

import random
from dataclasses import dataclass, field
from datetime import date, timedelta

from tools.fake_mcp.taxonomy import HOT, LeafSpec

LAST24_START = date(2024, 10, 1)
SNAPSHOT_END = date(2026, 9, 30)
ROUND_LADDER = ("pre_seed", "seed", "series_a", "series_b", "series_c", "series_d", "series_e")
STAGE_BY_ROUND = {
    "pre_seed": "PRE_SEED", "seed": "SEED", "series_a": "SERIES_A", "series_b": "SERIES_B",
    "series_c": "SERIES_C", "series_d": "SERIES_D", "series_e": "SERIES_E",
}
ROUND_SIZE_USD = {
    "pre_seed": (300_000, 1_500_000), "seed": (1_500_000, 5_000_000),
    "series_a": (6_000_000, 18_000_000), "series_b": (15_000_000, 45_000_000),
    "series_c": (35_000_000, 90_000_000), "series_d": (60_000_000, 150_000_000),
    "series_e": (100_000_000, 250_000_000),
}
OTHER_HIGHLIGHTS = (
    "Top Company Alum", "Major Tech Company Experience", "Seasoned Executive",
    "Top University", "Seasoned Founder", "Seasoned Operator", "Major Research Institution Experience",
)
TECHNOLOGY_TYPES = (
    ("Software", 0.76), ("Artificial Intelligence", 0.11), ("Data Analytics", 0.08),
    ("Blockchain", 0.02), ("Robotics", 0.01), ("Sensors", 0.02),
)


@dataclass(frozen=True)
class FundingRound:
    announced_on: date
    investment_type: str
    raised_usd: int


@dataclass
class VendorProfile:
    vendor_id: str
    name: str
    domain: str
    kind: str  # young | mature | incumbent | tiny
    plant: str | None
    founded_on: date
    headcount: int
    headcount_growth: float
    engineering_growth: float
    traffic_growth: float
    customer_type: str
    technology_type: str | None
    stage: str
    highlights: list[str]
    leadership_prior: list[str]
    rounds: list[FundingRound]
    matched: bool
    has_crunchbase: bool
    exit_type: str | None = None
    exited_at: date | None = None
    price_disclosed: bool = False
    leaf_names: set[str] = field(default_factory=set)

    @property
    def total_funding_usd(self) -> int:
        return sum(item.raised_usd for item in self.rounds)


def _random_date(generator: random.Random, start: date, end: date) -> date:
    span = max((end - start).days, 1)
    return start + timedelta(days=generator.randrange(span))


def choose_kind(generator: random.Random, young_share: float) -> str:
    if generator.random() < young_share:
        return "young"
    return generator.choices(("mature", "tiny", "incumbent"), weights=(0.62, 0.16, 0.22))[0]


def _growth_triplet(generator: random.Random, kind: str, plant: str | None) -> tuple[float, float, float]:
    if kind == "young" and plant == HOT:
        return generator.gauss(85, 22), generator.gauss(105, 30), generator.gauss(130, 40)
    if kind == "young":
        return generator.gauss(20, 22), generator.gauss(24, 28), generator.gauss(15, 35)
    if kind == "tiny":
        return generator.gauss(25, 40), generator.gauss(25, 45), generator.gauss(20, 50)
    if kind == "mature":
        return generator.gauss(6, 12), generator.gauss(5, 14), generator.gauss(4, 25)
    return generator.gauss(2, 7), generator.gauss(3, 9), generator.gauss(1, 15)


def _founded_and_headcount(generator: random.Random, kind: str) -> tuple[date, int]:
    if kind == "young":
        founded = _random_date(generator, date(2017, 1, 1), date(2024, 6, 30))
        headcount = int(min(max(generator.lognormvariate(4.1, 0.9), 10), 1000))
    elif kind == "tiny":
        founded = _random_date(generator, date(2018, 1, 1), date(2025, 3, 1))
        headcount = generator.randint(2, 9)
    elif kind == "mature":
        founded = _random_date(generator, date(2004, 1, 1), date(2016, 12, 31))
        headcount = int(min(max(generator.lognormvariate(5.0, 0.8), 25), 950))
    else:
        founded = _random_date(generator, date(1996, 1, 1), date(2012, 12, 31))
        headcount = int(min(max(generator.lognormvariate(8.0, 0.9), 1_100), 40_000))
    return founded, headcount


def _rounds(generator: random.Random, kind: str, founded: date, plant: str | None) -> list[FundingRound]:
    if kind == "tiny":
        last_index = generator.choice((-1, 0, 0, 1))
    elif kind == "young":
        last_index = generator.choices(range(5), weights=(0.1, 0.3, 0.3, 0.22, 0.08))[0]
    elif kind == "mature":
        last_index = generator.randint(2, 5)
    else:
        last_index = generator.randint(3, 6)
    if last_index < 0:
        return []
    ladder = ROUND_LADDER[generator.choice((0, 1)) if kind != "incumbent" else 1 : last_index + 1]
    if not ladder:
        ladder = ROUND_LADDER[last_index : last_index + 1]
    start = max(founded, date(2005, 1, 1))
    end = SNAPSHOT_END
    if plant == HOT and kind == "young":
        # Planted: the hot market's young vendors closed their latest one or two rounds in last24.
        recent_count = min(len(ladder), generator.choice((1, 2, 2)))
        early = ladder[: len(ladder) - recent_count]
        dates = sorted(_random_date(generator, start, LAST24_START) for _ in early)
        dates += sorted(_random_date(generator, LAST24_START, end) for _ in range(recent_count))
    else:
        if kind == "incumbent":
            end = min(end, date(2019, 12, 31))
        dates = sorted(_random_date(generator, start, end) for _ in ladder)
    return [
        FundingRound(announced_on, investment_type, generator.randint(*ROUND_SIZE_USD[investment_type]))
        for announced_on, investment_type in zip(dates, ladder, strict=True)
    ]


def build_profile(
    generator: random.Random,
    identity: tuple[str, str, str],
    kind: str,
    spec: LeafSpec,
) -> VendorProfile:
    vendor_id, name, domain = identity
    founded, headcount = _founded_and_headcount(generator, kind)
    headcount_growth, engineering_growth, traffic_growth = _growth_triplet(generator, kind, spec.plant)
    rounds = _rounds(generator, kind, founded, spec.plant)
    roll = generator.random()
    if roll < spec.b2c_vendor_share:
        customer_type = "B2C"
    elif roll < spec.b2c_vendor_share + 0.02:
        customer_type = "B2G"
    else:
        customer_type = "B2B"
    if generator.random() < spec.hardware_vendor_share:
        technology_type: str | None = "Hardware"
    elif "services" in spec.extra and generator.random() < 0.6:
        technology_type = None
    else:
        technology_type = generator.choices(
            [item[0] for item in TECHNOLOGY_TYPES], weights=[item[1] for item in TECHNOLOGY_TYPES]
        )[0]
    prior_exit_rate = 0.45 if (spec.plant == HOT and kind == "young") else 0.15
    highlights = generator.sample(OTHER_HIGHLIGHTS, generator.randint(0, 3))
    if generator.random() < prior_exit_rate:
        highlights.insert(0, "Prior Exit")
    stage = STAGE_BY_ROUND[rounds[-1].investment_type] if rounds else generator.choice(("STEALTH", "VENTURE_UNKNOWN"))
    has_crunchbase = generator.random() < (0.92 if spec.plant else 0.6) and bool(rounds)
    profile = VendorProfile(
        vendor_id=vendor_id, name=name, domain=domain, kind=kind, plant=spec.plant,
        founded_on=founded, headcount=headcount, headcount_growth=round(headcount_growth, 2),
        engineering_growth=round(engineering_growth, 2), traffic_growth=round(traffic_growth, 2),
        customer_type=customer_type, technology_type=technology_type, stage=stage,
        highlights=highlights, leadership_prior=[], rounds=rounds,
        matched=generator.random() < spec.harmonic_match_share, has_crunchbase=has_crunchbase,
    )
    _assign_exit(generator, profile, spec)
    return profile


def _assign_exit(generator: random.Random, profile: VendorProfile, spec: LeafSpec) -> None:
    if generator.random() >= spec.exit_share:
        return
    can_ipo = profile.kind in ("mature", "incumbent")
    profile.exit_type = "IPO" if can_ipo and generator.random() < 0.3 else "ACQUISITION"
    earliest = max(profile.founded_on + timedelta(days=700), date(2014, 6, 1))
    if profile.rounds:
        earliest = max(earliest, profile.rounds[-1].announced_on + timedelta(days=90))
    if earliest >= date(2026, 9, 1):
        profile.exit_type = None
        return
    profile.exited_at = _random_date(generator, earliest, date(2026, 9, 15))
    profile.stage = "EXITED"
    profile.has_crunchbase = True
    profile.price_disclosed = profile.exit_type == "ACQUISITION" and generator.random() < spec.disclosed_price_share
    if spec.plant and spec.exit_share >= 0.3 and profile.total_funding_usd < 5_000_000:
        # Planted exit parent: disclosed deals need acquirees above the $5M funding floor.
        profile.rounds.append(FundingRound(earliest - timedelta(days=60), "series_a", 9_000_000))
        profile.rounds.sort(key=lambda item: item.announced_on)
