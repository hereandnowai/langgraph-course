# File 3 of 10: the systems we write to: a booking database and an email outbox folder.
import sqlite3  # a database in one file, built into Python
from email.message import EmailMessage  # builds a standard email
from pathlib import Path  # paths that work on Mac, Linux and Windows

ROOT = Path(__file__).parent.parent  # the project folder
DB = ROOT / "data/bookings.db"  # the booking database (created the first time)
OUTBOX = ROOT / "outbox"  # emails wait here as files: nothing is really sent
TABLE = ("CREATE TABLE IF NOT EXISTS bookings (id TEXT PRIMARY KEY, traveler TEXT, "  # columns
         "city TEXT, hotel TEXT, check_in TEXT, nights INTEGER, total_eur INTEGER)")  # one row each
COLUMNS = ["id", "traveler", "city", "hotel", "check_in", "nights", "total_eur"]  # their order


def save_booking(b: dict) -> bool:  # stores a booking once; True if it is new
    db = sqlite3.connect(DB)  # open the database file
    with db:  # one transaction: all or nothing
        db.execute(TABLE)  # make the table the first time
        row = [b[c] for c in COLUMNS]  # the values, in the table's order
        sql = "INSERT OR IGNORE INTO bookings VALUES (?, ?, ?, ?, ?, ?, ?)"  # ? keeps data safe
        added = db.execute(sql, row).rowcount == 1  # the same number again is ignored
    db.close()  # close the file
    return added  # True = a new booking, False = it was already there


def all_bookings() -> list:  # every booking, for the tests and for you
    db = sqlite3.connect(DB)  # open the database file
    with db:  # one transaction
        db.execute(TABLE)  # make sure the table exists
        rows = db.execute("SELECT * FROM bookings").fetchall()  # read every row
    db.close()  # close the file
    return rows  # a list of rows


def write_email(b: dict) -> Path:  # writes the confirmation email into the outbox
    OUTBOX.mkdir(exist_ok=True)  # make the folder the first time
    mail = EmailMessage()  # a standard email
    mail["To"] = f"{b['traveler']}@example.com"  # a made-up address
    mail["From"] = "caramel-ai@example.com"  # Caramel AI's made-up address
    mail["Subject"] = f"Booking {b['id']}: {b['hotel']}, {b['city']}"  # the subject line
    body = (f"Hello {b['traveler'].title()},\n\n"  # the greeting
            f"Your stay at {b['hotel']} in {b['city']} is booked: "  # what
            f"{b['nights']} nights from {b['check_in']}, {b['total_eur']} euros.\n\n"  # when, cost
            "Caramel AI, the travel desk of HERE AND NOW AI\n")  # the signature
    mail.set_content(body, cte="8bit")  # the text of the email
    path = OUTBOX / f"{b['id']}.eml"  # one file per booking, named by its number
    path.write_text(mail.as_string(), encoding="utf-8")  # save it (the same number overwrites)
    return path  # where the email is
