"""Crunchbase tables keyed by uuid, consistent with COMPANY_FUNDING (CB_UUID, exits, rounds)."""

import json
import random
from datetime import date, timedelta

import pandas as pd

from tools.fake_mcp.naming import NameFactory
from tools.fake_mcp.profiles import VendorProfile
from tools.fake_mcp.seed_companies import CompanyRegistry
from tools.fake_mcp.seed_g2 import make_identifier
from tools.fake_mcp.taxonomy import EXIT_PARENT

EXECUTIVE_TITLES = ("Chief Executive Officer", "Co-Founder & CTO", "Co-Founder", "Chief Revenue Officer")
PRIOR_TITLES = ("VP Product", "Director of Engineering", "Head of Sales", "Senior Product Manager", "VP Customer Success")


def precision_date(value: date | None, generator: random.Random) -> str | None:
    if value is None:
        return None
    if generator.random() < 0.12:
        return json.dumps({"precision": "month", "value": value.replace(day=1).isoformat()})
    return json.dumps({"precision": "day", "value": value.isoformat()})


def _employee_band(headcount: int) -> str:
    for upper, label in ((10, "1-10"), (50, "11-50"), (100, "51-100"), (250, "101-250"), (500, "251-500"),
                         (1_000, "501-1000"), (5_000, "1001-5000"), (10_000, "5001-10000")):
        if headcount <= upper:
            return label
    return "10000+"


class CrunchbaseBuilder:
    def __init__(self, generator: random.Random, names: NameFactory, registry: CompanyRegistry) -> None:
        self._generator = generator
        self._names = names
        self._registry = registry
        self._by_name = {company.name: company for company in registry.companies}
        self._tables: dict[str, list[dict[str, object]]] = {
            name: [] for name in ("ORGANIZATIONS", "ACQUISITIONS", "IPOS", "FUNDING_ROUNDS", "PEOPLE", "JOBS")
        }

    def build(self) -> dict[str, pd.DataFrame]:
        organizations = [company for company in self._registry.companies if company.vendor_id in self._registry.cb_uuid_by_vendor]
        acquirers = [company for company in organizations if company.kind == "incumbent" and company.exit_type is None]
        acquirer_weights = [1.0 / (rank + 1) ** 0.6 for rank in range(len(acquirers))]
        for company in organizations:
            uuid = self._registry.cb_uuid_by_vendor[company.vendor_id]
            self._organization(company, uuid)
            self._rounds(company, uuid)
            if company.exit_type == "ACQUISITION":
                pool = [item for item in acquirers if item.vendor_id != company.vendor_id]
                acquirer = self._generator.choices(pool, weights=acquirer_weights[: len(pool)])[0]
                self._acquisition(company, uuid, acquirer)
            elif company.exit_type == "IPO":
                self._ipo(company, uuid)
            if company.leaf_names or self._generator.random() < 0.25:
                self._people(company, uuid)
        prefix = "CRUNCHBASE_ADVANCED_FINANCIALS.PUBLIC."
        return {prefix + name: pd.DataFrame(rows) for name, rows in self._tables.items()}

    def _organization(self, company: VendorProfile, uuid: str) -> None:
        status = {"ACQUISITION": "acquired", "IPO": "ipo"}.get(company.exit_type or "", "operating")
        self._tables["ORGANIZATIONS"].append(
            {
                "uuid": uuid, "name": company.name,
                "domain": company.domain if self._generator.random() < 0.8 else f"www.{company.domain}",
                "homepage_url": f"https://www.{company.domain}",
                "category_list": ",".join(sorted(company.leaf_names)) or "Software",
                "founded_on": company.founded_on, "status": status,
                "num_exits": 0, "total_funding_usd": float(company.total_funding_usd) or None,
                "employee_count": _employee_band(company.headcount),
            }
        )

    def _rounds(self, company: VendorProfile, uuid: str) -> None:
        for funding_round in company.rounds:
            self._tables["FUNDING_ROUNDS"].append(
                {
                    "uuid": make_identifier(self._generator), "org_uuid": uuid, "org_name": company.name,
                    "announced_on": funding_round.announced_on, "investment_type": funding_round.investment_type,
                    "raised_amount_usd": float(funding_round.raised_usd) if self._generator.random() < 0.9 else None,
                }
            )

    def _acquisition(self, company: VendorProfile, uuid: str, acquirer: VendorProfile) -> None:
        price = None
        if company.price_disclosed:
            low, high = (2.5, 9.0) if company.plant == EXIT_PARENT else (0.8, 6.0)
            price = round(max(company.total_funding_usd, 3_000_000) * self._generator.uniform(low, high), -5)
        self._tables["ACQUISITIONS"].append(
            {
                "uuid": make_identifier(self._generator), "acquiree_uuid": uuid, "acquiree_name": company.name,
                "acquirer_uuid": self._registry.cb_uuid_by_vendor[acquirer.vendor_id], "acquirer_name": acquirer.name,
                "acquisition_type": "acquisition",
                "announced_on": precision_date(company.exited_at, self._generator),
                "price": price, "price_currency_code": "USD" if price else None, "price_usd": price,
            }
        )

    def _ipo(self, company: VendorProfile, uuid: str) -> None:
        self._tables["IPOS"].append(
            {
                "uuid": make_identifier(self._generator), "org_uuid": uuid, "org_name": company.name,
                "went_public_on": company.exited_at,
                "money_raised_usd": float(self._generator.randint(80, 600) * 1_000_000),
                "stock_exchange_symbol": self._generator.choice(("nasdaq", "nyse")),
            }
        )

    def _people(self, company: VendorProfile, uuid: str) -> None:
        executive_count = 3 if company.leaf_names else 1
        prior_orgs = [self._by_name[name] for name in company.leadership_prior if name in self._by_name]
        for position in range(executive_count):
            person_uuid = make_identifier(self._generator)
            title = EXECUTIVE_TITLES[position % len(EXECUTIVE_TITLES)]
            full_name = self._names.person_name()
            first_name, last_name = full_name.split(" ", 1)
            self._tables["PEOPLE"].append(
                {
                    "uuid": person_uuid, "first_name": first_name, "last_name": last_name, "name": full_name,
                    "featured_job_title": title, "featured_job_organization_uuid": uuid,
                }
            )
            started = max(company.founded_on, date(2000, 1, 1))
            self._job(person_uuid, uuid, company.name, title, started, None)
            if position < len(prior_orgs):
                prior = prior_orgs[position]
            elif self._generator.random() < 0.6:
                prior = self._generator.choice(self._registry.companies)
            else:
                continue
            prior_uuid = self._registry.cb_uuid_by_vendor.get(prior.vendor_id)
            if prior_uuid is None:
                prior_uuid = self._ensure_organization(prior)
            prior_start = started - timedelta(days=self._generator.randint(900, 2_500))
            self._job(person_uuid, prior_uuid, prior.name, self._generator.choice(PRIOR_TITLES), prior_start, started - timedelta(days=30))

    def _ensure_organization(self, company: VendorProfile) -> str:
        uuid = make_identifier(self._generator)
        self._registry.cb_uuid_by_vendor[company.vendor_id] = uuid
        self._organization(company, uuid)
        return uuid

    def _job(self, person_uuid: str, org_uuid: str, org_name: str, title: str, started: date, ended: date | None) -> None:
        self._tables["JOBS"].append(
            {
                "uuid": make_identifier(self._generator), "person_uuid": person_uuid, "org_uuid": org_uuid,
                "org_name": org_name, "title": title, "is_current": ended is None,
                "started_on": precision_date(started, self._generator),
                "ended_on": precision_date(ended, self._generator),
                "job_type": "executive" if ended is None else "employee",
            }
        )


def crunchbase_tables(generator: random.Random, names: NameFactory, registry: CompanyRegistry) -> dict[str, pd.DataFrame]:
    return CrunchbaseBuilder(generator, names, registry).build()
