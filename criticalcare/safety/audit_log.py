"""Append-only JSONL audit log.

Stores enough detail for retrospective review without writing free-text PHI.
The raw query is hashed (SHA-256, first 16 hex chars) — content is not stored.
The structured PatientContext is logged in full because clinical fields are
diagnostically essential for auditing safety incidents.
"""

import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from criticalcare.config import settings
from criticalcare.models.pharmacotherapy import ClinicalResponse

logger = logging.getLogger(__name__)


class AuditLog:
    def __init__(self, path: str | None = None, enabled: bool | None = None):
        self.path = Path(path or settings.audit_log_path)
        self.enabled = enabled if enabled is not None else settings.enable_audit_log
        self._lock = Lock()
        if self.enabled:
            self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(
        self,
        query: str,
        response: ClinicalResponse,
        timings_ms: dict[str, float],
    ) -> None:
        if not self.enabled:
            return

        record = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "query_hash": hashlib.sha256(query.encode("utf-8")).hexdigest()[:16],
            "patient_context": response.patient_context.model_dump(exclude_none=True),
            "drug_recommendation": response.drug_recommendation.model_dump(),
            "evidence_grade": response.evidence_grade.model_dump(),
            "citation_count": len(response.citations),
            "safety_flag_count": len(response.safety_flags),
            "safety_flags": [
                {"type": f.flag_type, "severity": f.severity, "source": f.source}
                for f in response.safety_flags
            ],
            "degraded_mode": response.degraded_mode,
            "timings_ms": timings_ms,
            "schema_version": response.response_schema_version,
        }

        try:
            with self._lock, self.path.open("a") as fh:
                fh.write(json.dumps(record) + "\n")
        except OSError as e:
            logger.warning("Failed to write audit log entry: %s", e)
