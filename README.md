# Clinic Appointment CRM (Customer Support track)

FastAPI + Kipps.AI. Flow: Enquiry -> Booking -> Reminder -> Voice fallback -> No-show / Report ready.

## Run
    pip install -r requirements.txt
    cp .env.example .env      # WEBHOOK_SECRET badlo
    uvicorn main:app --reload
Test: http://localhost:8000/docs (har request mein x-secret header do).

## Kipps.AI setup (live mode)
1. Custom fields banao (org admin): stage, service, slot.
2. API key `.env` mein daalo.
3. WhatsApp templates banao: booking_confirmation, appointment_reminder, rebook, report_ready.
4. Workflows mein API/Webhook trigger banao (WhatsApp aur voice), URL `.env` mein daalo.
5. WhatsApp Agent mein function add karo jo POST /book call kare (public URL + x-secret header).
6. kipps.py mein VERIFY wali payload keys API docs se match karo, phir DRY_RUN=false.

DEMO_MODE=true mein reminder 1 min baad, voice call uske 1 min baad.

## Abhi baaki
Tags, report file bhejna, aur medical sawaal staff ko handoff (Kipps agent mein set karo).
