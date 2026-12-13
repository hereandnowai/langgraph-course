# File 6 of 10: the plan, then the booking agent. Nothing is booked or sent before a "yes".
import hashlib  # makes a short, repeatable booking number
from langgraph.graph import END  # the finish line
from langgraph.types import interrupt  # pause the graph and wait for a person
from caramel.agents import model  # file 4: the shared model
from caramel.records import save_booking, write_email  # file 3: database and outbox
from caramel.state import Desk  # file 1: the notepad

WRITER = ("You are Caramel AI, the travel desk of HERE AND NOW AI. In at most three short "  # job
          "sentences of plain text, tell the traveler the weather, and then the suggested hotel "  # ...
          "when the notes have one. Use only the facts and words in these notes: no advice, "  # facts
          "no guesses, no promises, no words like stunning or impressive.")  # small models embellish


def plan(state: Desk):  # joins the agents' reports into one answer
    reports = state["reports"]  # one line per agent
    if not reports["hotel"]:  # a weather question: one report, nothing to join
        return {"messages": [("ai", reports["weather"])]}  # the weather agent's own words
    asked = [m.content for m in state["messages"] if m.type == "human"][-1]  # the request
    notes = "\n".join(f"{k}: {v}" for k, v in reports.items() if v)  # the filled lines
    told = f"traveler: {asked}\n{notes}"  # the request, then the agents' reports
    return {"messages": [model.invoke([("system", WRITER), ("user", told)])]}  # the reply


def after_plan(state: Desk):  # the signpost after the plan
    wants = state["task"] == "book" and state["hotel"]  # a booking, and a hotel was found
    return "approval" if wants else END  # only a real booking goes on to the person


def approval(state: Desk):  # the human check
    h, t = state["hotel"], state["trip"]  # the hotel and the trip
    total = h["price_eur"] * t["nights"]  # the price comes from the hotel list, not the model
    question = (f"Book {h['name']} in {t['city']}, {t['nights']} nights from "  # the question
                f"{t['check_in']}, for {total} euros?")  # ...with the exact total
    answer = interrupt({"question": question})  # stop, save, and wait for Approve or Reject
    return {"booking": {"approved": answer == "approve", "total_eur": total}}  # the decision


def decided(state: Desk):  # the signpost after the person answered
    return "book" if state["booking"]["approved"] else "cancel"  # yes books, anything else stops


def book(state: Desk):  # runs only after Approve
    h, t = state["hotel"], state["trip"]  # what to book
    key = f"{state['traveler']}|{h['id']}|{t['check_in']}|{t['nights']}"  # the same trip...
    number = "CA-" + hashlib.sha1(key.encode()).hexdigest()[:6].upper()  # ...the same number
    b = {"id": number, "traveler": state["traveler"], "hotel": h["name"],  # who, which hotel
         "city": t["city"], "check_in": t["check_in"], "nights": t["nights"],  # where, when
         "total_eur": state["booking"]["total_eur"]}  # and the approved total
    new = save_booking(b)  # into the database; the same number twice is ignored
    write_email(b)  # the confirmation email goes to the outbox folder (nothing is sent)
    done = "Booked" if new else "Already booked"  # honest, even after a restart
    text = f"{done}! Booking {number}. Your confirmation email is in the outbox."  # the reply
    return {"booking": {**b, "approved": True}, "messages": [("ai", text)]}  # on the notepad


def cancel(state: Desk):  # runs after Reject
    text = "No problem. Nothing was booked and no email was sent."  # the reply
    return {"messages": [("ai", text)]}  # on the notepad
