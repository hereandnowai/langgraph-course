from typing_extensions import TypedDict  # describes what the graph remembers
from langgraph.graph import StateGraph, START, END  # the graph builder, and its start and end

class Trip(TypedDict):  # the state: the shared notepad of the graph
    city: str  # where we go
    reply: str  # what Caramel AI says

def greet(state: Trip):  # a node: one step of work
    return {"reply": f"Great choice, {state['city']}!"}  # write the reply on the notepad

builder = StateGraph(Trip)  # start an empty graph
builder.add_node("greet", greet)  # add the step
builder.add_edge(START, "greet")  # an edge: begin with greet
builder.add_edge("greet", END)  # then stop
graph = builder.compile()  # make it runnable

print(graph.invoke({"city": "Lisbon"}))  # run it
