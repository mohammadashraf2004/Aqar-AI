"""Deterministic response builder. If a generation client is available it is
used only to *rephrase* this grounded summary — never to add facts."""
from __future__ import annotations


def _fmt_egp(v) -> str:
    try:
        return f"{float(v):,.0f} EGP"
    except (TypeError, ValueError):
        return "—"


def build_response(state: dict, llm=None) -> str:
    parts: list[str] = []
    route = state.get("route", [])

    prop = state.get("property_result") or {}
    search = prop.get("search") or {}
    reco = prop.get("recommendation") or {}
    if "property" in route:
        total = search.get("total", 0)
        units = search.get("units", [])
        if total == 0:
            parts.append("I couldn't find available units matching those requirements yet.")
        else:
            parts.append(f"Found {total} matching unit(s). Top options:")
            top = (reco.get("recommendations") or [])[:3] or [
                {"unit_number": u["unit_number"], "project_name": u.get("project_name"),
                 "price_egp": u["price_egp"], "score": None,
                 "reasons": [], "availability": u.get("availability")}
                for u in units[:3]
            ]
            for r in top:
                line = f"• {r['unit_number']} — {r.get('project_name') or 'project'} — {_fmt_egp(r['price_egp'])}"
                if r.get("score") is not None:
                    line += f" ({round(r['score'] * 100)}% match)"
                if r.get("availability"):
                    line += f" — {r['availability']}"
                parts.append(line)
                for reason in (r.get("reasons") or [])[:2]:
                    parts.append(f"   - {reason}")

    inv = state.get("investment_result") or {}
    if "investment" in route and inv.get("metrics"):
        parts.append("")
        parts.append("Investment view (ESTIMATE — not guaranteed):")
        for m in inv["metrics"][:3]:
            if "error" in m:
                continue
            parts.append(
                f"• unit {m.get('unit_id')}: ~{m.get('net_yield_pct')}% est. net yield, "
                f"~{m.get('projected_total_return_5y_pct')}% projected 5-yr total return; "
                f"price/m² {_fmt_egp(m.get('price_per_m2_egp'))}"
            )
        if inv.get("ranking"):
            best = inv["ranking"]["ranking"][0]
            parts.append(f"Best on estimated return: unit {best['unit_id']}.")

    kn = state.get("knowledge_result") or {}
    if "rag" in route:
        parts.append("")
        if kn.get("has_support"):
            snippet = (kn.get("context") or [{}])[0].get("text", "")
            parts.append(f"From project documents: {snippet}")
            cites = kn.get("citations") or []
            if cites:
                names = {c.get("document_title") or c.get("source_name") for c in cites if c}
                parts.append("Sources: " + ", ".join(sorted(n for n in names if n)))
        else:
            parts.append("I don't have verified project information about that right now.")

    lead = state.get("lead_result") or {}
    if "lead" in route and lead:
        if lead.get("viewing"):
            parts.append("")
            parts.append("A viewing request has been sent to the developer's sales team.")
        elif lead.get("lead"):
            parts.append("")
            parts.append("I've noted your requirements — the sales team can follow up when you're ready.")

    text = "\n".join(p for p in parts if p is not None).strip()
    if not text:
        text = "Tell me your budget, preferred area and number of bedrooms and I'll find options."

    if llm is not None:
        try:  # optional natural rephrase; falls back to the grounded text
            polished = llm.generate_text(
                prompt=(
                    "Rephrase the following real-estate assistant reply to sound natural and "
                    "concise, in the user's language. Do NOT add, remove or change any facts, "
                    "numbers or source names.\n\n" + text
                ),
                chat_history=[],
            )
            if polished and isinstance(polished, str):
                return polished.strip()
        except Exception:  # noqa: BLE001
            pass
    return text
