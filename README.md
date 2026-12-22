# Clinic Appointment CRM

**Kipps.AI Hackathon Season 2 · Customer Support track**

A FastAPI service that helps a clinic capture patient enquiries, book appointments and follow up, using Kipps.AI Contacts as the CRM.

## Features
- Saves each patient as a Kipps contact (create or update)
- Tracks stages: New Enquiry, Booked, Confirmed, No-show, Completed, Cancelled
- Stores service and appointment slot as custom fields
- Prevents double booking and requires patient consent
- Schedules a reminder, then a voice fallback if the patient has not confirmed
- Triggers rebooking (No-show) and report-ready (Completed) follow-ups

## Architecture
```mermaid
flowchart LR
  A[Client request] --> B[FastAPI]
  B --> C[(SQLite: appointments and jobs)]
  B --> D[Kipps.AI Contacts]
  C --> E[Scheduler]
  E --> F[WhatsApp / Voice triggers - dry run]
```

## How Kipps.AI is used
- **Contacts API:** create and update contacts
- **Custom fields:** `stage`, `service`, `slot`
- **Workflow webhooks:** integration points for WhatsApp and voice

## API
| Endpoint | Purpose |
|---|---|
| `POST /enquiry` | Save a new enquiry |
| `POST /book` | Book an appointment |
| `POST /appointments/{id}/status` | Update appointment status |

All requests need the `x-secret` header.

## Run locally
```bash
pip install -r requirements.txt
cp .env.example .env   # add your API key and secret
uvicorn main:app --reload
```
Open http://localhost:8000/docs. With `DEMO_MODE=true`, the reminder runs after 1 minute and the voice fallback 1 minute later.

## Demo scope
Contact sync, booking and stage updates run against Kipps.AI. WhatsApp messages and voice calls run in **dry-run mode** (logged, not sent) because a WhatsApp Business number is not yet connected.
