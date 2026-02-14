"""
Chain Engine — LangGraph-inspired workflow execution engine.

Executes chains as directed acyclic graphs (DAGs) of nodes.
Each node type has a dedicated executor that processes input
and passes output to connected nodes.

Inspired by:
- Thomson Reuters Open Arena's Chain Builder
- LangGraph's stateful graph execution model

Node Types:
- prompt:     Format a prompt template with variables
- llm:        Call an LLM model (via LLM Router)
- retriever:  Retrieve documents from knowledge base (RAG)
- transform:  Transform data (uppercase, truncate, regex, etc.)
- output:     Format and return final output
- condition:  If/else branching based on content

Execution Model:
- Topological sort determines execution order
- Each node receives accumulated state from predecessors
- Condition nodes enable branching (true/false paths)
- Results are collected per-node for debugging/inspection
"""

import re
import time
import json
import asyncio
from typing import Any, AsyncGenerator
from collections import defaultdict

from app.core.llm_router import llm_router
from app.core.rag_pipeline import rag_pipeline
from app.models.chain import (
    ChainConfig,
    ChainNode,
    ChainConnection,
    NodeExecutionResult,
    ChainRunResult,
)


# ============================================================
# Node Executors — One per node type
# ============================================================

async def _execute_prompt_node(
    node: ChainNode, state: dict, accumulated: str
) -> tuple[str, dict]:
    """
    Prompt Node — Format a template with variables.

    Template variables use {variable_name} syntax.
    Pulls values from input_data state or uses accumulated text.
    """
    config = node.config
    template = config.get("template", "{input}")

    # Build variable map from state + accumulated
    variables = {**state}
    variables["input"] = accumulated or state.get("input", "")
    variables["accumulated"] = accumulated

    # Format template
    try:
        output = template.format(**variables)
    except KeyError as e:
        # If variable not found, leave placeholder
        output = template
        for key, val in variables.items():
            output = output.replace(f"{{{key}}}", str(val))

    return output, {"template": template, "variables_used": list(variables.keys())}


async def _execute_llm_node(
    node: ChainNode, state: dict, accumulated: str
) -> tuple[str, dict]:
    """
    LLM Node — Call an LLM model with accumulated context.

    Uses the LLM Router for model-agnostic execution.
    """
    config = node.config
    model_id = config.get("model_id", "gpt-4o")
    temperature = config.get("temperature", 0.7)
    max_tokens = config.get("max_tokens", 2048)
    system_prompt = config.get("system_prompt")

    prompt = accumulated or state.get("input", "")

    response = await llm_router.generate(
        prompt=prompt,
        model_id=model_id,
        temperature=temperature,
        max_tokens=max_tokens,
        system_prompt=system_prompt,
    )

    metadata = {
        "model_id": model_id,
        "tokens_input": response.metadata.tokens_input,
        "tokens_output": response.metadata.tokens_output,
        "tokens_total": response.metadata.tokens_total,
        "cost_usd": response.metadata.cost_usd,
        "latency_ms": response.metadata.latency_ms,
    }

    return response.content, metadata


async def _execute_retriever_node(
    node: ChainNode, state: dict, accumulated: str
) -> tuple[str, dict]:
    """
    Retriever Node — Search knowledge base and return relevant chunks.

    Uses the RAG pipeline's retrieve method.
    """
    config = node.config
    collection_name = config.get("collection_name", "default")
    top_k = config.get("top_k", 5)
    score_threshold = config.get("score_threshold", 0.0)

    query = accumulated or state.get("input", "")

    sources = await rag_pipeline.retrieve(
        query=query,
        collection_name=collection_name,
        top_k=top_k,
        score_threshold=score_threshold,
    )

    if not sources:
        return "No relevant documents found.", {"sources_count": 0}

    # Format retrieved content as context
    context_parts = []
    for i, src in enumerate(sources, 1):
        context_parts.append(
            f"[Source {i}: {src.document_name} "
            f"(relevance: {src.relevance_score:.2f})]\n{src.content}"
        )

    output = "\n\n---\n\n".join(context_parts)

    metadata = {
        "sources_count": len(sources),
        "collection": collection_name,
        "top_score": sources[0].relevance_score if sources else 0,
        "source_docs": [s.document_name for s in sources],
    }

    return output, metadata


async def _execute_transform_node(
    node: ChainNode, state: dict, accumulated: str
) -> tuple[str, dict]:
    """
    Transform Node — Apply data transformations.

    Operations:
    - passthrough: No change
    - uppercase / lowercase: Case conversion
    - truncate: Limit character count
    - json_extract: Extract field from JSON
    - regex: Apply regex substitution
    - template: Apply a simple template
    - summarize: Truncate with ellipsis
    - word_count: Return word count
    - combine: Combine with state values
    """
    config = node.config
    operation = config.get("operation", "passthrough")
    params = config.get("params", {})
    text = accumulated or ""

    if operation == "passthrough":
        output = text

    elif operation == "uppercase":
        output = text.upper()

    elif operation == "lowercase":
        output = text.lower()

    elif operation == "truncate":
        max_chars = params.get("max_chars", 500)
        output = text[:max_chars]
        if len(text) > max_chars:
            output += "..."

    elif operation == "json_extract":
        field_name = params.get("field", "")
        try:
            data = json.loads(text)
            output = str(data.get(field_name, text))
        except (json.JSONDecodeError, AttributeError):
            output = text

    elif operation == "regex":
        pattern = params.get("pattern", "")
        replacement = params.get("replacement", "")
        try:
            output = re.sub(pattern, replacement, text)
        except re.error:
            output = text

    elif operation == "template":
        template = params.get("template", "{text}")
        output = template.replace("{text}", text)
        for key, val in state.items():
            output = output.replace(f"{{{key}}}", str(val))

    elif operation == "word_count":
        count = len(text.split())
        output = f"Word count: {count}"

    elif operation == "combine":
        separator = params.get("separator", "\n\n")
        extra = params.get("extra_text", "")
        output = f"{text}{separator}{extra}"

    else:
        output = text

    return output, {"operation": operation, "input_length": len(text), "output_length": len(output)}


async def _execute_output_node(
    node: ChainNode, state: dict, accumulated: str
) -> tuple[str, dict]:
    """
    Output Node — Format and return the final output.
    """
    config = node.config
    fmt = config.get("format", "text")
    text = accumulated or ""

    if fmt == "json":
        try:
            # Try to parse as JSON for pretty formatting
            data = json.loads(text)
            output = json.dumps(data, indent=2, ensure_ascii=False)
        except (json.JSONDecodeError, TypeError):
            output = json.dumps({"result": text}, indent=2, ensure_ascii=False)

    elif fmt == "markdown":
        output = f"## Chain Output\n\n{text}"

    else:
        output = text

    return output, {"format": fmt, "output_length": len(output)}


async def _execute_condition_node(
    node: ChainNode, state: dict, accumulated: str
) -> tuple[str, dict]:
    """
    Condition Node — Evaluate a condition and return "true" or "false".

    The chain engine uses the output to determine which branch to follow.
    """
    config = node.config
    condition_type = config.get("condition_type", "not_empty")
    value = config.get("value", "")
    text = accumulated or ""

    result = False

    if condition_type == "contains":
        result = value.lower() in text.lower()

    elif condition_type == "not_empty":
        result = len(text.strip()) > 0

    elif condition_type == "length_gt":
        try:
            result = len(text) > int(value)
        except ValueError:
            result = False

    elif condition_type == "length_lt":
        try:
            result = len(text) < int(value)
        except ValueError:
            result = False

    elif condition_type == "regex_match":
        try:
            result = bool(re.search(value, text))
        except re.error:
            result = False

    elif condition_type == "equals":
        result = text.strip().lower() == value.strip().lower()

    branch = "true" if result else "false"

    return text, {
        "condition_type": condition_type,
        "condition_value": value,
        "result": result,
        "branch": branch,
    }


# Executor registry
_NODE_EXECUTORS = {
    "prompt": _execute_prompt_node,
    "llm": _execute_llm_node,
    "retriever": _execute_retriever_node,
    "transform": _execute_transform_node,
    "output": _execute_output_node,
    "condition": _execute_condition_node,
}


# ============================================================
# Chain Engine — DAG Execution
# ============================================================

class ChainEngine:
    """
    Executes chains as directed acyclic graphs.

    Execution flow:
    1. Build adjacency list from connections
    2. Topological sort for execution order
    3. Execute each node in order, passing state forward
    4. Handle condition nodes (branching)
    5. Collect results per node
    """

    def _build_graph(
        self, nodes: list[ChainNode], connections: list[ChainConnection]
    ) -> tuple[dict, dict, dict]:
        """
        Build graph structures from nodes and connections.

        Returns:
            - adjacency: node_id → list of (target_id, label)
            - reverse_adj: node_id → list of source_id
            - node_map: node_id → ChainNode
        """
        node_map = {n.id: n for n in nodes}
        adjacency = defaultdict(list)
        reverse_adj = defaultdict(list)

        for conn in connections:
            adjacency[conn.from_node].append((conn.to_node, conn.label))
            reverse_adj[conn.to_node].append(conn.from_node)

        return dict(adjacency), dict(reverse_adj), node_map

    def _topological_sort(
        self, node_map: dict, adjacency: dict, reverse_adj: dict
    ) -> list[str]:
        """
        Topological sort using Kahn's algorithm.

        Returns execution order as list of node IDs.
        """
        in_degree = {nid: 0 for nid in node_map}
        for nid, sources in reverse_adj.items():
            in_degree[nid] = len(sources)

        # Start with nodes that have no incoming edges
        queue = [nid for nid, deg in in_degree.items() if deg == 0]
        order = []

        while queue:
            # Sort queue for deterministic ordering
            queue.sort()
            current = queue.pop(0)
            order.append(current)

            for target_id, _label in adjacency.get(current, []):
                in_degree[target_id] -= 1
                if in_degree[target_id] == 0:
                    queue.append(target_id)

        if len(order) != len(node_map):
            # Cycle detected — add remaining nodes
            remaining = [nid for nid in node_map if nid not in order]
            order.extend(remaining)

        return order

    async def execute(
        self,
        chain: ChainConfig,
        input_data: dict,
    ) -> ChainRunResult:
        """
        Execute a complete chain.

        Args:
            chain: Chain configuration with nodes and connections
            input_data: Initial input data (accessible via {input} in templates)

        Returns:
            ChainRunResult with per-node results and final output
        """
        if not chain.nodes:
            return ChainRunResult(
                chain_id=chain.id,
                status="error",
                final_output="Chain has no nodes",
                node_results=[],
            )

        # Build graph
        adjacency, reverse_adj, node_map = self._build_graph(
            chain.nodes, chain.connections
        )

        # Determine execution order
        exec_order = self._topological_sort(node_map, adjacency, reverse_adj)

        # Execution state
        state = {**input_data}
        node_outputs: dict[str, str] = {}  # node_id → output text
        node_results: list[NodeExecutionResult] = []
        skipped_nodes: set[str] = set()
        total_tokens = 0
        total_cost = 0.0
        total_start = time.time()

        # Execute nodes in topological order
        for node_id in exec_order:
            if node_id in skipped_nodes:
                node_results.append(NodeExecutionResult(
                    node_id=node_id,
                    node_type=node_map[node_id].type if node_id in node_map else "unknown",
                    status="skipped",
                ))
                continue

            node = node_map.get(node_id)
            if not node:
                continue

            executor = _NODE_EXECUTORS.get(node.type)
            if not executor:
                node_results.append(NodeExecutionResult(
                    node_id=node_id,
                    node_type=node.type,
                    status="error",
                    error=f"Unknown node type: {node.type}",
                ))
                continue

            # Collect input from predecessor nodes
            predecessors = reverse_adj.get(node_id, [])
            if predecessors:
                # Combine outputs from all predecessors
                pred_outputs = [
                    node_outputs[pid]
                    for pid in predecessors
                    if pid in node_outputs
                ]
                accumulated = "\n\n".join(pred_outputs) if pred_outputs else ""
            else:
                # Root node — use input_data
                accumulated = input_data.get("input", "")

            # Execute node
            start_time = time.time()
            try:
                output, metadata = await executor(node, state, accumulated)
                latency_ms = int((time.time() - start_time) * 1000)

                # Track tokens/cost from LLM nodes
                if node.type == "llm":
                    total_tokens += metadata.get("tokens_total", 0)
                    total_cost += metadata.get("cost_usd", 0.0)

                node_outputs[node_id] = output

                node_results.append(NodeExecutionResult(
                    node_id=node_id,
                    node_type=node.type,
                    status="success",
                    output=output[:2000] if output else "",  # Truncate for storage
                    latency_ms=latency_ms,
                    metadata=metadata,
                ))

                # Handle condition branching
                if node.type == "condition":
                    branch = metadata.get("branch", "true")
                    # Find connected nodes and skip the wrong branch
                    for target_id, label in adjacency.get(node_id, []):
                        if label and label != branch:
                            # Skip this branch and all its descendants
                            self._mark_skip(target_id, adjacency, skipped_nodes)

            except Exception as e:
                latency_ms = int((time.time() - start_time) * 1000)
                node_outputs[node_id] = f"Error: {str(e)}"

                node_results.append(NodeExecutionResult(
                    node_id=node_id,
                    node_type=node.type,
                    status="error",
                    error=str(e),
                    latency_ms=latency_ms,
                ))

        total_latency = int((time.time() - total_start) * 1000)

        # Find final output (last output node, or last executed node)
        final_output = ""
        for nr in reversed(node_results):
            if nr.status == "success" and nr.output:
                if nr.node_type == "output":
                    final_output = nr.output
                    break
        if not final_output:
            # Fallback to last successful node
            for nr in reversed(node_results):
                if nr.status == "success" and nr.output:
                    final_output = nr.output
                    break

        # Determine overall status
        errors = [nr for nr in node_results if nr.status == "error"]
        if errors and not final_output:
            status = "error"
        elif errors:
            status = "partial"
        else:
            status = "success"

        return ChainRunResult(
            chain_id=chain.id,
            status=status,
            final_output=final_output,
            node_results=node_results,
            total_latency_ms=total_latency,
            total_tokens=total_tokens,
            total_cost_usd=round(total_cost, 6),
        )

    def _mark_skip(
        self, node_id: str, adjacency: dict, skipped: set
    ) -> None:
        """Recursively mark a node and its descendants as skipped."""
        if node_id in skipped:
            return
        skipped.add(node_id)
        for target_id, _ in adjacency.get(node_id, []):
            self._mark_skip(target_id, adjacency, skipped)

    async def execute_stream(
        self,
        chain: ChainConfig,
        input_data: dict,
    ) -> AsyncGenerator[str, None]:
        """
        Stream chain execution progress as SSE events.

        Events:
        - node_start: Node execution started
        - node_complete: Node finished with result
        - node_error: Node failed
        - chain_complete: Entire chain finished
        """
        import json as json_mod

        if not chain.nodes:
            yield f"data: {json_mod.dumps({'type': 'error', 'message': 'Chain has no nodes'})}\n\n"
            return

        adjacency, reverse_adj, node_map = self._build_graph(
            chain.nodes, chain.connections
        )
        exec_order = self._topological_sort(node_map, adjacency, reverse_adj)

        state = {**input_data}
        node_outputs = {}
        skipped_nodes = set()
        all_results = []
        total_start = time.time()

        for node_id in exec_order:
            node = node_map.get(node_id)
            if not node:
                continue

            if node_id in skipped_nodes:
                yield f"data: {json_mod.dumps({'type': 'node_skipped', 'node_id': node_id, 'node_type': node.type})}\n\n"
                continue

            # Emit start event
            yield f"data: {json_mod.dumps({'type': 'node_start', 'node_id': node_id, 'node_type': node.type, 'label': node.label or node.type})}\n\n"

            executor = _NODE_EXECUTORS.get(node.type)
            if not executor:
                yield f"data: {json_mod.dumps({'type': 'node_error', 'node_id': node_id, 'error': f'Unknown type: {node.type}'})}\n\n"
                continue

            # Collect predecessor outputs
            predecessors = reverse_adj.get(node_id, [])
            if predecessors:
                pred_outputs = [node_outputs[pid] for pid in predecessors if pid in node_outputs]
                accumulated = "\n\n".join(pred_outputs) if pred_outputs else ""
            else:
                accumulated = input_data.get("input", "")

            start_time = time.time()
            try:
                output, metadata = await executor(node, state, accumulated)
                latency_ms = int((time.time() - start_time) * 1000)
                node_outputs[node_id] = output

                yield f"data: {json_mod.dumps({'type': 'node_complete', 'node_id': node_id, 'node_type': node.type, 'output_preview': (output or '')[:500], 'latency_ms': latency_ms, 'metadata': metadata})}\n\n"

                # Handle condition branching
                if node.type == "condition":
                    branch = metadata.get("branch", "true")
                    for target_id, label in adjacency.get(node_id, []):
                        if label and label != branch:
                            self._mark_skip(target_id, adjacency, skipped_nodes)

                all_results.append({"node_id": node_id, "status": "success"})

            except Exception as e:
                latency_ms = int((time.time() - start_time) * 1000)
                node_outputs[node_id] = f"Error: {str(e)}"

                yield f"data: {json_mod.dumps({'type': 'node_error', 'node_id': node_id, 'error': str(e), 'latency_ms': latency_ms})}\n\n"
                all_results.append({"node_id": node_id, "status": "error"})

        total_latency = int((time.time() - total_start) * 1000)

        # Find final output
        final_output = ""
        for node_id in reversed(exec_order):
            if node_id in node_outputs and node_id not in skipped_nodes:
                node = node_map.get(node_id)
                if node and node.type == "output":
                    final_output = node_outputs[node_id]
                    break
        if not final_output:
            for node_id in reversed(exec_order):
                if node_id in node_outputs and node_id not in skipped_nodes:
                    final_output = node_outputs[node_id]
                    break

        yield f"data: {json_mod.dumps({'type': 'chain_complete', 'final_output': (final_output or '')[:2000], 'total_latency_ms': total_latency})}\n\n"


# Singleton
chain_engine = ChainEngine()
