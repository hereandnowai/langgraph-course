from typing_extensions import TypedDict  # describes the state
from langgraph.graph import StateGraph, START, END  # the graph builder

class Ask(TypedDict):  # the shared notepad
    question: str  # what the visitor typed
    answer: str  # what comes back

def weather(state: Ask):  # one path
    return {"answer": "Weather desk here."}  # its answer

def booking(state: Ask):  # another path
    return {"answer": "Booking desk here."}  # its answer

def choose(state: Ask):  # the signpost: returns the name of the next step
    return "booking" if "book" in state["question"].lower() else "weather"  # a simple rule

builder = StateGraph(Ask)  # start the graph
builder.add_node("weather", weather)  # first desk
builder.add_node("booking", booking)  # second desk
builder.add_conditional_edges(START, choose, ["weather", "booking"])  # the fork in the road
graph = builder.compile()  # make it runnable

print(graph.invoke({"question": "Please book Lisbon"})["answer"])  # goes to booking
print(graph.invoke({"question": "Is it sunny?"})["answer"])  # goes to weather
