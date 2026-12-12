from typing_extensions import TypedDict  # describes the state
from langgraph.graph import StateGraph, START  # the graph builder
from langgraph.checkpoint.memory import InMemorySaver  # keeps every past step

class Trip(TypedDict):  # the shared notepad
    city: str  # where we go
    plan: str  # the plan made from the city

def pick(state: Trip):  # step one
    return {"city": "Lisbon"}  # first choice

def make_plan(state: Trip):  # step two
    return {"plan": f"Three days in {state['city']}"}  # plan from the city

builder = StateGraph(Trip)  # start the graph
builder.add_sequence([pick, make_plan])  # two steps
builder.add_edge(START, "pick")  # begin here
graph = builder.compile(checkpointer=InMemorySaver())  # save every step
config = {"configurable": {"thread_id": "emma"}}  # whose trip this is
print(graph.invoke({}, config))  # the first run

history = graph.get_state_history(config)  # every saved moment, newest first
past = next(s for s in history if s.next == ("make_plan",))  # the moment before the plan
fork = graph.update_state(past.config, {"city": "Tokyo"})  # go back and change the city
print(graph.invoke(None, fork))  # continue from there
