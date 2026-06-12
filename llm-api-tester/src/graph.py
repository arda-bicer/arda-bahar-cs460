"""Assemble the LangGraph state machine for the testing pipeline.

    generate -> execute -> analyze -> debug -> refine -> (loop to execute | END)

The refine -> execute edge is a genuine cycle: failures in one round seed
targeted follow-up tests in the next, bounded by `max_iterations`.
"""
from __future__ import annotations

from typing import Optional

from langgraph.graph import END, StateGraph

from .config import Config
from .generation import TestGenerator
from .llm import LLMClient
from .nodes import (
    PipelineState,
    analyze_node,
    debug_node,
    execute_node,
    generate_node,
    refine_node,
    should_continue,
)
from .spec_loader import Operation


def build_graph():
    g = StateGraph(PipelineState)
    g.add_node("generate", generate_node)
    g.add_node("execute", execute_node)
    g.add_node("analyze", analyze_node)
    g.add_node("debug", debug_node)
    g.add_node("refine", refine_node)

    g.set_entry_point("generate")
    g.add_edge("generate", "execute")
    g.add_edge("execute", "analyze")
    g.add_edge("analyze", "debug")
    g.add_edge("debug", "refine")
    g.add_conditional_edges("refine", should_continue, {"continue": "execute", "end": END})
    return g.compile()


def run_pipeline(
    base_url: str,
    ops: list[Operation],
    cfg: Optional[Config] = None,
    llm: Optional[LLMClient] = None,
) -> PipelineState:
    cfg = cfg or Config()
    llm = llm or LLMClient(cfg)
    generator = TestGenerator(llm)
    graph = build_graph()

    initial: PipelineState = {
        "base_url": base_url,
        "ops": ops,
        "ops_by_key": {(op.method, op.path): op for op in ops},
        "generator": generator,
        "llm": llm,
        "timeout": cfg.request_timeout,
        "max_iterations": cfg.max_iterations,
        "iteration": 0,
        "pending": [],
        "batch_results": [],
        "results": [],
        "insights": [],
    }
    # recursion_limit guards the cyclic graph
    return graph.invoke(initial, config={"recursion_limit": 50})
