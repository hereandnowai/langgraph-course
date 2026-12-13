# File 5 of 10: the supervisor. It reads the request, remembers wishes, and hands out the work.
import re  # finds patterns in text, like "december 20"
from datetime import date, timedelta  # today, and the days after it
from typing import Literal  # a field that may hold only a few fixed words
from pydantic import BaseModel, Field  # describes the form the model fills in
from langgraph.runtime import Runtime  # gives a step the long-term memory (the store)
from langgraph.types import Send  # starts a step with its own task
from caramel.agents import model  # file 4: the shared model
from caramel.state import Desk  # file 1: the notepad
from caramel.tools import HOTELS  # file 2: the hotel list

NAMES = ["january", "february", "march", "april", "may", "june", "july", "august",  # in order
         "september", "october", "november", "december"]  # ...so March is number 3
NUMBER = {n[:3]: i for i, n in enumerate(NAMES, 1)}  # "dec" -> 12
WEEK = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]  # Monday = 0
CITIES = sorted({h["city"].lower() for h in HOTELS})  # the cities we have hotels in
WISHES = sorted({tag for h in HOTELS for tag in h["tags"]})  # wish words: quiet, central...
SOON = {"today": 0, "tonight": 0, "tomorrow": 1, "day after tomorrow": 2}  # days from today
COUNT = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7}  # in words
MONTH = rf"(?P<m>{'|'.join(NAMES)}|{'|'.join(n[:3] for n in NAMES)}|sept)\.?"  # december, dec
DAY = r"(?P<d>\d{1,2})(?:st|nd|rd|th)?\b(?! ?(?:night|day|euro|€))"  # 20 or 20th, not 20 nights
YEAR = r"(?:,? (?P<y>\d{4}))?"  # an optional year, like 2027
DATES = [rf"\b(?P<y>\d{{4}})-(?P<n>\d{{1,2}})-(?P<d>\d{{1,2}})\b",  # 2026-12-20
         rf"\b{MONTH} (?:the )?{DAY}{YEAR}",  # december 20th, dec the 22nd, december 20, 2027
         rf"\b{DAY}(?: of)? {MONTH}{YEAR}",  # 20 december, 20th of dec
         r"\bthe (?P<d>\d{1,2})(?:st|nd|rd|th)\b",  # the 27th: this month, or the next one
         rf"\b(?P<w>{'|'.join(sorted(SOON, key=len, reverse=True))})\b",  # day after tomorrow...
         rf"\b(?P<w>{'|'.join(WEEK)})\b"]  # (next) friday
DATE_WORDS = rf"\b({'|'.join(NAMES)}|week|weekend|christmas|easter|date|dates)\b|\d+[/.]\d+"  # dates?
NIGHTS = rf"\b(\d+|{'|'.join(COUNT)}) (?:nights?|days?)\b"  # 3 nights, two nights, 3 days
MONEY = [r"\b(?:under|below|max|up to|at most|budget(?: of| is)?) ?€? ?(\d+)",  # under 150
         r"\b(\d+) ?(?:euros?|€)", r"€ ?(\d+)", r"\b(\d+) (?:a|per) night\b"]  # 150 euros, 90 a night
MONEY_WORDS = r"euro|€|\bbudget\b|\bunder\b|\bbelow\b|\bmax\b"  # a price was meant
ASKED = "Happy to help!"  # how the desk's own questions start


class Request(BaseModel):  # the form the model fills in: only the parts that need understanding
    task: Literal["book", "weather", "unclear"] = Field(description="what they want")  # 1 of 3
    city: str = Field(description="the city the traveler named, or empty")  # where


reader = model.with_structured_output(Request)  # the model must answer with this form
RULES = "Fill in the form from the traveler's words only."  # no guessing


def when(found: dict, today: date) -> str:  # turns a date pattern that was found into a real date
    word = found.get("w")  # tomorrow, friday...
    if word in WEEK:  # the next Friday after today
        ahead = (WEEK.index(word) - today.weekday() - 1) % 7 + 1  # 1 to 7 days from today
        return str(today + timedelta(days=ahead))  # the date of that day
    if word:  # day after tomorrow, tomorrow, today, tonight
        return str(today + timedelta(days=SOON[word]))  # today + 0, 1 or 2 days
    name = (found.get("m") or "")[:3]  # "dec", or "" when no month was written
    month = int(found.get("n") or NUMBER.get(name, today.month))  # 12; no month: this one
    day = int(found["d"])  # the day of the month
    year = int(found.get("y") or 0) or today.year  # written, or this year
    later = (month, day) < (today.month, today.day) and not found.get("y")  # already gone?
    if later and found.get("m"):  # a month that has gone by: next year
        year += 1  # in December, "january 10" means next January
    elif later:  # "the 3rd", once the 3rd has gone by: next month
        month, year = (1, year + 1) if month == 12 else (month + 1, year)  # the next month
    return str(date(year, month, day))  # February 30 raises ValueError: the caller asks


def read(text: str, today: date, guess: str = "") -> dict:  # what ONE message says; None = unreadable
    found = {}  # only the things this message really names
    places = CITIES + ([guess.lower()] if guess else [])  # our cities, or the model's city
    city = min((c for c in places if re.search(rf"\b{re.escape(c)}\b", text)), key=text.find, default="")  # 1st
    if city:  # a city was named
        found["city"] = city.title()  # "lisbon" -> "Lisbon"
    hit = next((m for p in DATES if (m := re.search(p, text))), None)  # the first date pattern
    if hit:  # a date was written
        try:  # it may not exist
            found["date"] = when(hit.groupdict(), today)  # a real date
        except ValueError:  # like February 30
            found["date"] = None  # unreadable: ask
    elif re.search(DATE_WORDS, text):  # date-like words we cannot read, like "next week"
        found["date"] = None  # unreadable: ask, never use an older date
    n = re.search(NIGHTS, text)  # how many nights
    if n:  # written as a number or a word
        found["nights"] = int(COUNT.get(n[1], n[1]))  # "two" -> 2
    elif re.search(r"\bnights\b", text):  # "a few nights"
        found["nights"] = None  # unreadable: ask
    money = next((m for p in MONEY if (m := re.search(p, text))), None)  # the budget per night
    if money:  # a number with a price word
        found["budget"] = int(money[1])  # euros per night
    elif re.search(MONEY_WORDS, text):  # "under a hundred euros"
        found["budget"] = None  # unreadable: ask
    return found  # e.g. {"city": "Lisbon", "date": "2026-12-20", "nights": 3, "budget": 150}


def this_request(messages: list) -> list:  # the traveler's messages for this request, newest first
    said = []  # newest first
    for m in reversed(messages):  # from the end of the chat
        if m.type == "human":  # the traveler
            said.append(m)  # part of this request
        elif not m.content.startswith(ASKED):  # the desk gave an answer: older requests are done
            break  # only an answer to our own question carries on
    return said  # e.g. ["Rome, 2 nights from December 21.", "Can you book me a hotel?"]


def supervisor(state: Desk, runtime: Runtime):  # the first step of every request
    said = this_request(state["messages"])  # this request's messages, newest first
    form = reader.invoke([("system", RULES)] + said[::-1])  # the model: the task, and a city
    today = date.today()  # today's date
    facts = {}  # what the traveler said, read by code
    for text in [m.content.lower() for m in said]:  # newest first, so a newer message wins
        for key, value in read(text, today, form.city.split(",")[0]).items():  # one message
            facts.setdefault(key, value)  # keep the newest
    weather = form.task == "weather"  # a weather question needs less
    trip = {"city": facts.get("city") or "",  # where
            "check_in": facts.get("date", str(today) if weather else "") or "",  # when
            "nights": facts.get("nights", 1 if weather else 0) or 0,  # how long
            "max_price": facts.get("budget", 300) or 0}  # no budget written: up to 300
    words = set(re.findall(r"[a-z]+", " ".join(m.content.lower() for m in said)))  # their words
    likes = " ".join(w for w in WISHES if w in words)  # wish words the traveler really used
    shelf = ("travelers", state["traveler"])  # this traveler's drawer in long-term memory
    saved = runtime.store.get(shelf, "wishes")  # what we remember from earlier chats
    if likes and form.task == "book":  # new wishes while booking
        runtime.store.put(shelf, "wishes", {"likes": likes})  # remembered, in every conversation
    elif saved:  # no wishes this time
        likes = saved.value.get("likes", "")  # the remembered ones (a budget is for one trip)
    return {"task": form.task, "trip": {**trip, "likes": likes},  # the request, and the wishes
            "reports": {"weather": "", "hotel": ""}, "hotel": {}, "booking": {}}  # a clean page


def missing(task: str, trip: dict) -> list:  # what we still need to know
    need = [("which city", not trip["city"]),  # where
            ("which date", trip["check_in"] < str(date.today()))]  # when (a past date counts)
    if task == "book":  # a booking also needs these
        need += [("how many nights", not trip["nights"]),  # how long
                 ("your budget per night", not trip["max_price"])]  # a budget we could not read
    return [q for q, gap in need if gap]  # e.g. ["which date"]


def route(state: Desk):  # the signpost after the supervisor (a conditional edge)
    if state["task"] == "unclear" or missing(state["task"], state["trip"]):  # can't plan yet
        return "clarify"  # ask the traveler
    jobs = [Send("weather_agent", state["trip"])]  # the weather agent always helps
    if state["task"] == "book":  # a booking needs a hotel too
        jobs.append(Send("hotel_agent", state["trip"]))  # ...and both agents work at the same time
    return jobs  # one Send per agent: parallel steps


def clarify(state: Desk):  # when we cannot plan yet
    need = missing(state["task"], state["trip"])  # what is missing
    need = need or ["which city", "which date", "how many nights"]  # unclear: ask for it all
    ask = ", ".join(need[:-1]) + (", and " if len(need) > 1 else "") + need[-1]  # one question
    return {"messages": [("ai", f"{ASKED} {ask[0].upper() + ask[1:]}?")]}  # on the notepad
