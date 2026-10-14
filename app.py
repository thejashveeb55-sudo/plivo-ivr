"""
Plivo IVR demo: outbound call -> OTP (DDMM birthday) -> language menu -> action menu.

Flow (each step is one webhook Plivo calls on our server):
  POST /call              you trigger it (curl or the web page at /)
  /otp_prompt             asks for 4 digits               (Plivo answer_url)
  /otp_check              right -> /lang_prompt, wrong -> say "wrong" and ask again
  /lang_prompt            Level 1: 1 English / 2 Spanish
  /lang_choice            remembers language, goes to Level 2
  /action_prompt?lang=..  Level 2: 1 play audio / 2 connect to associate
  /action_choice?lang=..  plays MP3 or dials the associate
Invalid input at any step repeats that step's prompt.
"""
import os
from xml.sax.saxutils import escape

import requests
from dotenv import load_dotenv
from flask import Flask, Response, jsonify, request

load_dotenv()

AUTH_ID = os.getenv("PLIVO_AUTH_ID", "")
AUTH_TOKEN = os.getenv("PLIVO_AUTH_TOKEN", "")
PLIVO_NUMBER = os.getenv("PLIVO_NUMBER", "")            # the Plivo number given in the assignment
PUBLIC_URL = os.getenv("PUBLIC_URL", "").rstrip("/")     # https URL printed by ngrok
OTP = os.getenv("OTP", "0000")                           # YOUR birthday as DDMM, e.g. 1503
ASSOCIATE_NUMBER = os.getenv("ASSOCIATE_NUMBER", "")     # live associate number
AUDIO_URL = os.getenv("AUDIO_URL", "")                   # any public .mp3 link
DEFAULT_TO = os.getenv("DEFAULT_TO", "")                 # your phone, e.g. +91XXXXXXXXXX

app = Flask(__name__)

# Spoken text per language. "lang" param carries the choice between requests.
TEXT = {
    "en": {
        "voice_lang": "en-US",
        "action": "Press 1 to hear a short audio message. Press 2 to speak to a live associate.",
        "invalid": "Sorry, that was not a valid option.",
        "audio_intro": "Playing your message.",
        "connecting": "Connecting you to a live associate.",
        "bye": "Thank you. Goodbye.",
    },
    "es": {
        "voice_lang": "es-ES",
        "action": "Presione 1 para escuchar un mensaje corto. Presione 2 para hablar con un asociado.",
        "invalid": "Lo siento, esa opcion no es valida.",
        "audio_intro": "Reproduciendo su mensaje.",
        "connecting": "Conectandolo con un asociado.",
        "bye": "Gracias. Adios.",
    },
}


def xml(body: str) -> Response:
    return Response(f"<Response>{body}</Response>", mimetype="text/xml")


def speak(text: str, lang: str = "en-US") -> str:
    return f'<Speak language="{lang}">{escape(text)}</Speak>'


def get_digits(action: str, prompt_xml: str, num: int) -> str:
    """Prompt + wait for `num` digits, then Plivo POSTs them to `action` as 'Digits'."""
    return (
        f'<GetDigits action="{escape(PUBLIC_URL + action)}" method="POST" '
        f'numDigits="{num}" timeout="10" retries="1">{prompt_xml}</GetDigits>'
    )


def redirect(path: str) -> str:
    return f'<Redirect method="POST">{escape(PUBLIC_URL + path)}</Redirect>'


# ---------- 1. outbound call ----------
def start_call(to: str) -> dict:
    r = requests.post(
        f"https://api.plivo.com/v1/Account/{AUTH_ID}/Call/",
        json={"from": PLIVO_NUMBER, "to": to,
              "answer_url": f"{PUBLIC_URL}/otp_prompt", "answer_method": "POST"},
        auth=(AUTH_ID, AUTH_TOKEN), timeout=20,
    )
    try:
        data = r.json()
    except ValueError:
        data = {"raw": r.text}
    return {"status_code": r.status_code, "plivo": data}


@app.post("/call")
def call():
    to = request.values.get("to") or (request.get_json(silent=True) or {}).get("to") or DEFAULT_TO
    if not to:
        return jsonify(error="no phone number given"), 400
    try:
        result = start_call(to)
    except requests.RequestException as e:
        return jsonify(error=f"could not reach Plivo: {e.__class__.__name__}"), 502
    return jsonify(result), (200 if result["status_code"] < 300 else 502)


# ---------- 2. OTP layer ----------
@app.route("/otp_prompt", methods=["GET", "POST"])
def otp_prompt():
    prompt = speak("Please enter your four digit O T P.")
    # if nothing is entered, fall through and ask again
    return xml(get_digits("/otp_check", prompt, 4) + speak("No input received.") + redirect("/otp_prompt"))


@app.route("/otp_check", methods=["GET", "POST"])
def otp_check():
    if request.values.get("Digits", "") == OTP:
        return xml(speak("Thank you. You are verified.") + redirect("/lang_prompt"))
    return xml(speak("Incorrect O T P. Please try again.") + redirect("/otp_prompt"))


# ---------- 3. Level 1: language ----------
@app.route("/lang_prompt", methods=["GET", "POST"])
def lang_prompt():
    prompt = (speak("For English, press 1.", "en-US")
              + speak("Para espanol, presione 2.", "es-ES"))
    return xml(get_digits("/lang_choice", prompt, 1) + redirect("/lang_prompt"))


@app.route("/lang_choice", methods=["GET", "POST"])
def lang_choice():
    d = request.values.get("Digits", "")
    if d == "1":
        return xml(redirect("/action_prompt?lang=en"))
    if d == "2":
        return xml(redirect("/action_prompt?lang=es"))
    return xml(speak("Invalid option.") + redirect("/lang_prompt"))


# ---------- 4. Level 2: action ----------
@app.route("/action_prompt", methods=["GET", "POST"])
def action_prompt():
    lang = request.args.get("lang", "en")
    t = TEXT.get(lang, TEXT["en"])
    prompt = speak(t["action"], t["voice_lang"])
    return xml(get_digits(f"/action_choice?lang={lang}", prompt, 1) + redirect(f"/action_prompt?lang={lang}"))


@app.route("/action_choice", methods=["GET", "POST"])
def action_choice():
    lang = request.args.get("lang", "en")
    t = TEXT.get(lang, TEXT["en"])
    d = request.values.get("Digits", "")
    if d == "1":
        return xml(speak(t["audio_intro"], t["voice_lang"]) + f"<Play>{escape(AUDIO_URL)}</Play>"
                   + speak(t["bye"], t["voice_lang"]))
    if d == "2":
        return xml(speak(t["connecting"], t["voice_lang"])
                   + f"<Dial><Number>{escape(ASSOCIATE_NUMBER)}</Number></Dial>")
    return xml(speak(t["invalid"], t["voice_lang"]) + redirect(f"/action_prompt?lang={lang}"))


# ---------- optional tiny frontend ----------
@app.get("/")
def home():
    return f"""<!doctype html><title>IVR demo</title>
<body style="font-family:sans-serif;max-width:420px;margin:40px auto">
<h2>Plivo IVR demo</h2>
<form method="post" action="/call">
<label>Phone to call (E.164)<br><input name="to" value="{escape(DEFAULT_TO)}" style="width:100%"></label><br><br>
<button>Call me</button></form></body>"""


if __name__ == "__main__":
    app.run(port=int(os.getenv("PORT", "5000")), debug=True)
