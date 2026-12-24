# AI Voice Assistant

A desktop voice assistant for Windows, built with Python, React, Electron and the Gemini API. Say "Hey Jarvis" to wake it.

## Features
- Wake word, speech recognition and spoken replies
- Opens listed apps, websites and folders, searches files and does basic math
- Lock, sleep, shutdown and restart (shutdown and restart need you to say "confirm")
- Answers other questions with Gemini

Planned: the Settings, Command History and Chat Log panels are placeholders.

## Setup
You need Python 3.10+, Node.js and a microphone.

1. Copy `.env.example` to `.env` and add your Gemini API key.
2. `pip install -r requirements.txt`
3. `cd ui` then `npm install`
4. Run `npm run dev`, and in a second terminal in `ui` run `npm run electron`.

Speech recognition and text-to-speech use Google services and need internet. Chat history is saved locally until you say "exit".
