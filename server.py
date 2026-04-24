import os
from dotenv import load_dotenv
load_dotenv()

from flask import Flask, request, jsonify
from flask_cors import CORS
from datetime import datetime
from flask import send_from_directory
import threading
import time

app = Flask(__name__)
CORS(app)

# ── AEVI STATE ──────────────────────────────────────────
state = {
    "authenticated": False,
    "lights": False,
    "fan": False,
    "ac": False,
    "door_lock": True,
    "last_message": "",
    "notifications": [],
    "conversation": []
}

# ── AUTH ────────────────────────────────────────────────
@app.route("/auth/status", methods=["GET"])
def auth_status():
    return jsonify({
        "authenticated": state["authenticated"],
        "timestamp": datetime.now().strftime("%I:%M %p")
    })

@app.route("/auth/simulate", methods=["POST"])
def simulate_fingerprint():
    # simulates fingerprint tap from app
    state["authenticated"] = True
    return jsonify({"success": True, "message": "Identity confirmed"})

@app.route("/auth/lock", methods=["POST"])
def lock():
    state["authenticated"] = False
    return jsonify({"success": True, "message": "Locked"})

# ── HOME CONTROLS ────────────────────────────────────────
@app.route("/home/status", methods=["GET"])
def home_status():
    return jsonify({
        "lights": state["lights"],
        "fan": state["fan"],
        "ac": state["ac"],
        "door_lock": state["door_lock"]
    })

@app.route("/home/toggle", methods=["POST"])
def toggle_device():
    data = request.json
    device = data.get("device")
    if device in ["lights", "fan", "ac", "door_lock"]:
        state[device] = not state[device]
        return jsonify({
            "success": True,
            "device": device,
            "status": state[device]
        })
    return jsonify({"success": False, "message": "Unknown device"})

@app.route("/home/set", methods=["POST"])
def set_device():
    data = request.json
    device = data.get("device")
    value = data.get("value")
    if device in ["lights", "fan", "ac", "door_lock"]:
        state[device] = value
        return jsonify({
            "success": True,
            "device": device,
            "status": state[device]
        })
    return jsonify({"success": False, "message": "Unknown device"})

# ── NOTIFICATIONS ────────────────────────────────────────
@app.route("/notifications", methods=["GET"])
def get_notifications():
    if not state["authenticated"]:
        return jsonify({"error": "Not authenticated"}), 403
    return jsonify({"notifications": state["notifications"]})

@app.route("/notifications/add", methods=["POST"])
def add_notification():
    data = request.json
    notif = {
        "from": data.get("from", "Unknown"),
        "message": data.get("message", ""),
        "app": data.get("app", "Unknown"),
        "time": datetime.now().strftime("%I:%M %p"),
        "read": False
    }
    state["notifications"].insert(0, notif)
    # keep only last 20
    state["notifications"] = state["notifications"][:20]
    return jsonify({"success": True})

@app.route("/notifications/clear", methods=["POST"])
def clear_notifications():
    state["notifications"] = []
    return jsonify({"success": True})

# ── CONVERSATION LOG ─────────────────────────────────────
@app.route("/conversation", methods=["GET"])
def get_conversation():
    if not state["authenticated"]:
        return jsonify({"error": "Not authenticated"}), 403
    return jsonify({"conversation": state["conversation"]})

@app.route("/conversation/add", methods=["POST"])
def add_conversation():
    data = request.json
    entry = {
        "role": data.get("role"),
        "message": data.get("message"),
        "time": datetime.now().strftime("%I:%M %p")
    }
    state["conversation"].insert(0, entry)
    state["conversation"] = state["conversation"][:50]
    return jsonify({"success": True})

# ── SYSTEM ───────────────────────────────────────────────
@app.route("/status", methods=["GET"])
def system_status():
    return jsonify({
        "status": "online",
        "authenticated": state["authenticated"],
        "time": datetime.now().strftime("%I:%M %p"),
        "date": datetime.now().strftime("%A, %B %d %Y")
    })

@app.route("/")
def serve_app():
    return send_from_directory("app", "index.html")
@app.route("/assistant-query", methods=["POST"])
def assistant_query():
    from groq import Groq
    from datetime import datetime
    
    data = request.json
    query = data.get("query", "")
    authenticated = state.get("authenticated", False)
    
    current_time = datetime.now().strftime("%I:%M %p")
    current_date = datetime.now().strftime("%A, %B %d %Y")
    
    client = Groq(api_key=os.environ.get("GROQ_API_KEY"))
    
    if authenticated:
        system_prompt = f"""You are AEVI, a personal AI assistant for Avi only.
        Be concise, smart, speak like a helpful but cool assistant.
        Keep responses short — this is a chat widget, not an essay.
        Never say you are a large language model. You are AEVI.
        Current time is {current_time}. Today is {current_date}.
        Current home status: lights={'on' if state['lights'] else 'off'}, fan={'on' if state['fan'] else 'off'}, ac={'on' if state['ac'] else 'off'}."""
    else:
        system_prompt = f"""You are AEVI, an AI assistant.
        A non-verified user is talking. Only answer general questions.
        Do NOT share anything personal about Avi.
        Keep responses short. You are AEVI, not a large language model.
        Current time is {current_time}. Today is {current_date}."""
    
    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": query}
            ],
            max_tokens=150
        )
        reply = response.choices[0].message.content
    except Exception as e:
        reply = "sorry, my brain is offline right now."
    
    return jsonify({"reply": reply})

@app.route("/calendar/today", methods=["GET"])
def get_today_events():
    if not state["authenticated"]:
        return jsonify({"error": "Not authenticated"}), 403
    try:
        from calendar_helper import get_todays_events
        events = get_todays_events()
        return jsonify({"events": events})
    except Exception as e:
        return jsonify({"events": "calendar unavailable"})

@app.route("/calendar/add", methods=["POST"])
def add_calendar_event():
    if not state["authenticated"]:
        return jsonify({"error": "Not authenticated"}), 403
    try:
        from calendar_helper import add_event
        data = request.json
        result = add_event(data["title"], data["date"], data.get("time", "10:00"))
        return jsonify({"success": True, "message": result})
    except Exception as e:
        return jsonify({"success": False, "message": str(e)})


@app.route("/weather", methods=["GET"])
def get_weather_endpoint():
    import requests as req
    api_key = os.environ.get("OPENWEATHER_API_KEY")
    url = f"http://api.openweathermap.org/data/2.5/weather?q=Ernakulam&appid={api_key}&units=metric"
    try:
        r = req.get(url)
        d = r.json()
        return jsonify({
            "temp": d["main"]["temp"],
            "feels_like": d["main"]["feels_like"],
            "humidity": d["main"]["humidity"],
            "description": d["weather"][0]["description"]
        })
    except:
        return jsonify({"temp": 0, "feels_like": 0, "humidity": 0, "description": "unavailable"})

@app.route("/spotify/current", methods=["GET"])
def spotify_current():
    try:
        from spotify_helper import get_current_track
        return jsonify(get_current_track())
    except Exception as e:
        return jsonify({"playing": False, "title": "spotify offline", "artist": "", "progress": 0, "duration": 0, "album_art": ""})

@app.route("/spotify/playpause", methods=["POST"])
def spotify_playpause():
    try:
        from spotify_helper import play_pause
        play_pause()
        return jsonify({"success": True})
    except:
        return jsonify({"success": False})

@app.route("/spotify/next", methods=["POST"])
def spotify_next():
    try:
        from spotify_helper import next_track
        next_track()
        return jsonify({"success": True})
    except:
        return jsonify({"success": False})

@app.route("/spotify/prev", methods=["POST"])
def spotify_prev():
    try:
        from spotify_helper import prev_track
        prev_track()
        return jsonify({"success": True})
    except:
        return jsonify({"success": False})

@app.route("/spotify/callback")
def spotify_callback():
    return "Spotify connected! You can close this tab."


if __name__ == "__main__":
    print("🚀 AEVI Server running on http://localhost:5001")
    app.run(host="0.0.0.0", port=5001, debug=False)