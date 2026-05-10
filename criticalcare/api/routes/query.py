"""POST /query — main reasoning endpoint."""

import logging
import uuid

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from criticalcare.models.pharmacotherapy import ClinicalResponse
from criticalcare.reasoning.chain import PharmacotherapyReasoningChain
from criticalcare.retrieval.base import RetrievalUnavailableError
from criticalcare.utils.conversation_buffer import ConversationStore

logger = logging.getLogger(__name__)

router = APIRouter()
_store = ConversationStore()
_chain: PharmacotherapyReasoningChain | None = None


def _get_chain() -> PharmacotherapyReasoningChain:
    global _chain
    if _chain is None:
        _chain = PharmacotherapyReasoningChain()
    return _chain


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Free-text clinical query")
    session_id: str | None = Field(
        None, description="Stable ID across turns; auto-generated if absent"
    )


class QueryResponse(BaseModel):
    session_id: str
    response: ClinicalResponse


@router.post("/query", response_model=QueryResponse)
async def post_query(req: QueryRequest) -> QueryResponse:
    sid = req.session_id or uuid.uuid4().hex[:12]
    buffer = _store.get(sid)
    chain = _get_chain()
    try:
        response = await chain.run(req.query, conversation=buffer)
    except RetrievalUnavailableError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except Exception as e:
        logger.exception("Reasoning chain failed")
        raise HTTPException(status_code=500, detail=f"Reasoning failure: {e}") from e
    return QueryResponse(session_id=sid, response=response)
