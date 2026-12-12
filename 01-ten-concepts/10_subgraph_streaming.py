from typing_extensions import TypedDict  # describes the state
from langgraph.graph import StateGraph, START  # the graph builder

class Trip(TypedDict):  # the shared notepad
    city: str  # where we go
    hotel: str  # the chosen hotel
    flight: str  # the chosen flight

def find_hotel(state: Trip):  # a step
    return {"hotel": f"Hotel in {state['city']}"}  # pretend hotel

def find_flight(state: Trip):  # a step
    return {"flight": f"Flight to {state['city']}"}  # pretend flight

small = StateGraph(Trip)  # a small graph of its own
small.add_sequence([find_hotel, find_flight])  # its two steps
small.add_edge(START, "find_hotel")  # its beginning

big = StateGraph(Trip)  # the main graph
big.add_node("planner", small.compile())  # the small graph is one step here
big.add_edge(START, "planner")  # begin here
graph = big.compile()  # make it runnable

stream = graph.stream({"city": "Lisbon"}, stream_mode="updates", subgraphs=True)  # watch live
for update in stream:  # each step, the moment it finishes
    print(update)  # one line per finished step
