# The tests: they need no Ollama and no internet. Run them with: uv run pytest
import httpx  # used to pretend the internet is down
from langgraph.types import Command  # resumes a paused graph
from caramel import records  # file 3: database and outbox
from caramel.graph import build_desk  # file 7: the travel desk
from caramel.tools import find_hotels, get_weather  # file 2: the tools

TRIP = {"city": "Lisbon", "check_in": "2030-01-10", "nights": 3,  # a trip far ahead...
        "max_price": 150, "likes": ""}  # ...with a budget
HOTEL = {"id": "H01", "name": "Courtyard Garden Rooms", "price_eur": 128}  # from the list


def hotels(**args):  # calls the hotel tool the way an agent does, to get the real data back
    call = {"type": "tool_call", "id": "1", "name": "find_hotels", "args": args}  # a tool call
    return find_hotels.invoke(call)  # a tool message with .artifact


def test_hotels_fit_the_budget_and_the_wishes():  # best match first, never over budget
    found = hotels(city="Lisbon", max_price=150, likes="quiet").artifact  # the real data
    assert found[0]["name"] == "Courtyard Garden Rooms"  # quiet, and in budget
    assert all(h["price_eur"] <= 150 for h in found)  # nothing too expensive


def test_no_hotel_is_an_answer_not_a_crash():  # a budget nothing fits
    assert hotels(city="Lisbon", max_price=10).artifact == []  # empty, and no error


def test_weather_when_offline_or_too_far_ahead(monkeypatch):  # honest answers, never a crash
    def offline(*args, **kwargs):  # pretends there is no connection
        raise httpx.ConnectError("no internet")  # what httpx raises
    monkeypatch.setattr(httpx, "get", offline)  # every web call now fails
    said = get_weather.invoke({"city": "Lisbon", "check_in": "2030-01-10", "nights": 2})  # ask
    assert "not available" in said  # an honest sentence instead of a crash
    days = {"time": ["2030-01-10"], "weather_code": [None], "temperature_2m_max": [None],  # one day
            "precipitation_probability_max": [None]}  # ...with no numbers yet
    empty = {"results": [{"latitude": 38.7, "longitude": -9.1}], "daily": days}  # for both calls
    monkeypatch.setattr(httpx, "get", lambda *a, **k: httpx.Response(200, json=empty))  # no numbers
    said = get_weather.invoke({"city": "Lisbon", "check_in": "2030-01-10", "nights": 0})  # ask
    assert "No forecast" in said  # a day without numbers yet is said, not crashed on


def test_same_booking_is_saved_once(tmp_path, monkeypatch):  # a retry never books twice
    monkeypatch.setattr(records, "DB", tmp_path / "bookings.db")  # a test database
    b = {"id": "CA-TEST", "traveler": "emma", "hotel": "Courtyard Garden Rooms",  # a booking
         **TRIP, "total_eur": 384}  # with its trip and total
    assert records.save_booking(b) is True  # first time: saved
    assert records.save_booking(b) is False  # same number again: ignored
    assert len(records.all_bookings()) == 1  # one row in the database


def paused(folder, monkeypatch):  # a travel desk waiting at the approval step (no model needed)
    monkeypatch.setattr(records, "DB", folder / "bookings.db")  # a test database
    monkeypatch.setattr(records, "OUTBOX", folder / "outbox")  # a test outbox
    desk, config = build_desk(folder), {"configurable": {"thread_id": "test"}}  # a new desk
    page = {"traveler": "emma", "task": "book", "trip": TRIP, "hotel": HOTEL}  # a ready plan
    desk.update_state(config, {**page, "messages": []}, as_node="plan")  # as if just planned
    desk.invoke(None, config)  # runs on, and stops at the approval
    return desk, config  # paused


def test_reject_books_and_sends_nothing(tmp_path, monkeypatch):  # the person says no
    desk, config = paused(tmp_path, monkeypatch)  # waiting for the person
    desk.invoke(Command(resume="reject"), config)  # Reject
    assert records.all_bookings() == []  # nothing in the database
    assert not (tmp_path / "outbox").exists()  # and no email written


def test_restart_while_waiting_for_approval(tmp_path, monkeypatch):  # the server stops
    desk, config = paused(tmp_path, monkeypatch)  # waiting for the person
    restarted = build_desk(tmp_path)  # a brand new desk on the same files, like a restart
    assert restarted.get_state(config).interrupts  # it is still waiting
    restarted.invoke(Command(resume="approve"), config)  # Approve, after the restart
    assert len(records.all_bookings()) == 1  # booked exactly once
    assert len(list((tmp_path / "outbox").glob("*.eml"))) == 1  # and one email in the outbox


READ = [  # what one message says, read by code on 13 December 2026 (None = written, but unreadable)
    ("Book 3 nights in Lisbon from December 20, under 150 euros a night.",  # a whole request
     {"city": "Lisbon", "date": "2026-12-20", "nights": 3, "budget": 150}),  # everything
    ("dec 20th", {"date": "2026-12-20"}), ("20 December", {"date": "2026-12-20"}),  # the same day,
    ("December the 20th", {"date": "2026-12-20"}), ("2026-12-20", {"date": "2026-12-20"}),  # 4 more ways
    ("from the 27th", {"date": "2026-12-27"}), ("from the 3rd", {"date": "2027-01-03"}),  # this month, next
    ("January 10", {"date": "2027-01-10"}), ("February 30", {"date": None}),  # next year; can't exist
    ("tomorrow", {"date": "2026-12-14"}), ("day after tomorrow", {"date": "2026-12-15"}),  # words
    ("tonight", {"date": "2026-12-13"}), ("next Friday", {"date": "2026-12-18"}),  # more words
    ("I'll confirm tomorrow, book from December 20", {"date": "2026-12-20"}),  # a real date wins
    ("from 5 January 10 nights", {"date": "2027-01-05", "nights": 10}),  # 10 is the nights
    ("from 20 December 2 nights", {"date": "2026-12-20", "nights": 2}),  # 2 is the nights
    ("next week", {"date": None}), ("on 22/12", {"date": None}),  # date words we can't read: ask
    ("two nights", {"nights": 2}), ("a few nights", {"nights": None}),  # nights
    ("under 100 a night", {"budget": 100}), ("90 a night", {"budget": 90}),  # no "euros" needed
    ("max 120", {"budget": 120}), ("under a hundred euros", {"budget": None}),  # unreadable: ask
    ("Can you book me a hotel?", {}),  # nothing at all
]  # end of the table


def ask(monkeypatch, *chat, task="book"):  # runs the supervisor on a chat, with a stand-in model
    from types import SimpleNamespace  # small stand-ins
    from langchain_core.messages import AIMessage, HumanMessage  # chat messages
    from langgraph.store.memory import InMemoryStore  # a store that lives in memory
    from caramel import supervisor as sv  # file 5
    form = sv.Request(task=task, city="")  # the model's form: just the task
    monkeypatch.setattr(sv, "reader", SimpleNamespace(invoke=lambda m: form))  # no model needed
    msgs = [AIMessage(t[3:]) if t.startswith("AI:") else HumanMessage(t) for t in chat]  # the chat
    run = SimpleNamespace(store=InMemoryStore())  # an empty long-term memory
    out = sv.supervisor({"messages": msgs, "traveler": "emma"}, run)  # the supervisor step
    return out["trip"], sv.route(out)  # the trip, and where it goes next


def test_requests_are_read_by_code(monkeypatch):  # the table above, then whole chats
    from datetime import date  # a fixed "today", so the test never goes stale
    from caramel.supervisor import read  # file 5
    for text, says in READ:  # every row of the table
        assert read(text.lower(), date(2026, 12, 13)) == says, text  # exactly what it says
    done = ["Book 3 nights in Lisbon from December 20, under 150 euros.",  # a request...
            "AI:Booked! Booking CA-1."]  # ...that was answered
    trip, _ = ask(monkeypatch, *done, "Now book Porto too, 2 nights from December 23.")  # follow-up
    assert (trip["city"], trip["nights"], trip["max_price"]) == ("Porto", 2, 300)  # not Lisbon, 3, 150
    _, go = ask(monkeypatch, *done, "Can you book me a hotel?")  # nothing said this time
    assert go == "clarify"  # we ask, we never reuse Lisbon
    asked = ["Can you book me a hotel?",  # too little...
             "AI:Happy to help! Which city, which date, and how many nights?"]  # ...so we asked
    trip, go = ask(monkeypatch, *asked, "Rome, 2 nights from December 21.")  # an answer to our question
    assert (trip["city"], trip["nights"], go != "clarify") == ("Rome", 2, True)  # ...completes it
    _, go = ask(monkeypatch, "Book 2 nights in Rome from December 21, under a hundred euros.")  # words
    assert go == "clarify"  # a price we can't read: ask
    _, go = ask(monkeypatch, "Book 2 nights in Rome from January 5, 2020.")  # a date in the past
    assert go == "clarify"  # we ask again


def test_code_checks_the_budget_and_the_city(monkeypatch):  # the model's tool call is not trusted
    from langchain_core.messages import ToolMessage  # what a tool sends back
    from caramel import agents  # file 4
    pricey = {"city": "Lisbon", "name": "Seven Hills Suites", "price_eur": 210}  # over budget
    porto = {"city": "Porto", "name": "Blue Tile House", "price_eur": 98}  # the wrong city
    said = [ToolMessage("two hotels", tool_call_id="1", artifact=[pricey, porto])]  # the tool's data
    monkeypatch.setattr(agents, "run_agent", lambda agent, q: said)  # a model that got it wrong
    assert agents.hotel_step(TRIP)["hotel"] == {}  # no hotel: nothing can be booked


def test_wishes_are_remembered_but_not_the_budget(monkeypatch):  # long-term memory
    from types import SimpleNamespace  # a small stand-in for the runtime
    from langchain_core.messages import HumanMessage  # a traveler's message
    from langgraph.store.memory import InMemoryStore  # a store that lives in memory
    from caramel import supervisor as sv  # file 5
    run = SimpleNamespace(store=InMemoryStore())  # the long-term memory
    form = sv.Request(task="book", city="Lisbon")  # the model's form
    monkeypatch.setattr(sv, "reader", SimpleNamespace(invoke=lambda chat: form))  # no model
    first = "Book Lisbon from December 20, under 150 euros, somewhere quiet."  # chat one
    trip = sv.supervisor({"messages": [HumanMessage(first)], "traveler": "emma"}, run)["trip"]  # go
    assert (trip["max_price"], trip["likes"]) == (150, "quiet")  # both used in this chat
    form.city = "Porto"  # chat two: no budget, no wishes, and no "150" written
    second = "Now book Porto too, 2 nights from December 23. Read the review first."  # chat two
    trip = sv.supervisor({"messages": [HumanMessage(second)], "traveler": "emma"}, run)["trip"]  # go
    assert (trip["max_price"], trip["likes"]) == (300, "quiet")  # wishes remembered, budget not
    no_memory = hotels(city="Porto", max_price=300, likes="").artifact[0]["name"]  # a stranger
    with_memory = hotels(city="Porto", max_price=300, likes="quiet").artifact[0]["name"]  # Emma
    assert (no_memory, with_memory) == ("Riverside Port Inn", "Blue Tile House")  # memory matters


def test_an_old_approval_card_cannot_approve_a_new_trip(tmp_path, monkeypatch):  # two questions
    from fastapi.testclient import TestClient  # calls the server without a browser
    import app  # file 8
    desk, config = paused(tmp_path, monkeypatch)  # the first question waits
    old = desk.get_state(config).interrupts[0].id  # the id on the first card
    porto = {"trip": {**TRIP, "city": "Porto"}, "hotel": {**HOTEL, "name": "Blue Tile House"}}  # new
    desk.update_state(config, porto, as_node="plan")  # the traveler changed the trip
    desk.invoke(None, config)  # a new question now waits
    new = desk.get_state(config).interrupts[0].id  # the id on the new card
    assert new != old  # every question has its own id
    monkeypatch.setattr(app, "desk", desk)  # the server uses our test desk
    web = TestClient(app.app)  # a pretend browser
    click = {"thread": "test", "text": "approve", "ask": old}  # Approve, on the old card
    said = web.post("/approve", json=click).text  # what the server answers
    assert "out of date" in said and records.all_bookings() == []  # the old card did nothing
    web.post("/approve", json={"thread": "test", "text": "approve", "ask": new})  # the new card
    assert [row[3] for row in records.all_bookings()] == ["Blue Tile House"]  # the right trip
