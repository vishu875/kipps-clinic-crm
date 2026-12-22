import asyncio, os, secrets, sqlite3, logging
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Literal

from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, Header, HTTPException, Depends
from pydantic import BaseModel, Field, AwareDatetime
import kipps

log = logging.getLogger("uvicorn.error")
DB = os.getenv("DB_PATH", "clinic.db")
DEMO = os.getenv("DEMO_MODE", "true").lower() == "true"


def db():
    con = sqlite3.connect(DB, isolation_level=None, timeout=10)
    con.row_factory = sqlite3.Row
    return con


def now():
    return datetime.now(timezone.utc)


def add_job(con, appt_id, kind, at):
    con.execute("INSERT INTO jobs(appt_id,kind,run_at) VALUES(?,?,?)",
                (appt_id, kind, at.timestamp()))


def run_due_jobs():
    con = db()
    rows = con.execute(
        "SELECT j.id job_id, j.kind, a.* FROM jobs j JOIN appts a ON a.id=j.appt_id "
        "WHERE j.done=0 AND j.run_at<=?", (now().timestamp(),)).fetchall()
    for r in rows:
        try:
            if r["kind"] == "reminder" and r["status"] == "Booked":
                kipps.send_whatsapp(r["phone"], "appointment_reminder", r["name"], r["slot"])
                add_job(con, r["id"], "voice", now() + (timedelta(minutes=1) if DEMO else timedelta(hours=3)))
            elif r["kind"] == "voice" and r["status"] == "Booked":
                kipps.voice_call(r["phone"], r["name"], r["slot"])
            con.execute("UPDATE jobs SET done=1 WHERE id=?", (r["job_id"],))
        except Exception:
            log.exception("job %s failed, retry hoga", r["job_id"])
    con.close()


async def scheduler():
    while True:
        try:
            await asyncio.to_thread(run_due_jobs)
        except Exception:
            log.exception("scheduler error")
        await asyncio.sleep(10)


@asynccontextmanager
async def lifespan(app):
    con = db()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS appts(id INTEGER PRIMARY KEY, phone TEXT, name TEXT,
      service TEXT, slot TEXT, status TEXT);
    CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY, appt_id INT, kind TEXT,
      run_at REAL, done INT DEFAULT 0);
    """)
    con.close()
    task = asyncio.create_task(scheduler())
    yield
    task.cancel()


def auth(x_secret: str = Header("")):
    expected = os.getenv("WEBHOOK_SECRET", "")
    if not expected or not secrets.compare_digest(x_secret.encode(), expected.encode()):
        raise HTTPException(401, "wrong secret")


app = FastAPI(title="Clinic Appointment CRM", lifespan=lifespan)


class Patient(BaseModel):
    phone: str = Field(pattern=r"^\+\d{10,15}$")
    name: str
    service: str
    consent: bool


class Booking(Patient):
    slot: AwareDatetime  # e.g. 2027-01-05T10:00:00+05:30


@app.post("/enquiry", dependencies=[Depends(auth)])
def enquiry(p: Patient):
    if not p.consent:
        raise HTTPException(400, "consent zaroori hai")
    kipps.upsert_contact(p.phone, p.name, "New Enquiry", {"service": p.service})
    return {"ok": True}


@app.post("/book", dependencies=[Depends(auth)])
def book(b: Booking):
    """Kipps WhatsApp Agent is endpoint ko function ki tarah call karega."""
    if not b.consent:
        raise HTTPException(400, "consent zaroori hai")
    if b.slot <= now():
        raise HTTPException(400, "slot future mein hona chahiye")
    slot = b.slot.astimezone(timezone.utc).isoformat()
    con = db()
    try:
        con.execute("BEGIN IMMEDIATE")
        if con.execute("SELECT 1 FROM appts WHERE slot=? AND status IN ('Booked','Confirmed')", (slot,)).fetchone():
            con.execute("ROLLBACK")
            raise HTTPException(409, "slot already booked")
        appt_id = con.execute("INSERT INTO appts(phone,name,service,slot,status) VALUES(?,?,?,?,'Booked')",
                              (b.phone, b.name, b.service, slot)).lastrowid
        remind = now() + timedelta(minutes=1) if DEMO else max(now(), b.slot - timedelta(days=1))
        add_job(con, appt_id, "reminder", remind)
        con.execute("COMMIT")
    finally:
        con.close()
    kipps.upsert_contact(b.phone, b.name, "Booked", {"service": b.service, "slot": slot})
    kipps.send_whatsapp(b.phone, "booking_confirmation", b.name, b.slot.isoformat())
    return {"appointment_id": appt_id}


class Status(BaseModel):
    status: Literal["Confirmed", "No-show", "Completed", "Cancelled"]


@app.post("/appointments/{appt_id}/status", dependencies=[Depends(auth)])
def set_status(appt_id: int, s: Status):
    con = db()
    r = con.execute("SELECT * FROM appts WHERE id=?", (appt_id,)).fetchone()
    if not r:
        con.close()
        raise HTTPException(404, "appointment nahi mila")
    con.execute("UPDATE appts SET status=? WHERE id=?", (s.status, appt_id))
    con.close()
    kipps.upsert_contact(r["phone"], r["name"], s.status)
    template = {"No-show": "rebook", "Completed": "report_ready"}.get(s.status)
    if template:
        kipps.send_whatsapp(r["phone"], template, r["name"], r["slot"])
    return {"ok": True}
