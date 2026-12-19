# -*- coding: utf-8 -*-
"""Central supervisor and component-agent runtime for ShuYing."""

from .contracts import AgentComponent, AgentRequirements, AgentTaskRequest, AgentTaskStatus

__all__ = [
    "AgentComponent",
    "AgentRequirements",
    "AgentTaskRequest",
    "AgentTaskStatus",
    "WorkbenchAgentRuntime",
    "create_workbench_agent_runtime",
]


def __getattr__(name):
    if name in {"WorkbenchAgentRuntime", "create_workbench_agent_runtime"}:
        from .workbench_bridge import WorkbenchAgentRuntime, create_workbench_agent_runtime

        globals()["WorkbenchAgentRuntime"] = WorkbenchAgentRuntime
        globals()["create_workbench_agent_runtime"] = create_workbench_agent_runtime
        return globals()[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
