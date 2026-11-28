"""G2 world: categories, vendors, products, category membership and the product plans for reviews."""

import math
import random
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import pandas as pd

from tools.fake_mcp.naming import NameFactory
from tools.fake_mcp.profiles import VendorProfile, build_profile, choose_kind
from tools.fake_mcp.taxonomy import (
    COMPLACENT,
    HOT,
    MATURE,
    CategoryNode,
    LeafSpec,
    build_category_nodes,
    leaf_spec,
)

REVIEW_START = date(2022, 1, 1)
REVIEW_END = date(2026, 10, 15)
REVIEW_SPAN_YEARS = (REVIEW_END - REVIEW_START).days / 365.25
SUITE_VENDOR_COUNT = 90
DEDICATED_VENDOR_SHARE = 0.35
MULTI_HOME_SHARE = 0.26


@dataclass
class ProductPlan:
    product_id: str
    name: str
    vendor: VendorProfile
    primary_leaf: CategoryNode
    leaves: list[CategoryNode]
    review_count: int
    start_years: float
    end_years: float
    star_mean: float
    role: str  # leader | incumbent | challenger | regular
    growth: float


@dataclass
class G2World:
    nodes: list[CategoryNode]
    specs: dict[str, LeafSpec]
    vendors: list[VendorProfile]
    products: list[ProductPlan]
    leaf_growth: dict[str, float]
    tables: dict[str, pd.DataFrame] = field(default_factory=dict)


def make_identifier(generator: random.Random) -> str:
    raw = f"{generator.getrandbits(128):032x}"
    return f"{raw[:8]}-{raw[8:12]}-{raw[12:16]}-{raw[16:20]}-{raw[20:]}"


def _years(value: date) -> float:
    return (value - REVIEW_START).days / 365.25


def _new_vendor(
    generator: random.Random, names: NameFactory, kind: str, spec: LeafSpec
) -> VendorProfile:
    name = names.company_name()
    identity = (make_identifier(generator), name, names.domain_for(name))
    return build_profile(generator, identity, kind, spec)


def _product_shares(generator: random.Random, spec: LeafSpec, count: int) -> list[float]:
    fixed = list(spec.leader_shares[:count])
    remaining = count - len(fixed)
    spread = spec.share_spread if spec.share_spread is not None else generator.uniform(0.5, 1.3)
    weights = [generator.lognormvariate(0, spread) for _ in range(remaining)]
    weights.sort(reverse=True)
    rest_total = 1.0 - sum(fixed)
    total_weight = sum(weights) or 1.0
    return fixed + [rest_total * weight / total_weight for weight in weights]


def _start_years(generator: random.Random, spec: LeafSpec, vendor: VendorProfile, is_new: bool) -> float:
    if is_new:
        return generator.uniform(_years(date(2024, 10, 1)), _years(date(2026, 6, 30)))
    if vendor.kind in ("young", "tiny"):
        founded = max(_years(vendor.founded_on) + 0.5, 0.0)
        return min(founded, _years(date(2024, 6, 30)))
    return 0.0


def build_g2_world(generator: random.Random, names: NameFactory) -> G2World:
    nodes = build_category_nodes()
    leaves = [node for node in nodes if node.is_leaf]
    specs = {node.name: leaf_spec(node) for node in leaves}
    suite_vendors = [
        _new_vendor(generator, names, generator.choice(("incumbent", "mature")), LeafSpec())
        for _ in range(SUITE_VENDOR_COUNT)
    ]
    suite_weights = [1.0 / (rank + 1) ** 0.8 for rank in range(SUITE_VENDOR_COUNT)]
    used_suites: dict[str, VendorProfile] = {}
    dedicated: list[VendorProfile] = []
    products: list[ProductPlan] = []
    leaf_growth: dict[str, float] = {}

    for leaf in leaves:
        spec = specs[leaf.name]
        growth = spec.yearly_growth or min(max(generator.gauss(1.1, 0.09), 0.88), 1.32)
        leaf_growth[leaf.name] = growth
        count = spec.product_count or generator.randint(6, 16)
        per_product = spec.reviews_per_product or generator.lognormvariate(math.log(72), 0.8)
        young_share = spec.young_vendor_share if spec.young_vendor_share is not None else generator.uniform(0.15, 0.55)
        shares = _product_shares(generator, spec, count)
        leaf_vendors: list[VendorProfile] = []
        for index, share in enumerate(shares):
            if index < len(spec.leader_shares):
                kind = "incumbent" if index == 0 else generator.choice(("incumbent", "mature"))
                role = "leader" if index == 0 else "incumbent"
            else:
                kind = choose_kind(generator, young_share)
                role = "challenger" if spec.leader_shares else "regular"
            if spec.dedicated_vendors or generator.random() < DEDICATED_VENDOR_SHARE:
                vendor = _new_vendor(generator, names, kind, spec)
                dedicated.append(vendor)
            else:
                vendor = generator.choices(suite_vendors, weights=suite_weights)[0]
                used_suites[vendor.vendor_id] = vendor
            vendor.leaf_names.add(leaf.name)
            leaf_vendors.append(vendor)
            is_new = generator.random() < spec.new_product_share and role in ("regular", "challenger")
            start = _start_years(generator, spec, vendor, is_new)
            dormant = spec.plant is None and generator.random() < 0.07
            end = generator.uniform(_years(date(2023, 3, 1)), _years(date(2024, 6, 1))) if dormant else REVIEW_SPAN_YEARS
            start = min(start, end - 0.3)
            star_mean = min(max(generator.gauss(4.35, 0.18), 3.6), 4.85)
            if spec.plant == COMPLACENT and role == "leader":
                star_mean = 4.62
            if spec.plant == MATURE and role in ("leader", "incumbent"):
                star_mean = 4.4
            products.append(
                ProductPlan(
                    product_id=make_identifier(generator),
                    name=names.product_name(vendor.name, leaf.name),
                    vendor=vendor,
                    primary_leaf=leaf,
                    leaves=[leaf],
                    # Volume is a rate: a product that launched late has proportionally fewer reviews.
                    review_count=max(1, round(count * per_product * share * (end - max(start, 0.0)) / REVIEW_SPAN_YEARS)),
                    start_years=max(start, 0.0),
                    end_years=end,
                    star_mean=star_mean,
                    role=role,
                    growth=growth,
                )
            )
        _plant_leadership(generator, spec, leaf_vendors)

    _multi_home(generator, products, leaves, specs)
    vendors = dedicated + list(used_suites.values())
    world = G2World(nodes=nodes, specs=specs, vendors=vendors, products=products, leaf_growth=leaf_growth)
    world.tables = _g2_tables(generator, world)
    return world


def _plant_leadership(generator: random.Random, spec: LeafSpec, leaf_vendors: list[VendorProfile]) -> None:
    others = [vendor.name for vendor in leaf_vendors]
    for position, vendor in enumerate(leaf_vendors):
        if vendor.leadership_prior:
            continue
        if spec.plant == COMPLACENT and position >= len(spec.leader_shares) and vendor.kind == "young":
            # Planted: challengers founded by people who left the complacent leader.
            peers = [name for name in others[1:] if name != vendor.name]
            vendor.leadership_prior = [leaf_vendors[0].name] + generator.sample(peers, 1)
        elif spec.plant == HOT and vendor.kind == "young" and generator.random() < 0.35:
            vendor.leadership_prior = generator.sample([name for name in others if name != vendor.name], 1)
        else:
            vendor.leadership_prior = []


def _multi_home(
    generator: random.Random,
    products: list[ProductPlan],
    leaves: list[CategoryNode],
    specs: dict[str, LeafSpec],
) -> None:
    open_leaves = [leaf for leaf in leaves if specs[leaf.name].plant is None]
    for product in products:
        if specs[product.primary_leaf.name].plant is not None or generator.random() >= MULTI_HOME_SHARE:
            continue
        siblings = [leaf for leaf in open_leaves if leaf.top_level == product.primary_leaf.top_level]
        pool = siblings if len(siblings) > 2 and generator.random() < 0.7 else open_leaves
        extra = [leaf for leaf in generator.sample(pool, min(len(pool), generator.randint(1, 3))) if leaf not in product.leaves]
        product.leaves.extend(extra)
        for leaf in extra:
            product.vendor.leaf_names.add(leaf.name)


def _website(generator: random.Random, domain: str) -> str | None:
    roll = generator.random()
    formats = (
        (0.55, f"https://www.{domain}/"), (0.70, f"https://{domain}"), (0.78, f"http://www.{domain}/about"),
        (0.85, domain), (0.88, f"HTTPS://WWW.{domain.upper()}/"), (0.93, f"https://app.{domain}/"),
    )
    for threshold, value in formats:
        if roll < threshold:
            return value
    return None


def _g2_tables(generator: random.Random, world: G2World) -> dict[str, pd.DataFrame]:
    categories = pd.DataFrame(
        {
            "ID": [node.category_id for node in world.nodes],
            "NAME": [node.name for node in world.nodes],
            "SLUG": [node.name.lower().replace(" ", "-").replace("&", "and") for node in world.nodes],
            "PARENT_ID": [node.parent_id for node in world.nodes],
            "PARENTRY": [" > ".join(node.path) for node in world.nodes],
            "PARENTRY_DEPTH": [len(node.path) for node in world.nodes],
        }
    )
    vendors = pd.DataFrame(
        {
            "ID": [vendor.vendor_id for vendor in world.vendors],
            "NAME": [vendor.name for vendor in world.vendors],
            "COMPANY_WEBSITE": [_website(generator, vendor.domain) for vendor in world.vendors],
        }
    )
    product_domains: list[str | None] = []
    for product in world.products:
        roll = generator.random()
        if roll < 0.7:
            product_domains.append(product.vendor.domain)
        elif roll < 0.85:
            product_domains.append(f"www.{product.vendor.domain}/{product.name.split()[-1].lower()}")
        else:
            product_domains.append(None)
    created = [
        datetime(2014, 1, 1) + timedelta(days=generator.randrange(3_900))
        if product.start_years == 0
        else datetime.combine(REVIEW_START, datetime.min.time()) + timedelta(days=product.start_years * 365.25 - 20)
        for product in world.products
    ]
    product_table = pd.DataFrame(
        {
            "ID": [product.product_id for product in world.products],
            "NAME": [product.name for product in world.products],
            "SLUG": [product.name.lower().replace(" ", "-") for product in world.products],
            "DOMAIN": product_domains,
            "VENDOR_ID": [product.vendor.vendor_id for product in world.products],
            "CREATED_AT": created,
        }
    )
    memberships = [(leaf.category_id, product.product_id) for product in world.products for leaf in product.leaves]
    category_product = pd.DataFrame(memberships, columns=["CATEGORY_ID", "PRODUCT_ID"])
    return {
        "ARCHIVE_G2.STANDARD.CATEGORY": categories,
        "ARCHIVE_G2.STANDARD.VENDOR": vendors,
        "ARCHIVE_G2.STANDARD.PRODUCT": product_table,
        "ARCHIVE_G2.STANDARD.CATEGORY_PRODUCT": category_product,
    }
