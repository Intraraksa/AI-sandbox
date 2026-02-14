"""
Chains API Routes — Build, manage, and execute workflow chains.

Endpoints:
  POST   /chains                    — Create a new chain
  GET    /chains                    — List all chains
  GET    /chains/templates          — Get pre-built templates
  GET    /chains/{id}               — Get chain configuration
  PUT    /chains/{id}               — Update chain
  DELETE /chains/{id}               — Delete chain
  POST   /chains/{id}/run           — Execute chain (sync)
  POST   /chains/{id}/run/stream    — Execute chain (streaming SSE)
  GET    /chains/{id}/runs          — Get execution history
  GET    /chains/runs/{run_id}      — Get detailed run result
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.models.chain import (
    ChainCreateRequest,
    ChainUpdateRequest,
    ChainRunRequest,
    ChainRunResult,
    ChainSummary,
    ChainRunSummary,
    ChainConfig,
)
from app.services.chain_service import chain_service

router = APIRouter(prefix="/chains", tags=["Chains"])


# -----------------------------------------------------------
# Chain CRUD
# -----------------------------------------------------------

@router.post("", response_model=dict)
async def create_chain(request: ChainCreateRequest):
    """
    Create a new chain configuration.

    A chain is a DAG of nodes (prompt, llm, retriever, transform,
    output, condition) connected by edges. Save your workflow
    and execute it later.
    """
    chain = await chain_service.create_chain(request)
    return {
        "status": "created",
        "chain": {
            "id": chain.id,
            "name": chain.name,
            "node_count": len(chain.nodes),
            "connection_count": len(chain.connections),
        },
    }


@router.get("", response_model=list[ChainSummary])
async def list_chains(limit: int = 50):
    """List all saved chains (most recent first)."""
    return await chain_service.list_chains(limit=limit)


@router.get("/templates")
async def get_templates():
    """
    Get pre-built chain templates.

    Templates include:
    - Simple Q&A: Basic prompt → LLM → output
    - RAG Pipeline: Retrieve → augment → generate
    - Summarize & Translate: Multi-step processing
    - Conditional Router: Branch based on content
    """
    return {"templates": chain_service.get_templates()}


@router.get("/{chain_id}")
async def get_chain(chain_id: str):
    """Get a chain configuration with all nodes and connections."""
    chain = await chain_service.get_chain(chain_id)
    if not chain:
        raise HTTPException(status_code=404, detail="Chain not found")
    return chain.model_dump()


@router.put("/{chain_id}")
async def update_chain(chain_id: str, request: ChainUpdateRequest):
    """
    Update a chain configuration.

    Only provided fields are updated (partial update supported).
    """
    chain = await chain_service.update_chain(chain_id, request)
    if not chain:
        raise HTTPException(status_code=404, detail="Chain not found")
    return {
        "status": "updated",
        "chain": {
            "id": chain.id,
            "name": chain.name,
            "node_count": len(chain.nodes),
            "connection_count": len(chain.connections),
        },
    }


@router.delete("/{chain_id}")
async def delete_chain(chain_id: str):
    """Delete a chain and all its execution history."""
    deleted = await chain_service.delete_chain(chain_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Chain not found")
    return {"status": "deleted", "chain_id": chain_id}


# -----------------------------------------------------------
# Chain Execution
# -----------------------------------------------------------

@router.post("/{chain_id}/run", response_model=ChainRunResult)
async def run_chain(chain_id: str, request: ChainRunRequest):
    """
    Execute a chain with the provided input data.

    The chain engine:
    1. Loads the chain DAG
    2. Topologically sorts nodes
    3. Executes each node in order
    4. Passes output between connected nodes
    5. Handles condition branching
    6. Returns per-node results and final output

    Input data is accessible in prompt templates via {input}
    and other variable names from the input_data dict.
    """
    result = await chain_service.run_chain(chain_id, request)
    return result


@router.post("/{chain_id}/run/stream")
async def run_chain_stream(chain_id: str, request: ChainRunRequest):
    """
    Stream chain execution progress via Server-Sent Events.

    Event types:
    - node_start: Node execution beginning
    - node_complete: Node finished with preview of output
    - node_error: Node execution failed
    - node_skipped: Node skipped (condition branch)
    - chain_complete: All nodes finished, final output
    """
    return StreamingResponse(
        chain_service.run_chain_stream(chain_id, request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# -----------------------------------------------------------
# Run History
# -----------------------------------------------------------

@router.get("/{chain_id}/runs", response_model=list[ChainRunSummary])
async def get_chain_runs(chain_id: str, limit: int = 20):
    """Get execution history for a chain."""
    return await chain_service.get_chain_runs(chain_id, limit=limit)


@router.get("/runs/{run_id}")
async def get_run_detail(run_id: str):
    """
    Get detailed results for a specific chain run.

    Includes per-node execution results with output previews,
    latency, token usage, and error messages.
    """
    detail = await chain_service.get_run_detail(run_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Run not found")
    return detail
