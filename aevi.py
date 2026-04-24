import speech_recognition as sr
import os
import time
from groq import Groq
from elevenlabs.client import ElevenLabs
from elevenlabs import stream
import io
import pygame

# ── AEVI CORE ──────────────────────────────────────────
WAKE_WORDS = ["aevi", "ivy", "avi", "navy", "heavy", "evy", "avie","av"]

# Groq client
groq_client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

# ElevenLabs client
eleven_client = ElevenLabs(api_key=os.environ.get("ELEVENLABS_API_KEY"))

# conversation history
conversation_history = []

# speaking flag
is_speaking = False

def speak(text):
    global is_speaking
    is_speaking = True
    print(f"AEVI: {text}")
    try:
        audio = eleven_client.text_to_speech.convert(
            text=text,
            voice_id="TX3LPaxmHKxFdv7VOQHJ",
            model_id="eleven_turbo_v2_5",
            output_format="mp3_44100_128"
        )
        # collect audio bytes
        audio_bytes = b"".join(audio)
        
        # play with pygame
        pygame.mixer.init()
        pygame.mixer.music.load(io.BytesIO(audio_bytes))
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            time.sleep(0.1)
    except Exception as e:
        print(f"[Voice error]: {e}")
    time.sleep(0.5)
    is_speaking = False

def listen():
    while is_speaking:
        time.sleep(0.1)

    r = sr.Recognizer()
    with sr.Microphone() as source:
        print("\n🎙️ Listening...")
        r.adjust_for_ambient_noise(source, duration=0.5)
        try:
            audio = r.listen(source, timeout=5, phrase_time_limit=10)
            text = r.recognize_google(audio).lower()
            print(f"You said: {text}")
            return text
        except sr.WaitTimeoutError:
            return ""
        except sr.UnknownValueError:
            return ""
        except Exception as e:
            return ""

def is_authenticated():
    print("\n🔐 AEVI: Identity verification required.")
    print("Press ENTER to simulate fingerprint tap...")
    input()
    return True

def get_weather(city="Ernakulam"):
    import requests
    api_key = os.environ.get("OPENWEATHER_API_KEY")
    url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={api_key}&units=metric"
    try:
        response = requests.get(url)
        data = response.json()
        temp = data["main"]["temp"]
        feels = data["main"]["feels_like"]
        desc = data["weather"][0]["description"]
        humidity = data["main"]["humidity"]
        return f"{desc}, {temp}°C, feels like {feels}°C, humidity {humidity}%"
    except Exception as e:
        return "Weather data unavailable right now."

def ask_aevi(query, authenticated):
    from datetime import datetime
    current_time = datetime.now().strftime("%I:%M %p")
    current_date = datetime.now().strftime("%A, %B %d %Y")

    # inject weather if query is about weather
    weather_info = ""
    if any(word in query for word in ["weather", "temperature", "hot", "cold", "rain", "humid"]):
        weather_info = get_weather()

    conversation_history.append({
        "role": "user",
        "content": query
    })

    if authenticated:
        system_prompt = f"""You are AEVI, a personal AI assistant for Avi only.
        You have full access to his personal info, schedule, and home controls.
        Be concise, smart, and speak like a helpful but cool assistant.
        Keep responses short — you're speaking out loud, not writing an essay.
        Never say you are a large language model. You are AEVI.
        Current time is {current_time}. Today is {current_date}.
        Current weather in Ernakulam: {weather_info if weather_info else 'not requested'}."""
    else:
        system_prompt = f"""You are AEVI, an AI assistant.
        A non-verified user is speaking. You can ONLY answer general questions
        like weather, time, general knowledge.
        Do NOT reveal anything personal about Avi.
        If asked personal things say: 'I can't share that information.'
        Never say you are a large language model. You are AEVI.
        Current time is {current_time}. Today is {current_date}.
        Current weather in Ernakulam: {weather_info if weather_info else 'not requested'}."""

    response = groq_client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {"role": "system", "content": system_prompt},
            *conversation_history
        ],
        max_tokens=150
    )

    reply = response.choices[0].message.content
    conversation_history.append({
        "role": "assistant",
        "content": reply
    })
    return reply

def main():
    speak("AEVI online. Say my name to wake me up.")
    authenticated = False

    while True:
        heard = listen()

        if not heard:
            continue

        # wake word detected
        if any(word in heard for word in WAKE_WORDS):
            speak("Yeah, I'm here. Do you want full access?")
            confirm = listen()

            if "yes" in confirm or "yeah" in confirm:
                authenticated = is_authenticated()
                
                if authenticated:
                    try:
                        import requests as req
                        req.post("http://localhost:5001/auth/simulate", timeout=2)
                    except:
                        pass
                    speak("Identity confirmed. Full access granted. What do you need?")
                else:
                    speak("Verification failed. Public mode only.")
            else:
                authenticated = False
                speak("Okay, public mode. Ask me anything general.")

        # morning briefing
        elif any(phrase in heard for phrase in ["good morning", "morning briefing", "morning update"]):
            speak("Good morning Avi! Let me get your briefing ready.")
            import requests as req
            briefing = ""
            try:
                from calendar_helper import get_todays_events
                events = get_todays_events()
                briefing += f"Your schedule today: {events}. "
            except:
                briefing += "I couldn't load your calendar. "
            try:
                w = req.get("http://localhost:5001/weather").json()
                briefing += f"Weather in Ernakulam is {w['description']}, {round(w['temp'])} degrees, feels like {round(w['feels_like'])}. Humidity is {w['humidity']} percent. "
            except:
                briefing += "Weather data is unavailable. "
            try:
                sp = req.get("http://localhost:5001/spotify/current").json()
                if sp['playing']:
                    briefing += f"You're currently listening to {sp['title']} by {sp['artist']}. "
            except:
                pass
            briefing += "Have a great day!"
            speak(briefing)

        # process query
        # home control commands
        elif "turn on" in heard or "turn off" in heard or "switch on" in heard or "switch off" in heard:
            import requests as req
            device_map = {
                "light": "lights", "lights": "lights",
                "fan": "fan",
                "ac": "ac", "air conditioner": "ac",
                "door": "door_lock", "lock": "door_lock"
            }
            action = "on" if ("turn on" in heard or "switch on" in heard) else "off"
            device = None
            for key in device_map:
                if key in heard:
                    device = device_map[key]
                    break
            if device:
                try:
                    req.post("http://localhost:5001/home/set",
                        json={"device": device, "value": action == "on"},
                        timeout=2)
                    speak(f"{device} turned {action}")
                except:
                    speak("couldn't connect to the server")
            else:
                speak("which device should I control?")

        # process query
        elif any(word in heard for word in ["what", "who", "when", "where", "how", "tell", "play", "turn", "add", "remind"]):
            reply = ask_aevi(heard, authenticated)
            speak(reply)
        
        # lock
        elif "lock" in heard or "logout" in heard:
            authenticated = False
            try:
                import requests as req
                req.post("http://localhost:5001/auth/lock", timeout=2)
            except:
                pass
            speak("Locked. Identity reset.")

if __name__ == "__main__":
    main()

