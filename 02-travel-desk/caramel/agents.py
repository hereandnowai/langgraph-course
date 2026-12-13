# File 4 of 10: the specialist agents. Each is a small graph: think, use a tool, think again.
import os  # reads settings from the environment
from langchain.chat_models import init_chat_model  # loads a chat model by name
from langchain_core.messages import AIMessage  # a message written by the AI
from langgraph.errors import GraphRecursionError  # raised when a loop runs too long
from langgraph.graph import StateGraph, MessagesState, START  # the graph parts
from langgraph.prebuilt import ToolNode, tools_condition  # runs tools; checks if one is wanted
from caramel.state import Trip  # file 1: the trip request
from caramel.tools import get_weather, find_hotels  # file 2: the tools

MODEL = os.getenv("CARAMEL_MODEL", "ollama:qwen3.5:4b")  # free and local; change it here
model = init_chat_model(MODEL, reasoning=False, temperature=0,  # thinking off, steady answers
                        num_predict=500)  # a cap on every answer's length: no runaway output


def make_specialist(tools: list, job: str):  # builds one agent from its tools and its job
    brain = model.bind_tools(tools)  # tell the model which tools it has

    def think(state: MessagesState):  # the model's turn
        return {"messages": [brain.invoke([("system", job)] + state["messages"])]}  # job first

    g = StateGraph(MessagesState)  # a small graph of its own
    g.add_node("think", think)  # the model step
    g.add_node("tools", ToolNode(tools))  # the tool step
    g.add_edge(START, "think")  # the model goes first
    g.add_conditional_edges("think", tools_condition)  # a tool wanted? go to tools, else stop
    g.add_edge("tools", "think")  # the loop: back to the model with the result
    return g.compile()  # a finished agent, ready to be one step of a bigger graph


WEATHER_JOB = ("You are Caramel AI's weather agent. Call get_weather once, then sum up the "  # part 1
               "forecast in two short sentences, using only its words and numbers.")  # part 2
HOTEL_JOB = ("You are Caramel AI's hotel agent. Call find_hotels once. The list is best "  # part 1
             "match first: recommend the first hotel in one sentence, and say why.")  # part 2
weather_agent = make_specialist([get_weather], WEATHER_JOB)  # agent one: the weather
hotel_agent = make_specialist([find_hotels], HOTEL_JOB)  # agent two: the hotels


def run_agent(agent, question: str) -> list:  # runs a specialist; a runaway loop can't hang us
    start = {"messages": [("user", question)]}  # the task, as a chat message
    try:  # the normal case
        return agent.invoke(start, {"recursion_limit": 8})["messages"]  # at most 8 steps
    except GraphRecursionError:  # it kept calling tools without answering
        return [AIMessage("Sorry, this agent could not finish. Please try again.")]  # say so


def weather_step(trip: Trip):  # one weather task, started by the supervisor with Send
    q = f"Weather in {trip['city']} from {trip['check_in']} for {trip['nights']} nights?"  # task
    said = run_agent(weather_agent, q)  # the agent loop runs to its answer
    return {"reports": {"weather": said[-1].content}}  # its answer, on the shared notepad


def hotel_step(trip: Trip):  # one hotel task, started by the supervisor with Send
    q = f"Hotel in {trip['city']}, max {trip['max_price']} euros, likes: {trip['likes']}"  # task
    said = run_agent(hotel_agent, q)  # the agent loop runs to its answer
    data = [m.artifact for m in said if getattr(m, "artifact", None)]  # the tool's real data
    fits = [h for h in (data[-1] if data else []) if h["price_eur"] <= trip["max_price"]  # code
            and h["city"].lower() == trip["city"].lower()]  # ...checks the budget and the city
    best = fits[0] if fits else {}  # the best match, straight from the hotel list
    return {"reports": {"hotel": said[-1].content}, "hotel": best}  # the answer and the hotel
