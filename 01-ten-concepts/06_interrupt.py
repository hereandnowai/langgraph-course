from typing_extensions import TypedDict  # describes the state
from langgraph.graph import StateGraph, START  # the graph builder
from langgraph.checkpoint.memory import InMemorySaver  # needed to pause and continue
from langgraph.types import interrupt, Command  # pause, and resume

class Trip(TypedDict):  # the shared notepad
    status: str  # what happened to the booking

def book(state: Trip):  # the booking step
    answer = interrupt("Book Lisbon for 900 euros? yes or no")  # stop here and ask a person
    return {"status": "booked" if answer == "yes" else "cancelled"}  # act on the answer

builder = StateGraph(Trip)  # start the graph
builder.add_node("book", book)  # the step
builder.add_edge(START, "book")  # begin here
graph = builder.compile(checkpointer=InMemorySaver())  # remember where we paused
config = {"configurable": {"thread_id": "emma"}}  # whose booking this is

print(graph.invoke({"status": "new"}, config)["__interrupt__"][0].value)  # ask the person
print(graph.invoke(Command(resume="yes"), config))  # the person says yes, the graph continues
