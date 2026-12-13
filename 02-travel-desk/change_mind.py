# File 10 of 10: time travel. Emma changes her mind about the city; only the research runs again.
import uuid  # makes a new conversation id each time you run this file
from caramel.graph import build_desk  # file 7: the travel desk

desk = build_desk()  # the same desk the chat screen uses
config = {"configurable": {"thread_id": "emma-" + uuid.uuid4().hex[:6]}}  # a new conversation
ask = "Book 2 nights in Lisbon from December 22, under 150 euros, somewhere quiet."  # request
desk.invoke({"messages": [("user", ask)], "traveler": "emma"}, config)  # runs to the approval
print("First plan:", desk.get_state(config).interrupts[0].value["question"])  # Lisbon

for saved in desk.get_state_history(config):  # every save point, newest first
    if saved.next == ("weather_agent", "hotel_agent"):  # the moment the supervisor finished
        break  # this is where we go back to
trip = {**saved.values["trip"], "city": "Porto"}  # the same trip, with the new city
fork = desk.update_state(saved.config, {"trip": trip}, as_node="supervisor")  # a new branch

for update in desk.stream(None, fork, stream_mode="updates"):  # carry on from the fork
    ran = [step for step in update if step != "__interrupt__"]  # the steps that just ran
    print("ran again:", ", ".join(ran) or "(paused for approval)")  # one line each
print("New plan:", desk.get_state(config).interrupts[0].value["question"])  # Porto
history = list(desk.get_state_history(config))  # every save point, both branches
lisbon = [s for s in history if s.values.get("trip", {}).get("city") == "Lisbon"]  # the old one
print("Lisbon save points still kept:", len(lisbon))  # time travel adds a branch, never erases
