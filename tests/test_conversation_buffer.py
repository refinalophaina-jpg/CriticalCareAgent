"""ConversationBuffer / ConversationStore tests."""

from criticalcare.utils.conversation_buffer import ConversationBuffer, ConversationStore


def test_buffer_starts_empty():
    buf = ConversationBuffer(session_id="s1")
    assert buf.patient_context() is None
    assert buf.to_prompt_context() == ""


def test_add_turn_records(make_clinical_response):
    buf = ConversationBuffer(session_id="s1")
    resp = make_clinical_response(drug_name="meropenem", dose="1 g")
    buf.add_turn("dose meropenem?", resp)

    assert buf.patient_context() is not None
    assert "meropenem" in buf.to_prompt_context()


def test_buffer_respects_max_turns(make_clinical_response):
    buf = ConversationBuffer(session_id="s1", max_turns=3)
    for i in range(5):
        buf.add_turn(f"turn {i}", make_clinical_response(drug_name=f"drug{i}"))

    assert len(buf.turns) == 3
    # Oldest turns dropped — only drug2..drug4 remain
    text = buf.to_prompt_context()
    assert "drug0" not in text
    assert "drug4" in text


def test_store_isolates_sessions(make_clinical_response):
    store = ConversationStore()
    a = store.get("session-a")
    b = store.get("session-b")
    a.add_turn("a query", make_clinical_response(drug_name="vancomycin"))

    assert b.patient_context() is None
    assert a.patient_context() is not None


def test_store_returns_same_buffer_for_same_id():
    store = ConversationStore()
    a1 = store.get("session-x")
    a2 = store.get("session-x")
    assert a1 is a2


def test_store_reset(make_clinical_response):
    store = ConversationStore()
    buf = store.get("session-y")
    buf.add_turn("q", make_clinical_response())
    store.reset("session-y")

    new_buf = store.get("session-y")
    assert new_buf.patient_context() is None
