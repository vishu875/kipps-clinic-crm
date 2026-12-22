import os, logging, httpx

log = logging.getLogger("uvicorn.error")
BASE = "https://backend.kipps.ai/api/v1/contacts/contacts/"
DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"


def _headers():
    return {"Authorization": f"Api-Key {os.environ['KIPPS_API_KEY']}"}


def _digits(s):
    return "".join(ch for ch in str(s or "") if ch.isdigit())


def upsert_contact(phone, name, stage, extra=None):
    fields = {"stage": stage, **(extra or {})}
    if DRY_RUN:
        log.info("[DRY] contact %s %s", name, fields)
        return
    with httpx.Client(headers=_headers(), timeout=15) as c:
        r = c.get(BASE, params={"search": _digits(phone)[-10:]})
        r.raise_for_status()
        match = next((x for x in r.json()["results"]
                      if _digits(x.get("country_code")) + _digits(x.get("national_number")) == _digits(phone)), None)
        if match:
            merged = {**(match.get("custom_fields") or {}), **fields}
            r = c.patch(f"{BASE}{match['id']}/", json={"first_name": name, "custom_fields": merged})
        else:
            r = c.post(BASE, json={"phone_number": phone, "first_name": name, "custom_fields": fields})
        if r.is_error:
            log.error("Kipps %s: %s", r.status_code, r.text)
        r.raise_for_status()


def _trigger(env, payload):
    if DRY_RUN:
        log.info("[DRY] %s", env)
        return
    httpx.post(os.environ[env], json=payload, headers=_headers(), timeout=15).raise_for_status()


def send_whatsapp(phone, template, name, when):
    _trigger("KIPPS_WHATSAPP_WEBHOOK",
             {"phone_number": phone, "template": template, "name": name, "when": when})


def voice_call(phone, name, when):
    _trigger("KIPPS_VOICE_WEBHOOK", {"phone_number": phone, "name": name, "when": when})