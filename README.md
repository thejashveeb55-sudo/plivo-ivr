# Plivo IVR Demo

A Flask app that places an outbound call through Plivo's API, verifies the caller with a 4-digit OTP, and runs a two-level IVR menu built with Plivo XML.

## Flow
1. **Outbound call:** the app asks Plivo to call the target number.
2. **OTP:** the caller enters a 4-digit OTP (the author's birthday in DDMM). A wrong OTP re-prompts until the correct one is entered.
3. **Level 1:** language selection. Press 1 for English, 2 for Spanish.
4. **Level 2:** press 1 to play an audio message, or 2 to connect to a live associate.
5. Invalid input at any step repeats that step's prompt.

## Requirements
- Python 3
- A Plivo account (Auth ID, Auth Token, a Plivo number)
- ngrok (to give Plivo a public URL to your local server)

## Setup
1. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and fill in:
   - `PLIVO_AUTH_ID`, `PLIVO_AUTH_TOKEN`: Plivo credentials
   - `PLIVO_NUMBER`: the Plivo number the call is made from
   - `OTP`: the hardcoded OTP (birthday in DDMM)
   - `ASSOCIATE_NUMBER`: number to forward to when the caller presses 2 (E.164, e.g. +91...)
   - `AUDIO_URL`: a publicly accessible MP3 link
   - `DEFAULT_TO`: the phone number to call
   - `PUBLIC_URL`: the https URL that ngrok gives you (no trailing slash)

## Run
1. Start the app:
   ```
   python app.py
   ```
2. In a second terminal, start the tunnel:
   ```
   ngrok http 5000 --url <your-ngrok-domain>
   ```
   Put that https address in `PUBLIC_URL` in `.env` and restart the app.
3. Open `http://localhost:5000` (or your ngrok address) and click **Call me**.
   Alternatively, trigger the call from the command line:
   ```
   curl -X POST http://localhost:5000/call -d "to=+91XXXXXXXXXX"
   ```

## Test
1. Answer the call.
2. Enter a wrong OTP, then the correct OTP.
3. Press 1 (English), then 1 to hear the audio.
4. Call again, press 2 (Spanish), then 2 to be forwarded to the associate.

## Routes
| Route | Purpose |
|---|---|
| `POST /call` | Triggers the outbound call |
| `/otp_prompt`, `/otp_check` | Asks for the OTP and validates it |
| `/lang_prompt`, `/lang_choice` | Level 1: language selection |
| `/action_prompt`, `/action_choice` | Level 2: audio or associate |

Plivo calls these routes during the call, and each returns Plivo XML (`GetDigits`, `Speak`, `Play`, `Dial`, `Redirect`).

## Notes
- Keep `.env` private and never commit it.
- The associate line is a placeholder number, so its greeting is not controlled by this IVR.