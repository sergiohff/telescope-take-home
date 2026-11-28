"""Telescope marts (Harmonic-sourced) and Revelio tables, projected from vendor profiles."""

import random
from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd

from tools.fake_mcp.naming import NameFactory
from tools.fake_mcp.profiles import VendorProfile, build_profile, choose_kind
from tools.fake_mcp.seed_g2 import make_identifier
from tools.fake_mcp.taxonomy import HOT, LeafSpec

UNRELATED_COMPANY_COUNT = 2_000
REVELIO_MONTHS = [f"{year}-{month:02d}" for year in (2024, 2025, 2026) for month in range(1, 13)][:33]
TITLES = (
    ("Chief Executive Officer", 7), ("Co-Founder & CTO", 7), ("VP Engineering", 6),
    ("Head of Sales", 5), ("Senior Software Engineer", 3), ("Account Executive", 3),
    ("Product Manager", 4), ("Customer Success Manager", 3), ("Data Scientist", 3),
)


@dataclass
class CompanyRegistry:
    """Every Harmonic company (vendors that matched plus unrelated companies)."""

    companies: list[VendorProfile]
    urn_by_vendor: dict[str, str]
    cb_uuid_by_vendor: dict[str, str]


def build_unrelated_companies(generator: random.Random, names: NameFactory) -> list[VendorProfile]:
    companies = []
    for _ in range(UNRELATED_COMPANY_COUNT):
        name = names.company_name()
        identity = (make_identifier(generator), name, names.domain_for(name))
        kind = choose_kind(generator, 0.35)
        profile = build_profile(generator, identity, kind, LeafSpec(harmonic_match_share=1.0, exit_share=0.03))
        companies.append(profile)
    return companies


def build_registry(generator: random.Random, vendors: list[VendorProfile], unrelated: list[VendorProfile]) -> CompanyRegistry:
    companies = [vendor for vendor in vendors if vendor.matched] + unrelated
    numbers = generator.sample(range(1_000_000, 99_000_000), len(companies) + 2)
    urn_by_vendor = {
        company.vendor_id: f"urn:harmonic:company:{number}" for company, number in zip(companies, numbers, strict=False)
    }
    cb_uuid_by_vendor = {
        company.vendor_id: make_identifier(generator) for company in companies if company.has_crunchbase
    }
    return CompanyRegistry(companies, urn_by_vendor, cb_uuid_by_vendor)


def _domain_value(generator: random.Random, domain: str) -> str:
    return generator.choices(
        (domain, f"www.{domain}", f"https://{domain}", f"https://www.{domain}/", domain.upper()),
        weights=(0.6, 0.15, 0.1, 0.1, 0.05),
    )[0]


def _linkedin_slug(company: VendorProfile) -> str:
    return company.domain.split(".")[0]


def harmonic_tables(generator: random.Random, registry: CompanyRegistry, big_names: list[str]) -> dict[str, pd.DataFrame]:
    identifiers: list[tuple[str, str, str, int]] = []
    for company in registry.companies:
        urn = registry.urn_by_vendor[company.vendor_id]
        identifiers.append((urn, "domain", _domain_value(generator, company.domain), 1))
        if generator.random() < 0.2:
            alias = f"get{company.domain}" if generator.random() < 0.5 else company.domain.split(".")[0] + ".net"
            identifiers.append((urn, "domain", alias, 2))
        linkedin = (
            f"https://www.linkedin.com/company/{_linkedin_slug(company)}"
            if generator.random() < 0.7
            else f"linkedin.com/company/{_linkedin_slug(company)}/"
        )
        identifiers.append((urn, "linkedin", linkedin, 1))
    # Planted trap: a stale duplicate Harmonic record claims the same rank-1 domain as a live vendor.
    duplicated = [company for company in registry.companies if company.leaf_names and company.plant is None][:2]
    for company, number in zip(duplicated, (99_000_001, 99_000_002), strict=True):
        identifiers.append((f"urn:harmonic:company:{number}", "domain", company.domain, 1))

    data_rows = []
    for company in registry.companies:
        prior = company.leadership_prior or generator.sample(big_names, generator.choice((0, 0, 1, 2)))
        data_rows.append(
            {
                "HARMONIC_URN": registry.urn_by_vendor[company.vendor_id],
                "NAME": company.name,
                "WEBSITE_DOMAIN": company.domain,
                "COMPANY_TYPE": "STARTUP" if company.kind in ("young", "tiny") else "UNKNOWN",
                "FOUNDED_DATE": company.founded_on,
                "HEADCOUNT": company.headcount,
                "HEADCOUNT_365D_PERCENT_CHANGE": company.headcount_growth,
                "HEADCOUNT_ENGINEERING_365D_PERCENT_CHANGE": company.engineering_growth,
                "WEB_TRAFFIC_365D_PERCENT_CHANGE": company.traffic_growth,
                "CUSTOMER_TYPE": company.customer_type,
                "TECHNOLOGY_TYPE": company.technology_type,
                "EMPLOYEE_HIGHLIGHTS": list(company.highlights),
                "LEADERSHIP_PRIOR_COMPANIES": list(prior),
                "STAGE": company.stage,
            }
        )
    funding_rows = []
    for company in registry.companies:
        if not company.rounds and company.exit_type is None:
            continue
        last_round = company.rounds[-1] if company.rounds else None
        funding_rows.append(
            {
                "HARMONIC_URN": registry.urn_by_vendor[company.vendor_id],
                "CB_UUID": registry.cb_uuid_by_vendor.get(company.vendor_id),
                "TOTAL_FUNDING_USD": float(company.total_funding_usd),
                "NUM_FUNDING_ROUNDS": len(company.rounds),
                "LAST_FUNDING_AT": last_round.announced_on if last_round else None,
                "LAST_FUNDING_TYPE": last_round.investment_type.upper() if last_round else None,
                "EXIT_TYPE": company.exit_type,
                "EXITED_AT": company.exited_at,
            }
        )
    return {
        "TELESCOPE_PROD.MARTS.COMPANY_IDENTIFIERS": pd.DataFrame(
            identifiers, columns=["HARMONIC_URN", "IDENTIFIER_TYPE", "VALUE", "VALUE_RANK"]
        ),
        "TELESCOPE_PROD.MARTS.COMPANY_DATA": pd.DataFrame(data_rows),
        "TELESCOPE_PROD.MARTS.COMPANY_FUNDING": pd.DataFrame(funding_rows),
    }


def revelio_tables(generator: random.Random, registry: CompanyRegistry) -> dict[str, pd.DataFrame]:
    reference_rows = []
    growth_rows = []
    position_rows = []
    covered = [company for company in registry.companies if generator.random() < (0.85 if company.leaf_names else 0.55)]
    rcids = generator.sample(range(100_000, 9_999_999), len(covered))
    for company, rcid in zip(covered, rcids, strict=True):
        url = generator.choice((f"www.{company.domain}", company.domain, f"http://www.{company.domain}"))
        linkedin = generator.choice(
            (f"linkedin.com/company/{_linkedin_slug(company)}", f"http://linkedin.com/company/{_linkedin_slug(company)}")
        )
        is_saas = company.technology_type in ("Software", "Artificial Intelligence", "Data Analytics") and company.customer_type == "B2B"
        reference_rows.append(
            {
                "RCID": rcid, "COMPANY": company.name, "YEAR_FOUNDED": company.founded_on.year,
                "URL": url, "LINKEDIN_URL": linkedin,
                "SAAS_COMPANY": is_saas if generator.random() > 0.05 else not is_saas,
            }
        )
        churn_mean = 0.009 if (company.plant == HOT and company.kind == "young") else generator.uniform(0.012, 0.028)
        headcount = float(company.headcount)
        monthly_growth = (1 + company.headcount_growth / 100) ** (1 / 12) - 1
        for month in REVELIO_MONTHS:
            outflow = max(headcount * generator.gauss(churn_mean, churn_mean * 0.3), 0.0)
            inflow = outflow + headcount * monthly_growth
            growth_rows.append(
                {
                    "RCID": rcid, "MONTH": month, "COUNT": round(headcount, 3),
                    "INFLOW": round(max(inflow, 0.0), 3), "OUTFLOW": round(outflow, 3),
                    "CHURN_RATE": round(outflow / headcount, 5) if headcount else None,
                    "HEADCOUNT_GROWTH_RATE": round(monthly_growth, 5),
                }
            )
            headcount = max(headcount * (1 + monthly_growth), 1.0)
        if len(position_rows) < 3_000:
            for _ in range(generator.randint(1, 3)):
                title, seniority = generator.choice(TITLES)
                start = company.founded_on + timedelta(days=generator.randrange(max((date(2026, 8, 1) - company.founded_on).days, 30)))
                ended = generator.random() < 0.35
                position_rows.append(
                    {
                        "USER_ID": generator.randrange(10**9), "RCID": rcid, "COMPANY": company.name,
                        "COMPANY_LINKEDIN_URL": f"linkedin.com/company/{_linkedin_slug(company)}",
                        "TITLE_RAW": title, "SENIORITY": seniority, "STARTDATE": start,
                        "ENDDATE": start + timedelta(days=generator.randint(90, 900)) if ended else None,
                    }
                )
    return {
        "ARCHIVE_REVELIO.TELESCOPE.COMPANY_REF_202609": pd.DataFrame(reference_rows),
        "ARCHIVE_REVELIO.TELESCOPE.GROWTH_METRICS_202609": pd.DataFrame(growth_rows),
        "ARCHIVE_REVELIO.TELESCOPE.INDIVIDUAL_POSITION_202609": pd.DataFrame(position_rows),
    }
