# from langgraph.graph import END, START, StateGraph
# from langgraph.checkpoint.memory import MemorySaver
# from state import State
# import config
# from agents.agent1_extraction   import agent1_extraction
# from agents.agent2_enrichment   import agent2_enrichment, agent2_qa_merge
# from agents.agent3_normalizer   import agent3_normalizer
# from agents.agent4_generator    import agent4_generator
# from agents.agent5_validator    import agent5_validator
# from agents.orchestration_agent import orchestration_agent, write_escalation_report

# # -- Routing -------------------------------------------------------------------

# def after_extraction(s: State):
#     return "agent2_enrichment" if not s.get("error") else END

# def after_enrichment(s: State):
#     if s.get("error"):             return END
#     return "agent2_qa_merge" if s.get("questions") else "agent3_normalizer"

# def after_qa_merge(s: State):
#     return END if s.get("error") else "agent3_normalizer"

# def after_generation(s: State):
#     return END if s.get("error") else "agent5_validator"

# def after_validation(s: State):
#     if s["decision"] in ("PASS", "WARN"):              return "orchestration_agent"
#     if s.get("retries", 0) < config.MAX_RETRY_LOOPS:  return "agent4_generator"
#     write_escalation_report(s)
#     return END

# # -- Build ---------------------------------------------------------------------

# def build():
#     g = StateGraph(State)
#     g.add_node("agent1_extraction",   agent1_extraction)
#     g.add_node("agent2_enrichment",   agent2_enrichment)
#     g.add_node("agent2_qa_merge",     agent2_qa_merge)
#     g.add_node("agent3_normalizer",   agent3_normalizer)
#     g.add_node("agent4_generator",    agent4_generator)
#     g.add_node("agent5_validator",    agent5_validator)
#     g.add_node("orchestration_agent", orchestration_agent)

#     g.add_edge(START, "agent1_extraction")
#     g.add_conditional_edges("agent1_extraction", after_extraction,
#                             {"agent2_enrichment": "agent2_enrichment", END: END})
#     g.add_conditional_edges("agent2_enrichment", after_enrichment,
#                             {"agent2_qa_merge": "agent2_qa_merge",
#                              "agent3_normalizer": "agent3_normalizer", END: END})
#     g.add_conditional_edges("agent2_qa_merge", after_qa_merge,
#                             {"agent3_normalizer": "agent3_normalizer", END: END})
#     g.add_edge("agent3_normalizer", "agent4_generator")
#     g.add_conditional_edges("agent4_generator", after_generation,
#                             {"agent5_validator": "agent5_validator", END: END})
#     g.add_conditional_edges("agent5_validator", after_validation,
#                             {"orchestration_agent": "orchestration_agent",
#                              "agent4_generator": "agent4_generator", END: END})
#     g.add_edge("orchestration_agent", END)

#     return g.compile(checkpointer=MemorySaver(), interrupt_before=["agent2_qa_merge"])

# graph = build()

from langgraph.graph import END, START, StateGraph
from langgraph.checkpoint.memory import MemorySaver
from state import State
import config
from agents.agent1_extraction   import agent1_extraction
from agents.agent2_enrichment   import agent2_enrichment, agent2_qa_merge
from agents.agent3_normalizer   import agent3_normalizer
from agents.agent4_generator    import agent4_generator
from agents.agent5_validator    import agent5_validator
from agents.agent6_improver     import agent6_improver
from agents.orchestration_agent import orchestration_agent

# -- Routing -------------------------------------------------------------------

def after_extraction(s: State):
    return "agent2_enrichment" if not s.get("error") else END

def after_enrichment(s: State):
    if s.get("error"):             return END
    return "agent2_qa_merge" if s.get("questions") else "agent3_normalizer"

def after_qa_merge(s: State):
    return END if s.get("error") else "agent3_normalizer"

def after_generation(s: State):
    return END if s.get("error") else "agent5_validator"

def after_validation(s: State):
    """
    Route after agent5 validates the generated Terraform files.

    Agent 6 always runs — it attempts to fix errors and harden the config
    regardless of the Agent 5 decision (PASS / WARN / FAIL).
    This gives every run a best-effort improvement pass.
    """
    return "agent6_improver"


def after_improvement(s: State):
    """
    Route after agent6 has applied improvements.

    Always delivers to the orchestration agent so the bundle is always
    produced. If the decision is still FAIL after agent6's best effort,
    the orchestration agent writes the escalation report alongside the
    (partially-improved) files.
    """
    return "orchestration_agent"


# -- Build ---------------------------------------------------------------------

def build():
    g = StateGraph(State)
    g.add_node("agent1_extraction",   agent1_extraction)
    g.add_node("agent2_enrichment",   agent2_enrichment)
    g.add_node("agent2_qa_merge",     agent2_qa_merge)
    g.add_node("agent3_normalizer",   agent3_normalizer)
    g.add_node("agent4_generator",    agent4_generator)
    g.add_node("agent5_validator",    agent5_validator)
    g.add_node("agent6_improver",     agent6_improver)
    g.add_node("orchestration_agent", orchestration_agent)

    g.add_edge(START, "agent1_extraction")
    g.add_conditional_edges("agent1_extraction", after_extraction,
                            {"agent2_enrichment": "agent2_enrichment", END: END})
    g.add_conditional_edges("agent2_enrichment", after_enrichment,
                            {"agent2_qa_merge": "agent2_qa_merge",
                             "agent3_normalizer": "agent3_normalizer", END: END})
    g.add_conditional_edges("agent2_qa_merge", after_qa_merge,
                            {"agent3_normalizer": "agent3_normalizer", END: END})
    g.add_edge("agent3_normalizer", "agent4_generator")
    g.add_conditional_edges("agent4_generator", after_generation,
                            {"agent5_validator": "agent5_validator", END: END})
    # Agent 5 → Agent 6 (always — improvement pass regardless of decision)
    g.add_conditional_edges("agent5_validator", after_validation,
                            {"agent6_improver": "agent6_improver"})
    # Agent 6 → Orchestration (always — deliver whatever was improved)
    g.add_conditional_edges("agent6_improver", after_improvement,
                            {"orchestration_agent": "orchestration_agent"})
    g.add_edge("orchestration_agent", END)

    return g.compile(checkpointer=MemorySaver(), interrupt_before=["agent2_qa_merge"])

graph = build()