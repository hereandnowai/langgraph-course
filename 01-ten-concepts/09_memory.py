from typing_extensions import TypedDict  # describes the state
from langgraph.graph import StateGraph, START  # the graph builder
from langgraph.store.memory import InMemoryStore  # facts that last across conversations
from langgraph.runtime import Runtime  # gives a step access to the store

class Chat(TypedDict):  # the notepad for one conversation
    seat: str  # the seat the visitor wants, or empty
    reply: str  # what we answer

def remember(state: Chat, runtime: Runtime):  # one step
    if state["seat"]:  # the visitor told us a seat
        runtime.store.put(("emma",), "seat", {"value": state["seat"]})  # save it for later
    saved = runtime.store.get(("emma",), "seat")  # look it up
    return {"reply": f"Your seat: {saved.value['value']}" if saved else "No seat saved"}  # answer

builder = StateGraph(Chat)  # start the graph
builder.add_node("remember", remember)  # the step
builder.add_edge(START, "remember")  # begin here
graph = builder.compile(store=InMemoryStore())  # attach the long-term memory

print(graph.invoke({"seat": "window"})["reply"])  # first conversation
print(graph.invoke({"seat": ""})["reply"])  # a new one still knows
