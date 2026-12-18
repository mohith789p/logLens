"""Independent confidence calibration for immediate mechanism and underlying cause."""

from typing import Any


def _format_citations(items: list[dict] | None) -> list[dict]:
    return [
        {
            "source_file": item.get("source_file", ""),
            "line_number": item.get("line_number", 0),
            "raw": item.get("raw", ""),
        }
        for item in (items or [])
    ]


def _build_reasoning(
    base: str,
    sup_count: int,
    contra_count: int,
    directness: str,
    temporal: bool,
    alts: list[str],
    missing: list[str],
) -> str:
    notes: list[str] = [base.strip()] if base.strip() else []
    notes.append(
        f"Evidence profile: {sup_count} supporting ({directness}), "
        f"{contra_count} contradictory, temporal_consistent={temporal}."
    )
    if alts:
        notes.append(f"Alternative explanations remain: {'; '.join(alts)}.")
    if missing:
        notes.append(f"Missing evidence: {'; '.join(missing)}.")
    return " ".join(notes)


def calibrate_assessment(
    claim: dict[str, Any] | None,
    *,
    default_description: str = "Unknown (not established by available logs)",
) -> dict[str, Any]:
    """Calibrate confidence and status independently from claim-specific evidence."""
    if not claim:
        return {
            "description": default_description,
            "confidence": "UNKNOWN",
            "status": "UNKNOWN",
            "supporting_evidence": [],
            "contradictory_evidence": [],
            "reasoning": "No structured claim or supporting evidence was provided.",
        }

    desc = (claim.get("description") or "").strip()
    sup = _format_citations(claim.get("supporting_evidence"))
    contra = _format_citations(claim.get("contradictory_evidence"))
    directness = claim.get("evidence_directness") or "none"
    temporal = bool(claim.get("temporal_consistent", True))
    alts = [str(a).strip() for a in (claim.get("alternative_explanations") or []) if str(a).strip()]
    missing = [str(m).strip() for m in (claim.get("missing_evidence") or []) if str(m).strip()]
    base_reason = claim.get("reasoning") or ""

    if not desc or desc.upper() == "UNKNOWN":
        return {
            "description": default_description,
            "confidence": "UNKNOWN",
            "status": "UNKNOWN",
            "supporting_evidence": sup,
            "contradictory_evidence": contra,
            "reasoning": _build_reasoning(
                base_reason or "Claim not established by available logs.",
                len(sup), len(contra), directness, temporal, alts, missing,
            ),
        }

    if len(sup) == 0:
        conf, status = ("LOW", "UNCONFIRMED") if contra else ("UNKNOWN", "UNKNOWN")
        reason = base_reason or "No verified supporting evidence; missing evidence cannot serve as proof."
    elif len(contra) > 0:
        if len(contra) >= len(sup) or not temporal:
            conf, status = "LOW", "UNCONFIRMED"
        else:
            conf, status = "MEDIUM", "PROBABLE"
        reason = base_reason or "Conflicting evidence prevents full confirmation."
    elif directness == "direct" and len(sup) >= 2 and temporal and not missing and not alts:
        conf, status = "HIGH", "CONFIRMED"
        reason = base_reason or "Multiple direct, temporally consistent records with no unresolved gaps."
    elif (
        (directness == "direct" and (len(sup) == 1 or alts or missing or not temporal))
        or (directness == "indirect" and len(sup) >= 2 and temporal)
    ):
        conf, status = "MEDIUM", "PROBABLE"
        reason = base_reason or "Supporting evidence is present but partial or has caveats."
    else:
        conf, status = "LOW", "UNCONFIRMED"
        reason = base_reason or "Supporting evidence is weak or indirect."

    return {
        "description": desc,
        "confidence": conf,
        "status": status,
        "supporting_evidence": sup,
        "contradictory_evidence": contra,
        "reasoning": _build_reasoning(reason, len(sup), len(contra), directness, temporal, alts, missing),
    }


def build_confidence_assessments(
    findings_data: dict[str, Any],
    evidence_status: str,
    validation: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], str]:
    """Build independent immediate-mechanism and underlying-cause assessments."""
    imm_claim = findings_data.get("immediate_mechanism")
    und_claim = findings_data.get("underlying_cause")
    has_invalid = bool(validation.get("invalid_citations"))

    if imm_claim is None and und_claim is None:
        legacy_conf = "LOW" if evidence_status == "insufficient" else ("MEDIUM" if has_invalid else "HIGH")
        first = (findings_data.get("findings") or [{}])[0]
        imm_fallback = {
            "description": first.get("hypothesis", ""),
            "evidence_directness": "direct" if first.get("supporting_evidence") else "none",
            "temporal_consistent": True,
            "supporting_evidence": first.get("supporting_evidence", []),
            "reasoning": first.get("explanation", ""),
        } if first else None
        return (
            calibrate_assessment(imm_fallback, default_description="Unknown immediate failure mechanism"),
            calibrate_assessment(None, default_description="Unknown underlying cause"),
            legacy_conf,
        )

    imm_out = calibrate_assessment(imm_claim, default_description="Unknown immediate failure mechanism")
    und_out = calibrate_assessment(und_claim, default_description="Unknown underlying cause")

    if evidence_status == "insufficient" or imm_out["confidence"] in ("LOW", "UNKNOWN"):
        overall = "LOW"
    elif imm_out["confidence"] == "HIGH" and und_out["confidence"] == "HIGH" and not has_invalid:
        overall = "HIGH"
    else:
        overall = "MEDIUM"

    return imm_out, und_out, overall
