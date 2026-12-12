from operator import add  # joins two lists
from typing import Annotated  # lets us attach a rule to a field
from typing_extensions import TypedDict  # describes the state
from langgraph.graph import StateGraph, START, END  # the graph builder

class Trip(TypedDict):  # the shared notepad
    budget: int  # no rule: a new value replaces the old one
    notes: Annotated[list[str], add]  # rule: new notes are added to the list

def ask_city(state: Trip):  # step one
    return {"notes": ["city: Lisbon"], "budget": 500}  # add a note, set the budget

def ask_dates(state: Trip):  # step two
    return {"notes": ["dates: 3 days"], "budget": 900}  # add a note, replace the budget

builder = StateGraph(Trip)  # start the graph
builder.add_sequence([ask_city, ask_dates])  # the two steps, in order
builder.add_edge(START, "ask_city")  # begin here
graph = builder.compile()  # make it runnable

print(graph.invoke({"budget": 0, "notes": []}))  # both notes stay, the budget is replaced
