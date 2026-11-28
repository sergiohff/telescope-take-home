"""Renders report.md from the scored tables."""

import pandas as pd

from pipeline import config
from pipeline.report import (
    ReportInputs,
    annotation_lines,
    band,
    bubble_challengers,
    cutoff_total,
    main_risk_line,
    one_line_reason,
    qualified_ranked,
    watchlist_table,
    who_to_call_lines,
    whitespace_line,
    why_now_lines,
)
from pipeline.report_phrases import PILLAR_LABELS

TITLE = "Where to look next: ranked B2B software markets"


def _table(headers: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(cell.replace("|", "/") for cell in row) + " |" for row in rows]
    return lines


def _metadata_section(inputs: ReportInputs) -> list[str]:
    lines = ["## Run", ""]
    for key, value in inputs.run_meta.items():
        lines.append(f"- {key}: {value}")
    weights = ", ".join(f"{PILLAR_LABELS[p]} {w:.2f}" for p, w in inputs.weights.items())
    lines.append(f"- weights: {weights}")
    if inputs.missing_pillar_files:
        lines.append("- missing signal files (treated as no data, never estimated): "
                     + ", ".join(inputs.missing_pillar_files))
    return lines + [""]


def _funnel_section(inputs: ReportInputs) -> list[str]:
    rows: list[list[str]] = []
    if inputs.foundation_funnel is not None:
        rows += [[str(step), str(count)] for step, count in
                 inputs.foundation_funnel[["step", "markets_remaining"]].itertuples(index=False)]
    gate_rows = inputs.result.gate_funnel
    if inputs.foundation_funnel is not None:
        # The foundation funnel already ends at the non-excluded count.
        gate_rows = gate_rows[gate_rows["step"] != "not excluded"]
    rows += [[str(step), str(count)] for step, count in gate_rows.itertuples(index=False)]
    watch_count = int((inputs.result.scored["status"] == "watchlist").sum())
    rows.append(["watchlist (failed only on size, fast growth)", str(watch_count)])
    gate_rules = (
        f"G1 >= {config.GATE_MIN_PRODUCTS} reviewed products; "
        f"G2 >= {config.GATE_MIN_REVIEWS_LAST24} reviews in 24 months; "
        f"G3 solo buyers <= {config.GATE_MAX_SOLO_SHARE:.0%} and B2B vendors "
        f">= {config.GATE_MIN_B2B_VENDOR_SHARE:.0%}; "
        f"G4 software vendors >= {config.GATE_MIN_SOFTWARE_VENDOR_SHARE:.0%}; "
        f"G5 review growth >= {config.GATE_MIN_PULL}x G2."
    )
    return ["## Gate funnel", "", *_table(["Step", "Markets remaining"], rows), "",
            gate_rules, ""]


def _market_section(inputs: ReportInputs, market: pd.Series) -> list[str]:
    result = inputs.result
    market_id = market["market_id"]
    flags = [{"yes": "robust", "mostly": "mostly robust", "no": "not robust"}[_robust_label(market)]]
    if market["low_confidence"]:
        flags.append("low confidence")
    lines = [
        f"### {int(market['rank'])}. {market['market_name']}",
        "",
        f"Parent: {market['parent_name']}. Score {market['total']:.1f}/100 ({', '.join(flags)}).",
        "",
        "**Why now**",
        "",
        *[f"- {line}" for line in why_now_lines(result, market_id)],
        "",
        f"**Whitespace:** {whitespace_line(result, market)}",
        "",
        f"**Main risk:** {main_risk_line(market)}",
        "",
        "**Who to call**",
        "",
        *[f"- {line}" for line in who_to_call_lines(inputs.vendors, market_id)],
        "",
    ]
    notes = annotation_lines(result, market)
    if notes:
        lines += ["**Worth noting**", "", *[f"- {note}" for note in notes], ""]
    return lines


def _robust_label(market: pd.Series) -> str:
    if market["robust"]:
        return "yes"
    return "mostly" if market.get("mostly_robust", False) else "no"


def _next_section(inputs: ReportInputs, ranked: pd.DataFrame) -> list[str]:
    following = ranked.iloc[config.SHORTLIST_DEPTH:config.SHORTLIST_DEPTH + config.SHORTLIST_NEXT]
    cutoff = cutoff_total(inputs.result)
    rows = [
        [str(int(market["rank"])), str(market["market_name"]), str(market["parent_name"]),
         f"{market['total']:.1f}", band(market["total"], cutoff), _robust_label(market),
         _gaps(market), one_line_reason(inputs.result, market["market_id"])]
        for _, market in following.iterrows()
    ]
    headers = ["Rank", "Market", "Parent", "Score", "Band", "Robust", "No data for", "Reason"]
    return [f"## The next {len(rows)}", "", *_table(headers, rows), "", *_bubble_section(inputs)]


def _gaps(market: pd.Series) -> str:
    missing = market["missing_pillars"]
    if not isinstance(missing, str) or not missing:
        return ""
    return ", ".join(PILLAR_LABELS[pillar] for pillar in missing.split(";"))


def _bubble_section(inputs: ReportInputs) -> list[str]:
    cutoff = cutoff_total(inputs.result)
    challengers = bubble_challengers(inputs.result)
    names = ", ".join(f"{row.market_name} (#{int(row.rank)}, {row.total:.1f})"
                      for row in challengers.itertuples(index=False)) or "none"
    return [f"**The bubble.** #15 scores {cutoff:.1f}. Markets within {config.BUBBLE_POINTS:.0f} "
            "point of it are marked *bubble*: their order flips under reasonable changes to "
            "weights, gates or tie-breaks, so treat them as one group. Challengers just below "
            f"the cut: {names}.", ""]


def _watchlist_section(inputs: ReportInputs) -> list[str]:
    watch = watchlist_table(inputs.result)
    if watch.empty:
        return ["## Watchlist", "", "No market qualified for the watchlist.", ""]
    rows = [
        [str(row.market_name), str(row.parent_name), str(row.why_listed),
         f"{row.n_products_last24:.0f}", f"{row.n_reviews_last24:.0f}",
         f"{row.review_growth_rel:.2f}x" if pd.notna(row.review_growth_rel) else "too new"]
        for row in watch.itertuples(index=False)
    ]
    headers = ["Market", "Parent", "Why listed", "Products", "Reviews (24 mo)",
               "Review growth vs G2"]
    intro = ("Not ranked, but worth a look: markets below the size gates whose review volume "
             f"grows at least {config.WATCHLIST_MIN_PULL}x as fast as G2, and markets that pass "
             "every gate but are too new to measure growth (fewer than "
             f"{config.GROWTH_MIN_PRIOR} prior-window reviews).")
    return ["## Watchlist", "", intro, "", *_table(headers, rows), ""]


def _how_to_read() -> list[str]:
    return [
        "## How to read this",
        "",
        "- Every signal is a percentile (0-100) among the markets that pass all gates, "
        "so 80 means better than 80% of qualified markets. Pillar scores average their "
        "signals; the market score is the weighted average of pillar scores.",
        "- Whitespace takes the better of two paths, a fragmented market or complacent "
        "incumbents, then is re-ranked so it sits on the same scale as the other pillars.",
        "- Weights live in pipeline/config.py. When a market has no data for a pillar, "
        "the remaining weights are scaled up and the gap is listed.",
        f"- Robust means the market stays in the top {config.ROBUST_TOP_N} with equal weights "
        "and with each pillar dropped in turn. Trust those first.",
        "- Low confidence means fewer than half of the market's products matched a company "
        "record, so vendor-based signals rest on a partial sample.",
        "",
    ]


def _campaign_section(inputs: ReportInputs, ranked: pd.DataFrame) -> list[str]:
    if inputs.campaign is None or inputs.campaign.empty:
        return []
    top = ranked.head(config.SHORTLIST_DEPTH + config.SHORTLIST_NEXT)
    checks = top.merge(inputs.campaign, on="market_id", how="left")
    rows = []
    for row in checks.itertuples(index=False):
        p1 = inputs.result.values.at[row.market_id, "P1_review_growth_rel"] \
            if row.market_id in inputs.result.values.index else float("nan")
        shift = row.incentive_share_recent - row.incentive_share_prior
        flag = "campaign-driven" if pd.notna(shift) and shift >= config.CAMPAIGN_SHIFT_FLAG else ""
        rows.append([f"{row.rank}", str(row.market_name), _fmt(p1, "{:.2f}x"),
                     _fmt(row.p1_organic, "{:.2f}x"),
                     f"{_fmt(row.incentive_share_prior, '{:.0%}')} -> "
                     f"{_fmt(row.incentive_share_recent, '{:.0%}')}", flag])
    headers = ["Rank", "Market", "Review growth vs G2", "Organic-only growth vs G2",
               "G2 incentive share (prior -> recent)", "Flag"]
    intro = ("Review growth includes G2's own incentive campaigns (gift-card invites, in-app "
             "prompts, G2 Gives). They are real buyers, so the score keeps them, but a market "
             f"whose incentive share rose by {config.CAMPAIGN_SHIFT_FLAG:.0%} points or more is "
             "flagged: read its pull on the organic-only column.")
    return ["## Campaign check (top 15)", "", intro, "", *_table(headers, rows), ""]


def _fmt(value: float, pattern: str) -> str:
    return pattern.format(value) if pd.notna(value) else "n/a"


def render_report(inputs: ReportInputs) -> str:
    ranked = qualified_ranked(inputs.result)
    lines = [f"# {TITLE}", "", *_metadata_section(inputs), *_funnel_section(inputs)]
    lines += [f"## Top {min(config.SHORTLIST_DEPTH, len(ranked))}", ""]
    for _, market in ranked.head(config.SHORTLIST_DEPTH).iterrows():
        lines += _market_section(inputs, market)
    lines += _next_section(inputs, ranked)
    lines += _campaign_section(inputs, ranked)
    lines += _watchlist_section(inputs)
    lines += _how_to_read()
    return "\n".join(lines).rstrip() + "\n"
