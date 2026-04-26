import os
from dotenv import load_dotenv
load_dotenv()

import spotipy
from spotipy.oauth2 import SpotifyOAuth
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

SPOTIPY_CLIENT_ID = os.environ.get("SPOTIFY_CLIENT_ID")
SPOTIPY_CLIENT_SECRET = os.environ.get("SPOTIFY_CLIENT_SECRET")
SPOTIPY_REDIRECT_URI = os.environ.get("SPOTIFY_REDIRECT_URI", "http://127.0.0.1:5001/spotify/callback")


SCOPE = "user-read-playback-state user-modify-playback-state user-read-currently-playing"

def get_spotify():
    return spotipy.Spotify(auth_manager=SpotifyOAuth(
        client_id=SPOTIPY_CLIENT_ID,
        client_secret=SPOTIPY_CLIENT_SECRET,
        redirect_uri=SPOTIPY_REDIRECT_URI,
        scope=SCOPE,
        cache_path=os.path.join(BASE_DIR, '.spotify_cache')
    ))

def get_current_track():
    try:
        sp = get_spotify()
        track = sp.current_playback()
        if not track or not track['is_playing']:
            return {"playing": False, "title": "nothing playing", "artist": "", "progress": 0, "duration": 0, "album_art": ""}
        item = track['item']
        return {
            "playing": True,
            "title": item['name'],
            "artist": ", ".join([a['name'] for a in item['artists']]),
            "progress": track['progress_ms'],
            "duration": item['duration_ms'],
            "album_art": item['album']['images'][0]['url'] if item['album']['images'] else ""
        }
    except Exception as e:
        return {"playing": False, "title": "spotify offline", "artist": "", "progress": 0, "duration": 0, "album_art": ""}

def play_pause():
    try:
        sp = get_spotify()
        track = sp.current_playback()
        if track and track['is_playing']:
            sp.pause_playback()
        else:
            sp.start_playback()
        return True
    except:
        return False

def next_track():
    try:
        sp = get_spotify()
        sp.next_track()
        return True
    except:
        return False

def prev_track():
    try:
        sp = get_spotify()
        sp.previous_track()
        return True
    except:
        return False
