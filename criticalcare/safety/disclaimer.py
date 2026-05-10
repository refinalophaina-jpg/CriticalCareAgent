"""Mandatory clinical disclaimer injected into every response."""

from criticalcare.models.pharmacotherapy import ClinicalResponse

CLINICAL_DISCLAIMER = (
    "This output is decision-support only and does not replace clinical judgment. "
    "Verify dosing against current institutional protocols and primary literature "
    "before acting on any recommendation. The treating clinician retains full "
    "responsibility for the patient."
)

DEGRADED_BANNER = (
    "[DEGRADED MODE — Antigravity retrieval offline; response is from local "
    "emergency-cache evidence only. Use with heightened caution.] "
)


def inject_disclaimer(response: ClinicalResponse) -> ClinicalResponse:
    if response.degraded_mode:
        full = DEGRADED_BANNER + CLINICAL_DISCLAIMER
    else:
        full = CLINICAL_DISCLAIMER
    return response.model_copy(update={"disclaimer": full})
