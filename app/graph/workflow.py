from langgraph.graph import StateGraph, END
from app.core.state import GraphState
from app.graph.nodes import retrieve_context, extract_sow

# 1. Initialize the graph using your state structure
workflow = StateGraph(GraphState)

# 2. Add the nodes to the graph
workflow.add_node("retrieve_context", retrieve_context)
workflow.add_node("extract_sow", extract_sow)

# 3. Define the starting edge
workflow.set_entry_point("retrieve_context")

# 4. Define the sequential edge
workflow.add_edge("retrieve_context", "extract_sow")

# 5. Define the finishing edge
workflow.add_edge("extract_sow", END)

# 6. Compile the graph into an executable variable
sow_app = workflow.compile()