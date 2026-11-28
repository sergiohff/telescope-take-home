"""Deterministic synthetic names and domains; every name is unique within one generator."""

import random

PREFIXES = (
    "Bright", "Cloud", "Data", "Blue", "Swift", "North", "Peak", "True", "Clear", "Nova",
    "Ever", "Iron", "Silver", "Quantum", "Rapid", "Pulse", "Stack", "Lumen", "Vector", "Atlas",
    "Orbit", "Signal", "Kite", "Harbor", "Cedar", "Summit", "Echo", "Prism", "Zen", "Arc",
)
SUFFIXES = (
    "loop", "ly", "flow", "hub", "base", "wise", "path", "grid", "forge", "mint",
    "scale", "sight", "stack", "works", "point", "logic", "nest", "spark", "line", "desk",
    "craft", "dock", "lane", "beam", "field", "shift", "frame", "bridge", "vault", "tide",
)
TOP_LEVEL_DOMAINS = (".com", ".io", ".ai", ".co", ".app", ".com", ".io")
PRODUCT_WORDS = ("", " Cloud", " Pro", " Platform", " Suite", " One", " HQ", " AI")


class NameFactory:
    def __init__(self, generator: random.Random) -> None:
        self._generator = generator
        self._used_names: set[str] = set()
        self._used_domains: set[str] = set()

    def company_name(self) -> str:
        for attempt in range(10_000):
            name = self._generator.choice(PREFIXES) + self._generator.choice(SUFFIXES)
            if attempt > 20:
                name += " " + self._generator.choice(CORPORATE_WORDS)
            if attempt > 400:
                name += f" {self._generator.randint(2, 999)}"
            if name not in self._used_names:
                self._used_names.add(name)
                return name
        raise RuntimeError("name space exhausted")

    def domain_for(self, company_name: str) -> str:
        slug = "".join(character for character in company_name.lower() if character.isalnum())
        domain = slug + self._generator.choice(TOP_LEVEL_DOMAINS)
        while domain in self._used_domains:
            domain = f"{slug}{self._generator.randint(2, 99)}{self._generator.choice(TOP_LEVEL_DOMAINS)}"
        self._used_domains.add(domain)
        return domain

    def product_name(self, vendor_name: str, leaf_name: str) -> str:
        stem = leaf_name.replace(" Software", "").split(" (")[0].split()[-1]
        for _ in range(100):
            suffix = self._generator.choice(PRODUCT_WORDS)
            name = f"{vendor_name}{suffix}" if suffix else f"{vendor_name} {stem}"
            if name not in self._used_names:
                self._used_names.add(name)
                return name
        name = f"{vendor_name} {stem} {self._generator.randint(2, 999)}"
        self._used_names.add(name)
        return name

    def buyer_company(self) -> str:
        for _ in range(10_000):
            name = (
                f"{self._generator.choice(PREFIXES)} {self._generator.choice(LAST_NAMES)} "
                f"{self._generator.choice(INDUSTRY_WORDS)}"
            )
            if name not in self._used_names:
                self._used_names.add(name)
                return name
        raise RuntimeError("buyer name space exhausted")

    def person_name(self) -> str:
        first = self._generator.choice(FIRST_NAMES)
        last = self._generator.choice(LAST_NAMES)
        return f"{first} {last}"


FIRST_NAMES = (
    "Ana", "Ben", "Carla", "Dev", "Elena", "Farid", "Grace", "Hugo", "Ines", "Jon", "Kenji",
    "Lara", "Marco", "Nadia", "Omar", "Priya", "Quinn", "Rosa", "Sam", "Tara", "Uma", "Victor",
)
LAST_NAMES = (
    "Silva", "Nguyen", "Okafor", "Schmidt", "Rossi", "Kowalski", "Haddad", "Tanaka", "Moreau",
    "Lindqvist", "Patel", "Garcia", "Brennan", "Costa", "Novak", "Ibrahim", "Larsen", "Cho",
)
CORPORATE_WORDS = ("Labs", "Systems", "Technologies", "Software", "Group", "Inc", "Digital", "Analytics")
INDUSTRY_WORDS = (
    "Logistics", "Bank", "Health", "Foods", "Partners", "Insurance", "Retail", "Energy", "Media",
    "Consulting", "Manufacturing", "Realty", "Pharma", "Telecom", "Education", "Travel", "Legal",
    "Automotive", "Agency", "Holdings",
)
