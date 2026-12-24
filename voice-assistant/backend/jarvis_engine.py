"""
JARVIS - AI Voice Assistant (Headless Engine)
Electron/React-ready: emits JSON events on stdout + accepts JSON commands on stdin.
"""

# ============================================================================
# IMPORTS
# ============================================================================
import ast
import operator
import os
import sys
import json
import time
import glob
import re
import threading
import datetime
import subprocess
import webbrowser
from pathlib import Path

import speech_recognition as sr
from gtts import gTTS
import pygame

from dotenv import load_dotenv
from google import genai
from google.genai import types


# ============================================================================
# JSON EVENT BRIDGE (stdout) + COMMAND INTAKE (stdin)
# ============================================================================
def emit(payload: dict):
    """Send a JSON event to Electron/React (one JSON object per line)."""
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()


# ============================================================================
# CONFIGURATION & GLOBAL VARIABLES
# ============================================================================
pygame.mixer.init()

CHAT_FILE = Path("chat_history.json")
chat_history = []
client = None

# Load existing chat history if available
try:
    if CHAT_FILE.exists():
        with CHAT_FILE.open("r", encoding="utf-8") as f:
            chat_history = json.load(f)
    else:
        chat_history = []
except Exception:
    chat_history = []

# Engine flags
STOP_EVENT = threading.Event()


# ============================================================================
# CONFIGURATION FUNCTIONS
# ============================================================================
def configure_env():
    """Load environment variables and initialize Gemini client."""
    load_dotenv()
    global client
    api_key = os.getenv("api_key") or os.getenv("API_KEY")
    if not api_key:
        raise ValueError("API key not found. Set 'api_key' or 'API_KEY' in your .env file.")
    client = genai.Client(api_key=api_key)


def delete_chat_history():
    """Delete the chat history file."""
    try:
        if CHAT_FILE.exists():
            CHAT_FILE.unlink()
            emit({"type": "log", "speaker": "SYSTEM", "text": "Chat history deleted."})
        else:
            emit({"type": "log", "speaker": "SYSTEM", "text": "No chat history file found."})
    except Exception as e:
        emit({"type": "error", "message": f"Failed to delete chat history: {e}"})


# ============================================================================
# VOICE FUNCTIONS (Speech Recognition & Text-to-Speech)
# ============================================================================
def speak(text: str):
    """Convert text to speech and play it."""
    emit({"type": "state", "state": "speaking"})
    emit({"type": "log", "speaker": "JARVIS", "text": text})
    print(f"JARVIS: {text}")

    try:
        tts = gTTS(text=text, lang="en", slow=False)
        filename = "jarvis_speech.mp3"
        tts.save(filename)

        pygame.mixer.music.load(filename)
        pygame.mixer.music.play()

        while pygame.mixer.music.get_busy() and not STOP_EVENT.is_set():
            time.sleep(0.05)

        pygame.mixer.music.unload()
        time.sleep(0.05)

        if os.path.exists(filename):
            os.remove(filename)

    except Exception as e:
        emit({"type": "error", "message": f"Speech error: {e}"})
    finally:
        # Return to idle unless something else sets it
        emit({"type": "state", "state": "idle"})


def listen_for_wake_word():
    """Continuously listen for wake word (jarvis / hey jarvis / ok jarvis)."""
    recognizer = sr.Recognizer()
    wake_words = ["jarvis", "hey jarvis", "okay jarvis", "ok jarvis"]

    with sr.Microphone() as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.5)

        while not STOP_EVENT.is_set():
            try:
                emit({"type": "state", "state": "listening"})
                audio = recognizer.listen(source, timeout=1, phrase_time_limit=3)
                text = recognizer.recognize_google(audio, language="en-US").lower()
                emit({"type": "debug", "message": f"[wake-listen] {text}"})

                for wake_word in wake_words:
                    if wake_word in text:
                        emit({"type": "log", "speaker": "SYSTEM", "text": f"Wake word detected: {wake_word}"})
                        return True

            except sr.WaitTimeoutError:
                emit({"type": "state", "state": "idle"})
                continue
            except sr.UnknownValueError:
                continue
            except sr.RequestError as e:
                emit({"type": "error", "message": f"Speech recognition error: {e}"})
                time.sleep(1)
                continue
            except KeyboardInterrupt:
                return False

    return False


def listen_for_command():
    """Listen to user voice for commands."""
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        emit({"type": "state", "state": "listening"})
        recognizer.adjust_for_ambient_noise(source, duration=0.5)
        audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)

    try:
        query = recognizer.recognize_google(audio, language="en-US")
        emit({"type": "log", "speaker": "User", "text": query})
        return query.lower()
    except sr.WaitTimeoutError:
        emit({"type": "state", "state": "idle"})
        return ""
    except sr.UnknownValueError:
        speak("Sorry, I didn't catch that.")
        return ""
    except sr.RequestError:
        speak("Sorry, my speech service is down.")
        return ""
    finally:
        emit({"type": "state", "state": "idle"})


# ============================================================================
# AI FUNCTIONS
# ============================================================================
def ask_AI(question: str) -> str:
    """Ask Gemini AI for intelligent responses."""
    try:
        emit({"type": "state", "state": "thinking"})

        chat_history.append({
            "role": "user",
            "parts": [{"text": question}]
        })

        response = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
            contents=chat_history,
            config=types.GenerateContentConfig(
                system_instruction=(
                    "Act as an AI assistant named JARVIS that helps with general tasks and answers questions, "
                    "act like a human. keep answers short and conversational, NO asterisks."
                ),
            ),
        )

        answer = response.text or ""

        chat_history.append({
            "role": "model",
            "parts": [{"text": answer}]
        })

        with CHAT_FILE.open("w", encoding="utf-8") as f:
            json.dump(chat_history, f, indent=2, ensure_ascii=False)

        return answer

    except Exception as e:
        # Drop the unanswered question so the history stays valid
        if chat_history and chat_history[-1]["role"] == "user":
            chat_history.pop()
        emit({"type": "error", "message": f"AI error: {e}"})
        return "I'm having trouble accessing my knowledge base right now."
    finally:
        emit({"type": "state", "state": "idle"})


def greet():
    """Greet based on time of day."""
    hour = datetime.datetime.now().hour
    if hour < 12:
        speak("Good morning, sir!")
    elif hour < 18:
        speak("Good afternoon, sir!")
    else:
        speak("Good evening, sir!")
    speak("I am JARVIS. I'm now in sleep mode. Say 'Hey JARVIS' to wake me up.")


# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================
OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
SPOKEN_OPERATORS = {
    r"\bplus\b": "+",
    r"\bminus\b": "-",
    r"\b(multiplied by|times)\b": "*",
    r"(?<=\d)\s*x\s*(?=\d)": "*",
    r"\b(divided by|over)\b": "/",
}


def to_math(query: str) -> str | None:
    """Return a math expression if the query is one, otherwise None."""
    text = query.lower().replace(",", "")
    text = re.sub(r"^(please )?(calculate|what is|what's|compute|solve|evaluate)\b", "", text)
    for words, symbol in SPOKEN_OPERATORS.items():
        text = re.sub(words, symbol, text)
    text = text.strip(" ?=.")
    if re.fullmatch(r"[\d\s+\-*/().]+", text) and re.search(r"\d\s*\)*\s*[+\-*/]", text):
        return text
    return None


def calculate(expression: str) -> str:
    """Evaluate basic arithmetic without using eval."""
    def solve(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in OPERATORS:
            return OPERATORS[type(node.op)](solve(node.left), solve(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -solve(node.operand)
        raise ValueError("Unsupported expression")

    try:
        return f"The answer is {solve(ast.parse(expression, mode='eval').body)}"
    except ZeroDivisionError:
        return "Cannot divide by zero."
    except Exception:
        return "I couldn't calculate that."


def search_files(query: str) -> bool:
    """Search for files in common directories."""
    try:
        search_term = re.sub(r"(search|find|look for|files?|file named?|file called?)", "", query.lower()).strip()
        if not search_term:
            speak("What file would you like me to search for?")
            return True

        search_paths = [
            os.path.expanduser("~\\Desktop"),
            os.path.expanduser("~\\Documents"),
            os.path.expanduser("~\\Downloads"),
        ]

        found_files = []
        for p in search_paths:
            if os.path.exists(p):
                pattern = os.path.join(p, f"*{search_term}*")
                found_files.extend(glob.glob(pattern, recursive=False)[:5])

        if found_files:
            file_list = "\n".join([os.path.basename(f) for f in found_files[:10]])
            speak(f"I found {len(found_files)} file(s) matching '{search_term}'. Here are some:\n{file_list}")
        else:
            speak(f"I couldn't find any files matching '{search_term}' in common locations.")
        return True

    except Exception as e:
        speak(f"Error searching for files: {e}")
        return True


def open_folder(path_name: str) -> bool:
    """Open a folder or directory."""
    try:
        folders = {
            "desktop": os.path.expanduser("~\\Desktop"),
            "documents": os.path.expanduser("~\\Documents"),
            "downloads": os.path.expanduser("~\\Downloads"),
            "pictures": os.path.expanduser("~\\Pictures"),
            "videos": os.path.expanduser("~\\Videos"),
            "music": os.path.expanduser("~\\Music"),
        }

        path_name = path_name.lower().strip()

        if path_name in folders:
            os.startfile(folders[path_name])
            speak(f"Opening {path_name} folder")
            return True

        if os.path.isdir(path_name):
            os.startfile(path_name)
            speak(f"Opening {path_name}")
        else:
            speak(f"I couldn't find the folder '{path_name}'")
        return True

    except Exception as e:
        speak(f"Error opening folder: {e}")
        return True


def list_files(directory: str | None = None) -> bool:
    """List files in a directory."""
    try:
        directory = directory or os.getcwd()
        if os.path.exists(directory):
            files = os.listdir(directory)
            speak(f"There are {len(files)} items in this directory.")
            if len(files) <= 10:
                speak("Files: " + ", ".join(files[:10]))
        else:
            speak(f"Directory '{directory}' not found.")
        return True
    except Exception as e:
        speak(f"Error listing files: {e}")
        return True


def open_app(app_name: str) -> bool:
    """Open an application by name."""
    try:
        app_name = app_name.lower().strip()
        apps = {
            "notepad": "notepad.exe",
            "calculator": "calc.exe",
            "paint": "mspaint.exe",
            "wordpad": "wordpad.exe",
            "command prompt": "cmd.exe",
            "powershell": "powershell.exe",
            "task manager": "taskmgr.exe",
            "control panel": "control.exe",
            "settings": "ms-settings:",
            "file explorer": "explorer.exe",
            "chrome": "chrome.exe",
            "google chrome": "chrome.exe",
            "firefox": "firefox.exe",
            "edge": "msedge.exe",
            "spotify": "spotify.exe",
            "discord": "discord.exe",
            "steam": "steam.exe",
            "code": "code.exe",
            "visual studio code": "code.exe",
            "vscode": "code.exe",
        }

        # Only apps on this list can be opened
        if app_name not in apps:
            speak(f"{app_name} is not on my list of apps.")
            return True

        os.startfile(apps[app_name])
        speak(f"Opening {app_name}")
        return True

    except Exception as e:
        speak(f"Error opening application: {e}")
        return True


# ============================================================================
# COMMAND PROCESSING
# ============================================================================
pending_action = None  # "shutdown" or "restart" while waiting for "confirm"


def said(query: str, *phrases: str) -> bool:
    """True if any phrase appears as whole words."""
    return any(re.search(rf"\b{re.escape(p)}\b", query) for p in phrases)


def process_command(query: str):
    """Execute commands based on user query."""
    global pending_action
    query = (query or "").strip().lower().rstrip(".?!")
    if not query:
        return True

    # A shutdown or restart only runs if the very next command is "confirm"
    action, pending_action = pending_action, None
    if action and query in ("confirm", "yes confirm"):
        flag = "/s" if action == "shutdown" else "/r"
        speak(f"The computer will {action} in 30 seconds. Say cancel shutdown to abort.")
        subprocess.run(["shutdown", flag, "/t", "30"])
        return True

    math = to_math(query)
    opening = re.match(r"(?:please )?(?:open|launch|start|run) (?:app )?(.+)", query)

    # Cancel must be checked before shutdown
    if said(query, "cancel shutdown", "cancel shut down", "abort shutdown", "cancel restart"):
        subprocess.run(["shutdown", "/a"])
        speak("Cancelled.")

    elif said(query, "shutdown", "shut down", "turn off the computer"):
        pending_action = "shutdown"
        speak("Say confirm to shut down the computer.")

    elif said(query, "restart", "reboot") and not opening:
        pending_action = "restart"
        speak("Say confirm to restart the computer.")

    elif query in ("lock", "lock screen", "lock the screen", "lock computer", "lock the computer"):
        speak("Locking the screen.")
        subprocess.run(["rundll32.exe", "user32.dll,LockWorkStation"])

    elif said(query, "hibernate", "put computer to sleep", "computer sleep"):
        speak("Putting the computer to sleep.")
        subprocess.run(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])

    elif said(query, "go to sleep", "sleep mode", "sleep jarvis", "jarvis sleep", "standby"):
        speak("Going to sleep mode. Say 'Hey JARVIS' to wake me up.")
        return "sleep"

    elif query in ("exit", "quit", "goodbye", "exit jarvis", "quit jarvis"):
        speak("Goodbye, sir. Have a great day!")
        try:
            if client:
                client.close()
        except Exception:
            pass
        delete_chat_history()
        STOP_EVENT.set()
        return False

    elif said(query, "open youtube"):
        speak("Opening YouTube")
        webbrowser.open("https://youtube.com")

    elif said(query, "open google") and not said(query, "chrome"):
        speak("Opening Google")
        webbrowser.open("https://google.com")

    elif said(query, "open github"):
        speak("Opening GitHub")
        webbrowser.open("https://github.com")

    elif said(query, "what time is it", "what's the time", "what is the time", "tell me the time"):
        speak(f"The time is {datetime.datetime.now().strftime('%H:%M')}")

    elif said(query, "what's the date", "what is the date", "what is today's date", "what's today's date"):
        speak(f"Today is {datetime.datetime.now().strftime('%B %d, %Y')}")

    elif math:
        speak(calculate(math))

    elif said(query, "search file", "find file", "look for file", "file named", "file called"):
        search_files(query)

    elif said(query, "open folder", "open directory"):
        open_folder(re.sub(r"\b(open folder|open directory|folder|directory)\b", "", query).strip())

    elif said(query, "list files", "show files"):
        directory = re.sub(r"\b(list files|show files|in directory|in folder|in)\b", "", query).strip()
        list_files(directory or os.getcwd())

    elif opening:
        open_app(re.sub(r"\s+(app|application|program)$", "", opening.group(1)))

    else:
        speak(ask_AI(query))

    return True


# ============================================================================
# ENGINE: VOICE LOOP
# ============================================================================
def voice_loop():
    """Main voice loop: sleep -> wake word -> active commands."""
    emit({"type": "state", "state": "idle"})
    is_awake = False

    while not STOP_EVENT.is_set():
        try:
            if not is_awake:
                # Sleep mode: wait for wake word
                emit({"type": "state", "state": "idle"})
                ok = listen_for_wake_word()
                if not ok:
                    continue
                speak("Yes, sir?")
                is_awake = True
                emit({"type": "state", "state": "idle"})

            if is_awake:
                query = listen_for_command()
                if query:
                    result = process_command(query)

                    if result is False:
                        break
                    elif result == "sleep":
                        is_awake = False
                        emit({"type": "state", "state": "idle"})

        except KeyboardInterrupt:
            STOP_EVENT.set()
            break
        except Exception as e:
            emit({"type": "error", "message": f"Error in voice loop: {e}"})
            time.sleep(0.5)


# ============================================================================
# ENGINE: STDIN COMMAND LOOP (for Electron)
# ============================================================================
def stdin_loop():
    """
    Accept JSON commands from Electron on stdin:
      - {"type":"ask","text":"..."}
      - {"type":"command","text":"..."}  (same as process_command)
      - {"type":"sleep"}
      - {"type":"exit"}
      - {"type":"ping"}
    """
    for line in sys.stdin:
        if STOP_EVENT.is_set():
            break

        line = line.strip()
        if not line:
            continue

        try:
            msg = json.loads(line)
        except Exception:
            emit({"type": "error", "message": "Invalid JSON received on stdin."})
            continue

        mtype = msg.get("type")

        if mtype == "ping":
            emit({"type": "pong"})
            continue

        if mtype == "exit":
            process_command("exit")
            continue

        if mtype == "sleep":
            emit({"type": "state", "state": "idle"})
            continue

        if mtype in ("ask", "command"):
            text = (msg.get("text") or "").strip()
            if not text:
                continue
            emit({"type": "log", "speaker": "User", "text": text})
            # ask/command both go through the same processor, since your processor routes AI vs utilities
            result = process_command(text)
            if result is False:
                break
            continue

        emit({"type": "error", "message": f"Unknown stdin message type: {mtype}"})


# ============================================================================
# MAIN
# ============================================================================
def main():
    emit({"type": "state", "state": "booting"})

    configure_env()
    greet()

    emit({"type": "log", "speaker": "SYSTEM", "text": "JARVIS engine started (headless)."})
    emit({"type": "state", "state": "idle"})

    # Start stdin control thread (Electron can send commands)
    t = threading.Thread(target=stdin_loop, daemon=True)
    t.start()

    # Run voice loop on main thread
    voice_loop()

    emit({"type": "state", "state": "exiting"})
    try:
        if client:
            client.close()
    except Exception:
        pass


if __name__ == "__main__":
    main()
