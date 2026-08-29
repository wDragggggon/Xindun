from __future__ import annotations

import streamlit as st


_PENDING_PATIENT_KEY = "pending_patient_id"


def normalize_patient_id(patient_id: object) -> str:
    """Return the canonical form used by every patient-facing page."""
    return str(patient_id or "").strip().upper()


def navigate_to_patient_page(page: str, patient_id: object) -> None:
    """Queue a page change together with the patient that page must open."""
    normalized = normalize_patient_id(patient_id)
    if not normalized:
        return
    st.session_state.selected_patient_id = normalized
    st.session_state[_PENDING_PATIENT_KEY] = normalized
    st.session_state.pending_page = page


def consume_pending_patient_id() -> str | None:
    """Read a queued patient once, after routing has reached the target page."""
    normalized = normalize_patient_id(st.session_state.pop(_PENDING_PATIENT_KEY, None))
    return normalized or None
