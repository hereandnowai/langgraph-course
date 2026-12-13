# File 1 of 10: the shared notepad (the state) of Caramel AI's travel desk.
import operator  # gives us "or", which merges two dictionaries
from typing import Annotated  # lets a field carry a rule (a reducer)
from typing_extensions import TypedDict  # describes the notepad's fields
from langgraph.graph.message import add_messages  # rule: new chat messages are added


class Trip(TypedDict, total=False):  # what the traveler asked for
    city: str  # where to go, like "Lisbon"
    check_in: str  # the first night, like "2026-12-20"
    nights: int  # how many nights
    max_price: int  # the budget per night, in euros
    likes: str  # wishes, like "quiet"


class Desk(TypedDict, total=False):  # the notepad that every agent shares
    messages: Annotated[list, add_messages]  # the chat: new messages are added, never lost
    traveler: str  # who is chatting, like "emma"
    task: str  # the supervisor's decision: book, weather or unclear
    trip: Trip  # the request, filled in by the supervisor
    reports: Annotated[dict, operator.or_]  # one line per agent: merged, never overwritten
    hotel: dict  # the hotel picked from the hotel list
    booking: dict  # the decision and, once approved, the saved booking
