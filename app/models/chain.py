"""
Data models for Chain Builder — Visual workflow designer.

Supports node types: prompt, llm, retriever, transform, output, condition
Each chain is a DAG of nodes connected by edges.
"""

from datetime import datetime, timezone
from typing import Optional, Any
from pydantic import BaseModel, Field
import uuid


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


# ============================================================
# Node Configuration Schemas
# ============================================================

class PromptNodeConfig(BaseModel):
    """Configuration for a Prompt template node."""
    template: str = "You are a helpful assistant. {input}"
    input_variables: list[str] = ["input"]


class LLMNodeConfig(BaseModel):
    """Configuration for an LLM Call node."""
    model_id: str = "gpt-4o"
    temperature: float = 0.7
    max_tokens: int = 2048
    system_prompt: Optional[str] = None


class RetrieverNodeConfig(BaseModel):
    """Configuration for a RAG Retriever node."""
    collection_name: str = "default"
    top_k: int = 5
    score_threshold: float = 0.0


class TransformNodeConfig(BaseModel):
    """Configuration for a data Transform node."""
    operation: str = "passthrough"  # passthrough | uppercase | lowercase | truncate | json_extract | regex | template
    params: dict = {}


class OutputNodeConfig(BaseModel):
    """Configuration for an Output node."""
    format: str = "text"  # text | json | markdown
    save_to_history: bool = True


class ConditionNodeConfig(BaseModel):
    """Configuration for a Condition (if/else) node."""
    condition_type: str = "contains"  # contains | length_gt | length_lt | regex_match | not_empty | equals
    value: str = ""
    true_branch: Optional[str] = None   # node_id for true
    false_branch: Optional[str] = None  # node_id for false


# ============================================================
# Chain Structure
# ============================================================

class NodePosition(BaseModel):
    """Visual position of a node on the canvas."""
    x: float = 0.0
    y: float = 0.0


class ChainNode(BaseModel):
    """A single node in a chain."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    type: str  # prompt | llm | retriever | transform | output | condition
    label: str = ""
    position: NodePosition = NodePosition()
    config: dict = {}


class ChainConnection(BaseModel):
    """A connection (edge) between two nodes."""
    from_node: str  # source node id
    to_node: str    # target node id
    label: str = ""  # optional edge label (e.g., "true", "false")


class ChainConfig(BaseModel):
    """Complete chain configuration."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "default"
    name: str = "Untitled Chain"
    description: str = ""
    nodes: list[ChainNode] = []
    connections: list[ChainConnection] = []
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)


# ============================================================
# Chain Execution
# ============================================================

class NodeExecutionResult(BaseModel):
    """Result of executing a single node."""
    node_id: str
    node_type: str
    status: str = "success"  # success | error | skipped
    output: Any = None
    error: Optional[str] = None
    latency_ms: int = 0
    metadata: dict = {}


class ChainRunResult(BaseModel):
    """Result of a complete chain execution."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    chain_id: str
    status: str = "success"  # success | error | partial
    final_output: Any = None
    node_results: list[NodeExecutionResult] = []
    total_latency_ms: int = 0
    total_tokens: int = 0
    total_cost_usd: float = 0.0
    created_at: datetime = Field(default_factory=utc_now)


# ============================================================
# API Request / Response Schemas
# ============================================================

class ChainCreateRequest(BaseModel):
    """Request to create a new chain."""
    name: str = "Untitled Chain"
    description: str = ""
    nodes: list[ChainNode] = []
    connections: list[ChainConnection] = []


class ChainUpdateRequest(BaseModel):
    """Request to update a chain."""
    name: Optional[str] = None
    description: Optional[str] = None
    nodes: Optional[list[ChainNode]] = None
    connections: Optional[list[ChainConnection]] = None


class ChainRunRequest(BaseModel):
    """Request to execute a chain."""
    input_data: dict = {"input": "Hello, world!"}
    stream: bool = False


class ChainSummary(BaseModel):
    """Summary of a chain for listing."""
    id: str
    name: str
    description: str
    node_count: int
    connection_count: int
    created_at: datetime
    updated_at: datetime


class ChainRunSummary(BaseModel):
    """Summary of a chain run for listing."""
    id: str
    chain_id: str
    status: str
    total_latency_ms: int
    total_tokens: int
    created_at: datetime
