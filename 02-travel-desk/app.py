# File 8 of 10: the chat screen's server. It streams every step live and waits for Approve.
import json  # turns each event into one line of text
from pathlib import Path  # finds the chat page
import uvicorn  # the web server
from fastapi import FastAPI  # the web app
from fastapi.responses import FileResponse, StreamingResponse  # a page, and a live stream
from pydantic import BaseModel  # describes what the page sends us
from langgraph.types import Command  # resumes a paused graph
from caramel.graph import build_desk  # file 7: the travel desk

desk = build_desk()  # the travel desk, with its save points and its memory
app = FastAPI(title="Caramel AI travel desk")  # our web app
NDJSON = "application/x-ndjson"  # a stream of JSON lines, one event per line


class Turn(BaseModel):  # what the chat page sends
    thread: str  # which conversation (its own line of save points)
    text: str  # a chat message, or "approve" / "reject"
    ask: str = ""  # which question a button answers (its interrupt id)
    traveler: str = "emma"  # who is chatting (a real app takes this from the login)


def event(kind: str, text: str, ask: str = "") -> str:  # one line of the live stream
    return json.dumps({"kind": kind, "text": text, "ask": ask}) + "\n"  # JSON, one per line


def live(payload, thread: str):  # runs the graph and yields one line per event
    config = {"configurable": {"thread_id": thread}}  # this conversation's save line
    modes = ["updates", "messages"]  # finished steps, and words as they are written
    try:  # a model or the network can fail: we tell the page instead of crashing
        stream = desk.stream(payload, config, stream_mode=modes, subgraphs=True)  # live, inside too
        for ns, mode, data in stream:  # where it happened, what kind, and what it was
            if mode == "messages":  # a few words from a model
                words, info = data  # the words, and which step wrote them
                if info["langgraph_node"] == "plan" and words.content:  # only the plan's words
                    yield event("token", words.content)  # shown word by word
            elif ns:  # an update from inside a specialist agent (a subgraph)
                agent = ns[0].split(":")[0].replace("_", " ")  # like "weather agent"
                for msg in data.get("think", {}).get("messages", []):  # the model's turn
                    for call in msg.tool_calls:  # it asked for a tool
                        yield event("step", f"{agent} calls {call['name']}")  # say so
            else:  # a step of the main graph has finished
                for step, wrote in data.items():  # its name, and what it wrote
                    if step == "supervisor":  # say what it understood
                        said = f"supervisor: {wrote['task']} {wrote['trip']['city']}"  # e.g. book
                        yield event("step", said.strip())  # say so
                    elif step != "__interrupt__":  # the pause is reported below
                        yield event("step", step.replace("_", " ") + " done")  # say so
        state = desk.get_state(config)  # where the graph stopped
        if state.interrupts:  # paused at the human check
            waiting = state.interrupts[0]  # the question, and its id
            yield event("approval", waiting.value["question"], waiting.id)  # show the buttons
        else:  # the turn is finished
            yield event("reply", state.values["messages"][-1].content)  # the last answer
    except Exception as error:  # Ollama is off, the network is down...
        yield event("error", f"Sorry, something went wrong: {error}")  # the page shows it


@app.get("/")  # the chat page
def page():  # sends the page file
    return FileResponse(Path(__file__).parent / "web/chat.html")  # file 9


@app.post("/chat")  # a new chat message
def chat(turn: Turn):  # runs the desk on it, live
    payload = {"messages": [("user", turn.text)], "traveler": turn.traveler}  # the input
    return StreamingResponse(live(payload, turn.thread), media_type=NDJSON)  # streamed


@app.get("/pending/{thread}")  # after a restart: is a booking still waiting?
def pending(thread: str):  # looks at the saved state
    state = desk.get_state({"configurable": {"thread_id": thread}})  # from the save points
    if not state.interrupts:  # nothing is waiting
        return {"question": "", "ask": ""}  # the page shows nothing
    waiting = state.interrupts[0]  # the paused approval step
    return {"question": waiting.value["question"], "ask": waiting.id}  # the buttons come back


@app.post("/approve")  # the Approve or Reject button
def approve(turn: Turn):  # resumes the paused graph with the answer
    waiting = pending(turn.thread)  # the question waiting now, if any
    if waiting["ask"] != turn.ask or not turn.ask:  # nothing waits, or this is an older question
        old = "That question is out of date, so nothing was done."  # an older card was clicked
        said = old if waiting["ask"] else "Nothing is waiting for approval."  # a polite answer
        return StreamingResponse(iter([event("reply", said)]), media_type=NDJSON)  # one line
    resume = Command(resume={turn.ask: turn.text})  # the answer, for exactly this question
    return StreamingResponse(live(resume, turn.thread), media_type=NDJSON)  # streamed


if __name__ == "__main__":  # when you run: uv run app.py
    uvicorn.run(app, host="127.0.0.1", port=8000)  # then open http://127.0.0.1:8000
