"""
JARVIS - AI Voice Assistant with Clap Detection
Powered by Google Gemini 2.5 Flash
"""

import customtkinter as ctk
import tkinter as tk
from datetime import datetime
import json, os, webbrowser, threading, struct, math, re, random, time

# ===== AI & Voice =====
from google import genai
from dotenv import load_dotenv
import pyttsx3
import speech_recognition as sr
import pyaudio

# ===== PATHS =====
APP_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_FILE = os.path.join(APP_DIR, ".env")
HISTORY_FILE = os.path.join(APP_DIR, "history.json")
MEMORY_FILE = os.path.join(APP_DIR, "memory.json")

# ===== COLORS =====
BG_DARK = "#0a0a14"
BG_SIDEBAR = "#0f0f1e"
BG_CHAT = "#111122"
BG_INPUT = "#1a1a30"
BG_USER_MSG = "#4f46e5"
BG_BOT_MSG = "#1e1e38"
ACCENT = "#818cf8"
ACCENT_GLOW = "#6366f1"
TEXT_PRIMARY = "#e8e8f0"
TEXT_DIM = "#505070"
BORDER = "#222240"
JARVIS_BLUE = "#60a5fa"
JARVIS_CYAN = "#22d3ee"
LISTENING_RED = "#ef4444"
ACTIVE_GREEN = "#4ade80"

# ===== DATA =====
def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f: return json.load(f)
    except: return default

def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False)

# ===== GEMINI AI =====
SYSTEM_PROMPT = (
    "You are JARVIS, an advanced AI assistant inspired by Iron Man's JARVIS. "
    "You are intelligent, witty, and slightly formal but friendly. "
    "Address the user as 'Sir' or 'Ma'am' occasionally. "
    "Keep responses concise (2-4 sentences) unless asked for detail. "
    "You help with anything - coding, knowledge, tasks, creativity. "
    "You are confident, helpful, and always ready to serve."
)

def setup_gemini():
    load_dotenv(ENV_FILE)
    key = os.getenv("GEMINI_API_KEY")
    if not key or key == "your_key_here": return None
    return key

def ask_gemini(client, history, msg, name, memory):
    try:
        ctx = [f"System: {SYSTEM_PROMPT}"]
        if name: ctx.append(f"User's name: {name}")
        if memory: ctx.append(f"User info: {', '.join(f'{k}:{v}' for k,v in memory.items())}")

        contents = [
            {"role": "user", "parts": [{"text": "\n".join(ctx)}]},
            {"role": "model", "parts": [{"text": "At your service. How may I assist you?"}]}
        ]
        for m in history[-20:]:
            if m.startswith("You: "): contents.append({"role": "user", "parts": [{"text": m[5:]}]})
            elif m.startswith("Bot: "): contents.append({"role": "model", "parts": [{"text": m[5:]}]})
        contents.append({"role": "user", "parts": [{"text": msg}]})

        resp = client.models.generate_content(model="gemini-2.5-flash", contents=contents)
        return resp.text.strip()
    except Exception as e:
        err = str(e)
        if "429" in err: return "Rate limit reached, Sir. Please wait a moment."
        return f"Error: {err[:80]}"

# ===== CLAP DETECTOR =====
class ClapDetector:
    """Detects claps using microphone audio amplitude spikes."""
    def __init__(self, callback, threshold=2000, cooldown=1.0):
        self.callback = callback
        self.threshold = threshold
        self.cooldown = cooldown
        self.running = False
        self.last_clap = 0
        self.thread = None

    def start(self):
        if self.running: return
        self.running = True
        self.thread = threading.Thread(target=self._listen_loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False

    def _listen_loop(self):
        CHUNK = 1024
        RATE = 44100
        try:
            pa = pyaudio.PyAudio()
            stream = pa.open(format=pyaudio.paInt16, channels=1, rate=RATE,
                           input=True, frames_per_buffer=CHUNK)
        except:
            return

        while self.running:
            try:
                data = stream.read(CHUNK, exception_on_overflow=False)
                # Calculate RMS amplitude
                count = len(data) // 2
                shorts = struct.unpack(f"{count}h", data)
                rms = math.sqrt(sum(s * s for s in shorts) / count) if count > 0 else 0

                now = time.time()
                if rms > self.threshold and (now - self.last_clap) > self.cooldown:
                    self.last_clap = now
                    self.callback()
            except:
                pass

        stream.stop_stream()
        stream.close()
        pa.terminate()


# ===== VOICE ENGINE (Thread-Safe with Queue) =====
import queue

class VoiceEngine:
    def __init__(self):
        self.speech_queue = queue.Queue()
        self.recognizer = sr.Recognizer()
        self.is_speaking = False
        # Start dedicated voice thread (pyttsx3 must run in its own thread)
        self._voice_thread = threading.Thread(target=self._voice_worker, daemon=True)
        self._voice_thread.start()

    def _voice_worker(self):
        """Dedicated thread for pyttsx3 - creates engine here for thread safety."""
        engine = pyttsx3.init()
        voices = engine.getProperty('voices')
        for v in voices:
            if 'david' in v.name.lower() or 'male' in v.name.lower():
                engine.setProperty('voice', v.id)
                break
        engine.setProperty('rate', 170)
        engine.setProperty('volume', 1.0)

        while True:
            text = self.speech_queue.get()  # blocks until speech request
            if text is None: break
            self.is_speaking = True
            try:
                clean = re.sub(r'[^\x00-\x7F]+', '', text)
                if clean.strip():
                    engine.say(clean)
                    engine.runAndWait()
            except: pass
            self.is_speaking = False

    def speak(self, text):
        """Queue text for speech - thread safe."""
        self.speech_queue.put(text)

    def listen(self):
        try:
            with sr.Microphone() as source:
                self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
                audio = self.recognizer.listen(source, timeout=5, phrase_time_limit=10)
                text = self.recognizer.recognize_google(audio)
                return text
        except:
            return None


# ===== MAIN APP =====
class JarvisApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("J.A.R.V.I.S - AI Assistant")
        self.geometry("1000x720")
        self.minsize(800, 600)
        self.configure(fg_color=BG_DARK)

        self.user_name = "Sir"
        self.memory = load_json(MEMORY_FILE, {})
        self.history = load_json(HISTORY_FILE, [])
        self.client = None
        self.ai_enabled = False
        self.is_processing = False
        self.voice_enabled = True
        self.clap_enabled = True
        self.is_listening = False

        # AI setup
        key = setup_gemini()
        if key:
            try:
                self.client = genai.Client(api_key=key)
                self.ai_enabled = True
            except: pass

        # Voice & Clap
        self.voice = VoiceEngine()
        self.clap_detector = ClapDetector(callback=self._on_clap)

        self._build_ui()
        self.after(400, self._welcome)
        self.bind("<Return>", lambda e: self._on_send())

        # Start clap detection
        if self.clap_enabled:
            self.after(1000, self.clap_detector.start)

    def _build_ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._build_sidebar()
        self._build_chat()

    def _build_sidebar(self):
        sb = ctk.CTkFrame(self, width=230, fg_color=BG_SIDEBAR, corner_radius=0)
        sb.grid(row=0, column=0, sticky="nswe")
        sb.grid_propagate(False)
        sb.grid_rowconfigure(6, weight=1)

        # JARVIS Header
        hdr = ctk.CTkFrame(sb, fg_color="transparent")
        hdr.grid(row=0, column=0, padx=20, pady=(25, 5), sticky="ew")
        ctk.CTkLabel(hdr, text="J.A.R.V.I.S",
                     font=("Consolas", 26, "bold"), text_color=JARVIS_CYAN).pack(anchor="w")
        ctk.CTkLabel(hdr, text="AI Voice Assistant",
                     font=("Segoe UI", 11), text_color=TEXT_DIM).pack(anchor="w")

        # Status
        st = ctk.CTkFrame(sb, fg_color="#141428", corner_radius=8)
        st.grid(row=1, column=0, padx=15, pady=(15, 5), sticky="ew")
        self.status_lbl = ctk.CTkLabel(st, text="ONLINE" if self.ai_enabled else "OFFLINE",
            text_color=ACTIVE_GREEN if self.ai_enabled else LISTENING_RED,
            font=("Consolas", 11, "bold"))
        self.status_lbl.pack(padx=12, pady=8, anchor="w")

        # Voice toggle
        self.voice_btn = ctk.CTkButton(sb, text="Voice: ON",
            fg_color="#1a1a35", hover_color="#252545", text_color=ACTIVE_GREEN,
            font=("Consolas", 12), height=36, corner_radius=8,
            command=self._toggle_voice)
        self.voice_btn.grid(row=2, column=0, padx=15, pady=(10, 2), sticky="ew")

        # Clap toggle
        self.clap_btn = ctk.CTkButton(sb, text="Clap Detect: ON",
            fg_color="#1a1a35", hover_color="#252545", text_color=ACTIVE_GREEN,
            font=("Consolas", 12), height=36, corner_radius=8,
            command=self._toggle_clap)
        self.clap_btn.grid(row=3, column=0, padx=15, pady=(2, 2), sticky="ew")

        # Mic button
        self.mic_btn = ctk.CTkButton(sb, text="Press to Speak",
            fg_color=ACCENT_GLOW, hover_color="#4f46e5", text_color="white",
            font=("Segoe UI", 13, "bold"), height=44, corner_radius=10,
            command=self._on_mic_press)
        self.mic_btn.grid(row=4, column=0, padx=15, pady=(10, 5), sticky="ew")

        # Commands
        ctk.CTkLabel(sb, text="COMMANDS", font=("Consolas", 10, "bold"),
                     text_color=TEXT_DIM).grid(row=5, column=0, padx=20, pady=(15, 5), sticky="w")

        cf = ctk.CTkFrame(sb, fg_color="transparent")
        cf.grid(row=6, column=0, padx=10, pady=5, sticky="new")

        cmds = [
            ("Show Time", self._cmd_time), ("Show Date", self._cmd_date),
            ("Set Color", self._cmd_set_color), ("Set Goal", self._cmd_set_goal),
            ("Save Memory", lambda: (save_json(MEMORY_FILE, self.memory), self._bot_msg("Memory saved, Sir."))),
            ("Show Memory", self._cmd_show_memory),
            ("Open Chrome", lambda: os.system("start chrome")),
            ("Open YouTube", lambda: webbrowser.open("https://www.youtube.com")),
            ("Open VS Code", lambda: os.system("start code")),
            ("Clear Chat", self._cmd_clear),
        ]
        for txt, cmd in cmds:
            ctk.CTkButton(cf, text=f"  {txt}", fg_color="transparent", hover_color="#1e1e38",
                text_color=TEXT_DIM, font=("Segoe UI", 11), anchor="w", height=30,
                corner_radius=6, command=cmd).pack(fill="x", padx=5, pady=1)

        # Name
        self.name_lbl = ctk.CTkLabel(sb, text="User: Sir",
            font=("Consolas", 11), text_color=TEXT_DIM)
        self.name_lbl.grid(row=7, column=0, padx=20, pady=(10, 20), sticky="sw")

    def _build_chat(self):
        main = ctk.CTkFrame(self, fg_color=BG_CHAT, corner_radius=0)
        main.grid(row=0, column=1, sticky="nswe")
        main.grid_rowconfigure(1, weight=1)
        main.grid_columnconfigure(0, weight=1)

        # Top bar
        top = ctk.CTkFrame(main, fg_color=BG_SIDEBAR, height=50, corner_radius=0)
        top.grid(row=0, column=0, sticky="ew")
        top.grid_propagate(False)
        top.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(top, text="  JARVIS Terminal",
            font=("Consolas", 14, "bold"), text_color=JARVIS_CYAN).grid(
            row=0, column=0, padx=15, pady=10, sticky="w")

        self.status_text = ctk.CTkLabel(top, text="Ready",
            font=("Consolas", 11), text_color=ACCENT)
        self.status_text.grid(row=0, column=1, padx=10, pady=10, sticky="e")

        # Chat area
        self.chat_scroll = ctk.CTkScrollableFrame(main, fg_color=BG_CHAT,
            scrollbar_button_color="#1a1a35", scrollbar_button_hover_color="#252545")
        self.chat_scroll.grid(row=1, column=0, sticky="nswe")
        self.chat_scroll.grid_columnconfigure(0, weight=1)

        # Input
        inp = ctk.CTkFrame(main, fg_color=BG_SIDEBAR, height=65, corner_radius=0)
        inp.grid(row=2, column=0, sticky="ew")
        inp.grid_propagate(False)
        inp.grid_columnconfigure(0, weight=1)

        inner = ctk.CTkFrame(inp, fg_color="transparent")
        inner.grid(row=0, column=0, padx=15, pady=10, sticky="ew")
        inner.grid_columnconfigure(0, weight=1)

        self.entry = ctk.CTkEntry(inner, placeholder_text="Type or clap to speak...",
            font=("Segoe UI", 13), height=42, fg_color=BG_INPUT, border_color=BORDER,
            border_width=1, text_color=TEXT_PRIMARY, placeholder_text_color=TEXT_DIM,
            corner_radius=10)
        self.entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))

        self.send_btn = ctk.CTkButton(inner, text="Send",
            font=("Consolas", 13, "bold"), fg_color=ACCENT_GLOW,
            hover_color="#4f46e5", corner_radius=10, height=42, width=100,
            command=self._on_send)
        self.send_btn.grid(row=0, column=1)

    # ===== MESSAGE DISPLAY =====
    def _add_msg(self, sender, text, is_user=False):
        row = ctk.CTkFrame(self.chat_scroll, fg_color="transparent")
        row.grid(sticky="ew", padx=8, pady=3)
        row.grid_columnconfigure(0 if is_user else 1, weight=1)

        color = BG_USER_MSG if is_user else BG_BOT_MSG
        bubble = ctk.CTkFrame(row, fg_color=color, corner_radius=14)
        col = 1 if is_user else 0
        stick = "e" if is_user else "w"
        pad = (50, 5) if is_user else (5, 50)
        bubble.grid(row=0, column=col, sticky=stick, padx=pad)

        s_color = "#a5b4fc" if is_user else JARVIS_CYAN
        ctk.CTkLabel(bubble, text=sender, font=("Consolas", 10, "bold"),
                     text_color=s_color).pack(anchor="w", padx=12, pady=(8, 0))

        ctk.CTkLabel(bubble, text=text, font=("Segoe UI", 12),
                     text_color=TEXT_PRIMARY, wraplength=480,
                     justify="left").pack(anchor="w", padx=12, pady=(3, 4))

        t = datetime.now().strftime("%I:%M %p")
        ctk.CTkLabel(bubble, text=t, font=("Consolas", 9),
                     text_color=TEXT_DIM).pack(anchor="e", padx=12, pady=(0, 6))

        self.after(50, lambda: self.chat_scroll._parent_canvas.yview_moveto(1.0))

    def _bot_msg(self, text):
        self._add_msg("JARVIS", text)
        if self.voice_enabled:
            self.voice.speak(text)

    # ===== SEND / PROCESS =====
    def _on_send(self):
        if self.is_processing: return
        msg = self.entry.get().strip()
        if not msg: return
        self.entry.delete(0, "end")
        self._process_message(msg)

    def _process_message(self, msg):
        msg_lower = msg.lower().strip()

        # System commands
        sys_reply = self._check_system_cmd(msg_lower)
        if sys_reply:
            self._add_msg("You", msg, True)
            self._bot_msg(sys_reply)
            self.history.extend([f"You: {msg}", f"Bot: {sys_reply}"])
            save_json(HISTORY_FILE, self.history)
            return

        # Slash commands
        if msg_lower.startswith("/"):
            self._handle_slash(msg_lower)
            return

        # AI message
        self._add_msg("You", msg, True)
        self.history.append(f"You: {msg}")

        if self.ai_enabled and self.client:
            self.is_processing = True
            self.send_btn.configure(state="disabled", text="...")
            self.status_text.configure(text="Processing...", text_color=JARVIS_CYAN)
            threading.Thread(target=self._ai_call, args=(msg,), daemon=True).start()
        else:
            self._bot_msg("AI offline. Please configure your Gemini API key.")

    def _ai_call(self, msg):
        reply = ask_gemini(self.client, self.history, msg, self.user_name, self.memory)
        self.after(0, self._show_ai_reply, reply)

    def _show_ai_reply(self, reply):
        self.status_text.configure(text="Ready", text_color=ACCENT)
        self.send_btn.configure(state="normal", text="Send")
        self.is_processing = False
        self._bot_msg(reply)
        self.history.append(f"Bot: {reply}")
        save_json(HISTORY_FILE, self.history)

    # ===== CLAP HANDLER =====
    def _on_clap(self):
        if self.is_listening or self.is_processing or self.voice.is_speaking:
            return
        self.after(0, self._start_voice_listen)

    def _on_mic_press(self):
        if self.is_listening or self.is_processing:
            return
        self._start_voice_listen()

    def _start_voice_listen(self):
        self.is_listening = True
        self.status_text.configure(text="Listening...", text_color=LISTENING_RED)
        self.mic_btn.configure(text="Listening...", fg_color=LISTENING_RED)
        # Brief beep/notification
        self._bot_msg("I'm listening, Sir.")
        threading.Thread(target=self._voice_listen_thread, daemon=True).start()

    def _voice_listen_thread(self):
        # Wait for TTS to finish
        time.sleep(1.5)
        text = self.voice.listen()
        self.after(0, self._voice_result, text)

    def _voice_result(self, text):
        self.is_listening = False
        self.status_text.configure(text="Ready", text_color=ACCENT)
        self.mic_btn.configure(text="Press to Speak", fg_color=ACCENT_GLOW)

        if text:
            self._process_message(text)
        else:
            self._add_msg("JARVIS", "I didn't catch that. Try again, Sir.")

    # ===== TOGGLES =====
    def _toggle_voice(self):
        self.voice_enabled = not self.voice_enabled
        if self.voice_enabled:
            self.voice_btn.configure(text="Voice: ON", text_color=ACTIVE_GREEN)
        else:
            self.voice_btn.configure(text="Voice: OFF", text_color=LISTENING_RED)

    def _toggle_clap(self):
        self.clap_enabled = not self.clap_enabled
        if self.clap_enabled:
            self.clap_btn.configure(text="Clap Detect: ON", text_color=ACTIVE_GREEN)
            self.clap_detector.start()
        else:
            self.clap_btn.configure(text="Clap Detect: OFF", text_color=LISTENING_RED)
            self.clap_detector.stop()

    # ===== COMMANDS =====
    def _check_system_cmd(self, msg):
        if "open chrome" in msg: os.system("start chrome"); return "Opening Chrome, Sir."
        if "open vs code" in msg or "open visual studio" in msg: os.system("start code"); return "Opening VS Code, Sir."
        if "open youtube" in msg: webbrowser.open("https://www.youtube.com"); return "Opening YouTube, Sir."
        if "open google" in msg: webbrowser.open("https://www.google.com"); return "Opening Google, Sir."
        if "open notepad" in msg: os.system("notepad"); return "Opening Notepad, Sir."
        if "open calculator" in msg: os.system("calc"); return "Opening Calculator, Sir."
        if "open file explorer" in msg or "open explorer" in msg: os.system("explorer"); return "Opening File Explorer, Sir."
        return None

    def _handle_slash(self, cmd):
        cmds = {"/time": self._cmd_time, "/date": self._cmd_date,
                "/help": self._cmd_help, "/setcolor": self._cmd_set_color,
                "/setgoal": self._cmd_set_goal, "/showmemory": self._cmd_show_memory,
                "/clearhistory": self._cmd_clear}
        fn = cmds.get(cmd)
        if fn: fn()
        else: self._bot_msg(f"Unknown command: {cmd}")

    def _cmd_time(self):
        self._bot_msg(f"The time is {datetime.now().strftime('%I:%M:%S %p')}, Sir.")

    def _cmd_date(self):
        self._bot_msg(f"Today is {datetime.now().strftime('%A, %B %d, %Y')}, Sir.")

    def _cmd_set_color(self):
        d = ctk.CTkInputDialog(text="Your favorite color, Sir?", title="Set Color")
        c = d.get_input()
        if c: self.memory["color"] = c; save_json(MEMORY_FILE, self.memory); self._bot_msg(f"Noted. Your favorite color is {c}.")

    def _cmd_set_goal(self):
        d = ctk.CTkInputDialog(text="What is your goal, Sir?", title="Set Goal")
        g = d.get_input()
        if g: self.memory["goal"] = g; save_json(MEMORY_FILE, self.memory); self._bot_msg(f"Your goal: {g}. I'll help you achieve it, Sir.")

    def _cmd_show_memory(self):
        if self.memory:
            m = "\n".join(f"  {k}: {v}" for k,v in self.memory.items())
            self._bot_msg(f"Your profile, Sir:\n{m}")
        else: self._bot_msg("No saved data yet, Sir.")

    def _cmd_clear(self):
        self.history.clear()
        save_json(HISTORY_FILE, self.history)
        for w in self.chat_scroll.winfo_children(): w.destroy()
        self._bot_msg("Chat cleared, Sir.")

    def _cmd_help(self):
        self._bot_msg("Commands: /time, /date, /setcolor, /setgoal, /showmemory, /clearhistory\n"
                      "Or say: open chrome, open youtube, open vs code\n"
                      "Clap to activate voice, or press the mic button.")

    # ===== WELCOME =====
    def _welcome(self):
        self._add_msg("JARVIS", "Systems initialized. All modules online.\nGemini AI connected." if self.ai_enabled
                      else "Systems initialized. AI module offline.\nPlease configure API key.")

        d = ctk.CTkInputDialog(text="How shall I address you?", title="JARVIS - Identity")
        name = d.get_input()
        if name and name.strip():
            self.user_name = name.strip()
        self.name_lbl.configure(text=f"User: {self.user_name}")
        self._bot_msg(f"Good to have you, {self.user_name}. Clap or press the mic to speak. How may I assist you?")


if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("dark-blue")
    app = JarvisApp()
    app.mainloop()
