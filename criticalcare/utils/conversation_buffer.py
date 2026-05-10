"""In-memory ring buffer for multi-turn pharmacotherapy conversations.

The Reasoning Engine owns its own state. Antigravity is queried statelessly per
turn — it never sees the conversation history. This avoids tying retrieval state
to reasoning state and keeps Antigravity stateless across deployments.
"""

from collections import deque
from dataclasses import dataclass, field
from threading import Lock

from criticalcare.models.patient import PatientContext
from criticalcare.models.pharmacotherapy import ClinicalResponse


@dataclass
class Turn:
    query: str
    response: ClinicalResponse


@dataclass
class ConversationBuffer:
    """Bounded by max_turns. Single-process in-memory; swap for Redis later."""

    session_id: str
    max_turns: int = 10
    turns: deque[Turn] = field(default_factory=lambda: deque(maxlen=10))

    def __post_init__(self) -> None:
        if self.turns.maxlen != self.max_turns:
            self.turns = deque(self.turns, maxlen=self.max_turns)

    def add_turn(self, query: str, response: ClinicalResponse) -> None:
        self.turns.append(Turn(query=query, response=response))

    def patient_context(self) -> PatientContext | None:
        """Most recent PatientContext — used by Step 1 for delta extraction."""
        if not self.turns:
            return None
        return self.turns[-1].response.patient_context

    def to_prompt_context(self) -> str:
        """Compact textual summary for inclusion in the synthesis prompt."""
        if not self.turns:
            return ""
        lines: list[str] = []
        for i, t in enumerate(self.turns, 1):
            r = t.response
            lines.append(
                f"Turn {i}: {t.query!r}\n"
                f"  -> {r.drug_recommendation.name} {r.drug_recommendation.dose} "
                f"{r.drug_recommendation.route} {r.drug_recommendation.frequency}"
            )
        return "\n".join(lines)


class ConversationStore:
    """Thread-safe in-memory session map. One ConversationBuffer per session_id."""

    def __init__(self, max_turns: int = 10):
        self._sessions: dict[str, ConversationBuffer] = {}
        self._max_turns = max_turns
        self._lock = Lock()

    def get(self, session_id: str) -> ConversationBuffer:
        with self._lock:
            buf = self._sessions.get(session_id)
            if buf is None:
                buf = ConversationBuffer(session_id=session_id, max_turns=self._max_turns)
                self._sessions[session_id] = buf
            return buf

    def reset(self, session_id: str) -> None:
        with self._lock:
            self._sessions.pop(session_id, None)
