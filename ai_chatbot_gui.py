"""
VibeBot - AI-Powered Chatbot with Modern GUI
Powered by Google Gemini 2.5 Flash
"""

import customtkinter as ctk
import tkinter as tk
from datetime import datetime
import json
import os
import webbrowser
import threading
import re

# ========== AI LIBRARY ==========
from google import genai
from dotenv import load_dotenv

# ===== CONSTANTS =====
APP_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_FILE = os.path.join(APP_DIR, ".env")
HISTORY_FILE = os.path.join(APP_DIR, "history.json")
MEMORY_FILE = os.path.join(APP_DIR, "memory.json")

# ===== COLORS =====
BG_DARK = "#0f0f1a"
BG_SIDEBAR = "#161625"
BG_CHAT = "#1a1a2e"
BG_INPUT = "#252540"
BG_USER_MSG = "#6c5ce7"
BG_BOT_MSG = "#2d2d4a"
ACCENT = "#a855f7"
ACCENT_HOVER = "#c084fc"
TEXT_PRIMARY = "#f0f0f5"
TEXT_SECONDARY = "#9090b0"
TEXT_DIM = "#606080"
BORDER_COLOR = "#2a2a45"
ONLINE_GREEN = "#4ade80"
SEND_BTN = "#7c3aed"
SEND_BTN_HOVER = "#9333ea"


# =============================================================
#                    DATA FUNCTIONS
# =============================================================

def load_history():
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return []

def save_history(history):
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False)

def load_memory():
    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}

def save_memory(memory):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(memory, f, ensure_ascii=False)


# =============================================================
#                    GEMINI AI
# =============================================================

SYSTEM_PROMPT = (
    "You are VibeBot, a friendly, helpful, and witty AI assistant. "
    "Keep your responses concise (2-4 sentences) unless the user asks for detail. "
    "Use emojis occasionally to keep things fun. "
    "You can help with coding, general knowledge, math, science, creative writing, and more. "
    "If asked about your creator, say you were built by a talented developer. "
    "Always be encouraging and positive."
)

def setup_gemini():
    load_dotenv(ENV_FILE)
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or api_key == "your_key_here":
        return None
    return api_key

def create_client(api_key):
    return genai.Client(api_key=api_key)

def ask_gemini(client, conversation_history, user_message, user_name, memory):
    try:
        context_parts = [f"System instructions: {SYSTEM_PROMPT}"]
        if user_name:
            context_parts.append(f"The user's name is {user_name}.")
        if memory:
            memory_str = ", ".join([f"{k}: {v}" for k, v in memory.items()])
            context_parts.append(f"User's saved info: {memory_str}")

        recent_history = conversation_history[-20:]

        contents = []
        contents.append({"role": "user", "parts": [{"text": "\n".join(context_parts)}]})
        contents.append({"role": "model", "parts": [{"text": "Understood! I'm VibeBot, ready to help!"}]})

        for msg in recent_history:
            if msg.startswith("You: "):
                contents.append({"role": "user", "parts": [{"text": msg[5:]}]})
            elif msg.startswith("Bot: "):
                contents.append({"role": "model", "parts": [{"text": msg[5:]}]})

        contents.append({"role": "user", "parts": [{"text": user_message}]})

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=contents
        )
        return response.text.strip()

    except Exception as e:
        error_msg = str(e)
        if "API_KEY_INVALID" in error_msg or "401" in error_msg:
            return "API key is invalid. Please update your .env file."
        elif "429" in error_msg:
            return "Rate limit reached. Please wait a few seconds and try again."
        elif "SAFETY" in error_msg:
            return "I can't respond to that due to safety guidelines."
        else:
            return f"Error: {error_msg[:100]}"


# =============================================================
#                    MAIN GUI APPLICATION
# =============================================================

class VibeBotApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        # ===== Window Setup =====
        self.title("VibeBot - AI Chatbot")
        self.geometry("950x700")
        self.minsize(750, 550)
        self.configure(fg_color=BG_DARK)

        # ===== State =====
        self.user_name = "User"
        self.memory = load_memory()
        self.history = load_history()
        self.client = None
        self.ai_enabled = False
        self.is_processing = False

        # ===== Setup AI =====
        api_key = setup_gemini()
        if api_key:
            try:
                self.client = create_client(api_key)
                self.ai_enabled = True
            except:
                self.ai_enabled = False

        # ===== Build UI =====
        self._build_ui()

        # ===== Welcome =====
        self.after(300, self._show_welcome)

        # ===== Bind Enter key =====
        self.bind("<Return>", lambda e: self._on_send())

    # ---------------------------------------------------------
    #  UI BUILDING
    # ---------------------------------------------------------

    def _build_ui(self):
        # Main container
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # ===== SIDEBAR =====
        self._build_sidebar()

        # ===== MAIN CHAT AREA =====
        self._build_chat_area()

    def _build_sidebar(self):
        sidebar = ctk.CTkFrame(self, width=220, fg_color=BG_SIDEBAR, corner_radius=0,
                                border_width=0)
        sidebar.grid(row=0, column=0, sticky="nswe")
        sidebar.grid_propagate(False)
        sidebar.grid_rowconfigure(5, weight=1)

        # Logo area
        logo_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        logo_frame.grid(row=0, column=0, padx=20, pady=(25, 5), sticky="ew")

        ctk.CTkLabel(logo_frame, text="🤖", font=("Segoe UI Emoji", 32)).pack(anchor="w")
        ctk.CTkLabel(logo_frame, text="VibeBot",
                     font=("Segoe UI", 24, "bold"), text_color=TEXT_PRIMARY).pack(anchor="w")
        ctk.CTkLabel(logo_frame, text="Powered by Gemini AI",
                     font=("Segoe UI", 11), text_color=TEXT_DIM).pack(anchor="w")

        # Status indicator
        status_frame = ctk.CTkFrame(sidebar, fg_color="#1e1e35", corner_radius=8)
        status_frame.grid(row=1, column=0, padx=15, pady=(15, 10), sticky="ew")

        self.status_dot = ctk.CTkLabel(status_frame,
            text="●  Online" if self.ai_enabled else "●  Offline",
            text_color=ONLINE_GREEN if self.ai_enabled else "#ef4444",
            font=("Segoe UI", 12))
        self.status_dot.pack(padx=12, pady=8, anchor="w")

        # Quick Commands Label
        ctk.CTkLabel(sidebar, text="QUICK COMMANDS",
                     font=("Segoe UI", 10, "bold"), text_color=TEXT_DIM).grid(
                     row=2, column=0, padx=20, pady=(15, 5), sticky="w")

        # Command buttons
        cmd_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        cmd_frame.grid(row=3, column=0, padx=10, pady=5, sticky="ew")

        commands = [
            ("🕐  Time", self._cmd_time),
            ("📅  Date", self._cmd_date),
            ("🎨  Set Color", self._cmd_set_color),
            ("🎯  Set Goal", self._cmd_set_goal),
            ("💾  Save Memory", self._cmd_save_memory),
            ("📋  Show Memory", self._cmd_show_memory),
            ("🗑️  Clear History", self._cmd_clear_history),
        ]

        for text, cmd in commands:
            btn = ctk.CTkButton(cmd_frame, text=text, fg_color="transparent",
                                hover_color="#2a2a45", text_color=TEXT_SECONDARY,
                                font=("Segoe UI", 12), anchor="w", height=32,
                                corner_radius=6, command=cmd)
            btn.pack(fill="x", padx=5, pady=1)

        # System commands label
        ctk.CTkLabel(sidebar, text="SYSTEM",
                     font=("Segoe UI", 10, "bold"), text_color=TEXT_DIM).grid(
                     row=4, column=0, padx=20, pady=(15, 5), sticky="w")

        sys_frame = ctk.CTkFrame(sidebar, fg_color="transparent")
        sys_frame.grid(row=5, column=0, padx=10, pady=5, sticky="new")

        sys_commands = [
            ("🌐  Open Chrome", lambda: os.system("start chrome")),
            ("▶️  Open YouTube", lambda: webbrowser.open("https://www.youtube.com")),
            ("🔍  Open Google", lambda: webbrowser.open("https://www.google.com")),
            ("💻  Open VS Code", lambda: os.system("start code")),
        ]

        for text, cmd in sys_commands:
            btn = ctk.CTkButton(sys_frame, text=text, fg_color="transparent",
                                hover_color="#2a2a45", text_color=TEXT_SECONDARY,
                                font=("Segoe UI", 12), anchor="w", height=32,
                                corner_radius=6, command=cmd)
            btn.pack(fill="x", padx=5, pady=1)

        # User name at bottom
        self.name_label = ctk.CTkLabel(sidebar, text="👤 User",
                                        font=("Segoe UI", 12), text_color=TEXT_DIM)
        self.name_label.grid(row=6, column=0, padx=20, pady=(10, 20), sticky="sw")

    def _build_chat_area(self):
        chat_container = ctk.CTkFrame(self, fg_color=BG_CHAT, corner_radius=0)
        chat_container.grid(row=0, column=1, sticky="nswe")
        chat_container.grid_rowconfigure(1, weight=1)
        chat_container.grid_columnconfigure(0, weight=1)

        # ===== TOP BAR =====
        topbar = ctk.CTkFrame(chat_container, fg_color=BG_SIDEBAR, height=55, corner_radius=0)
        topbar.grid(row=0, column=0, sticky="ew")
        topbar.grid_propagate(False)
        topbar.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(topbar, text="  💬  Chat with VibeBot",
                     font=("Segoe UI", 15, "bold"), text_color=TEXT_PRIMARY).grid(
                     row=0, column=0, padx=15, pady=12, sticky="w")

        self.typing_label = ctk.CTkLabel(topbar, text="",
                                          font=("Segoe UI", 11), text_color=ACCENT)
        self.typing_label.grid(row=0, column=1, padx=10, pady=12, sticky="e")

        # ===== CHAT MESSAGES AREA =====
        self.chat_frame_outer = ctk.CTkScrollableFrame(
            chat_container, fg_color=BG_CHAT,
            scrollbar_button_color="#2a2a45",
            scrollbar_button_hover_color="#3a3a55"
        )
        self.chat_frame_outer.grid(row=1, column=0, sticky="nswe", padx=0, pady=0)
        self.chat_frame_outer.grid_columnconfigure(0, weight=1)

        # ===== INPUT AREA =====
        input_container = ctk.CTkFrame(chat_container, fg_color=BG_SIDEBAR, height=70,
                                        corner_radius=0)
        input_container.grid(row=2, column=0, sticky="ew")
        input_container.grid_propagate(False)
        input_container.grid_columnconfigure(0, weight=1)

        input_inner = ctk.CTkFrame(input_container, fg_color="transparent")
        input_inner.grid(row=0, column=0, padx=15, pady=12, sticky="ew")
        input_inner.grid_columnconfigure(0, weight=1)

        self.msg_entry = ctk.CTkEntry(
            input_inner,
            placeholder_text="Type a message...",
            font=("Segoe UI", 14),
            height=44,
            fg_color=BG_INPUT,
            border_color=BORDER_COLOR,
            border_width=1,
            text_color=TEXT_PRIMARY,
            placeholder_text_color=TEXT_DIM,
            corner_radius=12
        )
        self.msg_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        self.send_btn = ctk.CTkButton(
            input_inner, text="  Send  ➤",
            font=("Segoe UI", 13, "bold"),
            fg_color=SEND_BTN,
            hover_color=SEND_BTN_HOVER,
            corner_radius=12,
            height=44, width=110,
            command=self._on_send
        )
        self.send_btn.grid(row=0, column=1)

    # ---------------------------------------------------------
    #  CHAT BUBBLE RENDERING
    # ---------------------------------------------------------

    def _add_message(self, sender, text, is_user=False):
        """Add a chat bubble to the chat area."""
        # Outer frame for alignment
        row_frame = ctk.CTkFrame(self.chat_frame_outer, fg_color="transparent")
        row_frame.grid(sticky="ew", padx=10, pady=4)
        row_frame.grid_columnconfigure(0 if is_user else 1, weight=1)

        # Bubble
        bubble_color = BG_USER_MSG if is_user else BG_BOT_MSG
        max_width = 520

        bubble = ctk.CTkFrame(row_frame, fg_color=bubble_color, corner_radius=16)

        if is_user:
            bubble.grid(row=0, column=1, sticky="e", padx=(60, 5))
        else:
            bubble.grid(row=0, column=0, sticky="w", padx=(5, 60))

        # Sender label
        sender_color = "#c4b5fd" if is_user else ACCENT
        ctk.CTkLabel(bubble, text=sender,
                     font=("Segoe UI", 10, "bold"),
                     text_color=sender_color).pack(anchor="w", padx=14, pady=(10, 0))

        # Message text
        msg_label = ctk.CTkLabel(
            bubble, text=text,
            font=("Segoe UI", 13),
            text_color=TEXT_PRIMARY,
            wraplength=max_width,
            justify="left"
        )
        msg_label.pack(anchor="w", padx=14, pady=(4, 6))

        # Timestamp
        time_str = datetime.now().strftime("%I:%M %p")
        ctk.CTkLabel(bubble, text=time_str,
                     font=("Segoe UI", 9),
                     text_color=TEXT_DIM).pack(anchor="e", padx=14, pady=(0, 8))

        # Auto-scroll to bottom
        self.chat_frame_outer.after(50, self._scroll_to_bottom)

    def _scroll_to_bottom(self):
        self.chat_frame_outer._parent_canvas.yview_moveto(1.0)

    # ---------------------------------------------------------
    #  MESSAGE HANDLING
    # ---------------------------------------------------------

    def _on_send(self):
        if self.is_processing:
            return

        msg = self.msg_entry.get().strip()
        if not msg:
            return

        self.msg_entry.delete(0, "end")

        # Check for slash commands
        msg_lower = msg.lower()

        if msg_lower.startswith("/"):
            self._handle_slash_command(msg_lower)
            return

        # Handle system commands
        sys_reply = self._handle_system_command(msg_lower)
        if sys_reply:
            self._add_message("You", msg, is_user=True)
            self._add_message("VibeBot", sys_reply)
            self.history.append(f"You: {msg}")
            self.history.append(f"Bot: {sys_reply}")
            save_history(self.history)
            return

        # Normal AI message
        self._add_message("You", msg, is_user=True)
        self.history.append(f"You: {msg}")

        if self.ai_enabled and self.client:
            self.is_processing = True
            self.send_btn.configure(state="disabled", text="  Wait...  ")
            self.typing_label.configure(text="VibeBot is typing...")

            # Run AI call in background thread
            thread = threading.Thread(target=self._get_ai_response, args=(msg,), daemon=True)
            thread.start()
        else:
            reply = self._get_basic_response(msg_lower)
            self._add_message("VibeBot", reply)
            self.history.append(f"Bot: {reply}")
            save_history(self.history)

    def _get_ai_response(self, msg):
        """Run in background thread to avoid freezing GUI."""
        reply = ask_gemini(self.client, self.history, msg, self.user_name, self.memory)
        # Schedule UI update on main thread
        self.after(0, self._display_ai_response, reply)

    def _display_ai_response(self, reply):
        self.typing_label.configure(text="")
        self.send_btn.configure(state="normal", text="  Send  ➤")
        self.is_processing = False

        self._add_message("VibeBot", reply)
        self.history.append(f"Bot: {reply}")
        save_history(self.history)

    def _get_basic_response(self, msg):
        import random
        if msg in ["hi", "hello", "hey"]:
            return random.choice(["Hello!", "Hi there!", "Hey! How can I help you?"])
        elif "how are you" in msg:
            return random.choice(["I'm doing great!", "Feeling awesome!", "All good!"])
        elif "your name" in msg:
            return "My name is VibeBot"
        else:
            return "I'm in basic mode. Please configure your Gemini API key."

    # ---------------------------------------------------------
    #  COMMAND HANDLERS
    # ---------------------------------------------------------

    def _handle_slash_command(self, cmd):
        if cmd == "/time":
            self._cmd_time()
        elif cmd == "/date":
            self._cmd_date()
        elif cmd == "/setcolor":
            self._cmd_set_color()
        elif cmd == "/mycolor":
            self._cmd_show_color()
        elif cmd == "/setgoal":
            self._cmd_set_goal()
        elif cmd == "/mygoal":
            self._cmd_show_goal()
        elif cmd == "/save":
            self._cmd_save_memory()
        elif cmd == "/showmemory":
            self._cmd_show_memory()
        elif cmd == "/clearhistory":
            self._cmd_clear_history()
        elif cmd == "/help":
            self._cmd_help()
        else:
            self._add_message("VibeBot", f"Unknown command: {cmd}. Type /help for commands.")

    def _handle_system_command(self, msg):
        if "open chrome" in msg:
            os.system("start chrome")
            return "Opening Google Chrome..."
        elif "open vs code" in msg or "open visual studio code" in msg:
            os.system("start code")
            return "Opening Visual Studio Code..."
        elif "open youtube" in msg:
            webbrowser.open("https://www.youtube.com")
            return "Opening YouTube..."
        elif "open google" in msg:
            webbrowser.open("https://www.google.com")
            return "Opening Google..."
        elif "open notepad" in msg:
            os.system("notepad")
            return "Opening Notepad..."
        return None

    def _cmd_time(self):
        t = datetime.now().strftime("%I:%M:%S %p")
        self._add_message("VibeBot", f"Current time: {t}")

    def _cmd_date(self):
        d = datetime.now().strftime("%A, %B %d, %Y")
        self._add_message("VibeBot", f"Today's date: {d}")

    def _cmd_set_color(self):
        dialog = ctk.CTkInputDialog(text="Enter your favorite color:", title="Set Color")
        color = dialog.get_input()
        if color:
            self.memory["color"] = color
            save_memory(self.memory)
            self._add_message("VibeBot", f"Got it! Your favorite color is {color}.")

    def _cmd_show_color(self):
        if "color" in self.memory:
            self._add_message("VibeBot", f"Your favorite color is: {self.memory['color']}")
        else:
            self._add_message("VibeBot", "You haven't set a favorite color yet. Use /setcolor")

    def _cmd_set_goal(self):
        dialog = ctk.CTkInputDialog(text="Enter your goal:", title="Set Goal")
        goal = dialog.get_input()
        if goal:
            self.memory["goal"] = goal
            save_memory(self.memory)
            self._add_message("VibeBot", f"Nice! Your goal is: {goal}")

    def _cmd_show_goal(self):
        if "goal" in self.memory:
            self._add_message("VibeBot", f"Your goal is: {self.memory['goal']}")
        else:
            self._add_message("VibeBot", "You haven't set a goal yet. Use /setgoal")

    def _cmd_save_memory(self):
        save_memory(self.memory)
        self._add_message("VibeBot", "Memory saved permanently!")

    def _cmd_show_memory(self):
        if self.memory:
            mem_text = "\n".join([f"  {k}: {v}" for k, v in self.memory.items()])
            self._add_message("VibeBot", f"Here's what I remember:\n{mem_text}")
        else:
            self._add_message("VibeBot", "No saved memory yet.")

    def _cmd_clear_history(self):
        self.history.clear()
        save_history(self.history)
        # Clear chat bubbles
        for widget in self.chat_frame_outer.winfo_children():
            widget.destroy()
        self._add_message("VibeBot", "Chat history cleared!")

    def _cmd_help(self):
        help_text = (
            "Available commands:\n"
            "  /time - Show current time\n"
            "  /date - Show today's date\n"
            "  /setcolor - Set favorite color\n"
            "  /mycolor - Show favorite color\n"
            "  /setgoal - Save your goal\n"
            "  /mygoal - Show your goal\n"
            "  /save - Save memory\n"
            "  /showmemory - Show all memory\n"
            "  /clearhistory - Clear chat\n"
            "  /help - Show this help\n\n"
            "Or just type anything to chat with AI!"
        )
        self._add_message("VibeBot", help_text)

    # ---------------------------------------------------------
    #  WELCOME FLOW
    # ---------------------------------------------------------

    def _show_welcome(self):
        if self.ai_enabled:
            self._add_message("VibeBot",
                "Welcome! I'm VibeBot, your AI-powered assistant.\n"
                "Powered by Google Gemini AI.\n\n"
                "Ask me anything, or use the sidebar for quick commands!")
        else:
            self._add_message("VibeBot",
                "Welcome! I'm VibeBot.\n"
                "AI features are disabled. Please add your Gemini API key to the .env file.\n"
                "Get a free key at: https://aistudio.google.com/app/apikey")

        # Ask for name
        self.after(500, self._ask_name)

    def _ask_name(self):
        dialog = ctk.CTkInputDialog(text="What's your name?", title="Welcome to VibeBot")
        name = dialog.get_input()
        if name and name.strip():
            self.user_name = name.strip()
        self.name_label.configure(text=f"👤 {self.user_name}")
        self._add_message("VibeBot", f"Nice to meet you, {self.user_name}! Let's chat!")


# =============================================================
#                    RUN APP
# =============================================================

if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")

    app = VibeBotApp()
    app.mainloop()
