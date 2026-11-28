"""G2 category tree and the per-leaf generation knobs, including the planted markets.

Each planted leaf is documented in PLANTED.md; the tags here are the join key.
"""

from dataclasses import dataclass, field

# Planted-pattern tags (see PLANTED.md).
HOT = "hot_fragmented"
COMPLACENT = "complacent_incumbent"
MATURE = "mature_concentrated"
CONSUMER = "consumer_solo"
FADING = "fading"
TOO_NEW = "too_new_watchlist"
EXIT_PARENT = "exit_parent"
GREENFIELD = "greenfield_switching"
VENDOR_SPIKE = "vendor_campaign_spike"
HARDWARE = "hardware_vendors"
OTHER = "other_catch_all"
SERVICES = "services_branch"

# top-level -> {mid-level parent -> [leaves]}; the "" key holds leaves directly under the top level.
TREE: dict[str, dict[str, list[str]]] = {
    "Sales Software": {
        "": ["CRM Software", "Other Sales Software"],
        "Sales Intelligence": [
            "AI Sales Assistant Software",
            "Sales Intelligence Software",
            "Revenue Operations Software",
        ],
        "Sales Engagement": [
            "Sales Engagement Software",
            "Email Tracking Software",
            "Sales Gamification Software",
        ],
    },
    "Marketing Software": {
        "": ["SEO Software", "Social Media Management Software", "Other Marketing Software"],
        "Marketing Automation": [
            "Marketing Automation Software",
            "Email Marketing Software",
            "Lead Scoring Software",
        ],
        "Events": ["Webinar Software", "Event Management Platforms", "Virtual Event Platforms"],
    },
    "Security Software": {
        "": ["Other Security Software"],
        "Identity Management": [
            "Identity and Access Management (IAM) Software",
            "Privileged Access Management (PAM) Software",
            "Single Sign-On (SSO) Software",
        ],
        "Endpoint Protection": [
            "Endpoint Detection & Response (EDR) Software",
            "Antivirus Software",
        ],
        "Cloud Security": [
            "Cloud Security Posture Management (CSPM) Software",
            "Container Security Software",
        ],
    },
    "Finance & Accounting Software": {
        "": ["Accounting Software", "Billing Software"],
        "Budgeting": ["Personal Finance Software", "Budgeting and Forecasting Software"],
        "Accounts Payable": ["AP Automation Software", "Expense Management Software"],
    },
    "HR Software": {
        "": ["Core HR Software", "Payroll Software", "Employee Engagement Software"],
        "Recruiting": [
            "Applicant Tracking Systems (ATS)",
            "Recruitment Marketing Software",
            "Interview Intelligence Software",
        ],
    },
    "Collaboration & Productivity Software": {
        "": ["Project Management Software", "Whiteboard Software", "Note-Taking Software"],
        "Communication": [
            "Online Fax Software",
            "Team Chat Software",
            "Video Conferencing Software",
        ],
    },
    "IT Management Software": {
        "": ["IT Service Management Tools", "Remote Desktop Software"],
        "Observability": [
            "Application Performance Monitoring (APM) Software",
            "Log Analysis Software",
        ],
    },
    "Customer Service Software": {
        "": [
            "Help Desk Software",
            "Live Chat Software",
            "Customer Self-Service Software",
            "Call Center Software",
        ],
    },
    "Supply Chain & Logistics Software": {
        "": ["Warehouse Management Systems", "Fleet Management Software", "Procurement Software"],
        "Field Operations": ["Field Service Management Software", "Route Planning Software"],
    },
    "Construction Software": {
        "": [
            "Construction Estimating Software",
            "Construction Project Management Software",
            "Construction Accounting Software",
            "BIM Software",
        ],
    },
    "Artificial Intelligence Software": {
        "": ["Conversational Intelligence Software"],
        "Generative AI": [
            "AI Agent Builders Software",
            "AI Writing Assistant Software",
            "AI Code Generation Software",
        ],
        "Machine Learning": ["MLOps Platforms", "Data Labeling Software"],
    },
    "Data & Analytics Software": {
        "": [
            "Business Intelligence Software",
            "Data Warehouse Solutions",
            "ETL Tools",
            "Data Observability Software",
            "Product Analytics Software",
        ],
        "Retail Systems": ["POS Systems", "Inventory Management Software"],
    },
    "Professional Services": {
        "Marketing Services": ["Digital Marketing Agencies", "SEO Services"],
        "IT Services": ["Cloud Migration Services", "Managed Security Services Providers"],
    },
}


@dataclass(frozen=True)
class LeafSpec:
    """Generation knobs for one leaf. None means draw from the baseline distribution."""

    plant: str | None = None
    product_count: int | None = None
    reviews_per_product: float | None = None
    yearly_growth: float | None = None
    # Explicit review shares for the first products (the incumbents); the rest share the remainder.
    leader_shares: tuple[float, ...] = ()
    share_spread: float | None = None
    young_vendor_share: float | None = None
    new_product_share: float = 0.15
    solo_share: float = 0.04
    b2c_vendor_share: float = 0.04
    hardware_vendor_share: float = 0.03
    switch_rate: float = 0.25
    greenfield_share: float = 0.12
    exit_share: float = 0.06
    disclosed_price_share: float = 0.3
    dedicated_vendors: bool = False
    harmonic_match_share: float = 0.68
    extra: dict[str, float] = field(default_factory=dict)


IDENTITY_LEAVES = (
    "Identity and Access Management (IAM) Software",
    "Privileged Access Management (PAM) Software",
    "Single Sign-On (SSO) Software",
)

PLANTED_SPECS: dict[str, LeafSpec] = {
    "AI Sales Assistant Software": LeafSpec(
        plant=HOT, product_count=26, reviews_per_product=60, yearly_growth=2.1,
        share_spread=0.3, young_vendor_share=0.85, new_product_share=0.45,
        dedicated_vendors=True, harmonic_match_share=0.95, exit_share=0.0,
    ),
    "Field Service Management Software": LeafSpec(
        plant=COMPLACENT, product_count=14, reviews_per_product=110, yearly_growth=1.32,
        leader_shares=(0.55, 0.12, 0.08), young_vendor_share=0.6,
        dedicated_vendors=True, harmonic_match_share=0.95,
    ),
    "CRM Software": LeafSpec(
        plant=MATURE, product_count=20, reviews_per_product=140, yearly_growth=1.28,
        leader_shares=(0.45, 0.2, 0.12), young_vendor_share=0.05, new_product_share=0.0,
        switch_rate=0.15, dedicated_vendors=True, harmonic_match_share=0.95,
    ),
    "Personal Finance Software": LeafSpec(
        plant=CONSUMER, product_count=15, reviews_per_product=70, yearly_growth=1.2,
        solo_share=0.45, b2c_vendor_share=0.65, dedicated_vendors=True,
        harmonic_match_share=0.9,
    ),
    "Online Fax Software": LeafSpec(
        plant=FADING, product_count=14, reviews_per_product=80, yearly_growth=0.68,
        young_vendor_share=0.1, new_product_share=0.0, dedicated_vendors=True,
    ),
    "AI Agent Builders Software": LeafSpec(
        plant=TOO_NEW, product_count=6, reviews_per_product=25, yearly_growth=3.0,
        young_vendor_share=1.0, new_product_share=0.0, dedicated_vendors=True,
        harmonic_match_share=1.0, exit_share=0.0,
    ),
    "Construction Estimating Software": LeafSpec(
        plant=GREENFIELD, product_count=16, reviews_per_product=60, yearly_growth=1.4,
        switch_rate=0.4, greenfield_share=0.7, dedicated_vendors=True,
    ),
    "Webinar Software": LeafSpec(
        plant=VENDOR_SPIKE, product_count=15, reviews_per_product=70, yearly_growth=1.25,
        young_vendor_share=0.3, new_product_share=0.05, dedicated_vendors=True,
        extra={"campaign_reviews": 1500},
    ),
    "POS Systems": LeafSpec(
        plant=HARDWARE, yearly_growth=1.4, hardware_vendor_share=0.7, dedicated_vendors=True
    ),
    **{
        name: LeafSpec(
            plant=EXIT_PARENT, product_count=15, reviews_per_product=70, yearly_growth=1.35,
            exit_share=0.45, disclosed_price_share=0.75, dedicated_vendors=True,
            harmonic_match_share=0.95,
        )
        for name in IDENTITY_LEAVES
    },
}


@dataclass(frozen=True)
class CategoryNode:
    category_id: int
    name: str
    parent_id: int | None
    path: tuple[str, ...]
    is_leaf: bool
    top_level: str


def build_category_nodes() -> list[CategoryNode]:
    nodes: list[CategoryNode] = []
    next_id = 1000

    def add(name: str, parent: CategoryNode | None, is_leaf: bool, top_level: str) -> CategoryNode:
        nonlocal next_id
        next_id += 7
        node = CategoryNode(
            category_id=next_id,
            name=name,
            parent_id=parent.category_id if parent else None,
            path=(parent.path if parent else ()) + (name,),
            is_leaf=is_leaf,
            top_level=top_level,
        )
        nodes.append(node)
        return node

    for top_name, groups in TREE.items():
        top = add(top_name, None, False, top_name)
        for group_name, leaves in groups.items():
            parent = top if group_name == "" else add(group_name, top, False, top_name)
            for leaf in leaves:
                add(leaf, parent, True, top_name)
    return nodes


def leaf_spec(node: CategoryNode) -> LeafSpec:
    if node.name in PLANTED_SPECS:
        return PLANTED_SPECS[node.name]
    if node.name.startswith("Other "):
        return LeafSpec(plant=OTHER)
    if node.top_level == "Professional Services":
        return LeafSpec(plant=SERVICES, hardware_vendor_share=0.0, extra={"services": 1.0})
    return LeafSpec()
