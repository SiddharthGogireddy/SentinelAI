import requests
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.services.llm_explainer import explain_clause

router = APIRouter()


class ExplainRequest(BaseModel):
    clause: str
    labels: list


@router.post("/explain")
async def explain(request: ExplainRequest):

    try:
        explanation = explain_clause(
            request.clause,
            request.labels
        )

    except requests.Timeout:
        raise HTTPException(
            status_code=504,
            detail="Ollama took too long to answer. Please try again."
        )

    except requests.ConnectionError:
        raise HTTPException(
            status_code=503,
            detail="Ollama isn't running. Start it and try again."
        )

    except requests.HTTPError:
        raise HTTPException(
            status_code=502,
            detail="Ollama returned an error. Check that the model is installed."
        )

    return {
        "success": True,
        "explanation": explanation
    }