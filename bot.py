# ------------------ Part 1 of 2 ------------------
"""
Final Telethon Userbot — Part 1
Features in this part:
- config + imports
- helper functions (tag, status checks)
- scan + remove helpers
- welcome system (set + auto-welcome)
- anti-link (delete + warn)
- /start and Show Online/Offline/Bots/Deleted (Tag + ID)
Keep this as the top part of userbot.py. Request Part 2 next.
"""

import asyncio
import re
import os
from telethon import TelegramClient, events, Button
from telethon.tl.types import (
    UserStatusOnline, UserStatusRecently,
    UserStatusOffline, UserStatusLastWeek,
    UserStatusLastMonth
)

# ------------ CONFIG ------------
API_ID = 21552265        # replace if needed
API_HASH = "1c971ae7e62cc416ca977e040e700d09"  # replace if needed
SESSION = "userbot_session"
WELCOME_FILE = "welcome.txt"
WARN_LIMIT = 3

client = TelegramClient(SESSION, API_ID, API_HASH)

# ------------ HELPERS ------------
def tag_user(u):
    """Return @username or display name"""
    if getattr(u, "username", None):
        return f"@{u.username}"
    return u.first_name or "NoName"

def is_deleted(u):
    return getattr(u, 'deleted', False)

def is_online(u):
    return isinstance(
        getattr(u, 'status', None),
        (UserStatusOnline, UserStatusRecently)
    )

def is_offline(u):
    st = getattr(u, 'status', None)
    return isinstance(st, (UserStatusOffline, UserStatusLastWeek, UserStatusLastMonth)) or st is None

# ------------ SCAN + REMOVE HELPERS ------------
async def scan(chat):
    """Return lists of (UserEntity) in categories: online, offline, bots, deleted"""
    users = await client.get_participants(chat)
    online, offline, bots, deleted = [], [], [], []
    for u in users:
        if getattr(u, 'bot', False):
            bots.append(u)
            continue
        if is_deleted(u):
            deleted.append(u)
            continue
        if is_online(u):
            online.append(u)
        else:
            offline.append(u)
    return online, offline, bots, deleted

async def remove_users(chat, users):
    """Kick/ban list of users. users = list of UserEntity or list of tuples (u, info). Accepts either."""
    for u in users:
        # u might be User or tuple (User, info); normalize
        user_obj = u
        if isinstance(u, tuple) or isinstance(u, list):
            user_obj = u[0]
        try:
            await client.kick_participant(chat, user_obj.id)
            await asyncio.sleep(1)  # gentle delay to avoid flood
        except Exception:
            # ignore individual failures
            pass

# ------------ WELCOME SYSTEM ------------
# Default welcome template — supports {name}, {username}, {userid}, {group}
WELCOME_MSG = "👋 Welcome {name}!\n\nUsername: @{username}\nUser ID: {userid}\nGroup: {group}\n\nEnjoy and follow the rules ❤️"

# Load saved welcome message if exists
if os.path.exists(WELCOME_FILE):
    try:
        with open(WELCOME_FILE, "r", encoding="utf-8") as f:
            WELCOME_MSG = f.read().strip() or WELCOME_MSG
    except Exception:
        pass

@client.on(events.NewMessage(pattern=r"^/setwelcome(?:\s+(.+))?", incoming=True))
async def set_welcome(event):
    """
    Usage:
    /setwelcome Welcome {name} to {group}
    Supported variables: {name}, {username}, {userid}, {group}
    """
    global WELCOME_MSG
    text = event.pattern_match.group(1)
    if not text:
        return await event.reply("❗ Usage: /setwelcome Your welcome message here\nUse {name}, {username}, {userid}, {group}")
    WELCOME_MSG = text
    try:
        with open(WELCOME_FILE, "w", encoding="utf-8") as f:
            f.write(WELCOME_MSG)
    except Exception:
        pass
    await event.reply("✅ Welcome message updated.")

@client.on(events.ChatAction)
async def auto_welcome(event):
    # handle new joins (user_joined / user_added)
    try:
        if event.user_joined or event.user_added:
            user = await event.get_user()
            chat = await event.get_chat()
            # Prepare values
            name = user.first_name or "User"
            username = user.username or "NoUsername"
            userid = user.id
            group_name = getattr(chat, "title", "this chat")
            mention = f"<a href='tg://user?id={userid}'>{name}</a>"

            msg = WELCOME_MSG
            msg = msg.replace("{name}", name)
            msg = msg.replace("{username}", username)
            msg = msg.replace("{userid}", str(userid))
            msg = msg.replace("{group}", group_name)
            msg = msg.replace("{mention}", mention)

            # Send as HTML so mention clickable
            await event.respond(msg, parse_mode="html")
    except Exception:
        pass

# ------------ ANTI-LINK (DELETE + WARN) ------------
LINK_PATTERN = re.compile(
    r"(https?://|http://|www\.|t\.me/|telegram\.me/|wa\.me/|chat\.whatsapp\.com/)",
    re.IGNORECASE
)

# warn storage: {chat_id: {user_id: warns}}
warns = {}

@client.on(events.NewMessage)
async def anti_link_handler(event):
    # Skip private chats
    try:
        if event.is_private:
            return
        text = event.raw_text or ""
        if not text:
            return
        if LINK_PATTERN.search(text):
            sender = await event.get_sender()
            user_id = sender.id
            chat_id = event.chat_id

            # Delete offending message
            try:
                await event.delete()
            except Exception:
                pass

            # update warn count for this chat
            chat_warns = warns.setdefault(chat_id, {})
            chat_warns[user_id] = chat_warns.get(user_id, 0) + 1
            count = chat_warns[user_id]

            # send warn message (HTML)
            name = sender.first_name or "User"
            try:
                await event.respond(
                    f"⚠️ Link detected and removed.\n👤 <a href='tg://user?id={user_id}'>{name}</a>\n⚠️ Warning: {count}/{WARN_LIMIT}",
                    parse_mode="html"
                )
            except Exception:
                pass
    except Exception:
        pass

# ------------ START MENU + SHOW HANDLERS (Tag + ID) ------------
@client.on(events.NewMessage(pattern="/start"))
async def start(event):
    await event.respond(
        "⚡ Userbot Control Panel",
        buttons=[
            [Button.text("Scan Members")],
            [Button.text("Show Online"), Button.text("Show Offline")],
            [Button.text("Show Bots"), Button.text("Show Deleted")],
            [Button.text("Remove Deleted")],
            [Button.text("Remove Bots"), Button.text("Remove Offline")],
            [Button.text("Ban Deleted"), Button.text("Ban Bots"), Button.text("Ban Offline")]
        ]
    )

@client.on(events.NewMessage)
async def handler_lists(event):
    try:
        chat = event.chat_id
        txt = event.raw_text

        if txt == "Scan Members":
            o, f, b, d = await scan(chat)
            await event.respond(f"Scan Complete:\nOnline: {len(o)}\nOffline: {len(f)}\nBots: {len(b)}\nDeleted: {len(d)}")

        elif txt == "Show Online":
            o, _, _, _ = await scan(chat)
            lines = [f"{tag_user(u)} — {u.id}" for u in o][:200]  # show up to 200
            msg = "🟢 Online Users:\n" + ("\n".join(lines) if lines else "None")
            await event.respond(msg)

        elif txt == "Show Offline":
            _, f, _, _ = await scan(chat)
            lines = [f"{tag_user(u)} — {u.id}" for u in f][:200]
            msg = "🔵 Offline Users:\n" + ("\n".join(lines) if lines else "None")
            await event.respond(msg)

        elif txt == "Show Bots":
            _, _, b, _ = await scan(chat)
            lines = [f"{tag_user(u)} — {u.id}" for u in b][:200]
            msg = "🤖 Bots:\n" + ("\n".join(lines) if lines else "None")
            await event.respond(msg)

        elif txt == "Show Deleted":
            _, _, _, d = await scan(chat)
            lines = [f"Deleted — {u.id}" for u in d][:200]
            msg = "🗑 Deleted Accounts:\n" + ("\n".join(lines) if lines else "None")
            await event.respond(msg)

    except Exception:
        pass

# ------------------ End of Part 1 ------------------

# ------------------ Part 2 of 2 ------------------

# ------------ REPLY BAN COMMAND ------------
@client.on(events.NewMessage(pattern=r"^/ban"))
async def ban_user(event):
    if not event.is_reply:
        return await event.reply("⚠️ Reply to a user's message and type /ban to ban them!")
    try:
        reply = await event.get_reply_message()
        user = await client.get_entity(reply.sender_id)
        await client.kick_participant(event.chat_id, user.id)
        await event.reply(f"🚫 User Banned:\n👤 {user.first_name} ({user.id})")
    except Exception:
        await event.reply("❌ Could not ban user. Make sure I have admin rights!")

# ------------ BUTTON HANDLER: REMOVE + BAN ------------
@client.on(events.NewMessage)
async def handler_actions(event):
    try:
        chat = event.chat_id
        txt = event.raw_text

        # Remove Section
        if txt == "Remove Deleted":
            _, _, _, d = await scan(chat)
            await event.respond(f"Removing {len(d)} deleted accounts...")
            await remove_users(chat, d)
            await event.respond("✅ Deleted accounts removed.")

        elif txt == "Remove Bots":
            _, _, b, _ = await scan(chat)
            await event.respond(f"Removing {len(b)} bots...")
            await remove_users(chat, b)
            await event.respond("✅ Bots removed.")

        elif txt == "Remove Offline":
            _, f, _, _ = await scan(chat)
            await event.respond(f"Removing {len(f)} offline members...")
            await remove_users(chat, f)
            await event.respond("✅ Offline users removed.")

        # Ban Section
        elif txt == "Ban Deleted":
            _, _, _, d = await scan(chat)
            await event.respond(f"Banning {len(d)} deleted accounts...")
            await remove_users(chat, d)
            await event.respond("✅ Deleted accounts banned.")

        elif txt == "Ban Bots":
            _, _, b, _ = await scan(chat)
            await event.respond(f"Banning {len(b)} bots...")
            await remove_users(chat, b)
            await event.respond("✅ Bots banned.")

        elif txt == "Ban Offline":
            _, f, _, _ = await scan(chat)
            await event.respond(f"Banning {len(f)} offline members...")
            await remove_users(chat, f)
            await event.respond("✅ Offline users banned.")

    except Exception:
        pass

# ------------ FINAL START ------------
print("🚀 Userbot running...")
client.start()
client.run_until_disconnected()

# ------------------ END OF PART 2 ------------------
