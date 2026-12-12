from langchain.chat_models import init_chat_model  # loads a chat model
from langchain.tools import tool  # turns a function into a tool
from langgraph.graph import StateGraph, MessagesState, START  # a ready state that holds messages
from langgraph.prebuilt import ToolNode, tools_condition  # runs tools, and checks if one is wanted

@tool  # the model may call this function
def get_weather(city: str) -> str:
    """Get the weather for a city."""  # the model reads this label
    return f"It is sunny in {city}."  # pretend weather

model = init_chat_model("ollama:qwen3.5:4b", reasoning=False)  # a free local model, thinking off
model = model.bind_tools([get_weather])  # tell the model about the tool

def think(state: MessagesState):  # the model's turn
    return {"messages": [model.invoke(state["messages"])]}  # add its reply

builder = StateGraph(MessagesState)  # start the graph
builder.add_node("think", think)  # the model step
builder.add_node("tools", ToolNode([get_weather]))  # the tool step
builder.add_edge(START, "think")  # the model goes first
builder.add_conditional_edges("think", tools_condition)  # tool wanted? go to tools, else stop
builder.add_edge("tools", "think")  # the loop: back to the model
graph = builder.compile()  # make it runnable

for m in graph.invoke({"messages": [("user", "Weather in Lisbon?")]})["messages"]:  # run it
    m.pretty_print()  # show every message
