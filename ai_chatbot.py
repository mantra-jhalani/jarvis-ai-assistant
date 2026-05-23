import random
import sys
import io
from datetime import datetime
import json
import os
import webbrowser

# Fix Windows console encoding for emojis/unicode
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding='utf-8', errors='replace')

# ========== VOICE LIBRARIES ==========
import pyttsx3
import speech_recognition as sr

# ========== AI LIBRARY (New SDK) ==========
from google import genai
from dotenv import load_dotenv

# ===== VOICE ENGINE SETUP =====
engine = pyttsx3.init()
recognizer = sr.Recognizer()

voice_mode = False  # VOICE OFF BY DEFAULT

# ===== GEMINI AI SETUP =====
ENV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")

def setup_gemini():
    """Setup Gemini API key - loads from .env or asks user on first run."""
    load_dotenv(ENV_FILE)
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key or api_key == "your_key_here":
        print("=" * 55)
        print("  GEMINI API KEY SETUP (One-time only)")
        print("=" * 55)
        print("To use real AI, you need a FREE Gemini API key.")
        print("Go to: https://aistudio.google.com/app/apikey")
        print("   1. Sign in with Google")
        print("   2. Click 'Create API Key'")
        print("   3. Copy the key and paste it below")
        print("=" * 55)
        api_key = input("Paste your API key here: ").strip()

        if not api_key:
            print("No key entered. AI features will be disabled.")
            return None

        # Save to .env file so user never has to enter it again
        with open(ENV_FILE, "w") as f:
            f.write(f"GEMINI_API_KEY={api_key}\n")
        print("API key saved! You won't need to enter it again.\n")

    return api_key


def create_client(api_key):
    """Create a Gemini client with the API key."""
    client = genai.Client(api_key=api_key)
    return client


SYSTEM_PROMPT = (
    "You are VibeBot, a friendly, helpful, and witty AI assistant. "
    "Keep your responses concise (2-4 sentences) unless the user asks for detail. "
    "Use emojis occasionally to keep things fun. "
    "You can help with coding, general knowledge, math, science, creative writing, and more. "
    "If asked about your creator, say you were built by a talented developer. "
    "Always be encouraging and positive."
)


def ask_gemini(client, conversation_history, user_message, user_name, memory):
    """Send a message to Gemini and get a response using conversation history."""
    try:
        # Build the full message content with context
        messages = []

        # Add system context as the first user message
        context_parts = [f"System instructions: {SYSTEM_PROMPT}"]
        if user_name:
            context_parts.append(f"The user's name is {user_name}.")
        if memory:
            memory_str = ", ".join([f"{k}: {v}" for k, v in memory.items()])
            context_parts.append(f"User's saved info: {memory_str}")

        # Build conversation history for context (last 10 exchanges)
        recent_history = conversation_history[-20:]  # last 20 messages (10 exchanges)

        contents = []
        # Add system context
        contents.append({"role": "user", "parts": [{"text": "\n".join(context_parts)}]})
        contents.append({"role": "model", "parts": [{"text": "Understood! I'm VibeBot, ready to help!"}]})

        # Add conversation history
        for msg in recent_history:
            if msg.startswith("You: "):
                contents.append({"role": "user", "parts": [{"text": msg[5:]}]})
            elif msg.startswith("Bot: "):
                contents.append({"role": "model", "parts": [{"text": msg[5:]}]})

        # Add current user message
        contents.append({"role": "user", "parts": [{"text": user_message}]})

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=contents
        )
        return response.text.strip()

    except Exception as e:
        error_msg = str(e)
        if "API_KEY_INVALID" in error_msg or "401" in error_msg:
            return "API key is invalid. Delete the .env file and restart to enter a new key."
        elif "RATE_LIMIT" in error_msg or "429" in error_msg:
            return "Too many requests. Please wait a moment and try again."
        elif "SAFETY" in error_msg:
            return "I can't respond to that due to safety guidelines. Try asking differently!"
        else:
            return f"Error talking to AI: {error_msg}"


# ===== VOICE FUNCTIONS =====

def speak(text):
    """Speak text aloud using pyttsx3."""
    # Remove emojis for speech (pyttsx3 can't say emojis)
    import re
    clean_text = re.sub(r'[^\x00-\x7F]+', '', text)
    engine.say(clean_text)
    engine.runAndWait()


def listen():
    """Listen for voice input and return recognized text."""
    with sr.Microphone() as source:
        print("Listening...")
        audio = recognizer.listen(source)
        try:
            text = recognizer.recognize_google(audio)
            print("You said:", text)
            return text.lower()
        except:
            return ""


# ===== MEMORY FUNCTIONS =====

def load_history():
    """Load chat history from file."""
    try:
        with open("history.json", "r") as file:
            return json.load(file)
    except:
        return []


def save_history(history):
    """Save chat history to file."""
    with open("history.json", "w") as file:
        json.dump(history, file)


def load_memory():
    """Load memory from file."""
    try:
        with open("memory.json", "r") as file:
            return json.load(file)
    except:
        return {}


def save_memory(memory):
    """Save memory to file."""
    with open("memory.json", "w") as file:
        json.dump(memory, file)


# ===== HELP COMMAND =====

def show_help():
    """Display all available commands."""
    print("Bot: Here are the commands you can use:")
    print("-" * 45)
    print("  /help          - Show all commands")
    print("  /time          - Show current time")
    print("  /date          - Show today's date")
    print("  /setcolor      - Set your favorite color")
    print("  /mycolor       - Show your favorite color")
    print("  /setgoal       - Save your goal")
    print("  /mygoal        - Show your goal")
    print("  /save          - Save memory permanently")
    print("  /showmemory    - Show all saved memory")
    print("  /history       - Show last 10 chats")
    print("  /clearhistory  - Clear chat history")
    print("  /voice on      - Turn on voice mode")
    print("  /voice off     - Turn off voice mode")
    print("  /exit          - Exit the chatbot")
    print("-" * 45)
    print("  System: open chrome, open youtube, open google,")
    print("          open vs code, open notepad")
    print("-" * 45)
    print("  Or just ask me anything - I'm powered by Gemini AI!")
    print("-" * 45)


# ===== COMMAND FUNCTIONS =====

def show_time():
    current_time = datetime.now().strftime("%I:%M:%S %p")
    print("Bot: Current time is:", current_time)


def show_date():
    current_date = datetime.now().strftime("%A, %B %d, %Y")
    print("Bot: Today's date is:", current_date)


def set_color(memory):
    fav_color = input("Bot: Enter your favorite color: ")
    memory["color"] = fav_color
    print("Bot: Got it! I will remember your favorite color")


def my_color(memory):
    if "color" in memory:
        print("Bot: Your favorite color is", memory["color"])
    else:
        print("Bot: I don't know your favorite color yet. Use /setcolor")


def set_goal(memory):
    goal = input("Bot: Enter your goal: ")
    memory["goal"] = goal
    print("Bot: Nice! I will remember your goal")


def my_goal(memory):
    if "goal" in memory:
        print("Bot: Your goal is:", memory["goal"])
    else:
        print("Bot: I don't know your goal yet. Use /setgoal")


def show_memory(memory):
    if memory:
        print("Bot: Here is what I remember about you:")
        for key, value in memory.items():
            print(f"  {key}: {value}")
    else:
        print("Bot: I don't have anything saved yet")


# ===== HISTORY FUNCTIONS =====

def add_to_history(history, role, message):
    """Add a message to chat history and save."""
    history.append(f"{role}: {message}")
    save_history(history)


def show_history(history):
    if not history:
        print("Bot: No chat history yet.")
        return
    print("Bot: Here is your recent chat history:")
    print("-" * 40)
    last_messages = history[-10:]
    for msg in last_messages:
        print(f"  {msg}")
    print("-" * 40)


def clear_history(history):
    history.clear()
    print("Bot: Chat history cleared!")
    save_history(history)


# ===== SYSTEM COMMANDS =====

def handle_system_command(user_message):
    """Handle system commands like opening apps/websites. Returns reply or None."""
    if "open chrome" in user_message:
        os.system("start chrome")
        return "Opening Google Chrome..."
    elif "open vs code" in user_message or "open visual studio code" in user_message:
        os.system("start code")
        return "Opening Visual Studio Code..."
    elif "open youtube" in user_message:
        webbrowser.open("https://www.youtube.com")
        return "Opening YouTube..."
    elif "open google" in user_message:
        webbrowser.open("https://www.google.com")
        return "Opening Google..."
    elif "open notepad" in user_message:
        os.system("notepad")
        return "Opening Notepad..."
    return None


# =============================================================
#                    MAIN PROGRAM
# =============================================================

def main():
    global voice_mode

    print()
    print("=" * 50)
    print("     VibeBot -- AI-Powered Chatbot")
    print("     Powered by Google Gemini AI")
    print("=" * 50)
    print()

    # Setup Gemini AI
    api_key = setup_gemini()
    ai_enabled = api_key is not None
    client = None

    if ai_enabled:
        try:
            client = create_client(api_key)
            # Quick test to verify the key works
            test_response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents="Say 'Hello! VibeBot is online!' in exactly those words."
            )
            print(f"[AI Ready] {test_response.text.strip()}")
            print()
        except Exception as e:
            print(f"Could not start AI: {e}")
            print("Falling back to basic mode.\n")
            ai_enabled = False

    if not ai_enabled:
        print("Running in basic mode (no AI). Restart with a valid API key for full features.\n")

    # Get user name
    user_name = input("Bot: What is your name? ")
    print(f"Bot: Nice to meet you, {user_name}!\n")

    # Load memory
    memory = load_memory()
    if memory:
        print("Bot: I loaded your saved memory.")
    else:
        print("Bot: No saved memory found, starting fresh.")

    # Load history
    history = load_history()
    if history:
        print("Bot: Here are your last messages:")
        last_messages = history[-5:]
        for msg in last_messages:
            print(f"  {msg}")
        print()

    print("Bot: Type /help to see all commands")
    print("Or just chat with me -- I'm a real AI now!\n")

    # ===== MAIN CHAT LOOP =====
    while True:
        # Input mode
        if voice_mode:
            user_message = listen()
        else:
            user_message = input("You: ")

        if user_message.strip() == "":
            continue

        user_message_lower = user_message.lower().strip()

        # Add user message to history
        add_to_history(history, "You", user_message)

        # ===== VOICE MODE COMMANDS =====
        if user_message_lower == "/voice on":
            voice_mode = True
            print("Bot: Voice mode is ON")
            speak("Voice mode activated")
            continue

        elif user_message_lower == "/voice off":
            voice_mode = False
            print("Bot: Voice mode OFF")
            continue

        # ===== SLASH COMMANDS =====
        elif user_message_lower == "/help":
            show_help()
            add_to_history(history, "Bot", "Displayed help commands")
            continue

        elif user_message_lower == "/time":
            show_time()
            add_to_history(history, "Bot", "Displayed current time")
            continue

        elif user_message_lower == "/date":
            show_date()
            add_to_history(history, "Bot", "Displayed current date")
            continue

        elif user_message_lower == "/setcolor":
            set_color(memory)
            add_to_history(history, "Bot", "Set favorite color")
            continue

        elif user_message_lower == "/mycolor":
            my_color(memory)
            add_to_history(history, "Bot", "Displayed favorite color")
            continue

        elif user_message_lower == "/setgoal":
            set_goal(memory)
            add_to_history(history, "Bot", "Set goal")
            continue

        elif user_message_lower == "/mygoal":
            my_goal(memory)
            add_to_history(history, "Bot", "Displayed goal")
            continue

        elif user_message_lower == "/save":
            save_memory(memory)
            print("Bot: Memory saved permanently!")
            add_to_history(history, "Bot", "Memory saved permanently")
            continue

        elif user_message_lower == "/showmemory":
            show_memory(memory)
            add_to_history(history, "Bot", "Displayed full memory")
            continue

        elif user_message_lower == "/history":
            show_history(history)
            continue

        elif user_message_lower == "/clearhistory":
            clear_history(history)
            continue

        elif user_message_lower in ["/exit", "bye", "quit", "exit"]:
            reply = f"Goodbye {user_name}! See you soon!"
            print(f"Bot: {reply}")
            add_to_history(history, "Bot", reply)
            if voice_mode:
                speak(reply)
            save_memory(memory)
            break

        # ===== SYSTEM COMMANDS =====
        else:
            system_reply = handle_system_command(user_message_lower)
            if system_reply:
                print(f"Bot: {system_reply}")
                add_to_history(history, "Bot", system_reply)
                if voice_mode:
                    speak(system_reply)
                continue

            # ===== AI RESPONSE (THE MAGIC!) =====
            if ai_enabled and client:
                print("Bot: ", end="", flush=True)
                reply = ask_gemini(client, history, user_message, user_name, memory)
                print(reply)
            else:
                # Fallback basic responses (no AI)
                if user_message_lower in ["hi", "hello", "hey"]:
                    reply = random.choice(["Hello!", "Hi there!", "Hey! How can I help you?"])
                elif "how are you" in user_message_lower:
                    reply = random.choice(["I'm doing great!", "Feeling awesome!", "All good!"])
                elif "your name" in user_message_lower:
                    reply = "My name is VibeBot"
                elif "my name" in user_message_lower:
                    reply = f"Your name is {user_name}"
                else:
                    reply = "I'm in basic mode right now. Restart with a Gemini API key for real AI!"
                print(f"Bot: {reply}")

            add_to_history(history, "Bot", reply)
            if voice_mode:
                speak(reply)


if __name__ == "__main__":
    main()
