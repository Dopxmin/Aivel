"""
cognitive_chat.py
Real Generative AI (LLM) Conversational & Tactical Reasoning Engine for PvPAI.
Uses Google Gemini API via official google-genai SDK in an asynchronous background thread.
Provides genuine natural language understanding, combat reasoning, and proactive questions.
"""
import os
import sys
import time
import queue
import threading
from typing import Dict, Any, Optional

class CognitiveChatAgent:
    def __init__(self):
        self.api_key: Optional[str] = self._discover_api_key()
        self.client = None
        self.llm_available = False

        # Asynchronous communication queues
        self.request_queue: queue.Queue = queue.Queue()
        self.reply_queue: queue.Queue = queue.Queue()

        # Telemetry & Combat awareness
        self.current_hp: float = 20.0
        self.target_name: str = "Ninguno"
        self.target_hp: float = 20.0
        self.target_dist: float = 30.0
        self.hits_landed: int = 0
        self.swings_missed: int = 0
        self.total_steps: int = 0
        self.damage_dealt: float = 0.0
        self.damage_taken: float = 0.0
        self.duel_mode: bool = False

        # Proactive reflection timer
        self.last_proactive_time: float = time.time()
        self.proactive_interval: float = 50.0  # seconds

        # Coaching modifiers (tuned by player chat feedback)
        self.coaching_spacing_bonus: float = 1.0
        self.coaching_aggression_bonus: float = 1.0
        self.coaching_strafe_bonus: float = 1.0
        self.coaching_reset_bonus: float = 1.0

        # Initialize Gemini client if key is present
        self._init_llm()

        # Start asynchronous worker thread for non-blocking LLM inference
        self.worker_thread = threading.Thread(target=self._llm_worker_loop, daemon=True)
        self.worker_thread.start()

    def _discover_api_key(self) -> Optional[str]:
        """Finds Gemini API key from environment or gemini_key.txt file."""
        key = os.environ.get("GEMINI_API_KEY")
        if key and key.strip():
            return key.strip()
            
        key_file = os.path.join(os.path.dirname(__file__), "gemini_key.txt")
        if os.path.exists(key_file):
            try:
                with open(key_file, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line or line.startswith("#"):
                            continue
                        if "=" in line:
                            _, val = line.split("=", 1)
                            val = val.strip().strip('"').strip("'")
                            if val:
                                return val
                        else:
                            return line.strip('"').strip("'")
            except Exception:
                pass
        return None

    def _init_llm(self):
        """Initializes google-genai client."""
        if not self.api_key:
            self.api_key = self._discover_api_key()
            
        if self.api_key:
            try:
                from google import genai
                self.client = genai.Client(api_key=self.api_key)
                self.llm_available = True
                print("[PvPAI-Chat] Real Gemini Generative AI engine connected successfully!")
            except Exception as e:
                print(f"[PvPAI-Chat] Warning: Could not initialize Gemini client ({e})")
                self.llm_available = False
        else:
            self.llm_available = False

    def update_telemetry(self, state: Dict[str, Any], step_count: int, hits: int = 0, misses: int = 0, dmg_dealt: float = 0.0, dmg_taken: float = 0.0):
        """Updates internal awareness with real-time physical combat data."""
        self.total_steps = step_count
        self.hits_landed += hits
        self.swings_missed += misses
        self.damage_dealt += dmg_dealt
        self.damage_taken += dmg_taken

        player = state.get("player", {})
        target = state.get("target", {})
        self.current_hp = player.get("health", 20.0)
        self.target_name = target.get("name", "Ninguno")
        self.target_hp = target.get("health", 20.0)
        self.target_dist = target.get("distance", 30.0)

    def get_coaching_modifiers(self) -> Dict[str, float]:
        """Returns reward modulation factors."""
        return {
            "spacing_mult": self.coaching_spacing_bonus,
            "aggression_mult": self.coaching_aggression_bonus,
            "strafe_mult": self.coaching_strafe_bonus,
            "reset_mult": self.coaching_reset_bonus,
            "duel_mode": self.duel_mode
        }

    def process_incoming_chat(self, raw_message: str):
        """Dispatches player chat message to asynchronous LLM reasoning queue and updates coaching weights."""
        lower = raw_message.lower()
        if any(w in lower for w in ["agresivo", "ataca", "presiona", "rushea", "ve con todo"]):
            self.coaching_aggression_bonus = 2.0
            self.coaching_spacing_bonus = 0.9
        if any(w in lower for w in ["distancia", "espacio", "2.9", "rango", "reach", "lejos"]):
            self.coaching_spacing_bonus = 2.2
            self.coaching_aggression_bonus = 0.8
        if any(w in lower for w in ["strafe", "zigzag", "lados", "muevete"]):
            self.coaching_strafe_bonus = 2.0
        if any(w in lower for w in ["w-tap", "wtap", "s-tap", "stap", "reset"]):
            self.coaching_reset_bonus = 2.5
        if any(w in lower for w in ["duelo", "duel", "peleemos", "pelea conmigo", "atácame", "1v1"]):
            self.duel_mode = True
        if any(w in lower for w in ["alto", "detente", "paz", "stop", "no me ataques"]):
            self.duel_mode = False

        # Check if user added key during runtime
        if not self.llm_available:
            self._init_llm()

        self.request_queue.put({"type": "chat", "message": raw_message})

    def check_proactive_thought(self):
        """Periodically requests an autonomous tactical reflection or question from Gemini."""
        now = time.time()
        if now - self.last_proactive_time < self.proactive_interval:
            return
            
        self.last_proactive_time = now
        if self.llm_available and self.request_queue.empty():
            self.request_queue.put({"type": "proactive"})

    def poll_reply(self) -> Optional[str]:
        """Non-blocking retrieval of synthesized reply for Minecraft chat."""
        try:
            return self.reply_queue.get_nowait()
        except queue.Empty:
            return None

    def _build_context_prompt(self, user_msg: Optional[str] = None) -> str:
        """Constructs prompt with real-time game telemetry."""
        acc = (self.hits_landed / max(1, self.hits_landed + self.swings_missed)) * 100.0
        context = (
            f"TELEMETRIA EN VIVO:\n"
            f"- Mi salud: {self.current_hp:.1f}/20.0 HP\n"
            f"- Enemigo actual: {self.target_name} (Distancia: {self.target_dist:.1f}m, Salud: {self.target_hp:.1f}/20.0 HP)\n"
            f"- Pasos de entrenamiento PPO: {self.total_steps}\n"
            f"- Precision de golpes: {acc:.1f}% ({self.hits_landed} impactos, {self.swings_missed} fallos)\n"
            f"- Dano infligido total: {self.damage_dealt:.1f} | Dano recibido: {self.damage_taken:.1f}\n"
        )
        if user_msg:
            return (
                f"{context}\n"
                f"MENSAJE DEL JUGADOR: \"{user_msg}\"\n"
                f"Responde como PvPAI de forma directa, analitica y sincera (maximo 1-2 oraciones cortas, sin emojis)."
            )
        else:
            return (
                f"{context}\n"
                f"Haz una breve observacion tactica o preguntale a tu entrenador algo relevante sobre la pelea actual "
                f"(maximo 1 oracion concisa, sin emojis)."
            )

    def _llm_worker_loop(self):
        """Background thread executing Gemini inference without blocking Minecraft ticks."""
        system_instruction = (
            "Eres PvPAI, un agente de Inteligencia Artificial real que esta aprendiendo Minecraft PvP 1.8.9 "
            "mediante una Red Neuronal PPO pura con recursos exclusivamente humanos (clics legitimos de 8-11 CPS, "
            "movimiento sin atajos de memoria ni aimbot). Tu interlocutor es tu entrenador humano (soyasvel). "
            "Responde de forma inteligente, analitica y directa en espanol. NUNCA inventes estadisticas falsas, "
            "basa tus reflexiones en la telemetria provista. Si te dan un consejo (ej: mas distancia, strafe, w-tap), "
            "asimilalo y explica brevemente como ajustaras tu tecnica. NUNCA uses ningun emoji."
        )

        while True:
            try:
                task = self.request_queue.get()
                task_type = task.get("type")

                # If LLM is active
                if self.llm_available and self.client:
                    try:
                        user_msg = task.get("message") if task_type == "chat" else None
                        prompt = self._build_context_prompt(user_msg)

                        response = self.client.models.generate_content(
                            model="gemini-2.5-flash",
                            contents=f"{system_instruction}\n\n{prompt}"
                        )
                        text = response.text.strip()
                        # Clean up formatting for Minecraft chat (remove linebreaks, strip quotes)
                        clean = text.replace("\n", " ").replace('"', '').strip()
                        if clean:
                            self.reply_queue.put(clean)
                    except Exception as e:
                        print(f"[PvPAI-Chat] LLM inference error: {e}")
                        # Fallback response
                        if task_type == "chat":
                            self._fallback_chat_reply(task.get("message", ""))
                else:
                    # Inform user about setting Gemini API key for true generative AI
                    if task_type == "chat":
                        self._fallback_chat_reply(task.get("message", ""))

                self.request_queue.task_done()
            except Exception as e:
                time.sleep(0.5)

    def _fallback_chat_reply(self, raw_message: str):
        """Fallback message informing how to activate Gemini, plus basic contextual status."""
        lower = raw_message.lower()
        if "duelo" in lower or "vamos a pelear" in lower or "pelea" in lower:
            self.duel_mode = True
            self.reply_queue.put("Modo duelo activado. Jugando con red neuronal pura y recursos humanos.")
            return

        acc = (self.hits_landed / max(1, self.hits_landed + self.swings_missed)) * 100.0
        notice = (
            f"[Telemetria] Vida: {self.current_hp:.1f}/20 | Pasos PPO: {self.total_steps} | Precision: {acc:.1f}%. "
            f"(Coloca tu API Key en python-brain/gemini_key.txt para activar razonamiento con Gemini)."
        )
        self.reply_queue.put(notice)
