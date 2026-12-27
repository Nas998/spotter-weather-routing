"""
Ranking and summarization for /api/recommend.

Pure functions over the normalized route+checkpoint structure the view builds.
"""

from weather.utils.functions import tier_score


def summarize(checkpoints, total_mi):
    """Attribute each tier to the segment between its checkpoint and the next.

    Each checkpoint 'owns' the miles from itself to the next checkpoint. The
    last checkpoint owns the trailing distance to the destination. Checkpoints
    whose weather is Unknown (past forecast horizon) still own their segment
    but contribute to `unknown_miles` instead of a risk bucket, and are
    excluded from the weighted average.
    """
    buckets = {
        "Low": 0.0, "Moderate": 0.0, "High": 0.0,
        "Severe": 0.0, "NoTravel": 0.0, "Unknown": 0.0,
    }
    if not checkpoints:
        return {
            "low_miles": 0, "moderate_miles": 0, "high_miles": 0,
            "severe_miles": 0, "no_travel_miles": 0, "unknown_miles": 0,
            "avg_risk_score": 0, "no_go": False,
        }

    weighted_score_mi = 0.0
    scored_mi = 0.0

    for i, cp in enumerate(checkpoints):
        end_mi = checkpoints[i + 1]["mile_marker"] if i + 1 < len(checkpoints) else total_mi
        seg = max(0.0, end_mi - cp["mile_marker"])
        tier = cp["risk"]
        if tier not in buckets:
            tier = "Unknown"
        buckets[tier] += seg
        if tier != "Unknown":
            weighted_score_mi += tier_score(tier) * seg
            scored_mi += seg

    avg = (weighted_score_mi / scored_mi) if scored_mi > 0 else 0.0

    return {
        "low_miles": round(buckets["Low"], 1),
        "moderate_miles": round(buckets["Moderate"], 1),
        "high_miles": round(buckets["High"], 1),
        "severe_miles": round(buckets["Severe"], 1),
        "no_travel_miles": round(buckets["NoTravel"], 1),
        "unknown_miles": round(buckets["Unknown"], 1),
        "avg_risk_score": round(avg, 2),
        "no_go": buckets["NoTravel"] > 0,
    }


def rank(routes):
    """Rank routes lexicographically per the brief:
      1. no_go routes sink to the bottom
      2. fewest Severe miles
      3. fewest High miles
      4. lowest weighted-average risk score
      5. shortest duration

    Returns (recommended_id, ranking_reason, sorted_routes).
    """
    if not routes:
        return (None, "No routes available.", [])

    def key(r):
        s = r["summary"]
        return (
            1 if s["no_go"] else 0,
            s["severe_miles"],
            s["high_miles"],
            s["avg_risk_score"],
            r["duration_hr"],
        )

    sorted_routes = sorted(routes, key=key)
    top = sorted_routes[0]
    return (top["id"], _explain(top, sorted_routes), sorted_routes)


def _explain(winner, sorted_routes):
    """Explain why `winner` ranked first.

    `sorted_routes` is already in rank order from `rank()`; the winner is at
    index 0 and the runner-up at index 1. We compare the two and name the
    FIRST lex rule where the winner is strictly better than the runner-up —
    that's the rule that actually decided the ranking.

    An earlier version compared the winner against ALL other routes with a
    "tied-or-beats every competitor AND strictly beats at least one" check.
    That misreports the reason when the runner-up ties the winner at a rule
    but a third route doesn't: e.g. A=0 High, B=0 High, C=25 High — the
    winner beats *C* at the High rule, so "fewest High miles" would print,
    even though the actual tiebreaker between A and B was the next rule.
    """
    if winner["summary"]["no_go"]:
        return "All routes cross a No-Travel checkpoint; this is the least bad."
    if len(sorted_routes) < 2:
        return "Only one route available."

    w = winner["summary"]

    # If the entire window is past the forecast horizon for every route, the
    # risk measures all read as 0 and claiming a "tie on every risk measure"
    # is misleading. Say so explicitly.
    def _mostly_unknown(route):
        s = route["summary"]
        total = (s["low_miles"] + s["moderate_miles"] + s["high_miles"]
                 + s["severe_miles"] + s["no_travel_miles"] + s["unknown_miles"])
        return total > 0 and (s["unknown_miles"] / total) >= 0.95

    if all(_mostly_unknown(r) for r in sorted_routes):
        return "No forecast available for this departure; showing fastest route."

    # If a meaningful chunk of the winner is past the forecast horizon,
    # append it to the reason so we're not claiming full coverage.
    scored_mi = (w["low_miles"] + w["moderate_miles"] + w["high_miles"]
                 + w["severe_miles"] + w["no_travel_miles"])
    unk = w["unknown_miles"]
    total = scored_mi + unk
    qual = ""
    if total > 0 and unk / total >= 0.1:
        qual = (f" Based on the first {int(round(scored_mi))} mi; "
                f"{int(round(unk))} mi past the 48h forecast horizon.")

    second = sorted_routes[1]
    s2 = second["summary"]

    if w["severe_miles"] < s2["severe_miles"]:
        return "Fewest Severe miles." + qual
    if w["high_miles"] < s2["high_miles"]:
        return "Tied on Severe miles; fewest High miles." + qual
    if w["avg_risk_score"] < s2["avg_risk_score"]:
        return "Lowest mileage-weighted average risk." + qual
    if winner["duration_hr"] < second["duration_hr"]:
        return "Shortest driving time; tied on every risk measure." + qual

    return "Chosen by tie-breaker; routes are equivalent on risk and time." + qual
