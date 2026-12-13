# File 7 of 10: the whole travel desk as one graph, saved to disk so it survives a restart.
import sqlite3  # the database built into Python
from pathlib import Path  # folder paths
from langgraph.checkpoint.sqlite import SqliteSaver  # save points, in a database file
from langgraph.graph import StateGraph, START, END  # the graph builder
from langgraph.store.sqlite import SqliteStore  # long-term memory, in a database file
from caramel.agents import weather_step, hotel_step  # file 4: the specialists
from caramel.booking import plan, after_plan, approval, decided, book, cancel  # file 6
from caramel.records import ROOT  # file 3: the project folder
from caramel.state import Desk  # file 1: the notepad
from caramel.supervisor import supervisor, route, clarify  # file 5: the supervisor


def connect(path: Path):  # opens a database file that the web server's threads may share
    return sqlite3.connect(path, check_same_thread=False, isolation_level=None)  # autocommit


def build_desk(folder: Path = ROOT / "data"):  # builds the travel desk, ready to run
    saves = SqliteSaver(connect(folder / "checkpoints.db"))  # every step is saved here
    memory = SqliteStore(connect(folder / "memory.db"))  # wishes are remembered here
    memory.setup()  # make the memory tables the first time
    g = StateGraph(Desk)  # one notepad for every step
    g.add_node("supervisor", supervisor)  # reads the request, remembers wishes
    g.add_node("clarify", clarify)  # asks for what is missing
    g.add_node("weather_agent", weather_step)  # agent: real weather
    g.add_node("hotel_agent", hotel_step)  # agent: the hotel list
    g.add_node("plan", plan)  # joins the reports into one answer
    g.add_node("approval", approval)  # waits for the Approve button
    g.add_node("book", book)  # writes the database and the email
    g.add_node("cancel", cancel)  # after Reject
    g.add_edge(START, "supervisor")  # every request starts here
    places = ["clarify", "weather_agent", "hotel_agent"]  # where the supervisor may send work
    g.add_conditional_edges("supervisor", route, places)  # the signpost, with Send
    g.add_edge("weather_agent", "plan")  # both agents report to the plan...
    g.add_edge("hotel_agent", "plan")  # ...which waits until both have finished
    g.add_conditional_edges("plan", after_plan, ["approval", END])  # a booking? ask first
    g.add_conditional_edges("approval", decided, ["book", "cancel"])  # yes or no
    for last in ("clarify", "book", "cancel"):  # these steps end the turn
        g.add_edge(last, END)  # to the finish line
    return g.compile(checkpointer=saves, store=memory)  # runnable, with save points and memory
