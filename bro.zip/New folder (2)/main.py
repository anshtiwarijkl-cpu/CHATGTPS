import requests
import json
import uuid
import os
import time
import threading
from datetime import datetime
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
from telebot.apihelper import ApiTelegramException

# ==================== CONFIGURATION ====================
BOT_TOKEN = "8926092088:AAESJNATAhdUS4wOwU4iAUWEMFcn3gUUmNQ"
ADMIN_IDS = [8674362992]
CONFIG_FILE = "config.json"
COOKIES_FILE = "cookies.json"
CHANNEL_USERNAME = "@editortrue"

# ==================== PAYLOAD CONFIGURATION ====================
PAYLOAD_CONFIG = {
    "model": "auto",
    "history_and_training_disabled": False,
    "enable_message_followups": True,
    "force_use_sse": True,
    "force_use_search": None,
    "force_paragen": False,
    "supports_buffering": False,
    "timezone": "Africa/Cairo",
    "timezone_offset_min": -180,
    "system_hints": [],
    "is_onboarding_conversation": False,
    "no_auth_ad_preferences": {"personalization_enabled": False, "history_enabled": True},
    "client_prepare_dispatch": "debounced",
    "client_prepare_source": "composer_editor_state",
    "client_prepare_state": "success"
}

PAYLOAD_LABELS = {
    "model": "Model",
    "history_and_training_disabled": "Disable History & Training",
    "enable_message_followups": "Enable Message Followups",
    "force_use_sse": "Force Use SSE",
    "force_use_search": "Force Use Search",
    "force_paragen": "Force Paragen",
    "supports_buffering": "Supports Buffering",
    "timezone": "Timezone",
    "timezone_offset_min": "Timezone Offset",
    "system_hints": "System Hints",
    "is_onboarding_conversation": "Onboarding Conversation",
    "no_auth_ad_preferences": "No Auth Ad Preferences",
    "client_prepare_dispatch": "Client Prepare Dispatch",
    "client_prepare_source": "Client Prepare Source",
    "client_prepare_state": "Client Prepare State"
}

# ==================== CHATGPT CLASS ====================
class ChatGPT:
    def __init__(self):
        self.session = requests.Session()
        self.payload_config = PAYLOAD_CONFIG.copy()
        self.device_id = None
        self.conduit_token = None
        self.chat_req_token = None
        self.play_integrity_token = None
        self.convo_session_id = None
        self.turn_trace_id = None

        self.base_url = "https://android.chat.openai.com"
        self.prepare_path = "/backend-anon/f/conversation/prepare"
        self.sentinel_path = "/backend-anon/sentinel/chat-requirements"
        self.conversation_path = "/backend-anon/f/conversation"
        self.user_agent = "ChatGPT/1.2026.195 (Android 15; RMX3834; build 2619512)"
        self.device_tier = "lower_mid"
        self.account_id = "default"
        self.residency_region = "no_constraint"
        self.accept_language = "ar-EG,ar;q=0.9,en-US;q=0.8,en;q=0.7"
        self.timezone = "Africa/Cairo"
        self.timezone_offset = -180

        self.load_state()
        if not self.device_id:
            self.device_id = str(uuid.uuid4())
            self.save_state()
        self.init_session()

    def load_state(self):
        """Load saved state from config files"""
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.device_id = data.get("device_id")
            self.play_integrity_token = data.get("play_integrity_token", "")
            self.conduit_token = data.get("conduit_token", "")
            if "payload_config" in data:
                for k, v in data["payload_config"].items():
                    if k in self.payload_config:
                        self.payload_config[k] = v
            for attr in ["base_url","prepare_path","sentinel_path","conversation_path",
                          "user_agent","device_tier","account_id","residency_region",
                          "accept_language","timezone","timezone_offset"]:
                if attr in data:
                    setattr(self, attr, data[attr])
        if os.path.exists(COOKIES_FILE):
            with open(COOKIES_FILE, "r") as f:
                self.session.cookies.update(json.load(f))
        self.validate_payload_config()

    def validate_payload_config(self):
        """Validate and correct payload configuration values"""
        valid_states = ["success", "failed", "prepared"]
        if self.payload_config.get("client_prepare_state") not in valid_states:
            self.payload_config["client_prepare_state"] = "success"
        if self.payload_config.get("force_use_search") not in (True, False, None):
            self.payload_config["force_use_search"] = None
        bool_fields = ["history_and_training_disabled", "enable_message_followups",
                       "force_use_sse", "force_paragen", "supports_buffering",
                       "is_onboarding_conversation"]
        for f in bool_fields:
            if not isinstance(self.payload_config.get(f), bool):
                self.payload_config[f] = False
        self.save_state()

    def save_state(self):
        """Save current state to config files"""
        data = {
            "device_id": self.device_id,
            "play_integrity_token": self.play_integrity_token,
            "conduit_token": self.conduit_token,
            "payload_config": self.payload_config,
            "base_url": self.base_url,
            "prepare_path": self.prepare_path,
            "sentinel_path": self.sentinel_path,
            "conversation_path": self.conversation_path,
            "user_agent": self.user_agent,
            "device_tier": self.device_tier,
            "account_id": self.account_id,
            "residency_region": self.residency_region,
            "accept_language": self.accept_language,
            "timezone": self.timezone,
            "timezone_offset": self.timezone_offset
        }
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        with open(COOKIES_FILE, "w") as f:
            json.dump(self.session.cookies.get_dict(), f, indent=2)

    def generate_sentry(self):
        """Generate Sentry trace headers"""
        tid = uuid.uuid4().hex
        self.sentry_trace = f"{tid[:16]}-{tid[16:32]}"
        self.baggage = f"sentry-environment=production,sentry-org_id=33249,sentry-public_key=6884768431e4ba548d58cbf3ad96e4ce,sentry-release=com.openai.chatgpt%401.2026.195%2B2619512,sentry-sample_rand=0.{int(time.time()*1000)%1000000},sentry-trace_id={tid[:16]}"

    def common_headers(self):
        """Generate common headers for API requests"""
        self.generate_sentry()
        return {
            "host": self.base_url.replace("https://", ""),
            "user-agent": self.user_agent,
            "oai-package-name": "com.openai.chatgpt",
            "oai-client-type": "android",
            "oai-device-id": self.device_id,
            "accept-language": self.accept_language,
            "x-device-tier": self.device_tier,
            "chatgpt-account-id": self.account_id,
            "chatgpt-residency-region": self.residency_region,
            "accept": "application/json",
            "sentry-trace": self.sentry_trace,
            "baggage": self.baggage,
            "accept-encoding": "gzip"
        }

    def init_session(self):
        """Initialize a new ChatGPT session"""
        self.convo_session_id = str(uuid.uuid4())
        self.turn_trace_id = str(uuid.uuid4())

        # Prepare endpoint
        url = f"{self.base_url}{self.prepare_path}"
        headers = {**self.common_headers(),
                   "x-oai-convo-session-id": self.convo_session_id,
                   "x-oai-turn-trace-id": self.turn_trace_id,
                   "x-conduit-token": self.conduit_token or "",
                   "x-openai-target-path": self.prepare_path,
                   "content-type": "application/json"}
        prepare_body = {
            "action":"next","messages":[],"model":self.payload_config["model"],
            "history_and_training_disabled":self.payload_config["history_and_training_disabled"],
            "fork_from_shared_post":False,"enable_message_followups":False,
            "force_use_sse":False,"force_use_search":None,"force_paragen":False,
            "supports_buffering":False,"timezone":self.timezone,
            "timezone_offset_min":self.timezone_offset,
            "system_hints":self.payload_config["system_hints"],
            "is_onboarding_conversation":self.payload_config["is_onboarding_conversation"],
            "no_auth_ad_preferences":self.payload_config["no_auth_ad_preferences"],
            "client_prepare_dispatch":self.payload_config["client_prepare_dispatch"],
            "client_prepare_source":self.payload_config["client_prepare_source"]
        }
        try:
            r = self.session.post(url, headers=headers, json=prepare_body)
            if r.ok and "conduit_token" in r.json():
                self.conduit_token = r.json()["conduit_token"]
                self.save_state()
        except:
            pass

        # Sentinel endpoint
        url2 = f"{self.base_url}{self.sentinel_path}"
        headers2 = {**self.common_headers(),
                    "x-openai-target-path": self.sentinel_path,
                    "content-type": "application/json"}
        try:
            r = self.session.post(url2, headers=headers2, json={})
            if r.ok:
                self.chat_req_token = r.json()["token"]
        except:
            pass
        self.save_state()

    def send_message(self, text, conversation_id=None, parent_id=None, on_token=None, retry=True):
        """
        Send a message to ChatGPT and stream the response
        
        Args:
            text: User message
            conversation_id: Previous conversation ID (for context)
            parent_id: Previous parent message ID
            on_token: Callback function for streaming tokens
            retry: Whether to retry on failure
            
        Returns:
            Tuple: (full_response, conversation_id, parent_id, model_used, error)
        """
        url = f"{self.base_url}{self.conversation_path}"
        sentinel = {"bot_token": {"play_integrity_token": self.play_integrity_token or "",
                                  "chat_requirement_token": self.chat_req_token or ""}}
        headers = {**self.common_headers(),
                   "accept":"text/event-stream,application/json",
                   "cache-control":"no-cache",
                   "x-sentinel-payload":json.dumps(sentinel),
                   "x-conduit-token":self.conduit_token or "",
                   "x-oai-convo-session-id":self.convo_session_id,
                   "x-oai-turn-trace-id":str(uuid.uuid4()),
                   "oai-echo-logs":"1,552,0,822,1,3296,1,5355,0,5533,1,8297,0,8739,1,9818,0,11081,1,12543",
                   "x-openai-target-path":self.conversation_path,
                   "content-type":"application/json"}
        msg_id = str(uuid.uuid4())
        body = {
            "action":"next",
            "messages":[{"id":msg_id,"author":{"role":"user"},
                          "content":{"parts":[text],"content_type":"text"},
                          "status":"finished_successfully","recipient":"all",
                          "metadata":{"model_slug":self.payload_config["model"],
                                     "default_model_slug":"auto"}}],
            "model":self.payload_config["model"],
            "history_and_training_disabled":self.payload_config["history_and_training_disabled"],
            "enable_message_followups":self.payload_config["enable_message_followups"],
            "force_use_sse":self.payload_config["force_use_sse"],
            "force_use_search":self.payload_config["force_use_search"],
            "force_paragen":self.payload_config["force_paragen"],
            "supports_buffering":self.payload_config["supports_buffering"],
            "timezone":self.timezone,
            "timezone_offset_min":self.timezone_offset,
            "system_hints":self.payload_config["system_hints"],
            "is_onboarding_conversation":self.payload_config["is_onboarding_conversation"],
            "no_auth_ad_preferences":self.payload_config["no_auth_ad_preferences"],
            "client_prepare_state":self.payload_config["client_prepare_state"],
            "stream":True
        }
        if conversation_id:
            body["conversation_id"] = conversation_id
        if parent_id:
            body["parent_message_id"] = parent_id

        try:
            r = self.session.post(url, headers=headers, json=body, stream=True)
            if r.status_code in (401, 403, 422, 500) and retry:
                self.init_session()
                return self.send_message(text, conversation_id, parent_id, on_token, False)
            r.raise_for_status()
        except Exception as e:
            error_msg = f"Exception: {e}\nStatus: {r.status_code}\nBody: {json.dumps(body, indent=2, ensure_ascii=False)[:1000]}"
            return None, None, None, None, error_msg

        if "x-conduit-token" in r.headers:
            self.conduit_token = r.headers["x-conduit-token"]
            self.save_state()

        full_text = ""
        new_conv = conversation_id
        new_parent = parent_id
        model_used = self.payload_config["model"]

        try:
            for line in r.iter_lines(decode_unicode=True):
                if not line or not line.startswith("data: "):
                    continue
                data = line[6:]
                if data == "[DONE]":
                    break
                try:
                    ev = json.loads(data)
                except:
                    continue
                if ev.get("type") == "resume_conversation_token":
                    new_conv = ev.get("conversation_id", new_conv)
                if "message" in ev:
                    m = ev["message"]
                    if m["author"]["role"] == "assistant" and m.get("channel") == "final":
                        new_parent = m["id"]
                        if "metadata" in m and "model_slug" in m["metadata"]:
                            model_used = m["metadata"]["model_slug"]
                        parts = m["content"]["parts"]
                        if parts:
                            cur = "".join(parts)
                            if cur != full_text:
                                new_part = cur[len(full_text):]
                                full_text = cur
                                if on_token:
                                    on_token(new_part)
        except Exception as e:
            error_msg = f"Stream Error: {e}"
            return full_text or None, new_conv, new_parent, model_used, error_msg

        self.save_state()
        return full_text, new_conv, new_parent, model_used, None

# ==================== USER SESSIONS CLASS ====================
class UserSessions:
    def __init__(self):
        self.sessions = {}
        self.timeout = 1800  # 30 minutes

    def get(self, chat_id):
        """Get or create a user session"""
        if chat_id not in self.sessions:
            self.sessions[chat_id] = {
                "conversation_id": None,
                "parent_id": None,
                "history": [],
                "last_active": datetime.now()
            }
        self.sessions[chat_id]["last_active"] = datetime.now()
        return self.sessions[chat_id]

    def reset(self, chat_id):
        """Reset a user's session"""
        self.sessions[chat_id] = {
            "conversation_id": None,
            "parent_id": None,
            "history": [],
            "last_active": datetime.now()
        }

    def timeout_check(self):
        """Remove inactive sessions"""
        now = datetime.now()
        for cid in list(self.sessions.keys()):
            if (now - self.sessions[cid]["last_active"]).total_seconds() > self.timeout:
                del self.sessions[cid]

    def active_count(self):
        return len(self.sessions)

# ==================== INITIALIZE BOT ====================
gpt = ChatGPT()
users = UserSessions()
bot = telebot.TeleBot(BOT_TOKEN)

def auto_saver():
    """Background thread to clean inactive sessions"""
    while True:
        time.sleep(300)  # Check every 5 minutes
        users.timeout_check()

threading.Thread(target=auto_saver, daemon=True).start()

def is_admin(uid):
    return uid in ADMIN_IDS

# ==================== SUBSCRIPTION CHECK ====================
def check_subscription(user_id):
    """Check if user is subscribed to the channel"""
    try:
        member = bot.get_chat_member(CHANNEL_USERNAME, user_id)
        return member.status not in ['left', 'kicked']
    except ApiTelegramException as e:
        # If channel doesn't exist or bot isn't admin, allow access temporarily
        return True

def bool_icon(value):
    return "✅" if value else "❌"

def search_icon(value):
    return "✅" if value else ("❌" if value is False else "⚪")

def safe_edit_text(text, chat_id, mid, **kwargs):
    """Safely edit a message without triggering 'not modified' errors"""
    try:
        return bot.edit_message_text(text, chat_id, mid, **kwargs)
    except ApiTelegramException as e:
        if "message is not modified" not in str(e):
            raise

# ==================== KEYBOARD MENUS ====================
def main_menu():
    """Main menu keyboard"""
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("🆕 New Chat", callback_data="new_chat"),
        InlineKeyboardButton("ℹ️ Session Status", callback_data="session_status"),
        InlineKeyboardButton("⚙️ Payload Settings", callback_data="payload_menu")
    )
    return kb

def payload_menu():
    """Payload settings menu"""
    kb = InlineKeyboardMarkup(row_width=2)
    for key, label in PAYLOAD_LABELS.items():
        val = gpt.payload_config.get(key)
        if isinstance(val, bool):
            icon = bool_icon(val)
        elif key == "force_use_search":
            icon = search_icon(val)
        elif isinstance(val, (list, dict)):
            icon = "⚙️"
        else:
            icon = f"`{val}`" if val else "⚪"
        kb.add(InlineKeyboardButton(f"{label}: {icon}", callback_data=f"edit|{key}"))
    kb.add(
        InlineKeyboardButton("📊 Full JSON", callback_data="show_payload"),
        InlineKeyboardButton("🔙 Main Menu", callback_data="main_menu")
    )
    return kb

def boolean_edit_menu(key):
    """Boolean value edit menu"""
    current = gpt.payload_config[key]
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("✅ Enable" if not current else "✅ Enabled", callback_data=f"toggle|{key}|true"),
        InlineKeyboardButton("❌ Disable" if current else "❌ Disabled", callback_data=f"toggle|{key}|false")
    )
    kb.add(InlineKeyboardButton("🔙 Back", callback_data="payload_menu"))
    return kb

def search_edit_menu(key):
    """Search (tri-state) value edit menu"""
    current = gpt.payload_config[key]
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(
        InlineKeyboardButton("✅ True", callback_data=f"search_toggle|{key}|true"),
        InlineKeyboardButton("❌ False", callback_data=f"search_toggle|{key}|false"),
        InlineKeyboardButton("⚪ None", callback_data=f"search_toggle|{key}|none")
    )
    kb.add(InlineKeyboardButton("🔙 Back", callback_data="payload_menu"))
    return kb

def model_edit_menu():
    """Model selection menu"""
    current = gpt.payload_config["model"]
    models = ["auto", "gpt-4o", "gpt-5", "gpt-5-5"]
    kb = InlineKeyboardMarkup(row_width=2)
    for m in models:
        kb.add(InlineKeyboardButton(f"{m} {'✅' if m == current else ''}", callback_data=f"model_select|{m}"))
    kb.add(InlineKeyboardButton("🔙 Back", callback_data="payload_menu"))
    return kb

# ==================== COMMAND HANDLERS ====================
@bot.message_handler(commands=['start'])
def start(msg):
    if not check_subscription(msg.from_user.id):
        bot.send_message(
            msg.chat.id,
            "⚠️ You must subscribe to the channel first to use this bot:\n"
            "https://t.me/editortrue",
            reply_markup=InlineKeyboardMarkup().add(
                InlineKeyboardButton("Subscribe Now", url="https://t.me/editortrue")
            )
        )
        return
    bot.send_message(
        msg.chat.id,
        "🤖 **Welcome!**\nChatGPT Bot with live streaming and Payload settings.\nSend your message.",
        parse_mode="Markdown",
        reply_markup=main_menu()
    )

@bot.message_handler(commands=['new'])
def new(msg):
    if not check_subscription(msg.from_user.id):
        bot.send_message(msg.chat.id, "⚠️ You must subscribe to @editortrue first.")
        return
    users.reset(msg.chat.id)
    bot.reply_to(msg, "✅ New conversation started.", reply_markup=main_menu())

# ==================== TEXT MESSAGE HANDLER WITH STREAMING ====================
@bot.message_handler(func=lambda m: True, content_types=['text'])
def handle_text(msg):
    chat_id = msg.chat.id
    
    # Check subscription
    if not check_subscription(msg.from_user.id):
        bot.send_message(
            chat_id,
            "⚠️ You must subscribe to the channel first:\nhttps://t.me/editortrue",
            reply_markup=InlineKeyboardMarkup().add(
                InlineKeyboardButton("Subscribe Now", url="https://t.me/editortrue")
            )
        )
        return

    text = msg.text.strip()
    if text.startswith("/"):
        return

    session = users.get(chat_id)
    bot.send_chat_action(chat_id, 'typing')

    # Send initial loading message
    draft = bot.reply_to(msg, "⏳")
    draft_id = draft.message_id
    full = ""
    last = time.time()

    def on_chunk(chunk):
        """Callback function for streaming response tokens"""
        nonlocal full, last
        full += chunk
        now = time.time()
        if now - last > 0.8 or len(chunk) > 30:
            try:
                bot.edit_message_text(full + "▌", chat_id, draft_id)
                last = now
            except ApiTelegramException:
                pass

    # Send message to ChatGPT
    reply, new_cid, new_pid, model, error = gpt.send_message(
        text, session["conversation_id"], session["parent_id"], on_token=on_chunk
    )

    # Handle errors
    if error:
        # Retry for specific error codes
        if any(str(code) in str(error) for code in ["422", "401", "403"]):
            safe_edit_text("🔄 Refreshing session and retrying...", chat_id, draft_id)
            gpt.init_session()
            reply2, new_cid2, new_pid2, model2, error2 = gpt.send_message(
                text, session["conversation_id"], session["parent_id"], on_token=on_chunk, retry=False
            )
            if error2:
                safe_edit_text(f"❌ Failed after refresh: {error2}", chat_id, draft_id)
            else:
                if reply2 is None:
                    safe_edit_text("❌ Connection failed (no response received).", chat_id, draft_id)
                else:
                    try:
                        bot.edit_message_text(reply2, chat_id, draft_id)
                    except ApiTelegramException:
                        bot.delete_message(chat_id, draft_id)
                        bot.send_message(chat_id, reply2, reply_markup=main_menu())
                    session["conversation_id"] = new_cid2
                    session["parent_id"] = new_pid2
                    ts = datetime.now().isoformat()
                    session["history"].append({"role": "user", "content": text, "timestamp": ts})
                    session["history"].append({"role": "assistant", "content": reply2, "model": model2, "timestamp": ts})
            return

        safe_edit_text(f"❌ Error: {error}", chat_id, draft_id)
        return

    if reply is None:
        safe_edit_text("❌ Connection failed (no response received).", chat_id, draft_id)
        return

    # Display final response
    try:
        bot.edit_message_text(reply, chat_id, draft_id)
    except ApiTelegramException:
        bot.delete_message(chat_id, draft_id)
        bot.send_message(chat_id, reply, reply_markup=main_menu())

    # Save to session history
    session["conversation_id"] = new_cid
    session["parent_id"] = new_pid
    ts = datetime.now().isoformat()
    session["history"].append({"role": "user", "content": text, "timestamp": ts})
    session["history"].append({"role": "assistant", "content": reply, "model": model, "timestamp": ts})

# ==================== CALLBACK QUERY HANDLER ====================
@bot.callback_query_handler(func=lambda call: True)
def callback_handler(call):
    chat_id = call.message.chat.id
    mid = call.message.message_id
    data = call.data
    uid = call.from_user.id

    # Check subscription
    if not check_subscription(uid):
        bot.answer_callback_query(call.id, "⚠️ You must subscribe to @editortrue first", show_alert=True)
        return

    # Admin-only actions
    admin_actions = ["edit|", "toggle|", "search_toggle|", "model_select|", "payload_menu", "show_payload"]
    if any(data.startswith(p) for p in admin_actions):
        if not is_admin(uid):
            bot.answer_callback_query(call.id, "⛔ Admin only", show_alert=True)
            return

    # Handle callbacks
    if data == "new_chat":
        users.reset(chat_id)
        safe_edit_text("✅ New conversation started.", chat_id, mid, reply_markup=main_menu())

    elif data == "session_status":
        s = users.get(chat_id)
        msgs = len(s["history"])
        conv = s["conversation_id"] or "New"
        bot.answer_callback_query(call.id, f"Messages: {msgs}\nConversation: {conv[:20]}...", show_alert=True)

    elif data == "payload_menu":
        safe_edit_text("⚙️ Payload Settings:", chat_id, mid, reply_markup=payload_menu())

    elif data == "main_menu":
        safe_edit_text("Main Menu:", chat_id, mid, reply_markup=main_menu())

    elif data == "show_payload":
        cfg = json.dumps(gpt.payload_config, indent=2, ensure_ascii=False)[:4000]
        kb = InlineKeyboardMarkup().add(InlineKeyboardButton("🔙 Back", callback_data="payload_menu"))
        safe_edit_text(f"```json\n{cfg}\n```", chat_id, mid, parse_mode="Markdown", reply_markup=kb)

    elif data.startswith("edit|"):
        key = data.split("|", 1)[1]
        if key in ("history_and_training_disabled", "enable_message_followups", "force_use_sse",
                   "force_paragen", "supports_buffering", "is_onboarding_conversation"):
            safe_edit_text(f"Editing: {PAYLOAD_LABELS[key]}", chat_id, mid, reply_markup=boolean_edit_menu(key))
        elif key == "force_use_search":
            safe_edit_text(f"Editing: {PAYLOAD_LABELS[key]}", chat_id, mid, reply_markup=search_edit_menu(key))
        elif key == "model":
            safe_edit_text("Select model:", chat_id, mid, reply_markup=model_edit_menu())
        elif key in ("timezone", "timezone_offset_min", "client_prepare_dispatch", "client_prepare_source", "client_prepare_state"):
            label = PAYLOAD_LABELS[key]
            safe_edit_text(f"Send value for {label}:", chat_id, mid)
            bot.register_next_step_handler(call.message, process_text_setting, key, mid)
        elif key in ("system_hints", "no_auth_ad_preferences"):
            label = PAYLOAD_LABELS[key]
            safe_edit_text(f"Send value for {label} (JSON):", chat_id, mid)
            bot.register_next_step_handler(call.message, process_json_setting, key, mid)

    elif data.startswith("toggle|"):
        _, key, value = data.split("|", 2)
        gpt.payload_config[key] = (value == "true")
        gpt.save_state()
        safe_edit_text(f"Editing: {PAYLOAD_LABELS[key]}", chat_id, mid, reply_markup=boolean_edit_menu(key))

    elif data.startswith("search_toggle|"):
        _, key, value = data.split("|", 2)
        if value == "none":
            gpt.payload_config[key] = None
        else:
            gpt.payload_config[key] = (value == "true")
        gpt.save_state()
        safe_edit_text(f"Editing: {PAYLOAD_LABELS[key]}", chat_id, mid, reply_markup=search_edit_menu(key))

    elif data.startswith("model_select|"):
        model = data.split("|", 1)[1]
        gpt.payload_config["model"] = model
        gpt.save_state()
        safe_edit_text("Select model:", chat_id, mid, reply_markup=model_edit_menu())

# ==================== STEP HANDLERS ====================
def process_text_setting(msg, key, mid):
    """Process text-based setting value"""
    if not check_subscription(msg.from_user.id):
        bot.reply_to(msg, "⚠️ You must subscribe to @editortrue first.")
        return
    
    val = msg.text.strip()
    if key == "timezone_offset_min":
        try:
            val = int(val)
        except:
            safe_edit_text("❌ Invalid number.", msg.chat.id, mid, reply_markup=payload_menu())
            return
    
    gpt.payload_config[key] = val
    gpt.save_state()
    safe_edit_text(f"✅ Updated {PAYLOAD_LABELS[key]}", msg.chat.id, mid, reply_markup=payload_menu())

def process_json_setting(msg, key, mid):
    """Process JSON-based setting value"""
    if not check_subscription(msg.from_user.id):
        bot.reply_to(msg, "⚠️ You must subscribe to @editortrue first.")
        return
    
    try:
        parsed = json.loads(msg.text.strip())
        gpt.payload_config[key] = parsed
        gpt.save_state()
        safe_edit_text(f"✅ Updated {PAYLOAD_LABELS[key]}", msg.chat.id, mid, reply_markup=payload_menu())
    except Exception as e:
        safe_edit_text(f"❌ Invalid JSON: {e}", msg.chat.id, mid, reply_markup=payload_menu())

# ==================== START BOT ====================
print("🤖 Bot is running...")
bot.infinity_polling()