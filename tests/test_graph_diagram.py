"""Offline checks for the read-only compiled LangGraph architecture view."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from grounded_travel_planner.adapters import NoOpTraceSink
from grounded_travel_planner.agents import ChatAgent, CoordinatorAgent, PlannerAgent
from grounded_travel_planner.config import RuntimeConfig
from grounded_travel_planner.service import TravelPlannerService
from grounded_travel_planner.ui.graph_diagram import (
    DiagramEdge,
    DiagramNode,
    compiled_graph_svg,
    render_topology_svg,
    topology_from_compiled_graph,
)


class NoCallModel:
    """A provider double that proves diagram rendering never invokes a model."""

    model_name = "coordinator-test-model"

    def generate_structured(self, *args: Any, **kwargs: Mapping[str, Any]) -> Any:
        raise AssertionError("The graph inspection page must not invoke a model")


class NoCallSearch:
    """A provider double that proves diagram rendering never searches."""

    def search_places(self, *args: Any, **kwargs: Mapping[str, Any]) -> list[Any]:
        raise AssertionError("The graph inspection page must not call Tavily")


def _service() -> TravelPlannerService:
    config = RuntimeConfig()
    return TravelPlannerService(
        CoordinatorAgent(NoCallModel()),
        PlannerAgent(NoCallModel()),
        ChatAgent(NoCallModel()),
        search=NoCallSearch(),
        trace_sink=NoOpTraceSink(),
        config=config,
    )


def test_svg_copies_compiled_topology_including_repair_loop() -> None:
    service = _service()
    nodes, edges = topology_from_compiled_graph(service.graph)
    identifiers = {node.identifier for node in nodes}
    edge_pairs = {(edge.source, edge.target, edge.conditional) for edge in edges}
    svg = compiled_graph_svg(service.graph)

    assert {
        "__start__",
        "coordinator_route",
        "planner_prepare",
        "search_tools",
        "planner_delegate",
        "validate_candidate",
        "chat_respond",
        "__end__",
    } <= identifiers
    assert ("coordinator_route", "planner_prepare", True) in edge_pairs
    assert ("coordinator_route", "chat_respond", True) in edge_pairs
    assert ("planner_prepare", "search_tools", True) in edge_pairs
    assert ("search_tools", "planner_delegate", True) in edge_pairs
    assert ("search_tools", "chat_respond", True) in edge_pairs
    assert ("planner_delegate", "validate_candidate", True) in edge_pairs
    assert ("validate_candidate", "chat_respond", False) in edge_pairs
    assert ("chat_respond", "__end__", True) in edge_pairs
    assert "Coordinator" in svg
    assert "Chat" in svg
    assert "Search tools" in svg
    assert "stroke-dasharray" in svg


def test_svg_escapes_dynamic_graph_labels() -> None:
    svg = render_topology_svg(
        [
            DiagramNode(
                identifier="<unknown>",
                label="<script>alert(1)</script>",
                description="A & B < C",
                kind="boundary",
            )
        ],
        [DiagramEdge("<unknown>", "<unknown>", False)],
    )

    assert "<script>" not in svg
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in svg
    assert "A &amp; B &lt; C" in svg
