from typing_extensions import TypedDict  # describes the state
from langgraph.graph import StateGraph, START  # the graph builder
from langgraph.checkpoint.sqlite import SqliteSaver  # saves the state in a file

class Trip(TypedDict):  # the shared notepad
    visits: int  # how many times this booking was opened

def count(state: Trip):  # one step
    return {"visits": state.get("visits", 0) + 1}  # one more visit

builder = StateGraph(Trip)  # start the graph
builder.add_node("count", count)  # the step
builder.add_edge(START, "count")  # begin here

with SqliteSaver.from_conn_string("bookings.db") as saver:  # the file that survives a restart
    graph = builder.compile(checkpointer=saver)  # save after every step
    config = {"configurable": {"thread_id": "emma"}}  # whose booking this is
    print(graph.invoke({}, config))  # run the program again and the number goes up
