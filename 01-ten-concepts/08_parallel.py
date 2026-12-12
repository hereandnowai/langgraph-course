from operator import add  # joins lists
from typing import Annotated  # attaches a rule to a field
from typing_extensions import TypedDict  # describes the state
from langgraph.graph import StateGraph, START  # the graph builder
from langgraph.types import Send  # starts many copies of one step

class Search(TypedDict):  # the shared notepad
    cities: list[str]  # what to check
    results: Annotated[list[str], add]  # every check adds one line

def check(job: dict):  # one worker checks one city
    return {"results": [f"{job['city']}: rooms free"]}  # pretend result

def split(state: Search):  # one job for every city
    return [Send("check", {"city": c}) for c in state["cities"]]  # all start together

builder = StateGraph(Search)  # start the graph
builder.add_node("check", check)  # the worker
builder.add_conditional_edges(START, split, ["check"])  # fan out
graph = builder.compile()  # make it runnable

print(graph.invoke({"cities": ["Lisbon", "Paris", "Tokyo"]})["results"])  # three answers
