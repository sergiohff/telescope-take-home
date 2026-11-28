"""REVIEW_V5 generation from the product plans (dates follow each leaf's yearly growth)."""

import math
import random
from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd

from tools.fake_mcp.naming import NameFactory
from tools.fake_mcp.seed_g2 import REVIEW_START, G2World, ProductPlan
from tools.fake_mcp.taxonomy import COMPLACENT, GREENFIELD, MATURE, VENDOR_SPIKE, LeafSpec

SIZE_BANDS = (
    ("2-10 employees", 0.16), ("11-50 employees", 0.2), ("51-200 employees", 0.2),
    ("201-500 employees", 0.13), ("501-1,000 employees", 0.09), ("1,001-5,000 employees", 0.1),
    ("5,001-10,000 employees", 0.05), ("10,001+ employees", 0.07),
)
SEGMENT_BY_SIZE = {
    "Myself Only": "Small-Business", "2-10 employees": "Small-Business",
    "11-50 employees": "Small-Business", "51-200 employees": "Mid-Market",
    "201-500 employees": "Mid-Market", "501-1,000 employees": "Mid-Market",
    "1,001-5,000 employees": "Enterprise", "5,001-10,000 employees": "Enterprise",
    "10,001+ employees": "Enterprise",
}
GREENFIELD_VALUES = (
    "Excel", "Microsoft Excel", "spreadsheets", "Spreadsheets", "Google Sheets", "excel sheets",
    "In-house solution", "Homegrown tool", "Manual process", "pen and paper", "None", "Email",
)
SWITCH_REASONS = (
    "Needed better reporting", "Price was too high", "Poor customer support",
    "Product stopped improving", "Better integrations", "Outgrew spreadsheets",
    "Needed automation", "Previous tool was too complex", "Company standardized on a new stack",
)
BUYER_POOL_SIZE = 5_000
CAMPAIGN_WINDOW = (date(2026, 2, 1), date(2026, 5, 31))
DECLINE_START_YEARS = (date(2025, 6, 1) - REVIEW_START).days / 365.25


@dataclass(frozen=True)
class Buyer:
    name: str
    domain: str
    size: str


def _sample_years(generator: random.Random, start: float, end: float, growth: float) -> float:
    # Inverse CDF of a density proportional to growth ** t on [start, end].
    span = end - start
    rate = math.log(growth)
    if abs(rate) < 1e-6:
        return start + generator.random() * span
    return start + math.log1p(generator.random() * math.expm1(rate * span)) / rate


def _buyers(generator: random.Random, names: NameFactory) -> tuple[list[Buyer], list[float]]:
    bands = [band for band, _ in SIZE_BANDS]
    band_weights = [weight for _, weight in SIZE_BANDS]
    buyers = []
    for _ in range(BUYER_POOL_SIZE):
        name = names.buyer_company()
        domain = "".join(character for character in name.lower() if character.isalnum())[:22] + ".com"
        buyers.append(Buyer(name, domain, generator.choices(bands, weights=band_weights)[0]))
    weights = [1.0 / (rank + 1) ** 0.55 for rank in range(BUYER_POOL_SIZE)]
    return buyers, weights


def _half_star(generator: random.Random, mean: float) -> float:
    value = round(min(max(generator.gauss(mean, 0.55), 1.0), 5.0) * 2) / 2
    return value


def _answer(generator: random.Random, no_share: float) -> str | None:
    roll = generator.random()
    if roll < 0.1:
        return None
    if roll < 0.1 + no_share:
        return "No"
    if roll < 0.24 + no_share:
        return "Don't Know"
    return "Yes"


def _noisy_name(generator: random.Random, name: str) -> str:
    roll = generator.random()
    if roll < 0.15:
        return name.lower()
    if roll < 0.22:
        return name + "."
    if roll < 0.27:
        return name.split()[0]
    return name


class ReviewWriter:
    def __init__(self, generator: random.Random, names: NameFactory, world: G2World) -> None:
        self._generator = generator
        self._world = world
        self._buyers, self._buyer_weights = _buyers(generator, names)
        self._leaf_products: dict[str, list[ProductPlan]] = {}
        for product in world.products:
            self._leaf_products.setdefault(product.primary_leaf.name, []).append(product)
        self._columns: dict[str, list[object]] = {name: [] for name in REVIEW_COLUMNS}

    def write_all(self) -> pd.DataFrame:
        for product in self._world.products:
            spec = self._world.specs[product.primary_leaf.name]
            for _ in range(product.review_count):
                offset = _sample_years(self._generator, product.start_years, product.end_years, product.growth)
                self._add(product, spec, offset, campaign=False)
            if spec.plant == VENDOR_SPIKE and product.role == "regular" and product is self._leaf_products[product.primary_leaf.name][2]:
                span_days = (CAMPAIGN_WINDOW[1] - CAMPAIGN_WINDOW[0]).days
                for _ in range(int(spec.extra["campaign_reviews"])):
                    day = CAMPAIGN_WINDOW[0] + timedelta(days=self._generator.randrange(span_days))
                    self._add(product, spec, (day - REVIEW_START).days / 365.25, campaign=True)
        frame = pd.DataFrame(self._columns)
        frame = frame.sort_values(["SUBMITTED_DATE", "PRODUCT_ID"], kind="stable").reset_index(drop=True)
        frame["REVIEW_ID"] = range(7_100_000, 7_100_000 + len(frame))
        return frame

    def _add(self, product: ProductPlan, spec: LeafSpec, offset: float, campaign: bool) -> None:
        generator = self._generator
        submitted = REVIEW_START + timedelta(days=int(offset * 365.25))
        is_recent = submitted >= date(2025, 10, 1)
        star_mean = product.star_mean
        no_share = 0.06
        switch_rate = spec.switch_rate
        if spec.plant == COMPLACENT and product.role == "leader":
            star_mean -= 0.52 * max(0.0, offset - DECLINE_START_YEARS)
            no_share = 0.42 if is_recent else 0.1
            switch_rate = 0.06
        elif spec.plant == COMPLACENT and product.role == "challenger":
            switch_rate = 0.55
        elif spec.plant == MATURE and product.role in ("leader", "incumbent"):
            no_share = 0.04
            switch_rate = 0.08
        if campaign:
            star_mean, no_share, switch_rate = 4.95, 0.0, 0.1
        stars = _half_star(generator, star_mean)
        switched = self._switch_answer(switch_rate)
        previous = self._previous_solution(product, spec) if switched == "Yes" else None
        if generator.random() < spec.solo_share:
            size: str | None = "Myself Only"
            company = "Self-employed" if generator.random() < 0.3 else None
            domain = None
        else:
            buyer = generator.choices(self._buyers, weights=self._buyer_weights)[0]
            size = buyer.size if generator.random() > 0.06 else None
            company = buyer.name
            domain = buyer.domain if generator.random() < 0.6 else None
        source = "vendor" if campaign else generator.choices(("organic", "g2_incentivized", "vendor"), weights=(0.55, 0.42, 0.03))[0]
        nps = None if generator.random() < 0.12 else int(min(max(round(stars * 2 + generator.gauss(-0.5, 1.2)), 0), 10))
        row = {
            "PRODUCT_ID": product.product_id,
            "REVIEWED_PRODUCT": product.name,
            "SUBMITTED_DATE": submitted,
            "STAR_RATING": stars,
            "NPS": nps,
            "GOING_IN_RIGHT_DIRECTION": _answer(generator, no_share),
            "SWITCHED_FROM_ANOTHER_SOLUTION": switched,
            "PREVIOUS_SOLUTION_USED": previous,
            "REASON_FOR_SWITCHING": generator.choice(SWITCH_REASONS) if previous else None,
            "USER_COMPANY_SEGMENT": SEGMENT_BY_SIZE.get(size) if size else None,
            "USER_COMPANY_SIZE": size,
            "USER_COMPANY": company,
            "USER_COMPANY_DOMAIN": domain,
            "REVIEW_SOURCE": source,
            "REVIEW_INCENTIVIZED": source == "g2_incentivized",
            "REVIEW_FOR_CATEGORIES": self._for_categories(product),
        }
        for column, value in row.items():
            self._columns[column].append(value)

    def _switch_answer(self, switch_rate: float) -> str | None:
        roll = self._generator.random()
        if roll < switch_rate:
            return "Yes"
        if roll < switch_rate + 0.08:
            return None
        return "Don't Know" if roll < switch_rate + 0.13 else "No"

    def _previous_solution(self, product: ProductPlan, spec: LeafSpec) -> str:
        generator = self._generator
        peers = [peer for peer in self._leaf_products[product.primary_leaf.name] if peer is not product]
        if spec.plant == COMPLACENT and product.role == "challenger" and generator.random() < 0.78:
            return _noisy_name(generator, self._leader_name(product))
        greenfield_share = spec.greenfield_share if spec.plant == GREENFIELD else 0.12
        roll = generator.random()
        if roll < greenfield_share:
            return generator.choice(GREENFIELD_VALUES)
        if roll < greenfield_share + 0.55 and peers:
            weights = [peer.review_count for peer in peers]
            return _noisy_name(generator, generator.choices(peers, weights=weights)[0].name)
        return _noisy_name(generator, generator.choice(self._world.products).name)

    def _leader_name(self, product: ProductPlan) -> str:
        leaf_products = self._leaf_products[product.primary_leaf.name]
        return next(peer.name for peer in leaf_products if peer.role == "leader")

    def _for_categories(self, product: ProductPlan) -> list[str] | None:
        roll = self._generator.random()
        if roll < 0.25:
            return None
        if roll < 0.3:
            return []
        names = [leaf.name for leaf in product.leaves]
        if self._generator.random() < 0.03:
            names = [name.lower() for name in names]
        return names


REVIEW_COLUMNS = (
    "PRODUCT_ID", "REVIEWED_PRODUCT", "SUBMITTED_DATE", "STAR_RATING", "NPS",
    "GOING_IN_RIGHT_DIRECTION", "SWITCHED_FROM_ANOTHER_SOLUTION", "PREVIOUS_SOLUTION_USED",
    "REASON_FOR_SWITCHING", "USER_COMPANY_SEGMENT", "USER_COMPANY_SIZE", "USER_COMPANY",
    "USER_COMPANY_DOMAIN", "REVIEW_SOURCE", "REVIEW_INCENTIVIZED", "REVIEW_FOR_CATEGORIES",
)


def build_reviews(generator: random.Random, names: NameFactory, world: G2World) -> pd.DataFrame:
    return ReviewWriter(generator, names, world).write_all()
