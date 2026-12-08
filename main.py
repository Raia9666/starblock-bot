import asyncio
import base64
import datetime as dt
import json
import logging
import os
import random
import re
import sqlite3
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Any

import discord
from discord import app_commands

import top_donator

TOKEN = os.getenv("TOKEN", "").strip()


def extract_app_id_from_token(token: str) -> int:
    try:
        first_part = token.split(".", 1)[0]
        padded = first_part + "=" * (-len(first_part) % 4)
        decoded = base64.urlsafe_b64decode(padded).decode("utf-8")
        if decoded.isdigit():
            return int(decoded)
    except Exception:
        pass
    return 0


APP_ID = extract_app_id_from_token(TOKEN)

# ==========================================
# Channel, Role, and Feature Configuration
# ==========================================
COMMAND_LOG_CHANNEL_ID = 1571820453180211260
INTRO_CHANNEL_ID = 1579576431539789834

TOPUP_LOG_CHANNEL_ID = 1577719763851939901
SLIP_CHECK_CHANNEL_ID = 1578189155282985131
ORDER_LOG_CHANNEL_ID = 1578189055705874452
GACHA_CHANNEL_ID = 1578189578228211794
SHOP_CHANNEL_ID = 1571835931546099763
TOPUP_CHANNEL_ID = 1571835861677641748
SUPPORT_CHANNEL_ID = 1571818022396498000
ADMIN_ROLE_ID = 1578049931627724800

VOICE_PANEL_CHANNEL_ID = 1579602941747269632
VOICE_CATEGORY_ID = 1571818751576506369
PROTECTED_VOICE_CHANNEL_IDS: frozenset[int] = frozenset({
    1571819155085201449,
    1571819233237803089,
    1579602941747269632,
})
VOICE_LOG_CHANNEL_ID = 0
ROOM_NOTICE_DELETE_SECONDS = 10
MAX_VOICE_ROOMS_PER_USER = 2
EMPTY_ROOM_DELETE_SECONDS = 3600
CHECK_INTERVAL_SECONDS = 60

GENDER_ROLE_MALE_ID = 1579577939287081102
GENDER_ROLE_FEMALE_ID = 1579578015153791126
GENDER_ROLE_LGBTQ_ID = 1579578107931787294

GENDER_CONFIG: dict[str, dict[str, Any]] = {
    "male": {"label": "ชาย", "emoji": "👨", "role_id": GENDER_ROLE_MALE_ID, "color": 0x3498DB},
    "female": {"label": "หญิง", "emoji": "👩", "role_id": GENDER_ROLE_FEMALE_ID, "color": 0xE91E63},
    "lgbtq": {"label": "เพศที่ 3", "emoji": "🌈", "role_id": GENDER_ROLE_LGBTQ_ID, "color": 0x9B59B6},
}

TIME_SLOT_LABELS: dict[str, str] = {
    "00_06": "00:00 - 06:00",
    "06_12": "06:00 - 12:00",
    "12_18": "12:00 - 18:00",
    "18_24": "18:00 - 24:00",
    "all_day": "ออนเรื่อยๆ ทั้งวัน",
}

DAY_GROUP_LABELS: dict[str, str] = {
    "everyday": "ทุกวัน",
    "weekdays": "จันทร์-ศุกร์",
    "weekends": "เสาร์-อาทิตย์",
}

SPAM_WINDOW_SECONDS = 12.0
SPAM_MAX_MESSAGES = 6
SPAM_TIMEOUT_MINUTES = 5
MAX_SPAM_STRIKES_BEFORE_BAN = 2
SPAM_LOG_CHANNEL_ID = 0

ALLOWED_DOMAINS = (
    "youtube.com",
    "www.youtube.com",
    "youtu.be",
    "tenor.com",
    "giphy.com",
    "cdn.discordapp.com",
    "media.discordapp.net",
)

DANGEROUS_EXTENSIONS = (
    ".exe", ".bat", ".cmd", ".scr", ".vbs", ".js",
    ".jar", ".apk", ".msi", ".ps1", ".com", ".pif",
)

URL_REGEX = re.compile(r"(https?://[^\s<>]+|discord\.gg/[^\s<>]+|discord\.com/invite/[^\s<>]+)", re.IGNORECASE)

RANK_ROLE_IDS: dict[str, int] = {
    "rank_vip": 1571834290063278191,
    "rank_master": 1578285784786804836,
    "rank_elite": 1578286100827349052,
    "rank_legend": 1578286307724107957,
    "rank_starlord": 1578286400560701471,
}

STAFF_ROLE_ID = 1571831874559418428
NO_VOTE_ROLE_IDS: frozenset[int] = frozenset({
    1571831158566817822,
    1571831874559418428,
    1571833501873995817,
})
REVIEW_DATA_FILE = Path("review_data.json")

STAR_FULL = "🌟"
STAR_EMPTY = "・"
BUTTON_EMOJI = "🌟"

COLORS: tuple[int, ...] = (
    0xF8BBD0,
    0xCE93D8,
    0x90CAF9,
    0x80DEEA,
    0xA5D6A7,
    0xFFF59D,
    0xFFCC80,
    0xFFAB91,
)

MODAL_LABEL = "พวกเราอยากบอกทีมงานว่า"
CARD_LABEL = "รีวิวคินค่าวา"
HIDE_AFTER_CARD = 45
HIDE_AFTER_LIST = 120

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("starblock_bot")

_background_tasks: set[asyncio.Task[Any]] = set()

MIN_TOPUP = 100
MAX_REJECT_PER_TIER = 3
SILENT_RESET_SECONDS = 3 * 24 * 3600
TIER_1_COOLDOWN = 10 * 60
TIER_2_COOLDOWN = 24 * 3600

RP_COST_1 = 10
RP_COST_5 = 50
MAX_FREE_REROLLS_PER_SPIN = 3
ANIMATION_SLEEP_SECONDS = 10.5
RESULT_AUTO_DELETE_SECONDS = 10.0
PITY_TARGET = 200
PITY_REWARD_NAME = "สมุด 3x3 เวล 3"
PITY_REWARD_EMOJI = "book"

QR_IMAGE_URL = "https://cdn.discordapp.com/attachments/1572584362392682548/1577998291923243069/20261203_174001.jpg?ex=6b1298ee&is=6b11476e&hm=49e031a93f234dd0eccfd74edc7e77c695a94afc8ae3cdd2e8893bf5c4795fee&"
BANNER_URL = "https://cdn.discordapp.com/attachments/1571921168779321384/1578526978183536640/lv_0_20261205044214.gif?ex=6b14854f&is=6b1333cf&hm=e88a1c3d647ee63f2aa0786874841c6b967a0ed328d26cedf3aac14eafb1f987&"
SHOP_BANNER_URL = ""
SHOP_NAME = "STARBLOCK SHOP"

ROLL_1_GIF_URL = "https://cdn.discordapp.com/attachments/1572584362392682548/1578447657284927550/lv_0_20261204232456.gif?ex=6b143b6f&is=6b12e9ef&hm=07ba47ff27f922e29876b9a444e08f4c028306c5aae91bc1728db0f5c30451aa&"
ROLL_2_GIF_URL = "https://cdn.discordapp.com/attachments/1572584362392682548/1578772560961863731/lv_0_20261205194402.gif?ex=6b156a06&is=6b141886&hm=c2ba050754c45bd1c4ba23c561b27ca04e65566ecb800addebdc5c3847dc32b7&"
ROLL_3_GIF_URL = "https://cdn.discordapp.com/attachments/1572584362392682548/1578772561448407202/lv_0_20261205194131.gif?ex=6b156a06&is=6b141886&hm=72e9c0fa05e3a2c952f126e8c109484cf79dafaecdb61707bb721063556ad64f&"
ROLL_4_GIF_URL = "https://cdn.discordapp.com/attachments/1572584362392682548/1578772560164954222/lv_0_20261205194812.gif?ex=6b156a06&is=6b141886&hm=97834ad586c89625c935231688d4db6bacfb17c365eca20991ef2c60c69d60c2&"
ROLL_5_GIF_URL = "https://cdn.discordapp.com/attachments/1572584362392682548/1578448744188485764/lv_0_20261204232910.gif?ex=6b143c72&is=6b12eaf2&hm=ac3fd69a58868efde92eb494399c139b6a1f7b4aaa946b9f4d5e70ebb172f16d&"

RANK_PERKS = {
    "rank_vip": {
        "title": "⭐ ยศ VIP (80 บาท)",
        "color": 0xF1C40F,
        "perks": (
            "• ตั้งจุดบ้าน (/home) ได้สูงสุด 3 จุด\n"
            "• เพิ่มจำนวนช่องลงขายของในตลาดกลาง (/ah) ได้ 5 ช่อง พร้อมกัน\n"
            "• กลับจุดตายได้\n"
            "• วางโพรเทคได้สูงสุด 5 ชิ้น\n"
            "• เปิดช่องเก็บของส่วนตัวได้ 5 ช่อง"
        ),
    },
    "rank_master": {
        "title": "⚔️ ยศ MASTER (120 บาท)",
        "color": 0xE67E22,
        "perks": (
            "• ตั้งจุดบ้าน (/home) ได้สูงสุด 6 จุด\n"
            "• เพิ่มจำนวนช่องลงขายของในตลาดกลาง (/ah) ได้ 10 ช่อง พร้อมกัน\n"
            "• กลับจุดตายได้\n"
            "• วางโพรเทคได้สูงสุด 7 ชิ้น\n"
            "• เปิดช่องเก็บของส่วนตัวได้ 10 ช่อง\n"
            "• เปิดกล่องเก็บของพกพา (/ec), เปิดโต๊ะคราฟต์ และซ่อมของในมือได้"
        ),
    },
    "rank_farmer": {
        "title": "🌾 ยศ FARMER (200 บาท)",
        "color": 0x2ECC71,
        "perks": (
            "• ตั้งจุดบ้าน (/home) ได้สูงสุด 9 จุด\n"
            "• เพิ่มจำนวนช่องลงขายของในตลาดกลาง (/ah) ได้ 15 ช่อง พร้อมกัน\n"
            "• กลับจุดตายได้\n"
            "• วางโพรเทคได้สูงสุด 9 ชิ้น\n"
            "• เปิดช่องเก็บของส่วนตัวได้ 15 ช่อง\n"
            "• เปิดกล่องเก็บของพกพา (/ec), เปิดโต๊ะคราฟต์, เปิดหีบเอนเดอร์, เปิดทั่งซ่อมของ และซ่อมของในมือได้\n"
            "• เปลี่ยนชื่อเล่นของตัวเองในเกมได้ (/nick)"
        ),
    },
    "rank_elite": {
        "title": "💠 ยศ ELITE (350 บาท)",
        "color": 0x3498DB,
        "perks": (
            "• ตั้งจุดบ้าน (/home) ได้สูงสุด 12 จุด\n"
            "• เพิ่มจำนวนช่องลงขายของในตลาดกลาง (/ah) ได้ 20 ช่อง พร้อมกัน\n"
            "• กลับจุดตายได้\n"
            "• วางโพรเทคได้สูงสุด 11 ชิ้น\n"
            "• เปิดช่องเก็บของส่วนตัวได้ 25 ช่อง\n"
            "• เปิดกล่องเก็บของพกพา (/ec), เปิดโต๊ะคราฟต์, เปิดหีบเอนเดอร์ และเปิดทั่งได้\n"
            "• ซ่อมแซมอุปกรณ์ได้ทั้งตัว (/fix)\n"
            "• เปิดโต๊ะเวทมนตร์พกพาได้\n"
            "• เปลี่ยนชื่อเล่นของตัวเองในเกมได้ (/nick)"
        ),
    },
    "rank_legend": {
        "title": "👑 ยศ LEGEND (450 บาท)",
        "color": 0x9B59B6,
        "perks": (
            "• ตั้งจุดบ้าน (/home) ได้สูงสุด 15 จุด\n"
            "• เพิ่มจำนวนช่องลงขายของในตลาดกลาง (/ah) ได้ 30 ช่อง พร้อมกัน\n"
            "• กลับจุดตายได้\n"
            "• วางโพรเทคได้สูงสุด 13 ชิ้น\n"
            "• เปิดช่องเก็บของส่วนตัวได้ 35 ช่อง\n"
            "• เปิดกล่องเก็บของพกพา (/ec), โต๊ะคราฟต์, หีบเอนเดอร์, ทั่ง และโต๊ะเวทมนตร์ได้\n"
            "• ซ่อมแซมอุปกรณ์ได้ทั้งตัว (/fix)\n"
            "• เปลี่ยนชื่อเล่นของตัวเองในเกมได้ (/nick)\n"
            "• เสกหัวคนอื่นได้\n"
            "• ตัวเรืองแสงได้ (จำกัดสี)"
        ),
    },
    "rank_starlord": {
        "title": "🌟 ยศ STARLORD (550 บาท)",
        "color": 0xE91E63,
        "perks": (
            "• ตั้งจุดบ้าน (/home) ได้สูงสุด 16 จุด\n"
            "• เพิ่มจำนวนช่องลงขายของในตลาดกลาง (/ah) ได้ถึง 50 ช่อง\n"
            "• กลับจุดตายได้\n"
            "• วางโพรเทคได้สูงสุด 15 ชิ้น\n"
            "• เปิดช่องเก็บของส่วนตัวได้ 50 ช่อง\n"
            "• เปิดกล่องเก็บของพกพา (/ec), โต๊ะคราฟต์, หีบเอนเดอร์, ทั่ง และโต๊ะเวทมนตร์ได้\n"
            "• ซ่อมแซมอุปกรณ์ได้ทั้งตัวแบบไม่มีคูลดาวน์ (/fix)\n"
            "• เปลี่ยนชื่อเล่นของตัวเองในเกมได้ (/nick)\n"
            "• เสกหัวคนอื่นได้\n"
            "• ตัวเรืองแสงได้ ไม่จำกัดสี\n"
            "• ขายของในตลาดเกมได้ ราคาดีขึ้น 10%\n"
            "• ปรับเวลากลางวัน / กลางคืนส่วนตัวได้\n"
            "• มีระบบจัดระเบียบไอเทมในตัว"
        ),
    },
}

SHOP_ITEMS = [
    {"id": "prot_30", "emoji_name": "3030", "fallback_emoji": "🪨", "name": "หินโพรเทคขนาด (บิน) 30x30", "price": 50, "desc": "หินโพรเทคขนาด 30x30 (บินได้)"},
    {"id": "prot_64", "emoji_name": "6464", "fallback_emoji": "🪨", "name": "หินโพรเทคขนาด (บิน) 64x64", "price": 90, "desc": "หินโพรเทคขนาด 64x64 (บินได้)"},
    {"id": "prot_128", "emoji_name": "128128", "fallback_emoji": "🪨", "name": "หินโพรเทคขนาด (บิน) 128x128", "price": 150, "desc": "หินโพรเทคขนาด 128x128 (บินได้)"},
    {"id": "prot_256", "emoji_name": "256256", "fallback_emoji": "🪨", "name": "หินโพรเทคขนาด (บิน) 256x256", "price": 400, "desc": "หินโพรเทคขนาด 256x256 (บินได้)"},
    {"id": "book_3x3", "emoji_name": "book", "fallback_emoji": "📖", "name": "สมุด 3x3", "price": 230, "desc": "ใช้ได้ทั้งที่ขุด จอบ ที่ขุดดิน"},
    {"id": "rank_vip", "emoji_name": None, "fallback_emoji": "⭐", "name": "ยศ VIP", "price": 80, "desc": "รับยศ VIP ในดิสและในเกม"},
    {"id": "rank_master", "emoji_name": None, "fallback_emoji": "⚔️", "name": "ยศ MASTER", "price": 120, "desc": "รับยศ MASTER ในดิสและในเกม"},
    {"id": "rank_farmer", "emoji_name": None, "fallback_emoji": "🌾", "name": "ยศ FARMER", "price": 200, "desc": "กดเมนู 'ดูความสามารถยศ' เพื่ออ่านสิทธิ์ทั้งหมด"},
    {"id": "rank_elite", "emoji_name": None, "fallback_emoji": "💠", "name": "ยศ ELITE", "price": 350, "desc": "รับยศ ELITE ในดิสและในเกม"},
    {"id": "rank_legend", "emoji_name": None, "fallback_emoji": "👑", "name": "ยศ LEGEND", "price": 450, "desc": "รับยศ LEGEND ในดิสและในเกม"},
    {"id": "rank_starlord", "emoji_name": None, "fallback_emoji": "🌟", "name": "ยศ STARLORD", "price": 550, "desc": "รับยศ STARLORD ในดิสและในเกม"},
]

RP_REWARDS = [
    {"name": "เกลือ", "emoji_name": "Sugar", "fallback_emoji": "🧂", "weight": 35.0, "claimable": False, "is_reroll": False, "is_salt": True},
    {"name": "Level 10", "emoji_name": "level", "fallback_emoji": "🧪", "weight": 16.0, "claimable": True, "is_reroll": False, "is_salt": False},
    {"name": "เพชร", "emoji_name": "Diamond", "fallback_emoji": "💎", "weight": 15.0, "claimable": True, "is_reroll": False, "is_salt": False},
    {"name": "ปีก Elytra", "emoji_name": "Elytra", "fallback_emoji": "🪽", "weight": 14.0, "claimable": True, "is_reroll": False, "is_salt": False},
    {"name": "เงินสตาร์", "emoji_name": "StarkMoney", "fallback_emoji": "🪙", "weight": 8.0, "claimable": True, "is_reroll": False, "is_salt": False},
    {"name": "เครื่องราง", "emoji_name": "Totem", "fallback_emoji": "🧿", "weight": 3.0, "claimable": True, "is_reroll": False, "is_salt": False},
    {"name": "หมุนได้อีกรอบ", "emoji_name": "conceagain", "fallback_emoji": "🔄", "weight": 3.0, "claimable": False, "is_reroll": True, "is_salt": False},
    {"name": "เนเธอร์ไรท์", "emoji_name": "Netherite", "fallback_emoji": "🧱", "weight": 3.0, "claimable": True, "is_reroll": False, "is_salt": False},
    {"name": "เนเธอร์สตาร์", "emoji_name": "Netherstar", "fallback_emoji": "🌟", "weight": 1.5, "claimable": True, "is_reroll": False, "is_salt": False},
    {"name": "สมุด 3x3", "emoji_name": "book", "fallback_emoji": "📖", "weight": 1.5, "claimable": True, "is_reroll": False, "is_salt": False},
]

MODE_LABELS = {
    "solo": "อยู่คนเดียว",
    "friends": "กำหนดเพื่อนเข้าได้",
    "locked": "ล็อกเป็นส่วนตัว",
    "public": "เปิดให้คนเข้าทั้งดิส",
}

# ==========================================
# Shared State & Locks
# ==========================================
managed_voice_rooms: dict[int, dict[str, Any]] = {}
pending_voice_setup: dict[int, dict[str, Any]] = {}
voice_lock = asyncio.Lock()

pending_intro_data: dict[int, dict[str, Any]] = {}
sticky_intro_message_id: int | None = None
sticky_intro_lock = asyncio.Lock()

user_msg_times: dict[tuple[int, int], deque[float]] = defaultdict(deque)
user_recent_msg_ids: dict[tuple[int, int], deque[tuple[int, float]]] = defaultdict(deque)
user_last_msg: dict[tuple[int, int], tuple[str, int, float]] = {}
user_spam_strikes: dict[tuple[int, int], int] = defaultdict(int)

user_locks: dict[int, asyncio.Lock] = {}
active_tickets: dict[int, dict] = {}


def is_admin(member: discord.abc.User) -> bool:
    if not isinstance(member, discord.Member):
        return False
    return member.guild_permissions.administrator or member.get_role(ADMIN_ROLE_ID) is not None


def count_user_voice_rooms(user_id: int) -> int:
    return sum(1 for info in managed_voice_rooms.values() if info["owner_id"] == user_id)


def count_human_members(channel: discord.VoiceChannel) -> int:
    return sum(1 for m in channel.members if not m.bot)


async def send_channel_log(client: discord.Client, channel_id: int, text: str) -> None:
    if not channel_id:
        return
    ch = client.get_channel(channel_id)
    if ch is None:
        try:
            ch = await client.fetch_channel(channel_id)
        except discord.HTTPException:
            return
    if isinstance(ch, discord.abc.Messageable):
        try:
            await ch.send(text)
        except discord.HTTPException:
            pass


async def log_command_usage(interaction: discord.Interaction) -> None:
    if not COMMAND_LOG_CHANNEL_ID or interaction.command is None:
        return

    cmd_name = interaction.command.qualified_name
    ch_mention = interaction.channel.mention if isinstance(interaction.channel, discord.abc.GuildChannel) else "DM"
    guild_name = interaction.guild.name if interaction.guild else "DM"

    options_parts: list[str] = []
    raw_opts = (interaction.data or {}).get("options") if isinstance(interaction.data, dict) else None
    if isinstance(raw_opts, list):
        for opt in raw_opts:
            if isinstance(opt, dict) and "name" in opt and "value" in opt:
                options_parts.append(f"{opt['name']}={opt['value']}")
    opts_str = f" ({', '.join(options_parts)})" if options_parts else ""

    embed = discord.Embed(
        title="Command Execution Log",
        color=0x5865F2,
        timestamp=discord.utils.utcnow(),
    )
    embed.add_field(name="User", value=f"{interaction.user.mention} (`{interaction.user.id}`)", inline=True)
    embed.add_field(name="Command", value=f"`/{cmd_name}{opts_str}`", inline=True)
    embed.add_field(name="Channel", value=f"{ch_mention} • `{guild_name}`", inline=False)

    ch = interaction.client.get_channel(COMMAND_LOG_CHANNEL_ID)
    if ch is None:
        try:
            ch = await interaction.client.fetch_channel(COMMAND_LOG_CHANNEL_ID)
        except discord.HTTPException:
            ch = None
    if isinstance(ch, discord.abc.Messageable):
        try:
            await ch.send(embed=embed)
        except discord.HTTPException:
            pass


# ==========================================
# Intro Sticky Panel, Modal, Select & Role Assignment
# ==========================================
async def _cleanup_old_intro_options_msg(user_id: int) -> None:
    data = pending_intro_data.get(user_id)
    if not isinstance(data, dict):
        return
    old_msg = data.get("picker_message")
    data["picker_message"] = None
    if old_msg is not None and hasattr(old_msg, "delete"):
        try:
            await old_msg.delete()
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            pass


async def refresh_sticky_intro_button(
    client: discord.Client,
    channel: discord.abc.Messageable | None = None,
    delete_current_msg: discord.Message | None = None,
) -> None:
    global sticky_intro_message_id

    target_ch = channel
    if target_ch is None and INTRO_CHANNEL_ID:
        ch_obj = client.get_channel(INTRO_CHANNEL_ID)
        if ch_obj is None:
            try:
                ch_obj = await client.fetch_channel(INTRO_CHANNEL_ID)
            except discord.HTTPException:
                ch_obj = None
        if isinstance(ch_obj, discord.abc.Messageable):
            target_ch = ch_obj

    if target_ch is None:
        return

    async with sticky_intro_lock:
        if delete_current_msg is not None:
            try:
                await delete_current_msg.delete()
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass

        if sticky_intro_message_id is not None:
            try:
                old_msg = await target_ch.fetch_message(sticky_intro_message_id)
                await old_msg.delete()
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass
            sticky_intro_message_id = None

        if client.user and hasattr(target_ch, "history"):
            try:
                async for msg in target_ch.history(limit=20):
                    if msg.author.id == client.user.id and msg.components:
                        has_intro_btn = any(
                            getattr(comp, "custom_id", None) == "intro_panel:open_modal"
                            for row in msg.components
                            for comp in getattr(row, "children", [])
                        )
                        if has_intro_btn:
                            try:
                                await msg.delete()
                            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                                pass
            except (discord.Forbidden, discord.HTTPException):
                pass

        embed = discord.Embed(
            title="🪪 แนะนำตัวผู้เล่น — 『 Starblocktown 』",
            description=(
                "กดปุ่มด้านล่างเพื่อกรอกแบบฟอร์มแนะนำตัว\n"
                "• **1. ชื่อเล่น** • **2. ชื่อในเกม** • **3. สไตล์การเล่น**\n"
                "• **วัน/ช่วงเวลาออน** • **เพศ (รับยศอัตโนมัติ)** • **สิ่งที่อยากบอกเพื่อนๆ**"
            ),
            color=0x5865F2,
        )
        try:
            new_msg = await target_ch.send(embed=embed, view=IntroStickyView())
            sticky_intro_message_id = new_msg.id
        except discord.HTTPException:
            pass


class IntroFormModal(discord.ui.Modal, title="🪪 แบบฟอร์มแนะนำตัวผู้เล่น"):
    nickname = discord.ui.TextInput(
        label="1. ชื่อเล่น",
        placeholder="เช่น บอส",
        required=True,
        max_length=60,
    )
    ign = discord.ui.TextInput(
        label="2. ชื่อในเกม",
        placeholder="เช่น Steve_TH",
        required=True,
        max_length=60,
    )
    playstyle = discord.ui.TextInput(
        label="3. สไตล์การเล่น",
        placeholder="เช่น ฟาร์ม / สร้างบ้าน / ล่าบอส / สายชิล",
        required=True,
        max_length=80,
    )
    bio = discord.ui.TextInput(
        label="สิ่งที่อยากบอกเพื่อนๆ",
        placeholder="เช่น หาตี้ฟาร์ม หาเพื่อนคุยเล่น ทักได้ครับ!",
        style=discord.TextStyle.paragraph,
        required=True,
        max_length=250,
    )

    def __init__(self, source_message: discord.Message | None = None):
        super().__init__()
        self.source_message = source_message

    async def on_submit(self, interaction: discord.Interaction):
        await _cleanup_old_intro_options_msg(interaction.user.id)

        pending_intro_data[interaction.user.id] = {
            "nickname": self.nickname.value.strip(),
            "ign": self.ign.value.strip(),
            "playstyle": self.playstyle.value.strip(),
            "bio": self.bio.value.strip(),
            "day_group": "everyday",
            "time_slot": "18_24",
            "gender": "male",
            "picker_message": None,
        }
        try:
            await interaction.response.send_message(
                "✨ เลื่อนเลือก **วัน** และ **ช่วงเวลาออน** แล้วกดปุ่ม **เพศ** เพื่อส่งการ์ดแนะนำตัวได้เลยครับ:",
                view=IntroOptionsAndGenderView(interaction.user.id),
                ephemeral=True,
            )
            try:
                picker_msg = await interaction.original_response()
                if interaction.user.id in pending_intro_data:
                    pending_intro_data[interaction.user.id]["picker_message"] = picker_msg
            except discord.HTTPException:
                pass
        except discord.NotFound:
            pass

        if isinstance(interaction.channel, discord.abc.Messageable):
            await refresh_sticky_intro_button(
                interaction.client,
                interaction.channel,
                delete_current_msg=self.source_message,
            )


class IntroDaySelect(discord.ui.Select):
    def __init__(self, owner_id: int):
        options = [
            discord.SelectOption(label="วัน: ทุกวัน", value="everyday", emoji="📅", default=True),
            discord.SelectOption(label="วัน: จันทร์ - ศุกร์", value="weekdays", emoji="🗓️"),
            discord.SelectOption(label="วัน: เสาร์ - อาทิตย์", value="weekends", emoji="🎉"),
        ]
        super().__init__(
            placeholder="📅 เลื่อนเลือกวันที่ออนบ่อย...",
            min_values=1,
            max_values=1,
            options=options,
            row=0,
        )
        self.owner_id = owner_id

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner_id:
            try:
                await interaction.response.send_message("❌ เมนูนี้ไม่ใช่ของคุณครับ", ephemeral=True)
            except discord.NotFound:
                pass
            return
        data = pending_intro_data.setdefault(self.owner_id, {})
        data["day_group"] = self.values[0]
        try:
            await interaction.response.defer()
        except discord.NotFound:
            pass


class IntroTimeSelect(discord.ui.Select):
    def __init__(self, owner_id: int):
        options = [
            discord.SelectOption(label="00:00 - 06:00", value="00_06", emoji="🌙"),
            discord.SelectOption(label="06:00 - 12:00", value="06_12", emoji="🌅"),
            discord.SelectOption(label="12:00 - 18:00", value="12_18", emoji="☀️"),
            discord.SelectOption(label="18:00 - 24:00", value="18_24", emoji="🌆", default=True),
            discord.SelectOption(label="ออนเรื่อยๆ ทั้งวัน", value="all_day", emoji="⏰"),
        ]
        super().__init__(
            placeholder="⏰ เลื่อนเลือกช่วงเวลาออน (00:00 - 24:00)...",
            min_values=1,
            max_values=1,
            options=options,
            row=1,
        )
        self.owner_id = owner_id

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner_id:
            try:
                await interaction.response.send_message("❌ เมนูนี้ไม่ใช่ของคุณครับ", ephemeral=True)
            except discord.NotFound:
                pass
            return
        data = pending_intro_data.setdefault(self.owner_id, {})
        data["time_slot"] = self.values[0]
        try:
            await interaction.response.defer()
        except discord.NotFound:
            pass


class IntroOptionsAndGenderView(discord.ui.View):
    def __init__(self, owner_id: int):
        super().__init__(timeout=180)
        self.owner_id = owner_id
        self.add_item(IntroDaySelect(owner_id))
        self.add_item(IntroTimeSelect(owner_id))

    async def _finalize_intro(self, interaction: discord.Interaction, gender_key: str) -> None:
        if interaction.user.id != self.owner_id:
            try:
                await interaction.response.send_message("❌ ปุ่มนี้ไม่ใช่ของคุณครับ", ephemeral=True)
            except discord.NotFound:
                pass
            return

        try:
            await interaction.response.defer(ephemeral=True)
        except discord.NotFound:
            return

        data = pending_intro_data.pop(self.owner_id, None)
        if not data:
            try:
                await interaction.followup.send("❌ ข้อมูลแบบฟอร์มหมดอายุ กรุณากดกรอกใหม่อีกครั้งครับ", ephemeral=True)
            except discord.NotFound:
                pass
            return

        cfg = GENDER_CONFIG[gender_key]
        day_text = DAY_GROUP_LABELS.get(data.get("day_group", "everyday"), "ทุกวัน")
        time_text = TIME_SLOT_LABELS.get(data.get("time_slot", "18_24"), "18:00 - 24:00")
        schedule_line = f"{day_text} • {time_text}"

        guild = interaction.guild
        role_mention = f"{cfg['emoji']} {cfg['label']}"

        if guild is not None and isinstance(interaction.user, discord.Member):
            all_gender_role_ids = {
                GENDER_ROLE_MALE_ID,
                GENDER_ROLE_FEMALE_ID,
                GENDER_ROLE_LGBTQ_ID,
            }
            roles_to_remove = [
                r for r in interaction.user.roles
                if r.id in all_gender_role_ids and r.id != cfg["role_id"]
            ]
            target_role = guild.get_role(cfg["role_id"])
            try:
                if roles_to_remove:
                    await interaction.user.remove_roles(*roles_to_remove, reason="Update intro gender role")
                if target_role is not None and target_role not in interaction.user.roles:
                    await interaction.user.add_roles(target_role, reason="Assign intro gender role")
                if target_role is not None:
                    role_mention = f"{cfg['emoji']} {target_role.mention}"
            except discord.Forbidden:
                role_mention = f"{cfg['emoji']} {cfg['label']} *(ยศบอทอยู่ต่ำกว่ายศเพศ)*"
            except discord.HTTPException:
                pass

        intro_ch = interaction.client.get_channel(INTRO_CHANNEL_ID) if INTRO_CHANNEL_ID else interaction.channel
        if not isinstance(intro_ch, discord.abc.Messageable):
            try:
                await interaction.followup.send("❌ ไม่พบห้องแนะนำตัวครับ", ephemeral=True)
            except discord.NotFound:
                pass
            return

        embed = discord.Embed(
            title=f"🪪 {data['nickname']} ({data['ign']})",
            description=(
                f"**1. ชื่อเล่น:** {data['nickname']} | **2. ชื่อในเกม:** {data['ign']} | **เพศ:** {role_mention}\n"
                f"**3. สไตล์การเล่น:** {data['playstyle']}\n"
                f"**เวลาที่ออนบ่อย:** {schedule_line}\n"
                f"**สิ่งที่อยากบอกเพื่อนๆ:** {data['bio']}"
            ),
            color=cfg["color"],
            timestamp=discord.utils.utcnow(),
        )
        embed.set_author(
            name=f"{interaction.user.display_name} (@{interaction.user.name})",
            icon_url=interaction.user.display_avatar.url,
        )
        embed.set_thumbnail(url=interaction.user.display_avatar.url)
        embed.set_footer(text=f"Starblocktown • {interaction.user.display_name}")

        await intro_ch.send(embed=embed)
        await refresh_sticky_intro_button(interaction.client, intro_ch)

        try:
            await interaction.delete_original_response()
        except discord.HTTPException:
            pass

    @discord.ui.button(label="ชาย", style=discord.ButtonStyle.primary, emoji="👨", row=2)
    async def pick_male(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._finalize_intro(interaction, "male")

    @discord.ui.button(label="หญิง", style=discord.ButtonStyle.danger, emoji="👩", row=2)
    async def pick_female(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._finalize_intro(interaction, "female")

    @discord.ui.button(label="เพศที่ 3", style=discord.ButtonStyle.secondary, emoji="🌈", row=2)
    async def pick_lgbtq(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._finalize_intro(interaction, "lgbtq")


class IntroStickyView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="กดกรอกแนะนำตัว",
        style=discord.ButtonStyle.success,
        emoji="🪪",
        custom_id="intro_panel:open_modal",
    )
    async def open_intro_modal(self, interaction: discord.Interaction, button: discord.ui.Button):
        try:
            await interaction.response.send_modal(IntroFormModal(source_message=interaction.message))
        except discord.NotFound:
            pass


# ==========================================
# Voice Channel System
# ==========================================
def build_voice_overwrites(
    guild: discord.Guild,
    owner: discord.Member,
    mode: str,
    friend_ids: list[int] | None = None,
) -> dict[discord.abc.Snowflake, discord.PermissionOverwrite]:
    friend_set = set(friend_ids or [])

    if mode == "public":
        default_perm = discord.PermissionOverwrite(view_channel=True, connect=True, speak=True)
    else:
        default_perm = discord.PermissionOverwrite(view_channel=True, connect=False, speak=True)

    overwrites: dict[discord.abc.Snowflake, discord.PermissionOverwrite] = {
        guild.default_role: default_perm,
        owner: discord.PermissionOverwrite(
            view_channel=True,
            connect=True,
            speak=True,
            manage_channels=True,
            move_members=True,
        ),
    }

    if guild.me:
        overwrites[guild.me] = discord.PermissionOverwrite(
            view_channel=True,
            connect=True,
            speak=True,
            manage_channels=True,
            move_members=True,
        )

    if mode == "friends":
        for fid in friend_set:
            if fid == owner.id:
                continue
            member = guild.get_member(fid)
            target = member if member is not None else discord.Object(id=fid)
            overwrites[target] = discord.PermissionOverwrite(
                view_channel=True,
                connect=True,
                speak=True,
            )

    return overwrites


async def sync_managed_voice_rooms(client: discord.Client, now: float | None = None) -> None:
    current_time = time.time() if now is None else now
    async with voice_lock:
        for guild in client.guilds:
            for vc in guild.voice_channels:
                if vc.id in PROTECTED_VOICE_CHANNEL_IDS:
                    managed_voice_rooms.pop(vc.id, None)
                    continue
                if VOICE_CATEGORY_ID and vc.category_id != VOICE_CATEGORY_ID:
                    continue

                is_empty = count_human_members(vc) == 0
                existing = managed_voice_rooms.get(vc.id)
                if existing is None:
                    managed_voice_rooms[vc.id] = {
                        "owner_id": 0,
                        "mode": "scanned",
                        "empty_since": current_time if is_empty else None,
                        "created_at": current_time,
                    }
                else:
                    if is_empty:
                        if existing.get("empty_since") is None:
                            existing["empty_since"] = current_time
                    else:
                        existing["empty_since"] = None


async def create_voice_room_for_user(
    interaction: discord.Interaction,
    room_name: str,
    mode: str,
    friend_ids: list[int] | None = None,
) -> tuple[bool, str]:
    guild = interaction.guild
    if guild is None or not isinstance(interaction.user, discord.Member):
        return False, "❌ ใช้งานได้เฉพาะในเซิร์ฟเวอร์ครับ"

    async with voice_lock:
        if count_user_voice_rooms(interaction.user.id) >= MAX_VOICE_ROOMS_PER_USER:
            return False, f"❌ คุณสร้างห้องเสียงได้สูงสุด **{MAX_VOICE_ROOMS_PER_USER} ห้อง** ต่อ 1 บัญชีครับ"

        clean_title = (room_name.strip() or f"ห้องของ {interaction.user.display_name}")[:90]

        category: discord.CategoryChannel | None = None
        if VOICE_CATEGORY_ID:
            cat_obj = guild.get_channel(VOICE_CATEGORY_ID)
            if isinstance(cat_obj, discord.CategoryChannel):
                category = cat_obj

        overwrites = build_voice_overwrites(guild, interaction.user, mode, friend_ids)
        try:
            vc = await guild.create_voice_channel(
                name=clean_title,
                category=category,
                overwrites=overwrites,
                reason=f"Custom voice room by {interaction.user} ({mode})",
            )
        except discord.Forbidden:
            return False, "❌ บอทไม่มีสิทธิ์สร้าง Voice Channel ครับ"
        except discord.HTTPException as e:
            return False, f"❌ สร้างห้องเสียงไม่สำเร็จ: {e}"

        now = time.time()
        managed_voice_rooms[vc.id] = {
            "owner_id": interaction.user.id,
            "mode": mode,
            "empty_since": now,
            "created_at": now,
        }

    mode_text = MODE_LABELS.get(mode, mode)
    await send_channel_log(
        interaction.client,
        VOICE_LOG_CHANNEL_ID,
        f"Voice room created: {vc.mention} (`{vc.name}`) by {interaction.user.mention} | mode={mode}",
    )

    if isinstance(interaction.channel, discord.abc.Messageable):
        try:
            await interaction.channel.send(
                f"✅ {interaction.user.mention} สร้างห้องเสียง {vc.mention} โหมด **{mode_text}** แล้วครับ (ลบอัตโนมัติถ้าว่างครบ 1 ชม.)",
                delete_after=ROOM_NOTICE_DELETE_SECONDS,
            )
        except discord.HTTPException:
            pass

    return True, f"✅ สร้างห้องเสียง {vc.mention} โหมด **{mode_text}** เรียบร้อยแล้ว! (ลบอัตโนมัติถ้าว่างครบ 1 ชม.)"


class VoiceRoomNameModal(discord.ui.Modal):
    room_title = discord.ui.TextInput(
        label="ชื่อห้องเสียง",
        placeholder="เช่น ตี้ฟาร์ม / คุยเล่น / ห้องส่วนตัว",
        required=False,
        max_length=90,
    )

    def __init__(self, mode: str):
        super().__init__(title=f"สร้างห้องเสียง — {MODE_LABELS.get(mode, mode)}")
        self.mode = mode

    async def on_submit(self, interaction: discord.Interaction):
        if self.mode == "friends":
            pending_voice_setup[interaction.user.id] = {
                "title": (self.room_title.value or "").strip(),
                "mode": "friends",
                "friend_ids": [],
            }
            await interaction.response.send_message(
                f"👥 {interaction.user.mention} เลือกเพื่อนที่ต้องการให้เข้าห้องเสียงได้ด้านล่าง แล้วกด **ยืนยันสร้างห้อง** ครับ:",
                view=FriendSelectView(interaction.user.id),
                delete_after=ROOM_NOTICE_DELETE_SECONDS,
            )
            return

        _, msg = await create_voice_room_for_user(
            interaction=interaction,
            room_name=self.room_title.value or "",
            mode=self.mode,
        )
        await interaction.response.send_message(f"{interaction.user.mention} {msg}", delete_after=ROOM_NOTICE_DELETE_SECONDS)


class FriendUserSelect(discord.ui.UserSelect):
    def __init__(self, owner_id: int):
        super().__init__(
            placeholder="เลือกเพื่อนที่ให้เข้าห้องเสียงได้ (สูงสุด 20 คน)...",
            min_values=1,
            max_values=20,
        )
        self.owner_id = owner_id

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("❌ เมนูนี้ไม่ใช่ของคุณครับ", delete_after=ROOM_NOTICE_DELETE_SECONDS)
            return
        setup = pending_voice_setup.setdefault(
            self.owner_id,
            {"title": "", "mode": "friends", "friend_ids": []},
        )
        setup["friend_ids"] = [u.id for u in self.values]
        await interaction.response.send_message(
            f"✅ {interaction.user.mention} เลือกเพื่อนแล้ว **{len(setup['friend_ids'])} คน** — กดปุ่ม **ยืนยันสร้างห้อง** ได้เลยครับ",
            delete_after=ROOM_NOTICE_DELETE_SECONDS,
        )


class FriendSelectView(discord.ui.View):
    def __init__(self, owner_id: int):
        super().__init__(timeout=180)
        self.owner_id = owner_id
        self.add_item(FriendUserSelect(owner_id))

    @discord.ui.button(label="ยืนยันสร้างห้อง", style=discord.ButtonStyle.success, emoji="🎙️")
    async def confirm_create(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("❌ ปุ่มนี้ไม่ใช่ของคุณครับ", delete_after=ROOM_NOTICE_DELETE_SECONDS)
            return

        setup = pending_voice_setup.pop(
            self.owner_id,
            {"title": "", "mode": "friends", "friend_ids": []},
        )
        _, msg = await create_voice_room_for_user(
            interaction=interaction,
            room_name=setup.get("title", ""),
            mode="friends",
            friend_ids=setup.get("friend_ids", []),
        )
        await interaction.response.send_message(f"{interaction.user.mention} {msg}", delete_after=ROOM_NOTICE_DELETE_SECONDS)


class VoiceModeSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label="1. อยู่คนเดียว",
                description="สร้างห้องให้เข้าได้เฉพาะตัวคุณเอง",
                value="solo",
                emoji="🧍",
            ),
            discord.SelectOption(
                label="2. กำหนดเพื่อนเข้าได้",
                description="เลือกเพื่อนที่อนุญาตให้เข้าห้องเสียงได้",
                value="friends",
                emoji="👥",
            ),
            discord.SelectOption(
                label="3. ล็อกเป็นส่วนตัว",
                description="ล็อกห้องไว้ก่อน ยังไม่เปิดให้คนอื่นเข้า",
                value="locked",
                emoji="🔒",
            ),
            discord.SelectOption(
                label="4. เปิดให้คนเข้าทั้งดิส",
                description="ใครในเซิร์ฟเวอร์ก็เข้ามาในห้องเสียงได้",
                value="public",
                emoji="🌐",
            ),
        ]
        super().__init__(
            placeholder="🎙️ เลือกโหมดการสร้าง Voice Channel...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="voice_room:mode_select",
        )

    async def callback(self, interaction: discord.Interaction):
        if count_user_voice_rooms(interaction.user.id) >= MAX_VOICE_ROOMS_PER_USER:
            await interaction.response.send_message(
                f"❌ {interaction.user.mention} คุณมีห้องเสียงครบโควตาสูงสุด **{MAX_VOICE_ROOMS_PER_USER} ห้อง** แล้วครับ",
                delete_after=ROOM_NOTICE_DELETE_SECONDS,
            )
            return

        await interaction.response.send_modal(VoiceRoomNameModal(mode=self.values[0]))


class VoiceRoomPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(VoiceModeSelect())


async def empty_voice_room_cleaner(client: discord.Client) -> None:
    await client.wait_until_ready()
    await sync_managed_voice_rooms(client)
    while not client.is_closed():
        try:
            now = time.time()
            await sync_managed_voice_rooms(client, now=now)
            to_delete: list[int] = []

            async with voice_lock:
                for channel_id, info in list(managed_voice_rooms.items()):
                    if channel_id in PROTECTED_VOICE_CHANNEL_IDS:
                        managed_voice_rooms.pop(channel_id, None)
                        continue

                    ch = client.get_channel(channel_id)
                    if ch is None:
                        try:
                            ch = await client.fetch_channel(channel_id)
                        except discord.NotFound:
                            managed_voice_rooms.pop(channel_id, None)
                            continue
                        except discord.HTTPException:
                            continue

                    if not isinstance(ch, discord.VoiceChannel):
                        managed_voice_rooms.pop(channel_id, None)
                        continue

                    if VOICE_CATEGORY_ID and ch.category_id != VOICE_CATEGORY_ID:
                        continue

                    if count_human_members(ch) == 0:
                        if info.get("empty_since") is None:
                            info["empty_since"] = now
                        elif (now - float(info["empty_since"])) >= EMPTY_ROOM_DELETE_SECONDS:
                            to_delete.append(channel_id)
                    else:
                        info["empty_since"] = None

                for channel_id in to_delete:
                    managed_voice_rooms.pop(channel_id, None)
                    ch = client.get_channel(channel_id)
                    if isinstance(ch, discord.VoiceChannel) and ch.id not in PROTECTED_VOICE_CHANNEL_IDS:
                        room_title = ch.name
                        try:
                            await ch.delete(reason="Auto-delete empty voice channel after 1 hour")
                            await send_channel_log(
                                client,
                                VOICE_LOG_CHANNEL_ID,
                                f"Deleted empty voice channel: `{room_title}`",
                            )
                        except discord.HTTPException:
                            pass
        except Exception:
            pass

        await asyncio.sleep(CHECK_INTERVAL_SECONDS)


# ==========================================
# Anti-Spam, Link Filter & Attachment Guard
# ==========================================
def _has_blocked_link(content: str) -> bool:
    for match in URL_REGEX.finditer(content):
        url_lower = match.group(0).lower()
        if "discord.gg/" in url_lower or "discord.com/invite/" in url_lower:
            return True
        if not any(domain in url_lower for domain in ALLOWED_DOMAINS):
            return True
    return False


def _has_dangerous_attachment(message: discord.Message) -> bool:
    for att in message.attachments:
        fname = (att.filename or "").lower().strip()
        if any(fname.endswith(ext) for ext in DANGEROUS_EXTENSIONS):
            return True
    return False


async def _purge_spam_messages(
    channel: discord.abc.Messageable,
    message: discord.Message,
    ids_to_delete: list[int],
) -> None:
    if isinstance(channel, discord.TextChannel) and ids_to_delete:
        try:
            await channel.delete_messages([discord.Object(id=mid) for mid in ids_to_delete])
            return
        except discord.HTTPException:
            for mid in ids_to_delete:
                try:
                    await channel.get_partial_message(mid).delete()
                except discord.HTTPException:
                    pass
            return

    try:
        await message.delete()
    except discord.HTTPException:
        pass


async def handle_anti_spam(client: discord.Client, message: discord.Message) -> bool:
    if message.guild is None or not isinstance(message.author, discord.Member):
        return False
    if is_admin(message.author):
        return False

    content = (message.content or "").strip()

    if _has_dangerous_attachment(message):
        try:
            await message.delete()
        except discord.HTTPException:
            pass
        if isinstance(message.channel, discord.abc.Messageable):
            try:
                await message.channel.send(
                    f"🚫 {message.author.mention} ไม่อนุญาตให้ส่งไฟล์โปรแกรม/ไฟล์อันตรายในเซิร์ฟเวอร์ครับ",
                    delete_after=10,
                )
            except discord.HTTPException:
                pass
        return True

    if content and _has_blocked_link(content):
        try:
            await message.delete()
        except discord.HTTPException:
            pass
        if isinstance(message.channel, discord.abc.Messageable):
            try:
                await message.channel.send(
                    f"🚫 {message.author.mention} ไม่อนุญาตให้ส่งลิงก์ภายนอกหรือลิงก์เชิญเซิร์ฟเวอร์อื่นครับ",
                    delete_after=10,
                )
            except discord.HTTPException:
                pass
        return True

    now = time.time()
    key = (message.guild.id, message.author.id)
    q = user_msg_times[key]
    q.append(now)

    recent_ids = user_recent_msg_ids[key]
    recent_ids.append((message.id, now))

    while q and (now - q[0]) > SPAM_WINDOW_SECONDS:
        q.popleft()
    while recent_ids and (now - recent_ids[0][1]) > SPAM_WINDOW_SECONDS:
        recent_ids.popleft()

    repeat_count = 1
    prev = user_last_msg.get(key)
    if prev and prev[0] == content and content and (now - prev[2]) <= SPAM_WINDOW_SECONDS:
        repeat_count = prev[1] + 1
    user_last_msg[key] = (content, repeat_count, now)

    is_flood = len(q) > SPAM_MAX_MESSAGES
    is_repeat_spam = repeat_count >= 4

    if not (is_flood or is_repeat_spam):
        return False

    ids_to_delete = [mid for mid, ts in recent_ids if (now - ts) <= SPAM_WINDOW_SECONDS]
    q.clear()
    recent_ids.clear()
    user_last_msg.pop(key, None)

    await _purge_spam_messages(message.channel, message, ids_to_delete)

    user_spam_strikes[key] += 1
    strike = user_spam_strikes[key]

    if strike >= MAX_SPAM_STRIKES_BEFORE_BAN:
        user_spam_strikes.pop(key, None)
        punish_text = f"กวาดข้อความรอบนี้และแบนออกจากเซิร์ฟเวอร์ (ทำซ้ำรอบที่ {strike})"
        try:
            await message.author.ban(reason=f"Repeat spam/flood strike #{strike}")
        except discord.Forbidden:
            punish_text = "กวาดข้อความรอบนี้ (บอทไม่มีสิทธิ์แบนสมาชิกยศสูงกว่า)"
        except discord.HTTPException:
            pass
    else:
        punish_text = f"กวาดข้อความรอบนี้และปิดปาก {SPAM_TIMEOUT_MINUTES} นาที (รอบที่ {strike}/{MAX_SPAM_STRIKES_BEFORE_BAN} — ทำซ้ำอีกรอบแบนทันที)"
        if SPAM_TIMEOUT_MINUTES > 0:
            try:
                until_dt = discord.utils.utcnow() + dt.timedelta(minutes=SPAM_TIMEOUT_MINUTES)
                await message.author.timeout(until_dt, reason=f"Anti-spam strike #{strike}")
            except discord.Forbidden:
                punish_text = f"กวาดข้อความรอบนี้ (บอทไม่มีสิทธิ์ปิดปากสมาชิกยศสูงกว่า • รอบที่ {strike}/{MAX_SPAM_STRIKES_BEFORE_BAN})"
            except discord.HTTPException:
                pass

    if isinstance(message.channel, discord.abc.Messageable):
        try:
            await message.channel.send(
                f"⚠️ {message.author.mention} ตรวจพบการยิงแชท/สแปม ระบบดำเนินการ **{punish_text}** ครับ",
                delete_after=10,
            )
        except discord.HTTPException:
            pass

    await send_channel_log(
        client,
        SPAM_LOG_CHANNEL_ID,
        f"Anti-spam action on {message.author.mention} (`{message.author.id}`) in {message.channel.mention} | strike={strike}",
    )
    return True


# ==========================================
# Staff Review Board Helpers & Views
# ==========================================
def load_review_data() -> dict[str, dict[str, Any]]:
    if not REVIEW_DATA_FILE.exists():
        return {"sb": {}, "sr": {}}
    try:
        raw = json.loads(REVIEW_DATA_FILE.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return {"sb": {}, "sr": {}}
        sb = raw.get("sb") if isinstance(raw.get("sb"), dict) else {}
        sr = raw.get("sr") if isinstance(raw.get("sr"), dict) else {}
        return {"sb": sb, "sr": sr}
    except Exception:
        logger.exception("Failed to load %s", REVIEW_DATA_FILE)
        return {"sb": {}, "sr": {}}


def save_review_data(data: dict[str, dict[str, Any]]) -> None:
    tmp_path = REVIEW_DATA_FILE.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(REVIEW_DATA_FILE)


def has_any_role(user: discord.abc.User, role_ids: frozenset[int]) -> bool:
    if not isinstance(user, discord.Member):
        return False
    return any(role.id in role_ids for role in user.roles)


def is_review_staff(user: discord.abc.User) -> bool:
    return has_any_role(user, frozenset({STAFF_ROLE_ID}))


def is_blocked_from_voting(user: discord.abc.User) -> bool:
    return has_any_role(user, NO_VOTE_ROLE_IDS)


async def resolve_review_user(
    client: discord.Client, guild: discord.Guild | None, user_id: int
) -> discord.User | discord.Member | None:
    if guild is not None:
        member = guild.get_member(user_id)
        if member is not None:
            return member
    user = client.get_user(user_id)
    if user is not None:
        return user
    try:
        return await client.fetch_user(user_id)
    except discord.HTTPException:
        return None


def schedule_ephemeral_delete(message: discord.Message, delay_seconds: int) -> None:
    async def _runner() -> None:
        try:
            await asyncio.sleep(delay_seconds)
            await message.delete()
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            pass

    task = asyncio.create_task(_runner())
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


def format_review_rating(votes: dict[str, dict[str, Any]]) -> str:
    if not votes:
        return f"{STAR_EMPTY * 5} (0.0/5 • 0 รีวิว)"
    scores = [int(v.get("stars", 0)) for v in votes.values() if isinstance(v, dict)]
    if not scores:
        return f"{STAR_EMPTY * 5} (0.0/5 • 0 รีวิว)"
    avg = sum(scores) / len(scores)
    filled = max(0, min(5, round(avg)))
    stars = f"{STAR_FULL * filled}{STAR_EMPTY * (5 - filled)}"
    return f"{stars} ({avg:.1f}/5 • {len(scores)} รีวิว)"


def build_review_board_embed(
    staff_user: discord.User | discord.Member | None,
    board: dict[str, Any],
    votes: dict[str, dict[str, Any]],
) -> discord.Embed:
    motto = str(board.get("motto", "")).strip() or "ยินดีให้บริการครับ"
    color = board.get("color")
    if not isinstance(color, int):
        color = COLORS[0]

    staff_name = staff_user.display_name if staff_user else "ทีมงาน"
    avatar_url = staff_user.display_avatar.url if staff_user else None

    embed = discord.Embed(
        title=f"บอร์ดรีวิวของ {staff_name}",
        description=f"“{motto}”",
        color=color,
    )
    embed.add_field(
        name="คะแนนเฉลี่ย",
        value=format_review_rating(votes),
        inline=False,
    )
    if avatar_url:
        embed.set_thumbnail(url=avatar_url)
    return embed


def build_review_cards_embeds(
    staff_id: int,
    votes: dict[str, dict[str, Any]],
    page: int,
    per_page: int,
) -> tuple[list[discord.Embed], int]:
    entries = list(votes.items())
    total_pages = max(1, (len(entries) + per_page - 1) // per_page)
    safe_page = max(0, min(page, total_pages - 1))

    if not entries:
        empty_embed = discord.Embed(
            title=CARD_LABEL,
            description="ยังไม่มีรีวิวสำหรับทีมงานคนนี้",
            color=COLORS[0],
        )
        empty_embed.set_footer(text="หน้า 1/1 • ทั้งหมด 0 รีวิว")
        return [empty_embed], 1

    start = safe_page * per_page
    end = start + per_page
    slice_entries = entries[start:end]

    embeds: list[discord.Embed] = []
    for idx, (voter_id_str, vote_obj) in enumerate(slice_entries, start=start + 1):
        stars = int(vote_obj.get("stars", 0)) if isinstance(vote_obj, dict) else 0
        comment = str(vote_obj.get("comment", "")).strip() if isinstance(vote_obj, dict) else ""
        stars_clamped = max(0, min(5, stars))
        star_display = f"{STAR_FULL * stars_clamped}{STAR_EMPTY * (5 - stars_clamped)} ({stars_clamped}/5)"

        card = discord.Embed(
            title=f"{CARD_LABEL} #{idx}",
            description=comment if comment else "*ไม่มีข้อความเพิ่มเติม*",
            color=COLORS[(idx - 1) % len(COLORS)],
        )
        card.add_field(name="คะแนน", value=star_display, inline=True)
        card.add_field(name="ผู้รีวิว", value=f"<@{voter_id_str}>", inline=True)
        card.set_footer(text=f"หน้า {safe_page + 1}/{total_pages} • ทีมงาน ID: {staff_id}")
        embeds.append(card)

    return embeds, total_pages


class FeedbackModal(discord.ui.Modal):
    def __init__(self, staff_id: int, stars: int, board_message: discord.Message | None) -> None:
        super().__init__(title=f"ให้คะแนน {stars} ดาว")
        self.staff_id = staff_id
        self.stars = stars
        self.board_message = board_message

        self.comment_input = discord.ui.TextInput(
            label=MODAL_LABEL,
            style=discord.TextStyle.paragraph,
            placeholder="พิมพ์รีวิวหรือข้อเสนอแนะของคุณ...",
            required=False,
            max_length=500,
        )
        self.add_item(self.comment_input)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        if is_blocked_from_voting(interaction.user):
            await interaction.response.send_message(
                "คุณไม่มีสิทธิ์โหวตในบอร์ดรีวิว",
                ephemeral=True,
            )
            return

        comment = (self.comment_input.value or "").strip()
        staff_key = str(self.staff_id)
        voter_key = str(interaction.user.id)

        data = load_review_data()
        board = data["sb"].get(staff_key)
        if not isinstance(board, dict):
            board = {"motto": "ยินดีให้บริการครับ", "color": COLORS[0]}
            data["sb"][staff_key] = board

        staff_votes = data["sr"].setdefault(staff_key, {})
        if not isinstance(staff_votes, dict):
            staff_votes = {}
            data["sr"][staff_key] = staff_votes

        staff_votes[voter_key] = {
            "stars": self.stars,
            "comment": comment,
            "updated_at": int(time.time()),
        }
        save_review_data(data)

        target_msg = self.board_message or interaction.message
        if target_msg is not None:
            try:
                staff_user = await resolve_review_user(interaction.client, interaction.guild, self.staff_id)
                updated_embed = build_review_board_embed(staff_user, board, staff_votes)
                await target_msg.edit(embed=updated_embed, view=build_review_board_view(self.staff_id))
            except discord.HTTPException:
                logger.warning("Failed to update board message %s", target_msg.id)

        await interaction.response.send_message(
            f"บันทึกรีวิว {self.stars} ดาวเรียบร้อยแล้ว",
            ephemeral=True,
        )


class ReviewPager(discord.ui.View):
    PER_PAGE = 3

    def __init__(self, staff_id: int, votes: dict[str, dict[str, Any]], page: int = 0) -> None:
        super().__init__(timeout=180)
        self.staff_id = staff_id
        self.votes = votes
        self.page = page
        self._sync_buttons()

    def _total_pages(self) -> int:
        return max(1, (len(self.votes) + self.PER_PAGE - 1) // self.PER_PAGE)

    def _sync_buttons(self) -> None:
        total = self._total_pages()
        self.page = max(0, min(self.page, total - 1))
        self.prev_button.disabled = self.page <= 0
        self.next_button.disabled = self.page >= total - 1

    @discord.ui.button(label="ก่อนหน้า", style=discord.ButtonStyle.secondary)
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        self.page = max(0, self.page - 1)
        self._sync_buttons()
        embeds, _ = build_review_cards_embeds(self.staff_id, self.votes, self.page, self.PER_PAGE)
        await interaction.response.edit_message(embeds=embeds, view=self)

    @discord.ui.button(label="ถัดไป", style=discord.ButtonStyle.secondary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        total = self._total_pages()
        self.page = min(total - 1, self.page + 1)
        self._sync_buttons()
        embeds, _ = build_review_cards_embeds(self.staff_id, self.votes, self.page, self.PER_PAGE)
        await interaction.response.edit_message(embeds=embeds, view=self)


class RateButton(discord.ui.DynamicItem[discord.ui.Button], template=r"rate:(?P<staff_id>\d+):(?P<stars>[1-5])"):
    def __init__(self, staff_id: int, stars: int) -> None:
        self.staff_id = staff_id
        self.stars = stars
        super().__init__(
            discord.ui.Button(
                label=f"{stars} ดาว",
                emoji=BUTTON_EMOJI,
                style=discord.ButtonStyle.secondary,
                custom_id=f"rate:{staff_id}:{stars}",
            )
        )

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Button,
        match: re.Match[str],
    ) -> "RateButton":
        return cls(staff_id=int(match.group("staff_id")), stars=int(match.group("stars")))

    async def callback(self, interaction: discord.Interaction) -> None:
        if is_blocked_from_voting(interaction.user):
            await interaction.response.send_message(
                "คุณไม่มีสิทธิ์โหวตในบอร์ดรีวิว",
                ephemeral=True,
            )
            return

        modal = FeedbackModal(
            staff_id=self.staff_id,
            stars=self.stars,
            board_message=interaction.message,
        )
        await interaction.response.send_modal(modal)


class ViewReviewsButton(discord.ui.DynamicItem[discord.ui.Button], template=r"reviews:(?P<staff_id>\d+)"):
    def __init__(self, staff_id: int) -> None:
        self.staff_id = staff_id
        super().__init__(
            discord.ui.Button(
                label="ดูรีวิวทั้งหมด",
                style=discord.ButtonStyle.primary,
                custom_id=f"reviews:{staff_id}",
            )
        )

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Button,
        match: re.Match[str],
    ) -> "ViewReviewsButton":
        return cls(staff_id=int(match.group("staff_id")))

    async def callback(self, interaction: discord.Interaction) -> None:
        data = load_review_data()
        staff_votes = data["sr"].get(str(self.staff_id), {})
        if not isinstance(staff_votes, dict):
            staff_votes = {}

        embeds, _ = build_review_cards_embeds(
            staff_id=self.staff_id,
            votes=staff_votes,
            page=0,
            per_page=ReviewPager.PER_PAGE,
        )
        pager = ReviewPager(staff_id=self.staff_id, votes=staff_votes, page=0)
        await interaction.response.send_message(embeds=embeds, view=pager, ephemeral=True)

        try:
            msg = await interaction.original_response()
            schedule_ephemeral_delete(msg, HIDE_AFTER_LIST)
        except discord.HTTPException:
            pass


def build_review_board_view(staff_id: int) -> discord.ui.View:
    view = discord.ui.View(timeout=None)
    for stars in range(1, 6):
        view.add_item(RateButton(staff_id=staff_id, stars=stars))
    view.add_item(ViewReviewsButton(staff_id=staff_id))
    return view


# ==========================================
# Database & Economy Helpers
# ==========================================
def get_gif_for_step(base_rolls: int, step_index: int) -> str:
    if base_rolls >= 5 and step_index == 1:
        return ROLL_5_GIF_URL
    if step_index <= 1:
        return ROLL_1_GIF_URL
    if step_index == 2:
        return ROLL_2_GIF_URL
    if step_index == 3:
        return ROLL_3_GIF_URL
    return ROLL_4_GIF_URL


def format_reward_emoji(client: discord.Client, reward: dict) -> str:
    emoji_name = reward.get("emoji_name")
    if emoji_name:
        found = discord.utils.get(client.emojis, name=emoji_name)
        if found:
            return str(found)
    return reward.get("fallback_emoji", "🎁")


def is_valid_truemoney_voucher(url: str) -> bool:
    return bool(re.match(r"^https://gift\.truemoney\.com/campaign/\?v=[A-Za-z0-9_-]+$", url.strip()))


def is_valid_mc_name(name: str) -> bool:
    return bool(re.match(r"^[A-Za-z0-9_]{2,20}$", name.strip()))


db = sqlite3.connect("starblock_live.db", check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS balances (user_id INTEGER PRIMARY KEY, balance INTEGER NOT NULL DEFAULT 0)")
db.execute("CREATE TABLE IF NOT EXISTS rp_balances (user_id INTEGER PRIMARY KEY, rp INTEGER NOT NULL DEFAULT 0)")
db.execute("CREATE TABLE IF NOT EXISTS gacha_pity (user_id INTEGER PRIMARY KEY, pity_count INTEGER NOT NULL DEFAULT 0)")
db.execute(
    "CREATE TABLE IF NOT EXISTS orders ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "user_id INTEGER, mc_name TEXT, item_name TEXT, price INTEGER, status TEXT)"
)
order_cols = [row[1] for row in db.execute("PRAGMA table_info(orders)").fetchall()]
if "mc_name" not in order_cols:
    db.execute("ALTER TABLE orders ADD COLUMN mc_name TEXT")

db.execute(
    "CREATE TABLE IF NOT EXISTS penalty_state ("
    "user_id INTEGER PRIMARY KEY, "
    "reject_count INTEGER NOT NULL DEFAULT 0, "
    "tier INTEGER NOT NULL DEFAULT 0, "
    "blocked_until REAL NOT NULL DEFAULT 0, "
    "last_reject_at REAL NOT NULL DEFAULT 0)"
)
db.commit()


def get_user_lock(user_id: int) -> asyncio.Lock:
    lock = user_locks.get(user_id)
    if lock is None:
        lock = asyncio.Lock()
        user_locks[user_id] = lock
    return lock


def get_balance(user_id: int) -> int:
    row = db.execute("SELECT balance FROM balances WHERE user_id=?", (user_id,)).fetchone()
    return max(0, int(row[0])) if row else 0


def set_balance(user_id: int, amount: int) -> None:
    clean_amt = max(0, int(amount))
    db.execute(
        "INSERT INTO balances (user_id, balance) VALUES (?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET balance = ?",
        (user_id, clean_amt, clean_amt),
    )
    db.commit()


def add_balance(user_id: int, amount: int):
    if amount == 0:
        return
    db.execute(
        "INSERT INTO balances (user_id, balance) VALUES (?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET balance = MAX(0, balance + ?)",
        (user_id, max(0, amount), amount),
    )
    db.commit()


def try_spend_balance(user_id: int, amount: int) -> bool:
    if amount <= 0:
        return True
    cur = db.execute(
        "UPDATE balances SET balance = balance - ? WHERE user_id = ? AND balance >= ?",
        (amount, user_id, amount),
    )
    db.commit()
    return cur.rowcount > 0


def get_rp(user_id: int) -> int:
    row = db.execute("SELECT rp FROM rp_balances WHERE user_id=?", (user_id,)).fetchone()
    return max(0, int(row[0])) if row else 0


def set_rp(user_id: int, amount: int) -> None:
    clean_rp = max(0, int(amount))
    db.execute(
        "INSERT INTO rp_balances (user_id, rp) VALUES (?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET rp = ?",
        (user_id, clean_rp, clean_rp),
    )
    db.commit()


def add_rp(user_id: int, amount: int):
    if amount == 0:
        return
    db.execute(
        "INSERT INTO rp_balances (user_id, rp) VALUES (?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET rp = MAX(0, rp + ?)",
        (user_id, max(0, amount), amount),
    )
    db.commit()


def try_spend_rp(user_id: int, amount: int) -> bool:
    if amount <= 0:
        return True
    cur = db.execute(
        "UPDATE rp_balances SET rp = rp - ? WHERE user_id = ? AND rp >= ?",
        (amount, user_id, amount),
    )
    db.commit()
    return cur.rowcount > 0


def get_pity(user_id: int) -> int:
    row = db.execute("SELECT pity_count FROM gacha_pity WHERE user_id=?", (user_id,)).fetchone()
    return max(0, int(row[0])) if row else 0


def set_pity(user_id: int, count: int):
    clean_count = max(0, int(count))
    db.execute(
        "INSERT INTO gacha_pity (user_id, pity_count) VALUES (?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET pity_count = ?",
        (user_id, clean_count, clean_count),
    )
    db.commit()


def spin_rp_by_stages(rolls: int) -> list[list[dict]]:
    if not RP_REWARDS or rolls <= 0:
        return []
    stages: list[list[dict]] = []
    pending = rolls
    rerolls_used = 0
    weights = [float(r["weight"]) for r in RP_REWARDS]

    while pending > 0 and len(stages) < (MAX_FREE_REROLLS_PER_SPIN + 1):
        stage_picks = random.choices(RP_REWARDS, weights=weights, k=pending)
        stages.append(stage_picks)
        bonus_spins = 0
        for pick in stage_picks:
            if pick.get("is_reroll", False) and rerolls_used < MAX_FREE_REROLLS_PER_SPIN:
                rerolls_used += 1
                bonus_spins += 1
        pending = bonus_spins

    return stages


def resolve_emoji(client: discord.Client, item: dict):
    emoji_name = item.get("emoji_name")
    if emoji_name:
        found = discord.utils.get(client.emojis, name=emoji_name)
        if found:
            return found
    return item.get("fallback_emoji", "🛒")


async def grant_discord_rank_role(
    guild: discord.Guild | None,
    user_id: int,
    item_id: str,
) -> tuple[bool, str]:
    role_id = RANK_ROLE_IDS.get(item_id)
    if not role_id:
        return False, ""
    if guild is None:
        return False, "ไม่พบเซิร์ฟเวอร์สำหรับมอบยศ"

    member = guild.get_member(user_id)
    if member is None:
        try:
            member = await guild.fetch_member(user_id)
        except discord.HTTPException:
            member = None

    if member is None:
        return False, "ไม่พบสมาชิกในเซิร์ฟเวอร์"

    role = guild.get_role(role_id)
    if role is None:
        return False, f"ไม่พบบทบาท ID `{role_id}`"

    if role in member.roles:
        return True, f"มียศ {role.mention} อยู่แล้ว"

    try:
        await member.add_roles(role, reason=f"Purchased rank item {item_id} via {SHOP_NAME}")
        return True, f"ได้รับยศ {role.mention} ในดิสคอร์ดแล้ว"
    except discord.Forbidden:
        return False, "บอทไม่มีสิทธิ์มอบยศนี้ (เลื่อนยศบอทให้อยู่สูงกว่ายศที่ซื้อ)"
    except discord.HTTPException as e:
        return False, f"มอบยศไม่สำเร็จ: {e}"


def _reset_penalty_row(user_id: int):
    db.execute(
        "INSERT INTO penalty_state (user_id, reject_count, tier, blocked_until, last_reject_at) VALUES (?, 0, 0, 0, 0) "
        "ON CONFLICT(user_id) DO UPDATE SET reject_count=0, tier=0, blocked_until=0, last_reject_at=0",
        (user_id,),
    )
    db.commit()


def sync_silent_reset(user_id: int) -> tuple[int, int, float, float]:
    row = db.execute(
        "SELECT reject_count, tier, blocked_until, last_reject_at FROM penalty_state WHERE user_id=?",
        (user_id,),
    ).fetchone()
    if not row:
        return (0, 0, 0.0, 0.0)

    reject_count, tier, blocked_until, last_reject_at = row
    now = time.time()
    if last_reject_at > 0 and (now - last_reject_at) >= SILENT_RESET_SECONDS:
        _reset_penalty_row(user_id)
        return (0, 0, 0.0, 0.0)

    return (reject_count, tier, blocked_until, last_reject_at)


def get_remaining_cooldown_text(user_id: int) -> str | None:
    _, _, blocked_until, _ = sync_silent_reset(user_id)
    rem = int(blocked_until - time.time())
    if rem <= 0:
        return None
    hours, remainder = divmod(rem, 3600)
    minutes, seconds = divmod(remainder, 60)
    parts = []
    if hours > 0:
        parts.append(f"{hours} ชม.")
    if minutes > 0:
        parts.append(f"{minutes} นาที")
    if seconds > 0 or not parts:
        parts.append(f"{seconds} วิ")
    return " ".join(parts)


def handle_slip_rejected(user_id: int) -> dict:
    reject_count, tier, _, _ = sync_silent_reset(user_id)
    now = time.time()
    new_count = reject_count + 1

    if new_count < MAX_REJECT_PER_TIER:
        db.execute(
            "INSERT INTO penalty_state (user_id, reject_count, tier, blocked_until, last_reject_at) VALUES (?, ?, ?, 0, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET reject_count=?, last_reject_at=?",
            (user_id, new_count, tier, now, new_count, now),
        )
        db.commit()
        return {"action": "warn", "reject_count": new_count, "cooldown_text": None}

    next_tier = tier + 1
    if next_tier == 1:
        blocked_until = now + TIER_1_COOLDOWN
        db.execute(
            "INSERT INTO penalty_state (user_id, reject_count, tier, blocked_until, last_reject_at) VALUES (?, 0, 1, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET reject_count=0, tier=1, blocked_until=?, last_reject_at=?",
            (user_id, blocked_until, now, blocked_until, now),
        )
        db.commit()
        return {"action": "cooldown_10m", "reject_count": MAX_REJECT_PER_TIER, "cooldown_text": "10 นาที"}

    if next_tier == 2:
        blocked_until = now + TIER_2_COOLDOWN
        db.execute(
            "INSERT INTO penalty_state (user_id, reject_count, tier, blocked_until, last_reject_at) VALUES (?, 0, 2, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET reject_count=0, tier=2, blocked_until=?, last_reject_at=?",
            (user_id, blocked_until, now, blocked_until, now),
        )
        db.commit()
        return {"action": "cooldown_1d", "reject_count": MAX_REJECT_PER_TIER, "cooldown_text": "1 วัน"}

    _reset_penalty_row(user_id)
    return {"action": "ban", "reject_count": MAX_REJECT_PER_TIER, "cooldown_text": None}


async def auto_close_ticket_channel(channel: discord.abc.GuildChannel | None, delay_seconds: int = 5):
    if not channel:
        return
    active_tickets.pop(channel.id, None)
    await asyncio.sleep(delay_seconds)
    try:
        await channel.delete(reason="Auto-close ticket after 3 invalid slips")
    except discord.HTTPException:
        pass


class TicketCloseView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="ปิดทริกเก็ต", style=discord.ButtonStyle.secondary, emoji="🔒", custom_id="starblock:close_ticket")
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("🔒 กำลังปิดห้องทริกเก็ต...", ephemeral=True)
        active_tickets.pop(interaction.channel_id, None)
        try:
            await interaction.channel.delete()
        except discord.HTTPException:
            pass


class SlipApproveDetailsModal(discord.ui.Modal, title="✅ กรอกรายละเอียดตามสลิป"):
    sender_name = discord.ui.TextInput(
        label="ผู้โอน (เช่น นาย/นาง....)",
        placeholder="นาย/นาง....",
        max_length=100,
    )
    ref_code = discord.ui.TextInput(
        label="เลขอ้างอิง",
        placeholder="กรอกเลขอ้างอิงตามสลิป",
        max_length=100,
    )

    def __init__(self, target_message: discord.Message, user_id: int, amount_int: int, ticket_channel_id: int, mc_name_val: str):
        super().__init__()
        self.target_message = target_message
        self.user_id = user_id
        self.amount_int = amount_int
        self.ticket_channel_id = ticket_channel_id
        self.mc_name_val = mc_name_val

    async def on_submit(self, interaction: discord.Interaction):
        if not self.target_message.components:
            await interaction.response.send_message("❌ รายการสลิปนี้ถูกดำเนินการไปแล้วครับ", ephemeral=True)
            return

        sender_val = self.sender_name.value.strip()
        ref_val = self.ref_code.value.strip()
        if not sender_val or not ref_val:
            await interaction.response.send_message("❌ กรุณากรอกชื่อผู้โอนและเลขอ้างอิงให้ครบครับ", ephemeral=True)
            return

        async with get_user_lock(self.user_id):
            add_balance(self.user_id, self.amount_int)
            add_rp(self.user_id, self.amount_int)

        embed = self.target_message.embeds[0]
        embed.color = discord.Color.green()
        embed.title = "✅ ตรวจสอบสลิปสำเร็จและถูกต้อง!"
        for idx, field in enumerate(embed.fields):
            if field.name == "📌 สถานะ":
                embed.set_field_at(
                    idx,
                    name="📌 สถานะ",
                    value=f"✅ ตรวจสอบสลิปสำเร็จและถูกต้อง! ({self.amount_int:.2f} บาท | +{self.amount_int} RP)",
                    inline=False,
                )
                break

        slip_file_copy = None
        if self.target_message.attachments:
            try:
                slip_file_copy = await self.target_message.attachments[0].to_file()
            except Exception:
                slip_file_copy = None

        await interaction.response.edit_message(embed=embed, view=None)

        topup_log = interaction.client.get_channel(TOPUP_LOG_CHANNEL_ID)
        if topup_log:
            archive_embed = discord.Embed(title="📁 บันทึกสลิปเติมเงิน", color=0x2ECC71)
            archive_embed.add_field(name="👤 ผู้เติม", value=f"<@{self.user_id}> (`{self.user_id}`)", inline=False)
            archive_embed.add_field(name="🎮 ชื่อในเกม", value=self.mc_name_val, inline=True)
            archive_embed.add_field(name="📝 ผู้โอน", value=sender_val, inline=True)
            archive_embed.add_field(name="💵 ยอดเงิน", value=f"**{self.amount_int:.2f} บาท** (+{self.amount_int} RP)", inline=True)
            archive_embed.add_field(name="🔢 เลขอ้างอิง", value=ref_val, inline=False)
            archive_embed.set_footer(text=f"© {SHOP_NAME} • บันทึกหลักฐานการเติมเงินถาวร")

            if slip_file_copy:
                archive_embed.set_image(url=f"attachment://{slip_file_copy.filename}")
                await topup_log.send(embed=archive_embed, file=slip_file_copy)
            else:
                if embed.image and embed.image.url:
                    archive_embed.set_image(url=embed.image.url)
                await topup_log.send(embed=archive_embed)

        result_text = (
            "✅ **ตรวจสอบสลิปสำเร็จและถูกต้อง!**\n"
            f"• **ผู้โอน:** {sender_val}\n"
            f"• **ยอดเงิน:** {self.amount_int:.2f} บาท\n"
            f"• **ได้รับพ้อย:** +{self.amount_int} RP\n"
            f"• **เลขอ้างอิง:** {ref_val}"
        )

        if self.ticket_channel_id:
            t_ch = interaction.client.get_channel(self.ticket_channel_id)
            if t_ch:
                try:
                    await t_ch.send(content=f"<@{self.user_id}>\n{result_text}")
                except discord.HTTPException:
                    pass

        try:
            user = await interaction.client.fetch_user(self.user_id)
            await user.send(result_text)
        except discord.HTTPException:
            pass


class ApproveSlipView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="อนุมัติ", style=discord.ButtonStyle.success, emoji="✅", custom_id="starblock:slip_approve")
    async def approve(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_admin(interaction.user):
            await interaction.response.send_message("❌ เฉพาะทีมงาน/แอดมินเท่านั้นที่กดปุ่มนี้ได้ครับ", ephemeral=True)
            return

        embed = interaction.message.embeds[0]
        parts = embed.footer.text.split("|")
        user_id = int(parts[0])
        amount_int = int(float(parts[1]))
        ticket_channel_id = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0

        mc_name_val = "-"
        for field in embed.fields:
            if field.name == "🎮 ชื่อในเกม":
                mc_name_val = field.value
                break

        await interaction.response.send_modal(
            SlipApproveDetailsModal(
                target_message=interaction.message,
                user_id=user_id,
                amount_int=amount_int,
                ticket_channel_id=ticket_channel_id,
                mc_name_val=mc_name_val,
            )
        )

    @discord.ui.button(label="ปฏิเสธ", style=discord.ButtonStyle.danger, emoji="❌", custom_id="starblock:slip_reject")
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_admin(interaction.user):
            await interaction.response.send_message("❌ เฉพาะทีมงาน/แอดมินเท่านั้นที่กดปุ่มนี้ได้ครับ", ephemeral=True)
            return

        embed = interaction.message.embeds[0]
        parts = embed.footer.text.split("|")
        user_id = int(parts[0])
        ticket_channel_id = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0

        embed.color = discord.Color.red()
        embed.title = "❌ สลิปไม่ถูกต้อง"
        for idx, field in enumerate(embed.fields):
            if field.name == "📌 สถานะ":
                embed.set_field_at(idx, name="📌 สถานะ", value="❌ สลิปไม่ถูกต้อง", inline=False)
                break

        await interaction.response.edit_message(embed=embed, view=None)

        async with get_user_lock(user_id):
            penalty = handle_slip_rejected(user_id)

        action = penalty["action"]
        t_ch = interaction.client.get_channel(ticket_channel_id) if ticket_channel_id else None

        if action == "warn":
            notice = (
                f"<@{user_id}> ❌ **สลิปไม่ถูกต้อง** กรุณาส่งสลิปที่ถูกต้องเข้ามาใหม่\n"
                f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>"
            )
            if t_ch:
                try:
                    await t_ch.send(notice)
                except discord.HTTPException:
                    pass
            try:
                user = await interaction.client.fetch_user(user_id)
                await user.send(
                    f"❌ สลิปไม่ถูกต้อง กรุณาส่งสลิปที่ถูกต้องเข้ามาใหม่\n"
                    f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>"
                )
            except discord.HTTPException:
                pass

        elif action in ("cooldown_10m", "cooldown_1d"):
            cd_label = penalty["cooldown_text"]
            notice = (
                f"<@{user_id}> ⛔ **ส่งสลิปไม่ถูกต้องครบ {MAX_REJECT_PER_TIER} ครั้ง**\n"
                f"ระบบระงับการใช้งานเติมเงินชั่วคราวเป็นเวลา **{cd_label}** และกำลังปิดห้องทริกเก็ตอัตโนมัติ...\n"
                f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>"
            )
            if t_ch:
                try:
                    await t_ch.send(notice)
                except discord.HTTPException:
                    pass
                asyncio.create_task(auto_close_ticket_channel(t_ch, delay_seconds=5))

            try:
                user = await interaction.client.fetch_user(user_id)
                await user.send(
                    f"⛔ คุณส่งสลิปไม่ถูกต้องครบ {MAX_REJECT_PER_TIER} ครั้ง จึงถูกระงับการเติมเงินชั่วคราว **{cd_label}**\n"
                    f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>"
                )
            except discord.HTTPException:
                pass

        elif action == "ban":
            ban_msg = (
                f"<@{user_id}> 🔨 **ส่งสลิปไม่ถูกต้องซ้ำครบตามเกณฑ์รอบสุดท้าย**\n"
                "ระบบดำเนินการแบนออกจากเซิร์ฟเวอร์ถาวร และกำลังปิดห้องทริกเก็ตอัตโนมัติ..."
            )
            if t_ch:
                try:
                    await t_ch.send(ban_msg)
                except discord.HTTPException:
                    pass
                asyncio.create_task(auto_close_ticket_channel(t_ch, delay_seconds=5))

            guild = interaction.guild
            if guild:
                member = guild.get_member(user_id)
                if member:
                    try:
                        await member.send(
                            f"🔨 คุณส่งสลิปไม่ถูกต้องซ้ำครบตามเกณฑ์ จึงถูกแบนออกจากเซิร์ฟเวอร์ {guild.name} ถาวร"
                        )
                    except discord.HTTPException:
                        pass
                    try:
                        await guild.ban(member, reason=f"Invalid topup slips threshold exceeded ({SHOP_NAME})")
                    except discord.HTTPException:
                        pass
                else:
                    try:
                        await guild.ban(discord.Object(id=user_id), reason=f"Invalid topup slips threshold exceeded ({SHOP_NAME})")
                    except discord.HTTPException:
                        pass


class AngpaoModal(discord.ui.Modal, title="🧧 เติมซองอั่งเปา"):
    voucher_link = discord.ui.TextInput(
        label="ลิงก์ซองอั่งเปา TrueMoney",
        placeholder="https://gift.truemoney.com/campaign/?v=...",
        max_length=250,
    )
    mc_name = discord.ui.TextInput(
        label="ชื่อในเกม",
        placeholder="ใส่ชื่อตัวละครของคุณให้ถูกต้อง",
        max_length=50,
    )

    async def on_submit(self, interaction: discord.Interaction):
        link_val = self.voucher_link.value.strip()
        mc_val = self.mc_name.value.strip()

        if not is_valid_truemoney_voucher(link_val):
            await interaction.response.send_message(
                "❌ กรุณากรอกลิงก์ซองอั่งเปา TrueMoney (`https://gift.truemoney.com/campaign/?v=...`) ให้ถูกต้องครับ",
                ephemeral=True,
            )
            return

        if not is_valid_mc_name(mc_val):
            await interaction.response.send_message(
                "❌ กรุณากรอกชื่อในเกมให้ถูกต้อง (ตัวอักษรภาษาอังกฤษ ตัวเลข หรือ `_` ความยาว 2-20 ตัว) ครับ",
                ephemeral=True,
            )
            return

        slip_check_channel = interaction.client.get_channel(SLIP_CHECK_CHANNEL_ID)
        if slip_check_channel:
            angpao_embed = discord.Embed(title="🧧 รายการซองอั่งเปา", color=0xE74C3C)
            angpao_embed.add_field(name="👤 ผู้เติม", value=f"{interaction.user.mention} (`{interaction.user.id}`)", inline=False)
            angpao_embed.add_field(name="🎮 ชื่อในเกม", value=f"**`{mc_val}`**", inline=True)
            angpao_embed.add_field(name="🔗 ลิงก์ซองอั่งเปา", value=link_val, inline=False)
            angpao_embed.add_field(name="📌 สถานะ", value="⏳ รอแอดมินตรวจสอบและระบุยอดเงิน", inline=False)
            angpao_embed.set_footer(text=f"{interaction.user.id}|ANGPAO|{mc_val}")

            await slip_check_channel.send(
                content=f"<@&{ADMIN_ROLE_ID}> มีรายการเติมซองอั่งเปาจาก {interaction.user.mention}",
                embed=angpao_embed,
                view=ApproveAngpaoView(),
            )

        await interaction.response.send_message(
            "✅ **ส่งลิงก์ซองอั่งเปาเรียบร้อยแล้ว!**\n"
            "⏳ กำลังรอทีมงานตรวจสอบและเติมยอดเข้ากระเป๋าให้ครับ\n"
            f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>",
            ephemeral=True,
        )


class AngpaoApproveModal(discord.ui.Modal, title="✅ อนุมัติซองอั่งเปา"):
    amount_input = discord.ui.TextInput(
        label="ยอดเงินที่รับได้จริง (บาท)",
        placeholder="กรอกยอดเงินเป็นตัวเลข เช่น 100",
        max_length=7,
    )

    def __init__(self, target_message: discord.Message, user_id: int, mc_name_val: str, link_val: str):
        super().__init__()
        self.target_message = target_message
        self.user_id = user_id
        self.mc_name_val = mc_name_val
        self.link_val = link_val

    async def on_submit(self, interaction: discord.Interaction):
        if not self.target_message.components:
            await interaction.response.send_message("❌ รายการซองอั่งเปานี้ถูกดำเนินการไปแล้วครับ", ephemeral=True)
            return

        if not self.amount_input.value.isdigit() or int(self.amount_input.value) <= 0:
            await interaction.response.send_message("❌ กรุณากรอกยอดเงินเป็นตัวเลขที่มากกว่า 0 ครับ", ephemeral=True)
            return

        amount_int = int(self.amount_input.value)
        async with get_user_lock(self.user_id):
            add_balance(self.user_id, amount_int)
            add_rp(self.user_id, amount_int)
            new_bal = get_balance(self.user_id)
            new_rp = get_rp(self.user_id)

        embed = self.target_message.embeds[0]
        embed.color = discord.Color.green()
        embed.title = "✅ ตรวจสอบซองอั่งเปาสำเร็จ!"
        for idx, field in enumerate(embed.fields):
            if field.name == "📌 สถานะ":
                embed.set_field_at(
                    idx,
                    name="📌 สถานะ",
                    value=f"✅ อนุมัติแล้ว +{amount_int} บาท (+{amount_int} RP) โดย {interaction.user.mention}",
                    inline=False,
                )
                break

        await interaction.response.edit_message(embed=embed, view=None)

        topup_log = interaction.client.get_channel(TOPUP_LOG_CHANNEL_ID)
        if topup_log:
            log_embed = discord.Embed(title="📁 บันทึกเติมซองอั่งเปา", color=0x2ECC71)
            log_embed.add_field(name="👤 ผู้เติม", value=f"<@{self.user_id}> (`{self.user_id}`)", inline=False)
            log_embed.add_field(name="🎮 ชื่อในเกม", value=f"**`{self.mc_name_val}`**", inline=True)
            log_embed.add_field(name="💵 ยอดที่ได้รับ", value=f"**{amount_int} บาท** (+{amount_int} RP)", inline=True)
            log_embed.add_field(name="💰 ยอดคงเหลือ", value=f"**{new_bal} บาท** | **{new_rp} RP**", inline=True)
            log_embed.add_field(name="🔗 ลิงก์ซอง", value=self.link_val, inline=False)
            log_embed.set_footer(text=f"© {SHOP_NAME} • บันทึกหลักฐานการเติมอั่งเปา")
            await topup_log.send(embed=log_embed)

        try:
            user = await interaction.client.fetch_user(self.user_id)
            await user.send(
                f"🧧 **เติมซองอั่งเปาสำเร็จ!**\n"
                f"• **ยอดที่ได้รับ:** +{amount_int} บาท\n"
                f"• **ได้รับพ้อย:** +{amount_int} RP\n"
                f"• **ชื่อในเกม:** `{self.mc_name_val}`\n"
                f"• **ยอดเงินคงเหลือ:** **{new_bal} บาท**\n"
                f"• **พ้อย (RP) คงเหลือ:** **{new_rp} RP**"
            )
        except discord.HTTPException:
            pass


class ApproveAngpaoView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="อนุมัติอั่งเปา", style=discord.ButtonStyle.success, emoji="✅", custom_id="starblock:angpao_approve")
    async def approve_angpao(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_admin(interaction.user):
            await interaction.response.send_message("❌ เฉพาะทีมงาน/แอดมินเท่านั้นที่กดปุ่มนี้ได้ครับ", ephemeral=True)
            return

        embed = interaction.message.embeds[0]
        parts = embed.footer.text.split("|")
        user_id = int(parts[0])
        mc_name_val = parts[2] if len(parts) > 2 else "-"
        link_val = "-"
        for field in embed.fields:
            if field.name == "🔗 ลิงก์ซองอั่งเปา":
                link_val = field.value
                break

        await interaction.response.send_modal(
            AngpaoApproveModal(
                target_message=interaction.message,
                user_id=user_id,
                mc_name_val=mc_name_val,
                link_val=link_val,
            )
        )

    @discord.ui.button(label="ปฏิเสธ", style=discord.ButtonStyle.danger, emoji="❌", custom_id="starblock:angpao_reject")
    async def reject_angpao(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_admin(interaction.user):
            await interaction.response.send_message("❌ เฉพาะทีมงาน/แอดมินเท่านั้นที่กดปุ่มนี้ได้ครับ", ephemeral=True)
            return

        embed = interaction.message.embeds[0]
        parts = embed.footer.text.split("|")
        user_id = int(parts[0])

        embed.color = discord.Color.red()
        embed.title = "❌ ซองอั่งเปาไม่ถูกต้อง / ถูกใช้งานแล้ว"
        for idx, field in enumerate(embed.fields):
            if field.name == "📌 สถานะ":
                embed.set_field_at(idx, name="📌 สถานะ", value="❌ ถูกปฏิเสธโดยทีมงาน", inline=False)
                break

        await interaction.response.edit_message(embed=embed, view=None)

        try:
            user = await interaction.client.fetch_user(user_id)
            await user.send(
                f"❌ **ซองอั่งเปาไม่ถูกต้องหรือถูกใช้งานไปแล้ว**\n"
                f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>"
            )
        except discord.HTTPException:
            pass


class TopupAmountModal(discord.ui.Modal, title="💳 เติมเงิน"):
    amount = discord.ui.TextInput(
        label="จำนวนเงิน (บาท)",
        placeholder=f"ขั้นต่ำ {MIN_TOPUP} บาท เช่น 100",
        max_length=7,
    )
    mc_name = discord.ui.TextInput(
        label="ชื่อในเกม",
        placeholder="ใส่ชื่อตัวละครของคุณให้ถูกต้อง",
        max_length=50,
    )

    async def on_submit(self, interaction: discord.Interaction):
        rem_text = get_remaining_cooldown_text(interaction.user.id)
        if rem_text:
            await interaction.response.send_message(
                f"⏳ คุณถูกระงับการใช้งานเติมเงินชั่วคราว กรุณารออีก **{rem_text}**\n"
                f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>",
                ephemeral=True,
            )
            return

        if not self.amount.value.isdigit() or int(self.amount.value) < MIN_TOPUP:
            await interaction.response.send_message(
                f"❌ กรุณากรอกจำนวนเงินเป็นตัวเลข และเติมขั้นต่ำ **{MIN_TOPUP} บาท** ครับ",
                ephemeral=True,
            )
            return

        mc_name_val = self.mc_name.value.strip()
        if not is_valid_mc_name(mc_name_val):
            await interaction.response.send_message(
                "❌ กรุณากรอกชื่อในเกมให้ถูกต้อง (ตัวอักษรภาษาอังกฤษ ตัวเลข หรือ `_` ความยาว 2-20 ตัว) ครับ",
                ephemeral=True,
            )
            return

        amount = int(self.amount.value)
        guild = interaction.guild
        admin_role = guild.get_role(ADMIN_ROLE_ID) if guild else None

        await interaction.response.defer(ephemeral=True)

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(
                view_channel=False,
                read_message_history=False,
            ),
            interaction.user: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                attach_files=True,
                read_message_history=True,
            ),
            guild.me: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                attach_files=True,
                manage_messages=True,
                manage_channels=True,
                read_message_history=True,
            ),
        }
        if admin_role:
            overwrites[admin_role] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                attach_files=True,
                read_message_history=True,
            )

        clean_name = "".join(c for c in interaction.user.name.lower() if c.isalnum())[:12] or "user"
        ticket_channel = await guild.create_text_channel(
            name=f"topup-{clean_name}",
            category=None,
            overwrites=overwrites,
            reason=f"Private topup ticket for {interaction.user} ({amount} THB)",
        )

        active_tickets[ticket_channel.id] = {
            "user_id": interaction.user.id,
            "mc_name": mc_name_val,
            "amount": amount,
        }

        qr_embed = discord.Embed(
            title="QR Code สำหรับชำระเงิน",
            description=(
                f"**ยอดชำระ: {amount:.2f} บาท**\n"
                f"**ชื่อในเกม: `{mc_name_val}`**\n\n"
                "1. สแกน QR Code ด้านบนเพื่อชำระเงิน\n"
                "2. ส่งรูปสลิปโอนเงินเข้ามาในแชทนี้\n\n"
                f"⚠️ **คำเตือน:** หากส่งสลิปไม่ถูกต้องครบ {MAX_REJECT_PER_TIER} ครั้งจะโดนบล็อก **10 นาที** -> ทำผิดซ้ำครบอีกจะโดน **1 วัน** -> และหากยังฝ่าฝืนซ้ำอีกรอบจะโดน **แบนถาวร**\n"
                f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>"
            ),
            color=0x2ECC71,
        )
        if QR_IMAGE_URL:
            qr_embed.set_image(url=QR_IMAGE_URL)
        qr_embed.set_footer(text=f"รอดำเนินการโดย: {interaction.user.name} | ยอดที่ต้องจ่าย: {amount:.1f} บาท")

        admin_mention = f"<@&{ADMIN_ROLE_ID}> " if admin_role else ""
        await ticket_channel.send(
            content=f"{admin_mention}{interaction.user.mention}",
            embed=qr_embed,
            view=TicketCloseView(),
        )

        msg = await interaction.followup.send(
            f"✅ สร้างห้องทริกเก็ตเติมเงินเรียบร้อยแล้ว! ไปที่ {ticket_channel.mention} เพื่อสแกน QR และส่งสลิปได้เลยครับ",
            ephemeral=True,
            wait=True,
        )
        await msg.delete(delay=8)


class TopupView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="เติมเงิน", style=discord.ButtonStyle.success, emoji="💳", custom_id="starblock:topup_modal_btn")
    async def open_topup_modal(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.channel_id != TOPUP_CHANNEL_ID:
            await interaction.response.send_message(
                f"❌ กรุณาใช้งานปุ่มเติมเงินในห้อง <#{TOPUP_CHANNEL_ID}> เท่านั้นครับ",
                ephemeral=True,
            )
            return

        rem_text = get_remaining_cooldown_text(interaction.user.id)
        if rem_text:
            await interaction.response.send_message(
                f"⏳ คุณถูกระงับการใช้งานเติมเงินชั่วคราว กรุณารออีก **{rem_text}**\n"
                f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>",
                ephemeral=True,
            )
            return

        await interaction.response.send_modal(TopupAmountModal())

    @discord.ui.button(label="เติมอั่งเปา", style=discord.ButtonStyle.danger, emoji="🧧", custom_id="starblock:angpao_modal_btn")
    async def open_angpao_modal(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.channel_id != TOPUP_CHANNEL_ID:
            await interaction.response.send_message(
                f"❌ กรุณาใช้งานปุ่มเติมอั่งเปาในห้อง <#{TOPUP_CHANNEL_ID}> เท่านั้นครับ",
                ephemeral=True,
            )
            return

        await interaction.response.send_modal(AngpaoModal())

    @discord.ui.button(label="เช็กยอดเงิน", style=discord.ButtonStyle.primary, emoji="💰", custom_id="starblock:check_bal")
    async def check_balance(self, interaction: discord.Interaction, button: discord.ui.Button):
        bal = get_balance(interaction.user.id)
        rp = get_rp(interaction.user.id)
        await interaction.response.send_message(
            f"💰 ยอดเงินคงเหลือของคุณ: **{bal} บาท**\n💎 พ้อย (RP) คงเหลือของคุณ: **{rp} RP**",
            ephemeral=True,
        )


class RankInfoSelect(discord.ui.Select):
    def __init__(self):
        rank_options = [
            discord.SelectOption(label="⭐ ยศ VIP (80 บาท)", description="ดูความสามารถทั้งหมดของยศ VIP", value="rank_vip"),
            discord.SelectOption(label="⚔️ ยศ MASTER (120 บาท)", description="ดูความสามารถทั้งหมดของยศ MASTER", value="rank_master"),
            discord.SelectOption(label="🌾 ยศ FARMER (200 บาท)", description="ดูความสามารถทั้งหมดของยศ FARMER", value="rank_farmer"),
            discord.SelectOption(label="💠 ยศ ELITE (350 บาท)", description="ดูความสามารถทั้งหมดของยศ ELITE", value="rank_elite"),
            discord.SelectOption(label="👑 ยศ LEGEND (450 บาท)", description="ดูความสามารถทั้งหมดของยศ LEGEND", value="rank_legend"),
            discord.SelectOption(label="🌟 ยศ STARLORD (550 บาท)", description="ดูความสามารถทั้งหมดของยศ STARLORD", value="rank_starlord"),
        ]
        super().__init__(
            placeholder="📖 เลือกยศเพื่อดูความสามารถ...",
            min_values=1,
            max_values=1,
            options=rank_options,
            custom_id="starblock:rank_info_select",
        )

    async def callback(self, interaction: discord.Interaction):
        info = RANK_PERKS.get(self.values[0])
        if not info:
            await interaction.response.send_message("❌ ไม่พบข้อมูลยศนี้", ephemeral=True)
            return

        embed = discord.Embed(title=info["title"], description=info["perks"], color=info["color"])
        embed.set_footer(text=f"© {SHOP_NAME} • STARBLOCKTOWN SMP")
        await interaction.response.send_message(embed=embed, ephemeral=True)


class RankInfoView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(RankInfoSelect())


class RpShopSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label="ยังไม่มีสินค้าในขณะนี้",
                description="ร้านค้าพ้อย (RP) ยังไม่เปิดขายสินค้าในขณะนี้",
                value="rp_shop_empty",
                emoji="💎",
            )
        ]
        super().__init__(
            placeholder="💎 ร้านพ้อย (RP) — เลือกสินค้า...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="starblock:rp_shop_select",
        )

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_message(
            "💎 **ร้านพ้อย (RP)**\nยังไม่มีสินค้าในขณะนี้ครับ",
            ephemeral=True,
        )


class RpShopView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(RpShopSelect())


async def execute_rp_spin(interaction: discord.Interaction, rolls: int, cost: int):
    user_id = interaction.user.id
    async with get_user_lock(user_id):
        if not try_spend_rp(user_id, cost):
            current_rp = get_rp(user_id)
            return await interaction.response.send_message(
                f"❌ RP ไม่พอ! ใช้ {cost} RP คุณมี {current_rp} RP",
                ephemeral=True,
            )

        stages = spin_rp_by_stages(rolls)
        all_res = [item for stage in stages for item in stage]

        salt_gained = sum(1 for r in all_res if r.get("is_salt", False))
        pity_now = get_pity(user_id) + salt_gained
        pity_triggered = False

        if pity_now >= PITY_TARGET:
            pity_triggered = True
            pity_now = pity_now % PITY_TARGET
            pity_item = {
                "name": PITY_REWARD_NAME,
                "emoji_name": PITY_REWARD_EMOJI,
                "fallback_emoji": "📖",
                "claimable": True,
                "is_reroll": False,
                "is_salt": False,
            }
            all_res.append(pity_item)
            if stages:
                stages[-1].append(pity_item)
        set_pity(user_id, pity_now)

        got = [f"{format_reward_emoji(interaction.client, r)} {r['name']}" for r in all_res if r.get("claimable", True)]
        summary = ", ".join(got) if got else "ไม่ได้รับไอเทม"

        db.execute(
            "INSERT INTO orders (user_id, mc_name, item_name, price, status) VALUES (?, ?, ?, ?, ?)",
            (user_id, interaction.user.name, f"[สุ่ม RP] {summary}", 0, "ส่งเข้าตัวในเกมแล้ว"),
        )
        db.commit()

        log_ch = interaction.client.get_channel(ORDER_LOG_CHANNEL_ID)
        if log_ch:
            log_emb = discord.Embed(title="🎲 บันทึกผลสุ่ม RP (เข้าตัวในเกม)", color=0x9B59B6)
            log_emb.add_field(name="👤 ผู้เล่น", value=f"{interaction.user.mention} (`{user_id}`)", inline=False)
            log_emb.add_field(name="🎁 ของที่ได้", value=summary, inline=False)
            log_emb.add_field(name="📌 สถานะ", value="✅ ส่งเข้าตัวในเกมแล้ว", inline=True)
            await log_ch.send(content=f"<@&{ADMIN_ROLE_ID}>", embed=log_emb, view=OrderDoneView())

    total_stages = len(stages)
    for step_idx, stage_items in enumerate(stages, start=1):
        gif_to_play = get_gif_for_step(rolls, step_idx)
        walk_emb = discord.Embed(color=0x3498DB if rolls >= 5 else 0x9B59B6)
        if step_idx > 1:
            walk_emb.title = f"🔄 หมุนได้อีกรอบ! กำลังเปิดกล่องที่ {step_idx}..."
        if gif_to_play:
            walk_emb.set_image(url=gif_to_play)

        if step_idx == 1:
            await interaction.response.send_message(embed=walk_emb, ephemeral=True)
        else:
            await interaction.edit_original_response(embed=walk_emb)

        if ANIMATION_SLEEP_SECONDS > 0:
            await asyncio.sleep(ANIMATION_SLEEP_SECONDS)

        if step_idx < total_stages:
            step_lines = "\n".join(
                f"• {format_reward_emoji(interaction.client, r)} **{r['name']}**"
                for r in stage_items
            )
            mid_emb = discord.Embed(
                title=f"📦 ผลกล่องที่ {step_idx} — ได้หมุนต่อ!",
                description=f"{step_lines}\n\n⏳ กำลังเปิดกล่องที่ {step_idx + 1}...",
                color=0xF1C40F,
            )
            await interaction.edit_original_response(embed=mid_emb)
            await asyncio.sleep(2.5)

    salt_emoji = format_reward_emoji(interaction.client, RP_REWARDS[0])
    lines = "\n".join(
        f"{i+1}. {format_reward_emoji(interaction.client, r)} **{r['name']}**"
        for i, r in enumerate(all_res)
    )
    pity_line = (
        f"📖 **เกลือครบ {PITY_TARGET} ครั้ง การันตีได้ {PITY_REWARD_NAME}!** (เกลือรอบใหม่: {pity_now}/{PITY_TARGET})"
        if pity_triggered
        else f"{salt_emoji} เกลือสะสม: **{pity_now}/{PITY_TARGET} ครั้ง** (ครบ {PITY_TARGET} ครั้ง ได้ {PITY_REWARD_NAME})"
    )
    desc = f"{lines}\n\n{pity_line}\n💎 คงเหลือ: **{get_rp(user_id)} RP**"

    done_emb = discord.Embed(
        title="🎉 ยินดีด้วย คุณได้รับ",
        description=desc,
        color=0x2ECC71,
    )
    done_emb.set_footer(text=f"ข้อความนี้จะหายไปอัตโนมัติใน {int(RESULT_AUTO_DELETE_SECONDS)} วินาที")
    await interaction.edit_original_response(embed=done_emb)

    await asyncio.sleep(RESULT_AUTO_DELETE_SECONDS)
    try:
        await interaction.delete_original_response()
    except discord.HTTPException:
        pass


class RpGachaView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="สุ่ม 1 ครั้ง (10 RP)", style=discord.ButtonStyle.primary, emoji="🎲", custom_id="starblock:rp_1")
    async def spin1(self, interaction: discord.Interaction, button: discord.ui.Button):
        await execute_rp_spin(interaction, 1, RP_COST_1)

    @discord.ui.button(label="สุ่ม 5 ครั้ง (50 RP)", style=discord.ButtonStyle.success, emoji="🔥", custom_id="starblock:rp_5")
    async def spin5(self, interaction: discord.Interaction, button: discord.ui.Button):
        await execute_rp_spin(interaction, 5, RP_COST_5)

    @discord.ui.button(label="เช็ก RP", style=discord.ButtonStyle.secondary, emoji="💎", custom_id="starblock:rp_bal")
    async def rp_bal(self, interaction: discord.Interaction, button: discord.ui.Button):
        pity_now = get_pity(interaction.user.id)
        salt_emoji = format_reward_emoji(interaction.client, RP_REWARDS[0])
        await interaction.response.send_message(
            f"💎 RP คงเหลือ: **{get_rp(interaction.user.id)} RP**\n"
            f"{salt_emoji} เกลือสะสม: **{pity_now}/{PITY_TARGET} ครั้ง** (ครบ {PITY_TARGET} ครั้ง ได้ {PITY_REWARD_NAME})",
            ephemeral=True,
        )


class OrderDoneView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="ให้ของ / ยศเรียบร้อยแล้ว", style=discord.ButtonStyle.success, emoji="📦", custom_id="starblock:order_done")
    async def mark_done(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_admin(interaction.user):
            await interaction.response.send_message("❌ เฉพาะทีมงาน/แอดมินเท่านั้นที่กดปุ่มนี้ได้ครับ", ephemeral=True)
            return

        embed = interaction.message.embeds[0]
        embed.color = discord.Color.green()
        for idx, field in enumerate(embed.fields):
            if field.name == "📌 สถานะ":
                embed.set_field_at(idx, name="📌 สถานะ", value=f"✅ ให้ของ/ยศเรียบร้อยแล้ว โดย {interaction.user.mention}", inline=True)
                break

        await interaction.response.edit_message(embed=embed, view=None)


class BuyConfirmModal(discord.ui.Modal, title="🛒 สั่งซื้อสินค้า / ยศ"):
    mc_name = discord.ui.TextInput(
        label="ชื่อในเกม",
        placeholder="ใส่ชื่อตัวละครของคุณให้ถูกต้อง",
        max_length=50,
    )

    def __init__(self, item: dict):
        super().__init__()
        self.item = item

    async def on_submit(self, interaction: discord.Interaction):
        item = self.item
        mc_name_clean = self.mc_name.value.strip()

        if not is_valid_mc_name(mc_name_clean):
            await interaction.response.send_message(
                "❌ กรุณากรอกชื่อในเกมให้ถูกต้อง (ตัวอักษรภาษาอังกฤษ ตัวเลข หรือ `_` ความยาว 2-20 ตัว) ครับ",
                ephemeral=True,
            )
            return

        user_id = interaction.user.id
        async with get_user_lock(user_id):
            if not try_spend_balance(user_id, item["price"]):
                bal = get_balance(user_id)
                await interaction.response.send_message(
                    f"❌ ยอดเงินไม่พอ! รายการ **{item['name']}** ราคา **{item['price']} บาท** "
                    f"(คุณมี **{bal} บาท** — เติมเงินได้ที่ <#{TOPUP_CHANNEL_ID}>)",
                    ephemeral=True,
                )
                return

            new_bal = get_balance(user_id)
            db.execute(
                "INSERT INTO orders (user_id, mc_name, item_name, price, status) VALUES (?, ?, ?, ?, ?)",
                (user_id, mc_name_clean, item["name"], item["price"], "ยืนยันการซื้อแล้ว"),
            )
            db.commit()

        _, role_status_msg = await grant_discord_rank_role(interaction.guild, user_id, item["id"])

        order_log = interaction.client.get_channel(ORDER_LOG_CHANNEL_ID)
        if order_log:
            log_embed = discord.Embed(title="🧾 บันทึกการซื้อสินค้า / ยศ", color=0x5865F2)
            log_embed.add_field(name="👤 ผู้ซื้อ", value=f"{interaction.user.mention} (`{user_id}`)", inline=False)
            log_embed.add_field(name="🎮 ชื่อในเกม", value=f"**`{mc_name_clean}`**", inline=True)
            log_embed.add_field(name="🎁 รายการที่ซื้อ", value=f"**{item['name']}**", inline=True)
            log_embed.add_field(name="💵 ราคา", value=f"**{item['price']} บาท**", inline=True)
            log_embed.add_field(name="💰 ยอดคงเหลือ", value=f"**{new_bal} บาท**", inline=True)
            if role_status_msg:
                log_embed.add_field(name="🏅 ยศในดิสคอร์ด", value=role_status_msg, inline=True)
            log_embed.add_field(name="📌 สถานะ", value="✅ ยืนยันการซื้อแล้ว (รอแอดของ/ยศในเกม)", inline=True)
            log_embed.set_footer(text=f"© {SHOP_NAME} • บันทึกการซื้อสินค้า")
            await order_log.send(content=f"<@&{ADMIN_ROLE_ID}>", embed=log_embed, view=OrderDoneView())

        role_line = f"\n• **สถานะยศดิสคอร์ด:** {role_status_msg}" if role_status_msg else ""
        await interaction.response.send_message(
            f"✅ **ซื้อสำเร็จ!**\n"
            f"• **รายการ:** {item['name']} ({item['price']} บาท)\n"
            f"• **ชื่อในเกม:** `{mc_name_clean}`\n"
            f"• **ยอดเงินคงเหลือ:** **{new_bal} บาท**{role_line}\n"
            f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>",
            ephemeral=True,
        )


def build_shop_select(client: discord.Client) -> discord.ui.Select:
    options = [
        discord.SelectOption(
            label=f"{item['name']} ({item['price']}฿)",
            description=f"ราคา {item['price']} บาท — {item['desc']}"[:100],
            value=item["id"],
            emoji=resolve_emoji(client, item),
        )
        for item in SHOP_ITEMS
    ]

    class ShopSelect(discord.ui.Select):
        def __init__(self):
            super().__init__(
                placeholder="🛒 เลือกสินค้าหรือยศที่ต้องการซื้อ...",
                min_values=1,
                max_values=1,
                options=options,
                custom_id="starblock:shop_select",
            )

        async def callback(self, interaction: discord.Interaction):
            if interaction.channel_id != SHOP_CHANNEL_ID:
                await interaction.response.send_message(
                    f"❌ กรุณาเลือกซื้อสินค้าในห้อง <#{SHOP_CHANNEL_ID}> เท่านั้นครับ",
                    ephemeral=True,
                )
                return

            selected_id = self.values[0]
            item = next((x for x in SHOP_ITEMS if x["id"] == selected_id), None)
            if not item:
                await interaction.response.send_message("❌ ไม่พบสินค้านี้", ephemeral=True)
                return

            bal = get_balance(interaction.user.id)
            if bal < item["price"]:
                await interaction.response.send_message(
                    f"❌ ยอดเงินไม่พอ! รายการ **{item['name']}** ราคา **{item['price']} บาท** "
                    f"(คุณมี **{bal} บาท** — เติมเงินได้ที่ <#{TOPUP_CHANNEL_ID}>)",
                    ephemeral=True,
                )
                return

            await interaction.response.send_modal(BuyConfirmModal(item))

    return ShopSelect()


class ShopView(discord.ui.View):
    def __init__(self, client: discord.Client):
        super().__init__(timeout=None)
        self.add_item(build_shop_select(client))


# ==========================================
# Client & Slash Commands
# ==========================================
class StarblockCommandTree(app_commands.CommandTree):
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.type == discord.InteractionType.application_command and interaction.command is not None:
            asyncio.create_task(log_command_usage(interaction))
        return True


class StarblockUnifiedBot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        intents.voice_states = True
        super().__init__(intents=intents, application_id=APP_ID or None)
        self.tree = StarblockCommandTree(self)
        self._voice_cleaner_task: asyncio.Task[Any] | None = None
        self._commands_synced = False

    async def setup_hook(self):
        self.add_view(TopupView())
        self.add_view(ApproveSlipView())
        self.add_view(ApproveAngpaoView())
        self.add_view(TicketCloseView())
        self.add_view(OrderDoneView())
        self.add_view(RankInfoView())
        self.add_view(RpShopView())
        self.add_view(RpGachaView())
        self.add_view(VoiceRoomPanelView())
        self.add_view(IntroStickyView())
        self.add_dynamic_items(RateButton, ViewReviewsButton)

        top_donator.setup_top_donator(self, self.tree)

        self._voice_cleaner_task = asyncio.create_task(empty_voice_room_cleaner(self))

        if not self._commands_synced:
            await self.tree.sync()
            self._commands_synced = True

    async def on_ready(self):
        self.add_view(ShopView(self))
        await sync_managed_voice_rooms(self)
        logger.info("Bot online: %s (guilds=%d)", self.user, len(self.guilds))

    async def on_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ):
        now = time.time()
        async with voice_lock:
            for vc_state in (before, after):
                if vc_state.channel and vc_state.channel.id not in PROTECTED_VOICE_CHANNEL_IDS:
                    if isinstance(vc_state.channel, discord.VoiceChannel):
                        if VOICE_CATEGORY_ID and vc_state.channel.category_id != VOICE_CATEGORY_ID:
                            continue
                        info = managed_voice_rooms.setdefault(
                            vc_state.channel.id,
                            {
                                "owner_id": 0,
                                "mode": "scanned",
                                "empty_since": None,
                                "created_at": now,
                            },
                        )
                        info["empty_since"] = (
                            None
                            if count_human_members(vc_state.channel) > 0
                            else (info.get("empty_since") or now)
                        )

    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return

        if await handle_anti_spam(self, message):
            return

        if INTRO_CHANNEL_ID and message.channel.id == INTRO_CHANNEL_ID and not is_admin(message.author):
            try:
                await message.delete()
            except discord.HTTPException:
                pass
            if isinstance(message.channel, discord.abc.Messageable):
                try:
                    await message.channel.send(
                        f"🪪 {message.author.mention} กรุณากดปุ่ม **กดกรอกแนะนำตัว** ด้านล่างแทนการพิมพ์ข้อความครับ",
                        delete_after=8,
                    )
                except discord.HTTPException:
                    pass
                await refresh_sticky_intro_button(self, message.channel)

        ticket_info = active_tickets.get(message.channel.id)
        if not ticket_info:
            return

        if message.author.id != ticket_info["user_id"]:
            return

        image_attachments = [
            att for att in message.attachments if att.content_type and att.content_type.startswith("image/")
        ]
        if not image_attachments:
            return

        slip_att = image_attachments[0]
        amount = ticket_info["amount"]
        mc_name = ticket_info["mc_name"]

        wait_msg = await message.reply("⏳ กำลังดำเนินการ โปรดรอ 5-10 นาที")

        slip_check_channel = self.get_channel(SLIP_CHECK_CHANNEL_ID)
        if slip_check_channel is None:
            try:
                slip_check_channel = await self.fetch_channel(SLIP_CHECK_CHANNEL_ID)
            except Exception as e:
                logger.warning("Slip check channel lookup failed (%s): %s", SLIP_CHECK_CHANNEL_ID, e)
                await wait_msg.edit(content=f"⚠️ ส่งสลิปไม่สำเร็จ: บอทหาห้องตรวจสลิปไม่เจอ (`{e}`)")
                return

        try:
            check_embed = discord.Embed(title="🧾 รายการสลิป", color=0xFEE75C)
            check_embed.add_field(name="👤 ผู้เติม", value=f"{message.author.mention} (`{message.author.id}`)", inline=False)
            check_embed.add_field(name="🎮 ชื่อในเกม", value=f"**`{mc_name}`**", inline=True)
            check_embed.add_field(name="💵 ยอดที่แจ้ง", value=f"**{amount:.2f} บาท**", inline=True)
            check_embed.add_field(name="📌 สถานะ", value="⏳ กำลังดำเนินการ โปรดรอ 5-10 นาที", inline=False)
            check_embed.set_footer(text=f"{message.author.id}|{amount}|{message.channel.id}")

            file_to_send = await slip_att.to_file()
            check_embed.set_image(url=f"attachment://{file_to_send.filename}")
            await slip_check_channel.send(
                content=f"<@&{ADMIN_ROLE_ID}> สลิปจากห้อง {message.channel.mention}",
                embed=check_embed,
                file=file_to_send,
                view=ApproveSlipView(),
            )
            await wait_msg.edit(content="⏳ กำลังดำเนินการ โปรดรอ 5-10 นาที")
        except Exception as e:
            logger.warning("Failed to forward slip to check channel: %s", e)
            await wait_msg.edit(content=f"⚠️ บอทส่งสลิปเข้าห้องตรวจสลิปไม่ได้ (เช็กสิทธิ์บอทในห้องตรวจสลิป): `{e}`")


bot = StarblockUnifiedBot()


@bot.tree.command(name="give_money", description="เสก/เพิ่มยอดเงิน (บาท) ให้ผู้เล่น (เฉพาะทีมงาน)")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(member="ผู้เล่นที่ต้องการเสกเงิน", amount="จำนวนเงิน (บาท)")
async def give_money(interaction: discord.Interaction, member: discord.Member, amount: int):
    if not is_admin(interaction.user):
        await interaction.response.send_message("❌ เฉพาะทีมงาน/แอดมินเท่านั้นที่ใช้คำสั่งนี้ได้ครับ", ephemeral=True)
        return
    if amount <= 0:
        await interaction.response.send_message("❌ กรุณาระบุจำนวนเงินที่มากกว่า 0 ครับ", ephemeral=True)
        return

    async with get_user_lock(member.id):
        add_balance(member.id, amount)
        new_bal = get_balance(member.id)

    await interaction.response.send_message(
        f"✅ เสกเงินให้ {member.mention} จำนวน **+{amount:,} บาท** แล้ว (ยอดคงเหลือ: **{new_bal:,} บาท**)",
        ephemeral=True,
    )


@bot.tree.command(name="give_rp", description="เสก/เพิ่มพ้อย (RP) ให้ผู้เล่น (เฉพาะทีมงาน)")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(member="ผู้เล่นที่ต้องการเสกพ้อย", amount="จำนวนพ้อย (RP)")
async def give_rp(interaction: discord.Interaction, member: discord.Member, amount: int):
    if not is_admin(interaction.user):
        await interaction.response.send_message("❌ เฉพาะทีมงาน/แอดมินเท่านั้นที่ใช้คำสั่งนี้ได้ครับ", ephemeral=True)
        return
    if amount <= 0:
        await interaction.response.send_message("❌ กรุณาระบุจำนวนพ้อยที่มากกว่า 0 ครับ", ephemeral=True)
        return

    async with get_user_lock(member.id):
        add_rp(member.id, amount)
        new_rp = get_rp(member.id)

    await interaction.response.send_message(
        f"✅ เสกพ้อยให้ {member.mention} จำนวน **+{amount:,} RP** แล้ว (RP คงเหลือ: **{new_rp:,} RP**)",
        ephemeral=True,
    )


@bot.tree.command(name="reset_money", description="ล้างยอดเงิน (บาท) ของผู้เล่นที่ระบุ")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(member="ผู้เล่นที่ต้องการล้างยอดเงิน")
async def reset_money(interaction: discord.Interaction, member: discord.Member):
    if not is_admin(interaction.user):
        await interaction.response.send_message("❌ เฉพาะแอดมินเท่านั้นที่ใช้คำสั่งนี้ได้ครับ", ephemeral=True)
        return

    async with get_user_lock(member.id):
        old_bal = get_balance(member.id)
        set_balance(member.id, 0)

    await interaction.response.send_message(
        f"✅ ล้างยอดเงินของ {member.mention} เรียบร้อยแล้ว (เดิม **{old_bal} บาท** -> **0 บาท**)",
        ephemeral=True,
    )


@bot.tree.command(name="reset_rp", description="ล้างพ้อย (RP) ของผู้เล่นที่ระบุ")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(member="ผู้เล่นที่ต้องการล้างพ้อย (RP)")
async def reset_rp(interaction: discord.Interaction, member: discord.Member):
    if not is_admin(interaction.user):
        await interaction.response.send_message("❌ เฉพาะแอดมินเท่านั้นที่ใช้คำสั่งนี้ได้ครับ", ephemeral=True)
        return

    async with get_user_lock(member.id):
        old_rp = get_rp(member.id)
        set_rp(member.id, 0)

    await interaction.response.send_message(
        f"✅ ล้างพ้อย (RP) ของ {member.mention} เรียบร้อยแล้ว (เดิม **{old_rp} RP** -> **0 RP**)",
        ephemeral=True,
    )


@bot.tree.command(name="reset_all_wallet", description="ล้างทั้งเงิน (บาท) และพ้อย (RP) ของผู้เล่นที่ระบุ")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(member="ผู้เล่นที่ต้องการล้างข้อมูลทั้งหมด")
async def reset_all_wallet(interaction: discord.Interaction, member: discord.Member):
    if not is_admin(interaction.user):
        await interaction.response.send_message("❌ เฉพาะแอดมินเท่านั้นที่ใช้คำสั่งนี้ได้ครับ", ephemeral=True)
        return

    async with get_user_lock(member.id):
        old_bal = get_balance(member.id)
        old_rp = get_rp(member.id)
        set_balance(member.id, 0)
        set_rp(member.id, 0)

    await interaction.response.send_message(
        f"✅ ล้างข้อมูลกระเป๋าทั้งหมดของ {member.mention} เรียบร้อยแล้ว\n"
        f"• **เงิน:** {old_bal} บาท -> **0 บาท**\n"
        f"• **พ้อย:** {old_rp} RP -> **0 RP**",
        ephemeral=True,
    )


@bot.tree.command(name="reviewboard", description="Post or refresh your staff review board (one board per staff)")
@app_commands.describe(motto="Motto displayed on the review board.")
async def reviewboard(interaction: discord.Interaction, motto: str) -> None:
    if not is_review_staff(interaction.user):
        await interaction.response.send_message(
            "เฉพาะทีมงานเท่านั้นนะ",
            ephemeral=True,
        )
        return

    if interaction.channel is None or not isinstance(interaction.channel, discord.TextChannel):
        await interaction.response.send_message(
            "Cannot post review board in this channel.",
            ephemeral=True,
        )
        return

    data = load_review_data()
    staff_key = str(interaction.user.id)
    board = data["sb"].get(staff_key)

    if isinstance(board, dict):
        board["motto"] = motto
    else:
        board = {
            "motto": motto,
            "color": random.choice(COLORS),
        }
        data["sb"][staff_key] = board

    save_review_data(data)
    votes = data["sr"].get(staff_key, {})
    if not isinstance(votes, dict):
        votes = {}

    await interaction.response.send_message(
        "✅ โพสต์หรืออัปเดตบอร์ดเรียบร้อยแล้ว",
        ephemeral=True,
    )
    await interaction.channel.send(
        embed=build_review_board_embed(interaction.user, board, votes),
        view=build_review_board_view(interaction.user.id),
    )


@bot.tree.command(name="unblock_topup", description="ปลดล็อกและล้างประวัติโทษเติมเงินให้ผู้เล่น")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(member="ผู้เล่นที่ต้องการปลดล็อก")
async def unblock_topup(interaction: discord.Interaction, member: discord.Member):
    async with get_user_lock(member.id):
        _reset_penalty_row(member.id)
    await interaction.response.send_message(
        f"✅ ปลดล็อกและล้างประวัติโทษเติมเงินให้ {member.mention} เรียบร้อยแล้วครับ",
        ephemeral=True,
    )


@bot.tree.command(name="setup_topup", description="ส่งแผงปุ่มเติมเงินลงห้องเติมเงิน (เปิดทริกเก็ตส่วนตัว)")
@app_commands.default_permissions(administrator=True)
async def setup_topup(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    target_channel = interaction.client.get_channel(TOPUP_CHANNEL_ID) or interaction.channel

    embed = discord.Embed(title=f"💳 {SHOP_NAME} — เติมเงิน (TOP-UP)", color=0x2B2D31)
    embed.add_field(
        name="┃ วิธีเติมเงิน",
        value=(
            f"1. กดปุ่ม **[ 💳 เติมเงิน ]** ด้านล่าง และกรอกจำนวนเงิน (ขั้นต่ำ **{MIN_TOPUP} บาท**) พร้อมชื่อในเกม\n"
            "2. บอทจะเปิดห้องทริกเก็ตส่วนตัวพร้อม QR Code ให้คุณ\n"
            "3. ส่งรูปสลิปในห้องทริกเก็ต และรอระบบดำเนินการ\n"
            "หรือกดปุ่ม **[ 🧧 เติมอั่งเปา ]** เพื่อส่งลิงก์ซองอั่งเปา"
        ),
        inline=False,
    )
    embed.set_footer(text=f"© {SHOP_NAME} • STARBLOCKTOWN SMP")
    if BANNER_URL:
        embed.set_image(url=BANNER_URL)

    await target_channel.send(embed=embed, view=TopupView())
    await interaction.followup.send(f"✅ ส่งแผงเติมเงินไปที่ {target_channel.mention} เรียบร้อยแล้วครับ", ephemeral=True)


@bot.tree.command(name="setup_shop", description="ส่งแผงรายการสินค้าและยศลงห้องสินค้า")
@app_commands.default_permissions(administrator=True)
async def setup_shop(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    target_channel = interaction.client.get_channel(SHOP_CHANNEL_ID) or interaction.channel

    embed = discord.Embed(title=f"🛒 {SHOP_NAME} — ร้านค้าสินค้าและยศ", color=0x3BA55D)
    embed.add_field(
        name="┃ วิธีซื้อและดูความสามารถยศ",
        value=(
            f"1. เติมเงินได้ที่ห้อง <#{TOPUP_CHANNEL_ID}>\n"
            "2. กดเมนู **📖 เลือกยศเพื่อดูความสามารถ...** เพื่ออ่านรายละเอียดยศ\n"
            "3. กดเมนู **🛒 เลือกสินค้าหรือยศที่ต้องการซื้อ...** เพื่อสั่งซื้อทันที"
        ),
        inline=False,
    )
    embed.add_field(
        name="┃ คำแนะนำก่อนสั่งซื้อ",
        value="⚠️ กรุณา **ออนไลน์อยู่ในเกม** ขณะสั่งซื้อด้วยนะครับ หากไม่ออนไลน์ของจะไม่เข้าตัว",
        inline=False,
    )
    embed.set_footer(text=f"© {SHOP_NAME} • STARBLOCKTOWN SMP")
    if SHOP_BANNER_URL:
        embed.set_image(url=SHOP_BANNER_URL)

    await target_channel.send(embed=embed)
    await target_channel.send(view=RankInfoView())
    await target_channel.send(view=ShopView(interaction.client))
    await target_channel.send(view=RpShopView())
    await interaction.followup.send(f"✅ ส่งแผงสินค้าและเมนูยศไปที่ {target_channel.mention} เรียบร้อยแล้วครับ", ephemeral=True)


@bot.tree.command(name="setup_gacha", description="ส่งแผงสุ่มของด้วย RP")
@app_commands.default_permissions(administrator=True)
async def setup_gacha(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    ch = interaction.client.get_channel(GACHA_CHANNEL_ID) or interaction.channel
    e_book = format_reward_emoji(interaction.client, RP_REWARDS[9])
    e_nether = format_reward_emoji(interaction.client, RP_REWARDS[8])
    e_netherite = format_reward_emoji(interaction.client, RP_REWARDS[7])
    e_reroll = format_reward_emoji(interaction.client, RP_REWARDS[6])
    e_charm = format_reward_emoji(interaction.client, RP_REWARDS[5])
    e_money = format_reward_emoji(interaction.client, RP_REWARDS[4])
    e_elytra = format_reward_emoji(interaction.client, RP_REWARDS[3])
    e_diamond = format_reward_emoji(interaction.client, RP_REWARDS[2])
    e_level = format_reward_emoji(interaction.client, RP_REWARDS[1])
    e_salt = format_reward_emoji(interaction.client, RP_REWARDS[0])

    emb = discord.Embed(
        title=f"🎁 {SHOP_NAME} — สุ่มของ RP",
        description=(
            "**🏆 อันดับของรางวัล**\n"
            f"1. {e_book} **สมุด 3x3** (1.5%)\n"
            f"2. {e_nether} **เนเธอร์สตาร์** (1.5%)\n"
            f"3. {e_netherite} **เนเธอร์ไรท์** (3.0%)\n"
            f"4. {e_reroll} **หมุนได้อีกรอบ** (3.0%)\n"
            f"5. {e_charm} **เครื่องราง** (3.0%)\n"
            f"6. {e_money} **เงินสตาร์** (8.0%)\n"
            f"7. {e_elytra} **ปีก Elytra** (14.0%)\n"
            f"8. {e_diamond} **เพชร** (15.0%)\n"
            f"9. {e_level} **Level 10** (16.0%)\n"
            f"10. {e_salt} **เกลือ** (35.0%)"
        ),
        color=0x9B59B6,
    )
    await ch.send(embed=emb, view=RpGachaView())
    await interaction.followup.send(f"✅ ส่งแผงสุ่ม RP ไปที่ {ch.mention} แล้วครับ", ephemeral=True)


@bot.tree.command(name="setup_voice", description="ส่งแผงเลือกโหมดสร้าง Voice Channel")
async def setup_voice(interaction: discord.Interaction):
    panel_ch = interaction.client.get_channel(VOICE_PANEL_CHANNEL_ID) or interaction.channel
    if not isinstance(panel_ch, discord.abc.Messageable):
        await interaction.response.send_message("❌ ไม่พบห้องสำหรับส่งแผงครับ", delete_after=ROOM_NOTICE_DELETE_SECONDS)
        return

    embed = discord.Embed(
        title="🎙️ สร้างห้องพูดคุย (Voice Channel)",
        description=(
            "เลือกโหมดการสร้างห้องจากเมนูด้านล่าง:\n"
            "• **1. อยู่คนเดียว** — เข้าได้เฉพาะคุณ\n"
            "• **2. กำหนดเพื่อนเข้าได้** — เลือกเพื่อนให้เข้าได้\n"
            "• **3. ล็อกเป็นส่วนตัว** — ล็อกไว้ก่อน\n"
            "• **4. เปิดให้คนเข้าทั้งดิส** — เข้าได้ทุกคน\n\n"
            f"📌 สร้างได้สูงสุด **{MAX_VOICE_ROOMS_PER_USER} ห้อง/บัญชี** และถ้าไม่มีคนอยู่ครบ **1 ชม.** ระบบจะลบห้องให้อัตโนมัติ"
        ),
        color=0x5865F2,
    )
    await panel_ch.send(embed=embed, view=VoiceRoomPanelView())
    await interaction.response.send_message(
        f"✅ ส่งแผงสร้างห้องเสียงไปที่ {panel_ch.mention} แล้วครับ",
        delete_after=ROOM_NOTICE_DELETE_SECONDS,
    )


@bot.tree.command(name="setup_intro", description="ส่งปุ่มแนะนำตัวผู้เล่น (ปักล่างสุดของห้องตลอดเวลา)")
async def setup_intro(interaction: discord.Interaction):
    intro_ch = interaction.client.get_channel(INTRO_CHANNEL_ID) or interaction.channel
    if not isinstance(intro_ch, discord.abc.Messageable):
        await interaction.response.send_message("❌ ไม่พบห้องแนะนำตัวครับ", delete_after=10)
        return

    await refresh_sticky_intro_button(interaction.client, intro_ch)
    await interaction.response.send_message(
        f"✅ ส่งปุ่มแนะนำตัวไปที่ {intro_ch.mention} เรียบร้อยแล้วครับ",
        delete_after=10,
    )


if not TOKEN:
    raise RuntimeError("Missing TOKEN environment variable.")

bot.run(TOKEN)

    ".exe", ".bat", ".cmd", ".scr", ".vbs", ".js",
    ".jar", ".apk", ".msi", ".ps1", ".com", ".pif",
)

URL_REGEX = re.compile(r"(https?://[^\s<>]+|discord\.gg/[^\s<>]+|discord\.com/invite/[^\s<>]+)", re.IGNORECASE)

RANK_ROLE_IDS: dict[str, int] = {
    "rank_vip": 1571834290063278191,
    "rank_master": 1578285784786804836,
    "rank_elite": 1578286100827349052,
    "rank_legend": 1578286307724107957,
    "rank_starlord": 1578286400560701471,
}

STAFF_ROLE_ID = 1571831874559418428
NO_VOTE_ROLE_IDS: frozenset[int] = frozenset({
    1571831158566817822,
    1571831874559418428,
    1571833501873995817,
})
REVIEW_DATA_FILE = Path("review_data.json")

STAR_FULL = "🌟"
STAR_EMPTY = "・"
BUTTON_EMOJI = "🌟"

COLORS: tuple[int, ...] = (
    0xF8BBD0,
    0xCE93D8,
    0x90CAF9,
    0x80DEEA,
    0xA5D6A7,
    0xFFF59D,
    0xFFCC80,
    0xFFAB91,
)

MODAL_LABEL = "พวกเราอยากบอกทีมงานว่า"
CARD_LABEL = "รีวิวคินค่าวา"
HIDE_AFTER_CARD = 45
HIDE_AFTER_LIST = 120

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger("starblock_bot")

_background_tasks: set[asyncio.Task[Any]] = set()

MIN_TOPUP = 100
MAX_REJECT_PER_TIER = 3
SILENT_RESET_SECONDS = 3 * 24 * 3600
TIER_1_COOLDOWN = 10 * 60
TIER_2_COOLDOWN = 24 * 3600

RP_COST_1 = 10
RP_COST_5 = 50
MAX_FREE_REROLLS_PER_SPIN = 3
ANIMATION_SLEEP_SECONDS = 10.5
RESULT_AUTO_DELETE_SECONDS = 10.0
PITY_TARGET = 200
PITY_REWARD_NAME = "สมุด 3x3 เวล 3"
PITY_REWARD_EMOJI = "book"

QR_IMAGE_URL = "https://cdn.discordapp.com/attachments/1572584362392682548/1577998291923243069/20261203_174001.jpg?ex=6b1298ee&is=6b11476e&hm=49e031a93f234dd0eccfd74edc7e77c695a94afc8ae3cdd2e8893bf5c4795fee&"
BANNER_URL = "https://cdn.discordapp.com/attachments/1571921168779321384/1578526978183536640/lv_0_20261205044214.gif?ex=6b14854f&is=6b1333cf&hm=e88a1c3d647ee63f2aa0786874841c6b967a0ed328d26cedf3aac14eafb1f987&"
SHOP_BANNER_URL = ""
SHOP_NAME = "STARBLOCK SHOP"

ROLL_1_GIF_URL = "https://cdn.discordapp.com/attachments/1572584362392682548/1578447657284927550/lv_0_20261204232456.gif?ex=6b143b6f&is=6b12e9ef&hm=07ba47ff27f922e29876b9a444e08f4c028306c5aae91bc1728db0f5c30451aa&"
ROLL_2_GIF_URL = "https://cdn.discordapp.com/attachments/1572584362392682548/1578772560961863731/lv_0_20261205194402.gif?ex=6b156a06&is=6b141886&hm=c2ba050754c45bd1c4ba23c561b27ca04e65566ecb800addebdc5c3847dc32b7&"
ROLL_3_GIF_URL = "https://cdn.discordapp.com/attachments/1572584362392682548/1578772561448407202/lv_0_20261205194131.gif?ex=6b156a06&is=6b141886&hm=72e9c0fa05e3a2c952f126e8c109484cf79dafaecdb61707bb721063556ad64f&"
ROLL_4_GIF_URL = "https://cdn.discordapp.com/attachments/1572584362392682548/1578772560164954222/lv_0_20261205194812.gif?ex=6b156a06&is=6b141886&hm=97834ad586c89625c935231688d4db6bacfb17c365eca20991ef2c60c69d60c2&"
ROLL_5_GIF_URL = "https://cdn.discordapp.com/attachments/1572584362392682548/1578448744188485764/lv_0_20261204232910.gif?ex=6b143c72&is=6b12eaf2&hm=ac3fd69a58868efde92eb494399c139b6a1f7b4aaa946b9f4d5e70ebb172f16d&"

RANK_PERKS = {
    "rank_vip": {
        "title": "⭐ ยศ VIP (80 บาท)",
        "color": 0xF1C40F,
        "perks": (
            "• ตั้งจุดบ้าน (/home) ได้สูงสุด 3 จุด\n"
            "• เพิ่มจำนวนช่องลงขายของในตลาดกลาง (/ah) ได้ 5 ช่อง พร้อมกัน\n"
            "• กลับจุดตายได้\n"
            "• วางโพรเทคได้สูงสุด 5 ชิ้น\n"
            "• เปิดช่องเก็บของส่วนตัวได้ 5 ช่อง"
        ),
    },
    "rank_master": {
        "title": "⚔️ ยศ MASTER (120 บาท)",
        "color": 0xE67E22,
        "perks": (
            "• ตั้งจุดบ้าน (/home) ได้สูงสุด 6 จุด\n"
            "• เพิ่มจำนวนช่องลงขายของในตลาดกลาง (/ah) ได้ 10 ช่อง พร้อมกัน\n"
            "• กลับจุดตายได้\n"
            "• วางโพรเทคได้สูงสุด 7 ชิ้น\n"
            "• เปิดช่องเก็บของส่วนตัวได้ 10 ช่อง\n"
            "• เปิดกล่องเก็บของพกพา (/ec), เปิดโต๊ะคราฟต์ และซ่อมของในมือได้"
        ),
    },
    "rank_farmer": {
        "title": "🌾 ยศ FARMER (200 บาท)",
        "color": 0x2ECC71,
        "perks": (
            "• ตั้งจุดบ้าน (/home) ได้สูงสุด 9 จุด\n"
            "• เพิ่มจำนวนช่องลงขายของในตลาดกลาง (/ah) ได้ 15 ช่อง พร้อมกัน\n"
            "• กลับจุดตายได้\n"
            "• วางโพรเทคได้สูงสุด 9 ชิ้น\n"
            "• เปิดช่องเก็บของส่วนตัวได้ 15 ช่อง\n"
            "• เปิดกล่องเก็บของพกพา (/ec), เปิดโต๊ะคราฟต์, เปิดหีบเอนเดอร์, เปิดทั่งซ่อมของ และซ่อมของในมือได้\n"
            "• เปลี่ยนชื่อเล่นของตัวเองในเกมได้ (/nick)"
        ),
    },
    "rank_elite": {
        "title": "💠 ยศ ELITE (350 บาท)",
        "color": 0x3498DB,
        "perks": (
            "• ตั้งจุดบ้าน (/home) ได้สูงสุด 12 จุด\n"
            "• เพิ่มจำนวนช่องลงขายของในตลาดกลาง (/ah) ได้ 20 ช่อง พร้อมกัน\n"
            "• กลับจุดตายได้\n"
            "• วางโพรเทคได้สูงสุด 11 ชิ้น\n"
            "• เปิดช่องเก็บของส่วนตัวได้ 25 ช่อง\n"
            "• เปิดกล่องเก็บของพกพา (/ec), เปิดโต๊ะคราฟต์, เปิดหีบเอนเดอร์ และเปิดทั่งได้\n"
            "• ซ่อมแซมอุปกรณ์ได้ทั้งตัว (/fix)\n"
            "• เปิดโต๊ะเวทมนตร์พกพาได้\n"
            "• เปลี่ยนชื่อเล่นของตัวเองในเกมได้ (/nick)"
        ),
    },
    "rank_legend": {
        "title": "👑 ยศ LEGEND (450 บาท)",
        "color": 0x9B59B6,
        "perks": (
            "• ตั้งจุดบ้าน (/home) ได้สูงสุด 15 จุด\n"
            "• เพิ่มจำนวนช่องลงขายของในตลาดกลาง (/ah) ได้ 30 ช่อง พร้อมกัน\n"
            "• กลับจุดตายได้\n"
            "• วางโพรเทคได้สูงสุด 13 ชิ้น\n"
            "• เปิดช่องเก็บของส่วนตัวได้ 35 ช่อง\n"
            "• เปิดกล่องเก็บของพกพา (/ec), โต๊ะคราฟต์, หีบเอนเดอร์, ทั่ง และโต๊ะเวทมนตร์ได้\n"
            "• ซ่อมแซมอุปกรณ์ได้ทั้งตัว (/fix)\n"
            "• เปลี่ยนชื่อเล่นของตัวเองในเกมได้ (/nick)\n"
            "• เสกหัวคนอื่นได้\n"
            "• ตัวเรืองแสงได้ (จำกัดสี)"
        ),
    },
    "rank_starlord": {
        "title": "🌟 ยศ STARLORD (550 บาท)",
        "color": 0xE91E63,
        "perks": (
            "• ตั้งจุดบ้าน (/home) ได้สูงสุด 16 จุด\n"
            "• เพิ่มจำนวนช่องลงขายของในตลาดกลาง (/ah) ได้ถึง 50 ช่อง\n"
            "• กลับจุดตายได้\n"
            "• วางโพรเทคได้สูงสุด 15 ชิ้น\n"
            "• เปิดช่องเก็บของส่วนตัวได้ 50 ช่อง\n"
            "• เปิดกล่องเก็บของพกพา (/ec), โต๊ะคราฟต์, หีบเอนเดอร์, ทั่ง และโต๊ะเวทมนตร์ได้\n"
            "• ซ่อมแซมอุปกรณ์ได้ทั้งตัวแบบไม่มีคูลดาวน์ (/fix)\n"
            "• เปลี่ยนชื่อเล่นของตัวเองในเกมได้ (/nick)\n"
            "• เสกหัวคนอื่นได้\n"
            "• ตัวเรืองแสงได้ ไม่จำกัดสี\n"
            "• ขายของในตลาดเกมได้ ราคาดีขึ้น 10%\n"
            "• ปรับเวลากลางวัน / กลางคืนส่วนตัวได้\n"
            "• มีระบบจัดระเบียบไอเทมในตัว"
        ),
    },
}

SHOP_ITEMS = [
    {"id": "prot_30", "emoji_name": "3030", "fallback_emoji": "🪨", "name": "หินโพรเทคขนาด (บิน) 30x30", "price": 50, "desc": "หินโพรเทคขนาด 30x30 (บินได้)"},
    {"id": "prot_64", "emoji_name": "6464", "fallback_emoji": "🪨", "name": "หินโพรเทคขนาด (บิน) 64x64", "price": 90, "desc": "หินโพรเทคขนาด 64x64 (บินได้)"},
    {"id": "prot_128", "emoji_name": "128128", "fallback_emoji": "🪨", "name": "หินโพรเทคขนาด (บิน) 128x128", "price": 150, "desc": "หินโพรเทคขนาด 128x128 (บินได้)"},
    {"id": "prot_256", "emoji_name": "256256", "fallback_emoji": "🪨", "name": "หินโพรเทคขนาด (บิน) 256x256", "price": 400, "desc": "หินโพรเทคขนาด 256x256 (บินได้)"},
    {"id": "book_3x3", "emoji_name": "book", "fallback_emoji": "📖", "name": "สมุด 3x3", "price": 230, "desc": "ใช้ได้ทั้งที่ขุด จอบ ที่ขุดดิน"},
    {"id": "rank_vip", "emoji_name": None, "fallback_emoji": "⭐", "name": "ยศ VIP", "price": 80, "desc": "รับยศ VIP ในดิสและในเกม"},
    {"id": "rank_master", "emoji_name": None, "fallback_emoji": "⚔️", "name": "ยศ MASTER", "price": 120, "desc": "รับยศ MASTER ในดิสและในเกม"},
    {"id": "rank_farmer", "emoji_name": None, "fallback_emoji": "🌾", "name": "ยศ FARMER", "price": 200, "desc": "กดเมนู 'ดูความสามารถยศ' เพื่ออ่านสิทธิ์ทั้งหมด"},
    {"id": "rank_elite", "emoji_name": None, "fallback_emoji": "💠", "name": "ยศ ELITE", "price": 350, "desc": "รับยศ ELITE ในดิสและในเกม"},
    {"id": "rank_legend", "emoji_name": None, "fallback_emoji": "👑", "name": "ยศ LEGEND", "price": 450, "desc": "รับยศ LEGEND ในดิสและในเกม"},
    {"id": "rank_starlord", "emoji_name": None, "fallback_emoji": "🌟", "name": "ยศ STARLORD", "price": 550, "desc": "รับยศ STARLORD ในดิสและในเกม"},
]

RP_REWARDS = [
    {"name": "เกลือ", "emoji_name": "Sugar", "fallback_emoji": "🧂", "weight": 35.0, "claimable": False, "is_reroll": False, "is_salt": True},
    {"name": "Level 10", "emoji_name": "level", "fallback_emoji": "🧪", "weight": 16.0, "claimable": True, "is_reroll": False, "is_salt": False},
    {"name": "เพชร", "emoji_name": "Diamond", "fallback_emoji": "💎", "weight": 15.0, "claimable": True, "is_reroll": False, "is_salt": False},
    {"name": "ปีก Elytra", "emoji_name": "Elytra", "fallback_emoji": "🪽", "weight": 14.0, "claimable": True, "is_reroll": False, "is_salt": False},
    {"name": "เงินสตาร์", "emoji_name": "StarkMoney", "fallback_emoji": "🪙", "weight": 8.0, "claimable": True, "is_reroll": False, "is_salt": False},
    {"name": "เครื่องราง", "emoji_name": "Totem", "fallback_emoji": "🧿", "weight": 3.0, "claimable": True, "is_reroll": False, "is_salt": False},
    {"name": "หมุนได้อีกรอบ", "emoji_name": "conceagain", "fallback_emoji": "🔄", "weight": 3.0, "claimable": False, "is_reroll": True, "is_salt": False},
    {"name": "เนเธอร์ไรท์", "emoji_name": "Netherite", "fallback_emoji": "🧱", "weight": 3.0, "claimable": True, "is_reroll": False, "is_salt": False},
    {"name": "เนเธอร์สตาร์", "emoji_name": "Netherstar", "fallback_emoji": "🌟", "weight": 1.5, "claimable": True, "is_reroll": False, "is_salt": False},
    {"name": "สมุด 3x3", "emoji_name": "book", "fallback_emoji": "📖", "weight": 1.5, "claimable": True, "is_reroll": False, "is_salt": False},
]

MODE_LABELS = {
    "solo": "อยู่คนเดียว",
    "friends": "กำหนดเพื่อนเข้าได้",
    "locked": "ล็อกเป็นส่วนตัว",
    "public": "เปิดให้คนเข้าทั้งดิส",
}

# ==========================================
# Shared State & Locks
# ==========================================
managed_voice_rooms: dict[int, dict[str, Any]] = {}
pending_voice_setup: dict[int, dict[str, Any]] = {}
voice_lock = asyncio.Lock()

pending_intro_data: dict[int, dict[str, Any]] = {}
sticky_intro_message_id: int | None = None
sticky_intro_lock = asyncio.Lock()

user_msg_times: dict[tuple[int, int], deque[float]] = defaultdict(deque)
user_recent_msg_ids: dict[tuple[int, int], deque[tuple[int, float]]] = defaultdict(deque)
user_last_msg: dict[tuple[int, int], tuple[str, int, float]] = {}
user_spam_strikes: dict[tuple[int, int], int] = defaultdict(int)

user_locks: dict[int, asyncio.Lock] = {}
active_tickets: dict[int, dict] = {}


def is_admin(member: discord.abc.User) -> bool:
    if not isinstance(member, discord.Member):
        return False
    return member.guild_permissions.administrator or member.get_role(ADMIN_ROLE_ID) is not None


def count_user_voice_rooms(user_id: int) -> int:
    return sum(1 for info in managed_voice_rooms.values() if info["owner_id"] == user_id)


def count_human_members(channel: discord.VoiceChannel) -> int:
    return sum(1 for m in channel.members if not m.bot)


async def send_channel_log(client: discord.Client, channel_id: int, text: str) -> None:
    if not channel_id:
        return
    ch = client.get_channel(channel_id)
    if ch is None:
        try:
            ch = await client.fetch_channel(channel_id)
        except discord.HTTPException:
            return
    if isinstance(ch, discord.abc.Messageable):
        try:
            await ch.send(text)
        except discord.HTTPException:
            pass


async def log_command_usage(interaction: discord.Interaction) -> None:
    if not COMMAND_LOG_CHANNEL_ID or interaction.command is None:
        return

    cmd_name = interaction.command.qualified_name
    ch_mention = interaction.channel.mention if isinstance(interaction.channel, discord.abc.GuildChannel) else "DM"
    guild_name = interaction.guild.name if interaction.guild else "DM"

    options_parts: list[str] = []
    raw_opts = (interaction.data or {}).get("options") if isinstance(interaction.data, dict) else None
    if isinstance(raw_opts, list):
        for opt in raw_opts:
            if isinstance(opt, dict) and "name" in opt and "value" in opt:
                options_parts.append(f"{opt['name']}={opt['value']}")
    opts_str = f" ({', '.join(options_parts)})" if options_parts else ""

    embed = discord.Embed(
        title="Command Execution Log",
        color=0x5865F2,
        timestamp=discord.utils.utcnow(),
    )
    embed.add_field(name="User", value=f"{interaction.user.mention} (`{interaction.user.id}`)", inline=True)
    embed.add_field(name="Command", value=f"`/{cmd_name}{opts_str}`", inline=True)
    embed.add_field(name="Channel", value=f"{ch_mention} • `{guild_name}`", inline=False)

    ch = interaction.client.get_channel(COMMAND_LOG_CHANNEL_ID)
    if ch is None:
        try:
            ch = await interaction.client.fetch_channel(COMMAND_LOG_CHANNEL_ID)
        except discord.HTTPException:
            ch = None
    if isinstance(ch, discord.abc.Messageable):
        try:
            await ch.send(embed=embed)
        except discord.HTTPException:
            pass


# ==========================================
# Intro Sticky Panel, Modal, Select & Role Assignment
# ==========================================
async def _cleanup_old_intro_options_msg(user_id: int) -> None:
    data = pending_intro_data.get(user_id)
    if not isinstance(data, dict):
        return
    old_msg = data.get("picker_message")
    data["picker_message"] = None
    if old_msg is not None and hasattr(old_msg, "delete"):
        try:
            await old_msg.delete()
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            pass


async def refresh_sticky_intro_button(
    client: discord.Client,
    channel: discord.abc.Messageable | None = None,
    delete_current_msg: discord.Message | None = None,
) -> None:
    global sticky_intro_message_id

    target_ch = channel
    if target_ch is None and INTRO_CHANNEL_ID:
        ch_obj = client.get_channel(INTRO_CHANNEL_ID)
        if ch_obj is None:
            try:
                ch_obj = await client.fetch_channel(INTRO_CHANNEL_ID)
            except discord.HTTPException:
                ch_obj = None
        if isinstance(ch_obj, discord.abc.Messageable):
            target_ch = ch_obj

    if target_ch is None:
        return

    async with sticky_intro_lock:
        if delete_current_msg is not None:
            try:
                await delete_current_msg.delete()
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass

        if sticky_intro_message_id is not None:
            try:
                old_msg = await target_ch.fetch_message(sticky_intro_message_id)
                await old_msg.delete()
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                pass
            sticky_intro_message_id = None

        if client.user and hasattr(target_ch, "history"):
            try:
                async for msg in target_ch.history(limit=20):
                    if msg.author.id == client.user.id and msg.components:
                        has_intro_btn = any(
                            getattr(comp, "custom_id", None) == "intro_panel:open_modal"
                            for row in msg.components
                            for comp in getattr(row, "children", [])
                        )
                        if has_intro_btn:
                            try:
                                await msg.delete()
                            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                                pass
            except (discord.Forbidden, discord.HTTPException):
                pass

        embed = discord.Embed(
            title="🪪 แนะนำตัวผู้เล่น — 『 Starblocktown 』",
            description=(
                "กดปุ่มด้านล่างเพื่อกรอกแบบฟอร์มแนะนำตัว\n"
                "• **1. ชื่อเล่น** • **2. ชื่อในเกม** • **3. สไตล์การเล่น**\n"
                "• **วัน/ช่วงเวลาออน** • **เพศ (รับยศอัตโนมัติ)** • **สิ่งที่อยากบอกเพื่อนๆ**"
            ),
            color=0x5865F2,
        )
        try:
            new_msg = await target_ch.send(embed=embed, view=IntroStickyView())
            sticky_intro_message_id = new_msg.id
        except discord.HTTPException:
            pass


class IntroFormModal(discord.ui.Modal, title="🪪 แบบฟอร์มแนะนำตัวผู้เล่น"):
    nickname = discord.ui.TextInput(
        label="1. ชื่อเล่น",
        placeholder="เช่น บอส",
        required=True,
        max_length=60,
    )
    ign = discord.ui.TextInput(
        label="2. ชื่อในเกม",
        placeholder="เช่น Steve_TH",
        required=True,
        max_length=60,
    )
    playstyle = discord.ui.TextInput(
        label="3. สไตล์การเล่น",
        placeholder="เช่น ฟาร์ม / สร้างบ้าน / ล่าบอส / สายชิล",
        required=True,
        max_length=80,
    )
    bio = discord.ui.TextInput(
        label="สิ่งที่อยากบอกเพื่อนๆ",
        placeholder="เช่น หาตี้ฟาร์ม หาเพื่อนคุยเล่น ทักได้ครับ!",
        style=discord.TextStyle.paragraph,
        required=True,
        max_length=250,
    )

    def __init__(self, source_message: discord.Message | None = None):
        super().__init__()
        self.source_message = source_message

    async def on_submit(self, interaction: discord.Interaction):
        await _cleanup_old_intro_options_msg(interaction.user.id)

        pending_intro_data[interaction.user.id] = {
            "nickname": self.nickname.value.strip(),
            "ign": self.ign.value.strip(),
            "playstyle": self.playstyle.value.strip(),
            "bio": self.bio.value.strip(),
            "day_group": "everyday",
            "time_slot": "18_24",
            "gender": "male",
            "picker_message": None,
        }
        try:
            await interaction.response.send_message(
                "✨ เลื่อนเลือก **วัน** และ **ช่วงเวลาออน** แล้วกดปุ่ม **เพศ** เพื่อส่งการ์ดแนะนำตัวได้เลยครับ:",
                view=IntroOptionsAndGenderView(interaction.user.id),
                ephemeral=True,
            )
            try:
                picker_msg = await interaction.original_response()
                if interaction.user.id in pending_intro_data:
                    pending_intro_data[interaction.user.id]["picker_message"] = picker_msg
            except discord.HTTPException:
                pass
        except discord.NotFound:
            pass

        if isinstance(interaction.channel, discord.abc.Messageable):
            await refresh_sticky_intro_button(
                interaction.client,
                interaction.channel,
                delete_current_msg=self.source_message,
            )


class IntroDaySelect(discord.ui.Select):
    def __init__(self, owner_id: int):
        options = [
            discord.SelectOption(label="วัน: ทุกวัน", value="everyday", emoji="📅", default=True),
            discord.SelectOption(label="วัน: จันทร์ - ศุกร์", value="weekdays", emoji="🗓️"),
            discord.SelectOption(label="วัน: เสาร์ - อาทิตย์", value="weekends", emoji="🎉"),
        ]
        super().__init__(
            placeholder="📅 เลื่อนเลือกวันที่ออนบ่อย...",
            min_values=1,
            max_values=1,
            options=options,
            row=0,
        )
        self.owner_id = owner_id

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner_id:
            try:
                await interaction.response.send_message("❌ เมนูนี้ไม่ใช่ของคุณครับ", ephemeral=True)
            except discord.NotFound:
                pass
            return
        data = pending_intro_data.setdefault(self.owner_id, {})
        data["day_group"] = self.values[0]
        try:
            await interaction.response.defer()
        except discord.NotFound:
            pass


class IntroTimeSelect(discord.ui.Select):
    def __init__(self, owner_id: int):
        options = [
            discord.SelectOption(label="00:00 - 06:00", value="00_06", emoji="🌙"),
            discord.SelectOption(label="06:00 - 12:00", value="06_12", emoji="🌅"),
            discord.SelectOption(label="12:00 - 18:00", value="12_18", emoji="☀️"),
            discord.SelectOption(label="18:00 - 24:00", value="18_24", emoji="🌆", default=True),
            discord.SelectOption(label="ออนเรื่อยๆ ทั้งวัน", value="all_day", emoji="⏰"),
        ]
        super().__init__(
            placeholder="⏰ เลื่อนเลือกช่วงเวลาออน (00:00 - 24:00)...",
            min_values=1,
            max_values=1,
            options=options,
            row=1,
        )
        self.owner_id = owner_id

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner_id:
            try:
                await interaction.response.send_message("❌ เมนูนี้ไม่ใช่ของคุณครับ", ephemeral=True)
            except discord.NotFound:
                pass
            return
        data = pending_intro_data.setdefault(self.owner_id, {})
        data["time_slot"] = self.values[0]
        try:
            await interaction.response.defer()
        except discord.NotFound:
            pass


class IntroOptionsAndGenderView(discord.ui.View):
    def __init__(self, owner_id: int):
        super().__init__(timeout=180)
        self.owner_id = owner_id
        self.add_item(IntroDaySelect(owner_id))
        self.add_item(IntroTimeSelect(owner_id))

    async def _finalize_intro(self, interaction: discord.Interaction, gender_key: str) -> None:
        if interaction.user.id != self.owner_id:
            try:
                await interaction.response.send_message("❌ ปุ่มนี้ไม่ใช่ของคุณครับ", ephemeral=True)
            except discord.NotFound:
                pass
            return

        try:
            await interaction.response.defer(ephemeral=True)
        except discord.NotFound:
            return

        data = pending_intro_data.pop(self.owner_id, None)
        if not data:
            try:
                await interaction.followup.send("❌ ข้อมูลแบบฟอร์มหมดอายุ กรุณากดกรอกใหม่อีกครั้งครับ", ephemeral=True)
            except discord.NotFound:
                pass
            return

        cfg = GENDER_CONFIG[gender_key]
        day_text = DAY_GROUP_LABELS.get(data.get("day_group", "everyday"), "ทุกวัน")
        time_text = TIME_SLOT_LABELS.get(data.get("time_slot", "18_24"), "18:00 - 24:00")
        schedule_line = f"{day_text} • {time_text}"

        guild = interaction.guild
        role_mention = f"{cfg['emoji']} {cfg['label']}"

        if guild is not None and isinstance(interaction.user, discord.Member):
            all_gender_role_ids = {
                GENDER_ROLE_MALE_ID,
                GENDER_ROLE_FEMALE_ID,
                GENDER_ROLE_LGBTQ_ID,
            }
            roles_to_remove = [
                r for r in interaction.user.roles
                if r.id in all_gender_role_ids and r.id != cfg["role_id"]
            ]
            target_role = guild.get_role(cfg["role_id"])
            try:
                if roles_to_remove:
                    await interaction.user.remove_roles(*roles_to_remove, reason="Update intro gender role")
                if target_role is not None and target_role not in interaction.user.roles:
                    await interaction.user.add_roles(target_role, reason="Assign intro gender role")
                if target_role is not None:
                    role_mention = f"{cfg['emoji']} {target_role.mention}"
            except discord.Forbidden:
                role_mention = f"{cfg['emoji']} {cfg['label']} *(ยศบอทอยู่ต่ำกว่ายศเพศ)*"
            except discord.HTTPException:
                pass

        intro_ch = interaction.client.get_channel(INTRO_CHANNEL_ID) if INTRO_CHANNEL_ID else interaction.channel
        if not isinstance(intro_ch, discord.abc.Messageable):
            try:
                await interaction.followup.send("❌ ไม่พบห้องแนะนำตัวครับ", ephemeral=True)
            except discord.NotFound:
                pass
            return

        embed = discord.Embed(
            title=f"🪪 {data['nickname']} ({data['ign']})",
            description=(
                f"**1. ชื่อเล่น:** {data['nickname']} | **2. ชื่อในเกม:** {data['ign']} | **เพศ:** {role_mention}\n"
                f"**3. สไตล์การเล่น:** {data['playstyle']}\n"
                f"**เวลาที่ออนบ่อย:** {schedule_line}\n"
                f"**สิ่งที่อยากบอกเพื่อนๆ:** {data['bio']}"
            ),
            color=cfg["color"],
            timestamp=discord.utils.utcnow(),
        )
        embed.set_author(
            name=f"{interaction.user.display_name} (@{interaction.user.name})",
            icon_url=interaction.user.display_avatar.url,
        )
        embed.set_thumbnail(url=interaction.user.display_avatar.url)
        embed.set_footer(text=f"Starblocktown • {interaction.user.display_name}")

        await intro_ch.send(embed=embed)
        await refresh_sticky_intro_button(interaction.client, intro_ch)

        try:
            await interaction.delete_original_response()
        except discord.HTTPException:
            pass

    @discord.ui.button(label="ชาย", style=discord.ButtonStyle.primary, emoji="👨", row=2)
    async def pick_male(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._finalize_intro(interaction, "male")

    @discord.ui.button(label="หญิง", style=discord.ButtonStyle.danger, emoji="👩", row=2)
    async def pick_female(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._finalize_intro(interaction, "female")

    @discord.ui.button(label="เพศที่ 3", style=discord.ButtonStyle.secondary, emoji="🌈", row=2)
    async def pick_lgbtq(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._finalize_intro(interaction, "lgbtq")


class IntroStickyView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(
        label="กดกรอกแนะนำตัว",
        style=discord.ButtonStyle.success,
        emoji="🪪",
        custom_id="intro_panel:open_modal",
    )
    async def open_intro_modal(self, interaction: discord.Interaction, button: discord.ui.Button):
        try:
            await interaction.response.send_modal(IntroFormModal(source_message=interaction.message))
        except discord.NotFound:
            pass


# ==========================================
# Voice Channel System
# ==========================================
def build_voice_overwrites(
    guild: discord.Guild,
    owner: discord.Member,
    mode: str,
    friend_ids: list[int] | None = None,
) -> dict[discord.abc.Snowflake, discord.PermissionOverwrite]:
    friend_set = set(friend_ids or [])

    if mode == "public":
        default_perm = discord.PermissionOverwrite(view_channel=True, connect=True, speak=True)
    else:
        default_perm = discord.PermissionOverwrite(view_channel=True, connect=False, speak=True)

    overwrites: dict[discord.abc.Snowflake, discord.PermissionOverwrite] = {
        guild.default_role: default_perm,
        owner: discord.PermissionOverwrite(
            view_channel=True,
            connect=True,
            speak=True,
            manage_channels=True,
            move_members=True,
        ),
    }

    if guild.me:
        overwrites[guild.me] = discord.PermissionOverwrite(
            view_channel=True,
            connect=True,
            speak=True,
            manage_channels=True,
            move_members=True,
        )

    if mode == "friends":
        for fid in friend_set:
            if fid == owner.id:
                continue
            member = guild.get_member(fid)
            target = member if member is not None else discord.Object(id=fid)
            overwrites[target] = discord.PermissionOverwrite(
                view_channel=True,
                connect=True,
                speak=True,
            )

    return overwrites


async def sync_managed_voice_rooms(client: discord.Client, now: float | None = None) -> None:
    current_time = time.time() if now is None else now
    async with voice_lock:
        for guild in client.guilds:
            for vc in guild.voice_channels:
                if vc.id in PROTECTED_VOICE_CHANNEL_IDS:
                    managed_voice_rooms.pop(vc.id, None)
                    continue
                if VOICE_CATEGORY_ID and vc.category_id != VOICE_CATEGORY_ID:
                    continue

                is_empty = count_human_members(vc) == 0
                existing = managed_voice_rooms.get(vc.id)
                if existing is None:
                    managed_voice_rooms[vc.id] = {
                        "owner_id": 0,
                        "mode": "scanned",
                        "empty_since": current_time if is_empty else None,
                        "created_at": current_time,
                    }
                else:
                    if is_empty:
                        if existing.get("empty_since") is None:
                            existing["empty_since"] = current_time
                    else:
                        existing["empty_since"] = None


async def create_voice_room_for_user(
    interaction: discord.Interaction,
    room_name: str,
    mode: str,
    friend_ids: list[int] | None = None,
) -> tuple[bool, str]:
    guild = interaction.guild
    if guild is None or not isinstance(interaction.user, discord.Member):
        return False, "❌ ใช้งานได้เฉพาะในเซิร์ฟเวอร์ครับ"

    async with voice_lock:
        if count_user_voice_rooms(interaction.user.id) >= MAX_VOICE_ROOMS_PER_USER:
            return False, f"❌ คุณสร้างห้องเสียงได้สูงสุด **{MAX_VOICE_ROOMS_PER_USER} ห้อง** ต่อ 1 บัญชีครับ"

        clean_title = (room_name.strip() or f"ห้องของ {interaction.user.display_name}")[:90]

        category: discord.CategoryChannel | None = None
        if VOICE_CATEGORY_ID:
            cat_obj = guild.get_channel(VOICE_CATEGORY_ID)
            if isinstance(cat_obj, discord.CategoryChannel):
                category = cat_obj

        overwrites = build_voice_overwrites(guild, interaction.user, mode, friend_ids)
        try:
            vc = await guild.create_voice_channel(
                name=clean_title,
                category=category,
                overwrites=overwrites,
                reason=f"Custom voice room by {interaction.user} ({mode})",
            )
        except discord.Forbidden:
            return False, "❌ บอทไม่มีสิทธิ์สร้าง Voice Channel ครับ"
        except discord.HTTPException as e:
            return False, f"❌ สร้างห้องเสียงไม่สำเร็จ: {e}"

        now = time.time()
        managed_voice_rooms[vc.id] = {
            "owner_id": interaction.user.id,
            "mode": mode,
            "empty_since": now,
            "created_at": now,
        }

    mode_text = MODE_LABELS.get(mode, mode)
    await send_channel_log(
        interaction.client,
        VOICE_LOG_CHANNEL_ID,
        f"Voice room created: {vc.mention} (`{vc.name}`) by {interaction.user.mention} | mode={mode}",
    )

    if isinstance(interaction.channel, discord.abc.Messageable):
        try:
            await interaction.channel.send(
                f"✅ {interaction.user.mention} สร้างห้องเสียง {vc.mention} โหมด **{mode_text}** แล้วครับ (ลบอัตโนมัติถ้าว่างครบ 1 ชม.)",
                delete_after=ROOM_NOTICE_DELETE_SECONDS,
            )
        except discord.HTTPException:
            pass

    return True, f"✅ สร้างห้องเสียง {vc.mention} โหมด **{mode_text}** เรียบร้อยแล้ว! (ลบอัตโนมัติถ้าว่างครบ 1 ชม.)"


class VoiceRoomNameModal(discord.ui.Modal):
    room_title = discord.ui.TextInput(
        label="ชื่อห้องเสียง",
        placeholder="เช่น ตี้ฟาร์ม / คุยเล่น / ห้องส่วนตัว",
        required=False,
        max_length=90,
    )

    def __init__(self, mode: str):
        super().__init__(title=f"สร้างห้องเสียง — {MODE_LABELS.get(mode, mode)}")
        self.mode = mode

    async def on_submit(self, interaction: discord.Interaction):
        if self.mode == "friends":
            pending_voice_setup[interaction.user.id] = {
                "title": (self.room_title.value or "").strip(),
                "mode": "friends",
                "friend_ids": [],
            }
            await interaction.response.send_message(
                f"👥 {interaction.user.mention} เลือกเพื่อนที่ต้องการให้เข้าห้องเสียงได้ด้านล่าง แล้วกด **ยืนยันสร้างห้อง** ครับ:",
                view=FriendSelectView(interaction.user.id),
                delete_after=ROOM_NOTICE_DELETE_SECONDS,
            )
            return

        _, msg = await create_voice_room_for_user(
            interaction=interaction,
            room_name=self.room_title.value or "",
            mode=self.mode,
        )
        await interaction.response.send_message(f"{interaction.user.mention} {msg}", delete_after=ROOM_NOTICE_DELETE_SECONDS)


class FriendUserSelect(discord.ui.UserSelect):
    def __init__(self, owner_id: int):
        super().__init__(
            placeholder="เลือกเพื่อนที่ให้เข้าห้องเสียงได้ (สูงสุด 20 คน)...",
            min_values=1,
            max_values=20,
        )
        self.owner_id = owner_id

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("❌ เมนูนี้ไม่ใช่ของคุณครับ", delete_after=ROOM_NOTICE_DELETE_SECONDS)
            return
        setup = pending_voice_setup.setdefault(
            self.owner_id,
            {"title": "", "mode": "friends", "friend_ids": []},
        )
        setup["friend_ids"] = [u.id for u in self.values]
        await interaction.response.send_message(
            f"✅ {interaction.user.mention} เลือกเพื่อนแล้ว **{len(setup['friend_ids'])} คน** — กดปุ่ม **ยืนยันสร้างห้อง** ได้เลยครับ",
            delete_after=ROOM_NOTICE_DELETE_SECONDS,
        )


class FriendSelectView(discord.ui.View):
    def __init__(self, owner_id: int):
        super().__init__(timeout=180)
        self.owner_id = owner_id
        self.add_item(FriendUserSelect(owner_id))

    @discord.ui.button(label="ยืนยันสร้างห้อง", style=discord.ButtonStyle.success, emoji="🎙️")
    async def confirm_create(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("❌ ปุ่มนี้ไม่ใช่ของคุณครับ", delete_after=ROOM_NOTICE_DELETE_SECONDS)
            return

        setup = pending_voice_setup.pop(
            self.owner_id,
            {"title": "", "mode": "friends", "friend_ids": []},
        )
        _, msg = await create_voice_room_for_user(
            interaction=interaction,
            room_name=setup.get("title", ""),
            mode="friends",
            friend_ids=setup.get("friend_ids", []),
        )
        await interaction.response.send_message(f"{interaction.user.mention} {msg}", delete_after=ROOM_NOTICE_DELETE_SECONDS)


class VoiceModeSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label="1. อยู่คนเดียว",
                description="สร้างห้องให้เข้าได้เฉพาะตัวคุณเอง",
                value="solo",
                emoji="🧍",
            ),
            discord.SelectOption(
                label="2. กำหนดเพื่อนเข้าได้",
                description="เลือกเพื่อนที่อนุญาตให้เข้าห้องเสียงได้",
                value="friends",
                emoji="👥",
            ),
            discord.SelectOption(
                label="3. ล็อกเป็นส่วนตัว",
                description="ล็อกห้องไว้ก่อน ยังไม่เปิดให้คนอื่นเข้า",
                value="locked",
                emoji="🔒",
            ),
            discord.SelectOption(
                label="4. เปิดให้คนเข้าทั้งดิส",
                description="ใครในเซิร์ฟเวอร์ก็เข้ามาในห้องเสียงได้",
                value="public",
                emoji="🌐",
            ),
        ]
        super().__init__(
            placeholder="🎙️ เลือกโหมดการสร้าง Voice Channel...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="voice_room:mode_select",
        )

    async def callback(self, interaction: discord.Interaction):
        if count_user_voice_rooms(interaction.user.id) >= MAX_VOICE_ROOMS_PER_USER:
            await interaction.response.send_message(
                f"❌ {interaction.user.mention} คุณมีห้องเสียงครบโควตาสูงสุด **{MAX_VOICE_ROOMS_PER_USER} ห้อง** แล้วครับ",
                delete_after=ROOM_NOTICE_DELETE_SECONDS,
            )
            return

        await interaction.response.send_modal(VoiceRoomNameModal(mode=self.values[0]))


class VoiceRoomPanelView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(VoiceModeSelect())


async def empty_voice_room_cleaner(client: discord.Client) -> None:
    await client.wait_until_ready()
    await sync_managed_voice_rooms(client)
    while not client.is_closed():
        try:
            now = time.time()
            await sync_managed_voice_rooms(client, now=now)
            to_delete: list[int] = []

            async with voice_lock:
                for channel_id, info in list(managed_voice_rooms.items()):
                    if channel_id in PROTECTED_VOICE_CHANNEL_IDS:
                        managed_voice_rooms.pop(channel_id, None)
                        continue

                    ch = client.get_channel(channel_id)
                    if ch is None:
                        try:
                            ch = await client.fetch_channel(channel_id)
                        except discord.NotFound:
                            managed_voice_rooms.pop(channel_id, None)
                            continue
                        except discord.HTTPException:
                            continue

                    if not isinstance(ch, discord.VoiceChannel):
                        managed_voice_rooms.pop(channel_id, None)
                        continue

                    if VOICE_CATEGORY_ID and ch.category_id != VOICE_CATEGORY_ID:
                        continue

                    if count_human_members(ch) == 0:
                        if info.get("empty_since") is None:
                            info["empty_since"] = now
                        elif (now - float(info["empty_since"])) >= EMPTY_ROOM_DELETE_SECONDS:
                            to_delete.append(channel_id)
                    else:
                        info["empty_since"] = None

                for channel_id in to_delete:
                    managed_voice_rooms.pop(channel_id, None)
                    ch = client.get_channel(channel_id)
                    if isinstance(ch, discord.VoiceChannel) and ch.id not in PROTECTED_VOICE_CHANNEL_IDS:
                        room_title = ch.name
                        try:
                            await ch.delete(reason="Auto-delete empty voice channel after 1 hour")
                            await send_channel_log(
                                client,
                                VOICE_LOG_CHANNEL_ID,
                                f"Deleted empty voice channel: `{room_title}`",
                            )
                        except discord.HTTPException:
                            pass
        except Exception:
            pass

        await asyncio.sleep(CHECK_INTERVAL_SECONDS)


# ==========================================
# Anti-Spam, Link Filter & Attachment Guard
# ==========================================
def _has_blocked_link(content: str) -> bool:
    for match in URL_REGEX.finditer(content):
        url_lower = match.group(0).lower()
        if "discord.gg/" in url_lower or "discord.com/invite/" in url_lower:
            return True
        if not any(domain in url_lower for domain in ALLOWED_DOMAINS):
            return True
    return False


def _has_dangerous_attachment(message: discord.Message) -> bool:
    for att in message.attachments:
        fname = (att.filename or "").lower().strip()
        if any(fname.endswith(ext) for ext in DANGEROUS_EXTENSIONS):
            return True
    return False


async def _purge_spam_messages(
    channel: discord.abc.Messageable,
    message: discord.Message,
    ids_to_delete: list[int],
) -> None:
    if isinstance(channel, discord.TextChannel) and ids_to_delete:
        try:
            await channel.delete_messages([discord.Object(id=mid) for mid in ids_to_delete])
            return
        except discord.HTTPException:
            for mid in ids_to_delete:
                try:
                    await channel.get_partial_message(mid).delete()
                except discord.HTTPException:
                    pass
            return

    try:
        await message.delete()
    except discord.HTTPException:
        pass


async def handle_anti_spam(client: discord.Client, message: discord.Message) -> bool:
    if message.guild is None or not isinstance(message.author, discord.Member):
        return False
    if is_admin(message.author):
        return False

    content = (message.content or "").strip()

    if _has_dangerous_attachment(message):
        try:
            await message.delete()
        except discord.HTTPException:
            pass
        if isinstance(message.channel, discord.abc.Messageable):
            try:
                await message.channel.send(
                    f"🚫 {message.author.mention} ไม่อนุญาตให้ส่งไฟล์โปรแกรม/ไฟล์อันตรายในเซิร์ฟเวอร์ครับ",
                    delete_after=10,
                )
            except discord.HTTPException:
                pass
        return True

    if content and _has_blocked_link(content):
        try:
            await message.delete()
        except discord.HTTPException:
            pass
        if isinstance(message.channel, discord.abc.Messageable):
            try:
                await message.channel.send(
                    f"🚫 {message.author.mention} ไม่อนุญาตให้ส่งลิงก์ภายนอกหรือลิงก์เชิญเซิร์ฟเวอร์อื่นครับ",
                    delete_after=10,
                )
            except discord.HTTPException:
                pass
        return True

    now = time.time()
    key = (message.guild.id, message.author.id)
    q = user_msg_times[key]
    q.append(now)

    recent_ids = user_recent_msg_ids[key]
    recent_ids.append((message.id, now))

    while q and (now - q[0]) > SPAM_WINDOW_SECONDS:
        q.popleft()
    while recent_ids and (now - recent_ids[0][1]) > SPAM_WINDOW_SECONDS:
        recent_ids.popleft()

    repeat_count = 1
    prev = user_last_msg.get(key)
    if prev and prev[0] == content and content and (now - prev[2]) <= SPAM_WINDOW_SECONDS:
        repeat_count = prev[1] + 1
    user_last_msg[key] = (content, repeat_count, now)

    is_flood = len(q) > SPAM_MAX_MESSAGES
    is_repeat_spam = repeat_count >= 4

    if not (is_flood or is_repeat_spam):
        return False

    ids_to_delete = [mid for mid, ts in recent_ids if (now - ts) <= SPAM_WINDOW_SECONDS]
    q.clear()
    recent_ids.clear()
    user_last_msg.pop(key, None)

    await _purge_spam_messages(message.channel, message, ids_to_delete)

    user_spam_strikes[key] += 1
    strike = user_spam_strikes[key]

    if strike >= MAX_SPAM_STRIKES_BEFORE_BAN:
        user_spam_strikes.pop(key, None)
        punish_text = f"กวาดข้อความรอบนี้และแบนออกจากเซิร์ฟเวอร์ (ทำซ้ำรอบที่ {strike})"
        try:
            await message.author.ban(reason=f"Repeat spam/flood strike #{strike}")
        except discord.Forbidden:
            punish_text = "กวาดข้อความรอบนี้ (บอทไม่มีสิทธิ์แบนสมาชิกยศสูงกว่า)"
        except discord.HTTPException:
            pass
    else:
        punish_text = f"กวาดข้อความรอบนี้และปิดปาก {SPAM_TIMEOUT_MINUTES} นาที (รอบที่ {strike}/{MAX_SPAM_STRIKES_BEFORE_BAN} — ทำซ้ำอีกรอบแบนทันที)"
        if SPAM_TIMEOUT_MINUTES > 0:
            try:
                until_dt = discord.utils.utcnow() + dt.timedelta(minutes=SPAM_TIMEOUT_MINUTES)
                await message.author.timeout(until_dt, reason=f"Anti-spam strike #{strike}")
            except discord.Forbidden:
                punish_text = f"กวาดข้อความรอบนี้ (บอทไม่มีสิทธิ์ปิดปากสมาชิกยศสูงกว่า • รอบที่ {strike}/{MAX_SPAM_STRIKES_BEFORE_BAN})"
            except discord.HTTPException:
                pass

    if isinstance(message.channel, discord.abc.Messageable):
        try:
            await message.channel.send(
                f"⚠️ {message.author.mention} ตรวจพบการยิงแชท/สแปม ระบบดำเนินการ **{punish_text}** ครับ",
                delete_after=10,
            )
        except discord.HTTPException:
            pass

    await send_channel_log(
        client,
        SPAM_LOG_CHANNEL_ID,
        f"Anti-spam action on {message.author.mention} (`{message.author.id}`) in {message.channel.mention} | strike={strike}",
    )
    return True


# ==========================================
# Staff Review Board Helpers & Views
# ==========================================
def load_review_data() -> dict[str, dict[str, Any]]:
    if not REVIEW_DATA_FILE.exists():
        return {"sb": {}, "sr": {}}
    try:
        raw = json.loads(REVIEW_DATA_FILE.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            return {"sb": {}, "sr": {}}
        sb = raw.get("sb") if isinstance(raw.get("sb"), dict) else {}
        sr = raw.get("sr") if isinstance(raw.get("sr"), dict) else {}
        return {"sb": sb, "sr": sr}
    except Exception:
        logger.exception("Failed to load %s", REVIEW_DATA_FILE)
        return {"sb": {}, "sr": {}}


def save_review_data(data: dict[str, dict[str, Any]]) -> None:
    tmp_path = REVIEW_DATA_FILE.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(REVIEW_DATA_FILE)


def has_any_role(user: discord.abc.User, role_ids: frozenset[int]) -> bool:
    if not isinstance(user, discord.Member):
        return False
    return any(role.id in role_ids for role in user.roles)


def is_review_staff(user: discord.abc.User) -> bool:
    return has_any_role(user, frozenset({STAFF_ROLE_ID}))


def is_blocked_from_voting(user: discord.abc.User) -> bool:
    return has_any_role(user, NO_VOTE_ROLE_IDS)


async def resolve_review_user(
    client: discord.Client, guild: discord.Guild | None, user_id: int
) -> discord.User | discord.Member | None:
    if guild is not None:
        member = guild.get_member(user_id)
        if member is not None:
            return member
    user = client.get_user(user_id)
    if user is not None:
        return user
    try:
        return await client.fetch_user(user_id)
    except discord.HTTPException:
        return None


def schedule_ephemeral_delete(message: discord.Message, delay_seconds: int) -> None:
    async def _runner() -> None:
        try:
            await asyncio.sleep(delay_seconds)
            await message.delete()
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            pass

    task = asyncio.create_task(_runner())
    _background_tasks.add(task)
    task.add_done_callback(_background_tasks.discard)


def format_review_rating(votes: dict[str, dict[str, Any]]) -> str:
    if not votes:
        return f"{STAR_EMPTY * 5} (0.0/5 • 0 รีวิว)"
    scores = [int(v.get("stars", 0)) for v in votes.values() if isinstance(v, dict)]
    if not scores:
        return f"{STAR_EMPTY * 5} (0.0/5 • 0 รีวิว)"
    avg = sum(scores) / len(scores)
    filled = max(0, min(5, round(avg)))
    stars = f"{STAR_FULL * filled}{STAR_EMPTY * (5 - filled)}"
    return f"{stars} ({avg:.1f}/5 • {len(scores)} รีวิว)"


def build_review_board_embed(
    staff_user: discord.User | discord.Member | None,
    board: dict[str, Any],
    votes: dict[str, dict[str, Any]],
) -> discord.Embed:
    motto = str(board.get("motto", "")).strip() or "ยินดีให้บริการครับ"
    color = board.get("color")
    if not isinstance(color, int):
        color = COLORS[0]

    staff_name = staff_user.display_name if staff_user else "ทีมงาน"
    avatar_url = staff_user.display_avatar.url if staff_user else None

    embed = discord.Embed(
        title=f"บอร์ดรีวิวของ {staff_name}",
        description=f"“{motto}”",
        color=color,
    )
    embed.add_field(
        name="คะแนนเฉลี่ย",
        value=format_review_rating(votes),
        inline=False,
    )
    if avatar_url:
        embed.set_thumbnail(url=avatar_url)
    return embed


def build_review_cards_embeds(
    staff_id: int,
    votes: dict[str, dict[str, Any]],
    page: int,
    per_page: int,
) -> tuple[list[discord.Embed], int]:
    entries = list(votes.items())
    total_pages = max(1, (len(entries) + per_page - 1) // per_page)
    safe_page = max(0, min(page, total_pages - 1))

    if not entries:
        empty_embed = discord.Embed(
            title=CARD_LABEL,
            description="ยังไม่มีรีวิวสำหรับทีมงานคนนี้",
            color=COLORS[0],
        )
        empty_embed.set_footer(text="หน้า 1/1 • ทั้งหมด 0 รีวิว")
        return [empty_embed], 1

    start = safe_page * per_page
    end = start + per_page
    slice_entries = entries[start:end]

    embeds: list[discord.Embed] = []
    for idx, (voter_id_str, vote_obj) in enumerate(slice_entries, start=start + 1):
        stars = int(vote_obj.get("stars", 0)) if isinstance(vote_obj, dict) else 0
        comment = str(vote_obj.get("comment", "")).strip() if isinstance(vote_obj, dict) else ""
        stars_clamped = max(0, min(5, stars))
        star_display = f"{STAR_FULL * stars_clamped}{STAR_EMPTY * (5 - stars_clamped)} ({stars_clamped}/5)"

        card = discord.Embed(
            title=f"{CARD_LABEL} #{idx}",
            description=comment if comment else "*ไม่มีข้อความเพิ่มเติม*",
            color=COLORS[(idx - 1) % len(COLORS)],
        )
        card.add_field(name="คะแนน", value=star_display, inline=True)
        card.add_field(name="ผู้รีวิว", value=f"<@{voter_id_str}>", inline=True)
        card.set_footer(text=f"หน้า {safe_page + 1}/{total_pages} • ทีมงาน ID: {staff_id}")
        embeds.append(card)

    return embeds, total_pages


class FeedbackModal(discord.ui.Modal):
    def __init__(self, staff_id: int, stars: int, board_message: discord.Message | None) -> None:
        super().__init__(title=f"ให้คะแนน {stars} ดาว")
        self.staff_id = staff_id
        self.stars = stars
        self.board_message = board_message

        self.comment_input = discord.ui.TextInput(
            label=MODAL_LABEL,
            style=discord.TextStyle.paragraph,
            placeholder="พิมพ์รีวิวหรือข้อเสนอแนะของคุณ...",
            required=False,
            max_length=500,
        )
        self.add_item(self.comment_input)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        if is_blocked_from_voting(interaction.user):
            await interaction.response.send_message(
                "คุณไม่มีสิทธิ์โหวตในบอร์ดรีวิว",
                ephemeral=True,
            )
            return

        comment = (self.comment_input.value or "").strip()
        staff_key = str(self.staff_id)
        voter_key = str(interaction.user.id)

        data = load_review_data()
        board = data["sb"].get(staff_key)
        if not isinstance(board, dict):
            board = {"motto": "ยินดีให้บริการครับ", "color": COLORS[0]}
            data["sb"][staff_key] = board

        staff_votes = data["sr"].setdefault(staff_key, {})
        if not isinstance(staff_votes, dict):
            staff_votes = {}
            data["sr"][staff_key] = staff_votes

        staff_votes[voter_key] = {
            "stars": self.stars,
            "comment": comment,
            "updated_at": int(time.time()),
        }
        save_review_data(data)

        target_msg = self.board_message or interaction.message
        if target_msg is not None:
            try:
                staff_user = await resolve_review_user(interaction.client, interaction.guild, self.staff_id)
                updated_embed = build_review_board_embed(staff_user, board, staff_votes)
                await target_msg.edit(embed=updated_embed, view=build_review_board_view(self.staff_id))
            except discord.HTTPException:
                logger.warning("Failed to update board message %s", target_msg.id)

        await interaction.response.send_message(
            f"บันทึกรีวิว {self.stars} ดาวเรียบร้อยแล้ว",
            ephemeral=True,
        )


class ReviewPager(discord.ui.View):
    PER_PAGE = 3

    def __init__(self, staff_id: int, votes: dict[str, dict[str, Any]], page: int = 0) -> None:
        super().__init__(timeout=180)
        self.staff_id = staff_id
        self.votes = votes
        self.page = page
        self._sync_buttons()

    def _total_pages(self) -> int:
        return max(1, (len(self.votes) + self.PER_PAGE - 1) // self.PER_PAGE)

    def _sync_buttons(self) -> None:
        total = self._total_pages()
        self.page = max(0, min(self.page, total - 1))
        self.prev_button.disabled = self.page <= 0
        self.next_button.disabled = self.page >= total - 1

    @discord.ui.button(label="ก่อนหน้า", style=discord.ButtonStyle.secondary)
    async def prev_button(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        self.page = max(0, self.page - 1)
        self._sync_buttons()
        embeds, _ = build_review_cards_embeds(self.staff_id, self.votes, self.page, self.PER_PAGE)
        await interaction.response.edit_message(embeds=embeds, view=self)

    @discord.ui.button(label="ถัดไป", style=discord.ButtonStyle.secondary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button) -> None:
        total = self._total_pages()
        self.page = min(total - 1, self.page + 1)
        self._sync_buttons()
        embeds, _ = build_review_cards_embeds(self.staff_id, self.votes, self.page, self.PER_PAGE)
        await interaction.response.edit_message(embeds=embeds, view=self)


class RateButton(discord.ui.DynamicItem[discord.ui.Button], template=r"rate:(?P<staff_id>\d+):(?P<stars>[1-5])"):
    def __init__(self, staff_id: int, stars: int) -> None:
        self.staff_id = staff_id
        self.stars = stars
        super().__init__(
            discord.ui.Button(
                label=f"{stars} ดาว",
                emoji=BUTTON_EMOJI,
                style=discord.ButtonStyle.secondary,
                custom_id=f"rate:{staff_id}:{stars}",
            )
        )

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Button,
        match: re.Match[str],
    ) -> "RateButton":
        return cls(staff_id=int(match.group("staff_id")), stars=int(match.group("stars")))

    async def callback(self, interaction: discord.Interaction) -> None:
        if is_blocked_from_voting(interaction.user):
            await interaction.response.send_message(
                "คุณไม่มีสิทธิ์โหวตในบอร์ดรีวิว",
                ephemeral=True,
            )
            return

        modal = FeedbackModal(
            staff_id=self.staff_id,
            stars=self.stars,
            board_message=interaction.message,
        )
        await interaction.response.send_modal(modal)


class ViewReviewsButton(discord.ui.DynamicItem[discord.ui.Button], template=r"reviews:(?P<staff_id>\d+)"):
    def __init__(self, staff_id: int) -> None:
        self.staff_id = staff_id
        super().__init__(
            discord.ui.Button(
                label="ดูรีวิวทั้งหมด",
                style=discord.ButtonStyle.primary,
                custom_id=f"reviews:{staff_id}",
            )
        )

    @classmethod
    async def from_custom_id(
        cls,
        interaction: discord.Interaction,
        item: discord.ui.Button,
        match: re.Match[str],
    ) -> "ViewReviewsButton":
        return cls(staff_id=int(match.group("staff_id")))

    async def callback(self, interaction: discord.Interaction) -> None:
        data = load_review_data()
        staff_votes = data["sr"].get(str(self.staff_id), {})
        if not isinstance(staff_votes, dict):
            staff_votes = {}

        embeds, _ = build_review_cards_embeds(
            staff_id=self.staff_id,
            votes=staff_votes,
            page=0,
            per_page=ReviewPager.PER_PAGE,
        )
        pager = ReviewPager(staff_id=self.staff_id, votes=staff_votes, page=0)
        await interaction.response.send_message(embeds=embeds, view=pager, ephemeral=True)

        try:
            msg = await interaction.original_response()
            schedule_ephemeral_delete(msg, HIDE_AFTER_LIST)
        except discord.HTTPException:
            pass


def build_review_board_view(staff_id: int) -> discord.ui.View:
    view = discord.ui.View(timeout=None)
    for stars in range(1, 6):
        view.add_item(RateButton(staff_id=staff_id, stars=stars))
    view.add_item(ViewReviewsButton(staff_id=staff_id))
    return view


# ==========================================
# Database & Economy Helpers
# ==========================================
def get_gif_for_step(base_rolls: int, step_index: int) -> str:
    if base_rolls >= 5 and step_index == 1:
        return ROLL_5_GIF_URL
    if step_index <= 1:
        return ROLL_1_GIF_URL
    if step_index == 2:
        return ROLL_2_GIF_URL
    if step_index == 3:
        return ROLL_3_GIF_URL
    return ROLL_4_GIF_URL


def format_reward_emoji(client: discord.Client, reward: dict) -> str:
    emoji_name = reward.get("emoji_name")
    if emoji_name:
        found = discord.utils.get(client.emojis, name=emoji_name)
        if found:
            return str(found)
    return reward.get("fallback_emoji", "🎁")


def is_valid_truemoney_voucher(url: str) -> bool:
    return bool(re.match(r"^https://gift\.truemoney\.com/campaign/\?v=[A-Za-z0-9_-]+$", url.strip()))


def is_valid_mc_name(name: str) -> bool:
    return bool(re.match(r"^[A-Za-z0-9_]{2,20}$", name.strip()))


db = sqlite3.connect("starblock_live.db", check_same_thread=False)
db.execute("CREATE TABLE IF NOT EXISTS balances (user_id INTEGER PRIMARY KEY, balance INTEGER NOT NULL DEFAULT 0)")
db.execute("CREATE TABLE IF NOT EXISTS rp_balances (user_id INTEGER PRIMARY KEY, rp INTEGER NOT NULL DEFAULT 0)")
db.execute("CREATE TABLE IF NOT EXISTS gacha_pity (user_id INTEGER PRIMARY KEY, pity_count INTEGER NOT NULL DEFAULT 0)")
db.execute(
    "CREATE TABLE IF NOT EXISTS orders ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "user_id INTEGER, mc_name TEXT, item_name TEXT, price INTEGER, status TEXT)"
)
order_cols = [row[1] for row in db.execute("PRAGMA table_info(orders)").fetchall()]
if "mc_name" not in order_cols:
    db.execute("ALTER TABLE orders ADD COLUMN mc_name TEXT")

db.execute(
    "CREATE TABLE IF NOT EXISTS penalty_state ("
    "user_id INTEGER PRIMARY KEY, "
    "reject_count INTEGER NOT NULL DEFAULT 0, "
    "tier INTEGER NOT NULL DEFAULT 0, "
    "blocked_until REAL NOT NULL DEFAULT 0, "
    "last_reject_at REAL NOT NULL DEFAULT 0)"
)
db.commit()


def get_user_lock(user_id: int) -> asyncio.Lock:
    lock = user_locks.get(user_id)
    if lock is None:
        lock = asyncio.Lock()
        user_locks[user_id] = lock
    return lock


def get_balance(user_id: int) -> int:
    row = db.execute("SELECT balance FROM balances WHERE user_id=?", (user_id,)).fetchone()
    return max(0, int(row[0])) if row else 0


def set_balance(user_id: int, amount: int) -> None:
    clean_amt = max(0, int(amount))
    db.execute(
        "INSERT INTO balances (user_id, balance) VALUES (?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET balance = ?",
        (user_id, clean_amt, clean_amt),
    )
    db.commit()


def add_balance(user_id: int, amount: int):
    if amount == 0:
        return
    db.execute(
        "INSERT INTO balances (user_id, balance) VALUES (?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET balance = MAX(0, balance + ?)",
        (user_id, max(0, amount), amount),
    )
    db.commit()


def try_spend_balance(user_id: int, amount: int) -> bool:
    if amount <= 0:
        return True
    cur = db.execute(
        "UPDATE balances SET balance = balance - ? WHERE user_id = ? AND balance >= ?",
        (amount, user_id, amount),
    )
    db.commit()
    return cur.rowcount > 0


def get_rp(user_id: int) -> int:
    row = db.execute("SELECT rp FROM rp_balances WHERE user_id=?", (user_id,)).fetchone()
    return max(0, int(row[0])) if row else 0


def set_rp(user_id: int, amount: int) -> None:
    clean_rp = max(0, int(amount))
    db.execute(
        "INSERT INTO rp_balances (user_id, rp) VALUES (?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET rp = ?",
        (user_id, clean_rp, clean_rp),
    )
    db.commit()


def add_rp(user_id: int, amount: int):
    if amount == 0:
        return
    db.execute(
        "INSERT INTO rp_balances (user_id, rp) VALUES (?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET rp = MAX(0, rp + ?)",
        (user_id, max(0, amount), amount),
    )
    db.commit()


def try_spend_rp(user_id: int, amount: int) -> bool:
    if amount <= 0:
        return True
    cur = db.execute(
        "UPDATE rp_balances SET rp = rp - ? WHERE user_id = ? AND rp >= ?",
        (amount, user_id, amount),
    )
    db.commit()
    return cur.rowcount > 0


def get_pity(user_id: int) -> int:
    row = db.execute("SELECT pity_count FROM gacha_pity WHERE user_id=?", (user_id,)).fetchone()
    return max(0, int(row[0])) if row else 0


def set_pity(user_id: int, count: int):
    clean_count = max(0, int(count))
    db.execute(
        "INSERT INTO gacha_pity (user_id, pity_count) VALUES (?, ?) "
        "ON CONFLICT(user_id) DO UPDATE SET pity_count = ?",
        (user_id, clean_count, clean_count),
    )
    db.commit()


def spin_rp_by_stages(rolls: int) -> list[list[dict]]:
    if not RP_REWARDS or rolls <= 0:
        return []
    stages: list[list[dict]] = []
    pending = rolls
    rerolls_used = 0
    weights = [float(r["weight"]) for r in RP_REWARDS]

    while pending > 0 and len(stages) < (MAX_FREE_REROLLS_PER_SPIN + 1):
        stage_picks = random.choices(RP_REWARDS, weights=weights, k=pending)
        stages.append(stage_picks)
        bonus_spins = 0
        for pick in stage_picks:
            if pick.get("is_reroll", False) and rerolls_used < MAX_FREE_REROLLS_PER_SPIN:
                rerolls_used += 1
                bonus_spins += 1
        pending = bonus_spins

    return stages


def resolve_emoji(client: discord.Client, item: dict):
    emoji_name = item.get("emoji_name")
    if emoji_name:
        found = discord.utils.get(client.emojis, name=emoji_name)
        if found:
            return found
    return item.get("fallback_emoji", "🛒")


async def grant_discord_rank_role(
    guild: discord.Guild | None,
    user_id: int,
    item_id: str,
) -> tuple[bool, str]:
    role_id = RANK_ROLE_IDS.get(item_id)
    if not role_id:
        return False, ""
    if guild is None:
        return False, "ไม่พบเซิร์ฟเวอร์สำหรับมอบยศ"

    member = guild.get_member(user_id)
    if member is None:
        try:
            member = await guild.fetch_member(user_id)
        except discord.HTTPException:
            member = None

    if member is None:
        return False, "ไม่พบสมาชิกในเซิร์ฟเวอร์"

    role = guild.get_role(role_id)
    if role is None:
        return False, f"ไม่พบบทบาท ID `{role_id}`"

    if role in member.roles:
        return True, f"มียศ {role.mention} อยู่แล้ว"

    try:
        await member.add_roles(role, reason=f"Purchased rank item {item_id} via {SHOP_NAME}")
        return True, f"ได้รับยศ {role.mention} ในดิสคอร์ดแล้ว"
    except discord.Forbidden:
        return False, "บอทไม่มีสิทธิ์มอบยศนี้ (เลื่อนยศบอทให้อยู่สูงกว่ายศที่ซื้อ)"
    except discord.HTTPException as e:
        return False, f"มอบยศไม่สำเร็จ: {e}"


def _reset_penalty_row(user_id: int):
    db.execute(
        "INSERT INTO penalty_state (user_id, reject_count, tier, blocked_until, last_reject_at) VALUES (?, 0, 0, 0, 0) "
        "ON CONFLICT(user_id) DO UPDATE SET reject_count=0, tier=0, blocked_until=0, last_reject_at=0",
        (user_id,),
    )
    db.commit()


def sync_silent_reset(user_id: int) -> tuple[int, int, float, float]:
    row = db.execute(
        "SELECT reject_count, tier, blocked_until, last_reject_at FROM penalty_state WHERE user_id=?",
        (user_id,),
    ).fetchone()
    if not row:
        return (0, 0, 0.0, 0.0)

    reject_count, tier, blocked_until, last_reject_at = row
    now = time.time()
    if last_reject_at > 0 and (now - last_reject_at) >= SILENT_RESET_SECONDS:
        _reset_penalty_row(user_id)
        return (0, 0, 0.0, 0.0)

    return (reject_count, tier, blocked_until, last_reject_at)


def get_remaining_cooldown_text(user_id: int) -> str | None:
    _, _, blocked_until, _ = sync_silent_reset(user_id)
    rem = int(blocked_until - time.time())
    if rem <= 0:
        return None
    hours, remainder = divmod(rem, 3600)
    minutes, seconds = divmod(remainder, 60)
    parts = []
    if hours > 0:
        parts.append(f"{hours} ชม.")
    if minutes > 0:
        parts.append(f"{minutes} นาที")
    if seconds > 0 or not parts:
        parts.append(f"{seconds} วิ")
    return " ".join(parts)


def handle_slip_rejected(user_id: int) -> dict:
    reject_count, tier, _, _ = sync_silent_reset(user_id)
    now = time.time()
    new_count = reject_count + 1

    if new_count < MAX_REJECT_PER_TIER:
        db.execute(
            "INSERT INTO penalty_state (user_id, reject_count, tier, blocked_until, last_reject_at) VALUES (?, ?, ?, 0, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET reject_count=?, last_reject_at=?",
            (user_id, new_count, tier, now, new_count, now),
        )
        db.commit()
        return {"action": "warn", "reject_count": new_count, "cooldown_text": None}

    next_tier = tier + 1
    if next_tier == 1:
        blocked_until = now + TIER_1_COOLDOWN
        db.execute(
            "INSERT INTO penalty_state (user_id, reject_count, tier, blocked_until, last_reject_at) VALUES (?, 0, 1, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET reject_count=0, tier=1, blocked_until=?, last_reject_at=?",
            (user_id, blocked_until, now, blocked_until, now),
        )
        db.commit()
        return {"action": "cooldown_10m", "reject_count": MAX_REJECT_PER_TIER, "cooldown_text": "10 นาที"}

    if next_tier == 2:
        blocked_until = now + TIER_2_COOLDOWN
        db.execute(
            "INSERT INTO penalty_state (user_id, reject_count, tier, blocked_until, last_reject_at) VALUES (?, 0, 2, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET reject_count=0, tier=2, blocked_until=?, last_reject_at=?",
            (user_id, blocked_until, now, blocked_until, now),
        )
        db.commit()
        return {"action": "cooldown_1d", "reject_count": MAX_REJECT_PER_TIER, "cooldown_text": "1 วัน"}

    _reset_penalty_row(user_id)
    return {"action": "ban", "reject_count": MAX_REJECT_PER_TIER, "cooldown_text": None}


async def auto_close_ticket_channel(channel: discord.abc.GuildChannel | None, delay_seconds: int = 5):
    if not channel:
        return
    active_tickets.pop(channel.id, None)
    await asyncio.sleep(delay_seconds)
    try:
        await channel.delete(reason="Auto-close ticket after 3 invalid slips")
    except discord.HTTPException:
        pass


class TicketCloseView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="ปิดทริกเก็ต", style=discord.ButtonStyle.secondary, emoji="🔒", custom_id="starblock:close_ticket")
    async def close_ticket(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_message("🔒 กำลังปิดห้องทริกเก็ต...", ephemeral=True)
        active_tickets.pop(interaction.channel_id, None)
        try:
            await interaction.channel.delete()
        except discord.HTTPException:
            pass


class SlipApproveDetailsModal(discord.ui.Modal, title="✅ กรอกรายละเอียดตามสลิป"):
    sender_name = discord.ui.TextInput(
        label="ผู้โอน (เช่น นาย/นาง....)",
        placeholder="นาย/นาง....",
        max_length=100,
    )
    ref_code = discord.ui.TextInput(
        label="เลขอ้างอิง",
        placeholder="กรอกเลขอ้างอิงตามสลิป",
        max_length=100,
    )

    def __init__(self, target_message: discord.Message, user_id: int, amount_int: int, ticket_channel_id: int, mc_name_val: str):
        super().__init__()
        self.target_message = target_message
        self.user_id = user_id
        self.amount_int = amount_int
        self.ticket_channel_id = ticket_channel_id
        self.mc_name_val = mc_name_val

    async def on_submit(self, interaction: discord.Interaction):
        if not self.target_message.components:
            await interaction.response.send_message("❌ รายการสลิปนี้ถูกดำเนินการไปแล้วครับ", ephemeral=True)
            return

        sender_val = self.sender_name.value.strip()
        ref_val = self.ref_code.value.strip()
        if not sender_val or not ref_val:
            await interaction.response.send_message("❌ กรุณากรอกชื่อผู้โอนและเลขอ้างอิงให้ครบครับ", ephemeral=True)
            return

        async with get_user_lock(self.user_id):
            add_balance(self.user_id, self.amount_int)
            add_rp(self.user_id, self.amount_int)

        embed = self.target_message.embeds[0]
        embed.color = discord.Color.green()
        embed.title = "✅ ตรวจสอบสลิปสำเร็จและถูกต้อง!"
        for idx, field in enumerate(embed.fields):
            if field.name == "📌 สถานะ":
                embed.set_field_at(
                    idx,
                    name="📌 สถานะ",
                    value=f"✅ ตรวจสอบสลิปสำเร็จและถูกต้อง! ({self.amount_int:.2f} บาท | +{self.amount_int} RP)",
                    inline=False,
                )
                break

        slip_file_copy = None
        if self.target_message.attachments:
            try:
                slip_file_copy = await self.target_message.attachments[0].to_file()
            except Exception:
                slip_file_copy = None

        await interaction.response.edit_message(embed=embed, view=None)

        topup_log = interaction.client.get_channel(TOPUP_LOG_CHANNEL_ID)
        if topup_log:
            archive_embed = discord.Embed(title="📁 บันทึกสลิปเติมเงิน", color=0x2ECC71)
            archive_embed.add_field(name="👤 ผู้เติม", value=f"<@{self.user_id}> (`{self.user_id}`)", inline=False)
            archive_embed.add_field(name="🎮 ชื่อในเกม", value=self.mc_name_val, inline=True)
            archive_embed.add_field(name="📝 ผู้โอน", value=sender_val, inline=True)
            archive_embed.add_field(name="💵 ยอดเงิน", value=f"**{self.amount_int:.2f} บาท** (+{self.amount_int} RP)", inline=True)
            archive_embed.add_field(name="🔢 เลขอ้างอิง", value=ref_val, inline=False)
            archive_embed.set_footer(text=f"© {SHOP_NAME} • บันทึกหลักฐานการเติมเงินถาวร")

            if slip_file_copy:
                archive_embed.set_image(url=f"attachment://{slip_file_copy.filename}")
                await topup_log.send(embed=archive_embed, file=slip_file_copy)
            else:
                if embed.image and embed.image.url:
                    archive_embed.set_image(url=embed.image.url)
                await topup_log.send(embed=archive_embed)

        result_text = (
            "✅ **ตรวจสอบสลิปสำเร็จและถูกต้อง!**\n"
            f"• **ผู้โอน:** {sender_val}\n"
            f"• **ยอดเงิน:** {self.amount_int:.2f} บาท\n"
            f"• **ได้รับพ้อย:** +{self.amount_int} RP\n"
            f"• **เลขอ้างอิง:** {ref_val}"
        )

        if self.ticket_channel_id:
            t_ch = interaction.client.get_channel(self.ticket_channel_id)
            if t_ch:
                try:
                    await t_ch.send(content=f"<@{self.user_id}>\n{result_text}")
                except discord.HTTPException:
                    pass

        try:
            user = await interaction.client.fetch_user(self.user_id)
            await user.send(result_text)
        except discord.HTTPException:
            pass


class ApproveSlipView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="อนุมัติ", style=discord.ButtonStyle.success, emoji="✅", custom_id="starblock:slip_approve")
    async def approve(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_admin(interaction.user):
            await interaction.response.send_message("❌ เฉพาะทีมงาน/แอดมินเท่านั้นที่กดปุ่มนี้ได้ครับ", ephemeral=True)
            return

        embed = interaction.message.embeds[0]
        parts = embed.footer.text.split("|")
        user_id = int(parts[0])
        amount_int = int(float(parts[1]))
        ticket_channel_id = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0

        mc_name_val = "-"
        for field in embed.fields:
            if field.name == "🎮 ชื่อในเกม":
                mc_name_val = field.value
                break

        await interaction.response.send_modal(
            SlipApproveDetailsModal(
                target_message=interaction.message,
                user_id=user_id,
                amount_int=amount_int,
                ticket_channel_id=ticket_channel_id,
                mc_name_val=mc_name_val,
            )
        )

    @discord.ui.button(label="ปฏิเสธ", style=discord.ButtonStyle.danger, emoji="❌", custom_id="starblock:slip_reject")
    async def reject(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_admin(interaction.user):
            await interaction.response.send_message("❌ เฉพาะทีมงาน/แอดมินเท่านั้นที่กดปุ่มนี้ได้ครับ", ephemeral=True)
            return

        embed = interaction.message.embeds[0]
        parts = embed.footer.text.split("|")
        user_id = int(parts[0])
        ticket_channel_id = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0

        embed.color = discord.Color.red()
        embed.title = "❌ สลิปไม่ถูกต้อง"
        for idx, field in enumerate(embed.fields):
            if field.name == "📌 สถานะ":
                embed.set_field_at(idx, name="📌 สถานะ", value="❌ สลิปไม่ถูกต้อง", inline=False)
                break

        await interaction.response.edit_message(embed=embed, view=None)

        async with get_user_lock(user_id):
            penalty = handle_slip_rejected(user_id)

        action = penalty["action"]
        t_ch = interaction.client.get_channel(ticket_channel_id) if ticket_channel_id else None

        if action == "warn":
            notice = (
                f"<@{user_id}> ❌ **สลิปไม่ถูกต้อง** กรุณาส่งสลิปที่ถูกต้องเข้ามาใหม่\n"
                f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>"
            )
            if t_ch:
                try:
                    await t_ch.send(notice)
                except discord.HTTPException:
                    pass
            try:
                user = await interaction.client.fetch_user(user_id)
                await user.send(
                    f"❌ สลิปไม่ถูกต้อง กรุณาส่งสลิปที่ถูกต้องเข้ามาใหม่\n"
                    f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>"
                )
            except discord.HTTPException:
                pass

        elif action in ("cooldown_10m", "cooldown_1d"):
            cd_label = penalty["cooldown_text"]
            notice = (
                f"<@{user_id}> ⛔ **ส่งสลิปไม่ถูกต้องครบ {MAX_REJECT_PER_TIER} ครั้ง**\n"
                f"ระบบระงับการใช้งานเติมเงินชั่วคราวเป็นเวลา **{cd_label}** และกำลังปิดห้องทริกเก็ตอัตโนมัติ...\n"
                f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>"
            )
            if t_ch:
                try:
                    await t_ch.send(notice)
                except discord.HTTPException:
                    pass
                asyncio.create_task(auto_close_ticket_channel(t_ch, delay_seconds=5))

            try:
                user = await interaction.client.fetch_user(user_id)
                await user.send(
                    f"⛔ คุณส่งสลิปไม่ถูกต้องครบ {MAX_REJECT_PER_TIER} ครั้ง จึงถูกระงับการเติมเงินชั่วคราว **{cd_label}**\n"
                    f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>"
                )
            except discord.HTTPException:
                pass

        elif action == "ban":
            ban_msg = (
                f"<@{user_id}> 🔨 **ส่งสลิปไม่ถูกต้องซ้ำครบตามเกณฑ์รอบสุดท้าย**\n"
                "ระบบดำเนินการแบนออกจากเซิร์ฟเวอร์ถาวร และกำลังปิดห้องทริกเก็ตอัตโนมัติ..."
            )
            if t_ch:
                try:
                    await t_ch.send(ban_msg)
                except discord.HTTPException:
                    pass
                asyncio.create_task(auto_close_ticket_channel(t_ch, delay_seconds=5))

            guild = interaction.guild
            if guild:
                member = guild.get_member(user_id)
                if member:
                    try:
                        await member.send(
                            f"🔨 คุณส่งสลิปไม่ถูกต้องซ้ำครบตามเกณฑ์ จึงถูกแบนออกจากเซิร์ฟเวอร์ {guild.name} ถาวร"
                        )
                    except discord.HTTPException:
                        pass
                    try:
                        await guild.ban(member, reason=f"Invalid topup slips threshold exceeded ({SHOP_NAME})")
                    except discord.HTTPException:
                        pass
                else:
                    try:
                        await guild.ban(discord.Object(id=user_id), reason=f"Invalid topup slips threshold exceeded ({SHOP_NAME})")
                    except discord.HTTPException:
                        pass


class AngpaoModal(discord.ui.Modal, title="🧧 เติมซองอั่งเปา"):
    voucher_link = discord.ui.TextInput(
        label="ลิงก์ซองอั่งเปา TrueMoney",
        placeholder="https://gift.truemoney.com/campaign/?v=...",
        max_length=250,
    )
    mc_name = discord.ui.TextInput(
        label="ชื่อในเกม",
        placeholder="ใส่ชื่อตัวละครของคุณให้ถูกต้อง",
        max_length=50,
    )

    async def on_submit(self, interaction: discord.Interaction):
        link_val = self.voucher_link.value.strip()
        mc_val = self.mc_name.value.strip()

        if not is_valid_truemoney_voucher(link_val):
            await interaction.response.send_message(
                "❌ กรุณากรอกลิงก์ซองอั่งเปา TrueMoney (`https://gift.truemoney.com/campaign/?v=...`) ให้ถูกต้องครับ",
                ephemeral=True,
            )
            return

        if not is_valid_mc_name(mc_val):
            await interaction.response.send_message(
                "❌ กรุณากรอกชื่อในเกมให้ถูกต้อง (ตัวอักษรภาษาอังกฤษ ตัวเลข หรือ `_` ความยาว 2-20 ตัว) ครับ",
                ephemeral=True,
            )
            return

        slip_check_channel = interaction.client.get_channel(SLIP_CHECK_CHANNEL_ID)
        if slip_check_channel:
            angpao_embed = discord.Embed(title="🧧 รายการซองอั่งเปา", color=0xE74C3C)
            angpao_embed.add_field(name="👤 ผู้เติม", value=f"{interaction.user.mention} (`{interaction.user.id}`)", inline=False)
            angpao_embed.add_field(name="🎮 ชื่อในเกม", value=f"**`{mc_val}`**", inline=True)
            angpao_embed.add_field(name="🔗 ลิงก์ซองอั่งเปา", value=link_val, inline=False)
            angpao_embed.add_field(name="📌 สถานะ", value="⏳ รอแอดมินตรวจสอบและระบุยอดเงิน", inline=False)
            angpao_embed.set_footer(text=f"{interaction.user.id}|ANGPAO|{mc_val}")

            await slip_check_channel.send(
                content=f"<@&{ADMIN_ROLE_ID}> มีรายการเติมซองอั่งเปาจาก {interaction.user.mention}",
                embed=angpao_embed,
                view=ApproveAngpaoView(),
            )

        await interaction.response.send_message(
            "✅ **ส่งลิงก์ซองอั่งเปาเรียบร้อยแล้ว!**\n"
            "⏳ กำลังรอทีมงานตรวจสอบและเติมยอดเข้ากระเป๋าให้ครับ\n"
            f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>",
            ephemeral=True,
        )


class AngpaoApproveModal(discord.ui.Modal, title="✅ อนุมัติซองอั่งเปา"):
    amount_input = discord.ui.TextInput(
        label="ยอดเงินที่รับได้จริง (บาท)",
        placeholder="กรอกยอดเงินเป็นตัวเลข เช่น 100",
        max_length=7,
    )

    def __init__(self, target_message: discord.Message, user_id: int, mc_name_val: str, link_val: str):
        super().__init__()
        self.target_message = target_message
        self.user_id = user_id
        self.mc_name_val = mc_name_val
        self.link_val = link_val

    async def on_submit(self, interaction: discord.Interaction):
        if not self.target_message.components:
            await interaction.response.send_message("❌ รายการซองอั่งเปานี้ถูกดำเนินการไปแล้วครับ", ephemeral=True)
            return

        if not self.amount_input.value.isdigit() or int(self.amount_input.value) <= 0:
            await interaction.response.send_message("❌ กรุณากรอกยอดเงินเป็นตัวเลขที่มากกว่า 0 ครับ", ephemeral=True)
            return

        amount_int = int(self.amount_input.value)
        async with get_user_lock(self.user_id):
            add_balance(self.user_id, amount_int)
            add_rp(self.user_id, amount_int)
            new_bal = get_balance(self.user_id)
            new_rp = get_rp(self.user_id)

        embed = self.target_message.embeds[0]
        embed.color = discord.Color.green()
        embed.title = "✅ ตรวจสอบซองอั่งเปาสำเร็จ!"
        for idx, field in enumerate(embed.fields):
            if field.name == "📌 สถานะ":
                embed.set_field_at(
                    idx,
                    name="📌 สถานะ",
                    value=f"✅ อนุมัติแล้ว +{amount_int} บาท (+{amount_int} RP) โดย {interaction.user.mention}",
                    inline=False,
                )
                break

        await interaction.response.edit_message(embed=embed, view=None)

        topup_log = interaction.client.get_channel(TOPUP_LOG_CHANNEL_ID)
        if topup_log:
            log_embed = discord.Embed(title="📁 บันทึกเติมซองอั่งเปา", color=0x2ECC71)
            log_embed.add_field(name="👤 ผู้เติม", value=f"<@{self.user_id}> (`{self.user_id}`)", inline=False)
            log_embed.add_field(name="🎮 ชื่อในเกม", value=f"**`{self.mc_name_val}`**", inline=True)
            log_embed.add_field(name="💵 ยอดที่ได้รับ", value=f"**{amount_int} บาท** (+{amount_int} RP)", inline=True)
            log_embed.add_field(name="💰 ยอดคงเหลือ", value=f"**{new_bal} บาท** | **{new_rp} RP**", inline=True)
            log_embed.add_field(name="🔗 ลิงก์ซอง", value=self.link_val, inline=False)
            log_embed.set_footer(text=f"© {SHOP_NAME} • บันทึกหลักฐานการเติมอั่งเปา")
            await topup_log.send(embed=log_embed)

        try:
            user = await interaction.client.fetch_user(self.user_id)
            await user.send(
                f"🧧 **เติมซองอั่งเปาสำเร็จ!**\n"
                f"• **ยอดที่ได้รับ:** +{amount_int} บาท\n"
                f"• **ได้รับพ้อย:** +{amount_int} RP\n"
                f"• **ชื่อในเกม:** `{self.mc_name_val}`\n"
                f"• **ยอดเงินคงเหลือ:** **{new_bal} บาท**\n"
                f"• **พ้อย (RP) คงเหลือ:** **{new_rp} RP**"
            )
        except discord.HTTPException:
            pass


class ApproveAngpaoView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="อนุมัติอั่งเปา", style=discord.ButtonStyle.success, emoji="✅", custom_id="starblock:angpao_approve")
    async def approve_angpao(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_admin(interaction.user):
            await interaction.response.send_message("❌ เฉพาะทีมงาน/แอดมินเท่านั้นที่กดปุ่มนี้ได้ครับ", ephemeral=True)
            return

        embed = interaction.message.embeds[0]
        parts = embed.footer.text.split("|")
        user_id = int(parts[0])
        mc_name_val = parts[2] if len(parts) > 2 else "-"
        link_val = "-"
        for field in embed.fields:
            if field.name == "🔗 ลิงก์ซองอั่งเปา":
                link_val = field.value
                break

        await interaction.response.send_modal(
            AngpaoApproveModal(
                target_message=interaction.message,
                user_id=user_id,
                mc_name_val=mc_name_val,
                link_val=link_val,
            )
        )

    @discord.ui.button(label="ปฏิเสธ", style=discord.ButtonStyle.danger, emoji="❌", custom_id="starblock:angpao_reject")
    async def reject_angpao(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_admin(interaction.user):
            await interaction.response.send_message("❌ เฉพาะทีมงาน/แอดมินเท่านั้นที่กดปุ่มนี้ได้ครับ", ephemeral=True)
            return

        embed = interaction.message.embeds[0]
        parts = embed.footer.text.split("|")
        user_id = int(parts[0])

        embed.color = discord.Color.red()
        embed.title = "❌ ซองอั่งเปาไม่ถูกต้อง / ถูกใช้งานแล้ว"
        for idx, field in enumerate(embed.fields):
            if field.name == "📌 สถานะ":
                embed.set_field_at(idx, name="📌 สถานะ", value="❌ ถูกปฏิเสธโดยทีมงาน", inline=False)
                break

        await interaction.response.edit_message(embed=embed, view=None)

        try:
            user = await interaction.client.fetch_user(user_id)
            await user.send(
                f"❌ **ซองอั่งเปาไม่ถูกต้องหรือถูกใช้งานไปแล้ว**\n"
                f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>"
            )
        except discord.HTTPException:
            pass


class TopupAmountModal(discord.ui.Modal, title="💳 เติมเงิน"):
    amount = discord.ui.TextInput(
        label="จำนวนเงิน (บาท)",
        placeholder=f"ขั้นต่ำ {MIN_TOPUP} บาท เช่น 100",
        max_length=7,
    )
    mc_name = discord.ui.TextInput(
        label="ชื่อในเกม",
        placeholder="ใส่ชื่อตัวละครของคุณให้ถูกต้อง",
        max_length=50,
    )

    async def on_submit(self, interaction: discord.Interaction):
        rem_text = get_remaining_cooldown_text(interaction.user.id)
        if rem_text:
            await interaction.response.send_message(
                f"⏳ คุณถูกระงับการใช้งานเติมเงินชั่วคราว กรุณารออีก **{rem_text}**\n"
                f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>",
                ephemeral=True,
            )
            return

        if not self.amount.value.isdigit() or int(self.amount.value) < MIN_TOPUP:
            await interaction.response.send_message(
                f"❌ กรุณากรอกจำนวนเงินเป็นตัวเลข และเติมขั้นต่ำ **{MIN_TOPUP} บาท** ครับ",
                ephemeral=True,
            )
            return

        mc_name_val = self.mc_name.value.strip()
        if not is_valid_mc_name(mc_name_val):
            await interaction.response.send_message(
                "❌ กรุณากรอกชื่อในเกมให้ถูกต้อง (ตัวอักษรภาษาอังกฤษ ตัวเลข หรือ `_` ความยาว 2-20 ตัว) ครับ",
                ephemeral=True,
            )
            return

        amount = int(self.amount.value)
        guild = interaction.guild
        admin_role = guild.get_role(ADMIN_ROLE_ID) if guild else None

        await interaction.response.defer(ephemeral=True)

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(
                view_channel=False,
                read_message_history=False,
            ),
            interaction.user: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                attach_files=True,
                read_message_history=True,
            ),
            guild.me: discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                attach_files=True,
                manage_messages=True,
                manage_channels=True,
                read_message_history=True,
            ),
        }
        if admin_role:
            overwrites[admin_role] = discord.PermissionOverwrite(
                view_channel=True,
                send_messages=True,
                attach_files=True,
                read_message_history=True,
            )

        clean_name = "".join(c for c in interaction.user.name.lower() if c.isalnum())[:12] or "user"
        ticket_channel = await guild.create_text_channel(
            name=f"topup-{clean_name}",
            category=None,
            overwrites=overwrites,
            reason=f"Private topup ticket for {interaction.user} ({amount} THB)",
        )

        active_tickets[ticket_channel.id] = {
            "user_id": interaction.user.id,
            "mc_name": mc_name_val,
            "amount": amount,
        }

        qr_embed = discord.Embed(
            title="QR Code สำหรับชำระเงิน",
            description=(
                f"**ยอดชำระ: {amount:.2f} บาท**\n"
                f"**ชื่อในเกม: `{mc_name_val}`**\n\n"
                "1. สแกน QR Code ด้านบนเพื่อชำระเงิน\n"
                "2. ส่งรูปสลิปโอนเงินเข้ามาในแชทนี้\n\n"
                f"⚠️ **คำเตือน:** หากส่งสลิปไม่ถูกต้องครบ {MAX_REJECT_PER_TIER} ครั้งจะโดนบล็อก **10 นาที** -> ทำผิดซ้ำครบอีกจะโดน **1 วัน** -> และหากยังฝ่าฝืนซ้ำอีกรอบจะโดน **แบนถาวร**\n"
                f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>"
            ),
            color=0x2ECC71,
        )
        if QR_IMAGE_URL:
            qr_embed.set_image(url=QR_IMAGE_URL)
        qr_embed.set_footer(text=f"รอดำเนินการโดย: {interaction.user.name} | ยอดที่ต้องจ่าย: {amount:.1f} บาท")

        admin_mention = f"<@&{ADMIN_ROLE_ID}> " if admin_role else ""
        await ticket_channel.send(
            content=f"{admin_mention}{interaction.user.mention}",
            embed=qr_embed,
            view=TicketCloseView(),
        )

        msg = await interaction.followup.send(
            f"✅ สร้างห้องทริกเก็ตเติมเงินเรียบร้อยแล้ว! ไปที่ {ticket_channel.mention} เพื่อสแกน QR และส่งสลิปได้เลยครับ",
            ephemeral=True,
            wait=True,
        )
        await msg.delete(delay=8)


class TopupView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="เติมเงิน", style=discord.ButtonStyle.success, emoji="💳", custom_id="starblock:topup_modal_btn")
    async def open_topup_modal(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.channel_id != TOPUP_CHANNEL_ID:
            await interaction.response.send_message(
                f"❌ กรุณาใช้งานปุ่มเติมเงินในห้อง <#{TOPUP_CHANNEL_ID}> เท่านั้นครับ",
                ephemeral=True,
            )
            return

        rem_text = get_remaining_cooldown_text(interaction.user.id)
        if rem_text:
            await interaction.response.send_message(
                f"⏳ คุณถูกระงับการใช้งานเติมเงินชั่วคราว กรุณารออีก **{rem_text}**\n"
                f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>",
                ephemeral=True,
            )
            return

        await interaction.response.send_modal(TopupAmountModal())

    @discord.ui.button(label="เติมอั่งเปา", style=discord.ButtonStyle.danger, emoji="🧧", custom_id="starblock:angpao_modal_btn")
    async def open_angpao_modal(self, interaction: discord.Interaction, button: discord.ui.Button):
        if interaction.channel_id != TOPUP_CHANNEL_ID:
            await interaction.response.send_message(
                f"❌ กรุณาใช้งานปุ่มเติมอั่งเปาในห้อง <#{TOPUP_CHANNEL_ID}> เท่านั้นครับ",
                ephemeral=True,
            )
            return

        await interaction.response.send_modal(AngpaoModal())

    @discord.ui.button(label="เช็กยอดเงิน", style=discord.ButtonStyle.primary, emoji="💰", custom_id="starblock:check_bal")
    async def check_balance(self, interaction: discord.Interaction, button: discord.ui.Button):
        bal = get_balance(interaction.user.id)
        rp = get_rp(interaction.user.id)
        await interaction.response.send_message(
            f"💰 ยอดเงินคงเหลือของคุณ: **{bal} บาท**\n💎 พ้อย (RP) คงเหลือของคุณ: **{rp} RP**",
            ephemeral=True,
        )


class RankInfoSelect(discord.ui.Select):
    def __init__(self):
        rank_options = [
            discord.SelectOption(label="⭐ ยศ VIP (80 บาท)", description="ดูความสามารถทั้งหมดของยศ VIP", value="rank_vip"),
            discord.SelectOption(label="⚔️ ยศ MASTER (120 บาท)", description="ดูความสามารถทั้งหมดของยศ MASTER", value="rank_master"),
            discord.SelectOption(label="🌾 ยศ FARMER (200 บาท)", description="ดูความสามารถทั้งหมดของยศ FARMER", value="rank_farmer"),
            discord.SelectOption(label="💠 ยศ ELITE (350 บาท)", description="ดูความสามารถทั้งหมดของยศ ELITE", value="rank_elite"),
            discord.SelectOption(label="👑 ยศ LEGEND (450 บาท)", description="ดูความสามารถทั้งหมดของยศ LEGEND", value="rank_legend"),
            discord.SelectOption(label="🌟 ยศ STARLORD (550 บาท)", description="ดูความสามารถทั้งหมดของยศ STARLORD", value="rank_starlord"),
        ]
        super().__init__(
            placeholder="📖 เลือกยศเพื่อดูความสามารถ...",
            min_values=1,
            max_values=1,
            options=rank_options,
            custom_id="starblock:rank_info_select",
        )

    async def callback(self, interaction: discord.Interaction):
        info = RANK_PERKS.get(self.values[0])
        if not info:
            await interaction.response.send_message("❌ ไม่พบข้อมูลยศนี้", ephemeral=True)
            return

        embed = discord.Embed(title=info["title"], description=info["perks"], color=info["color"])
        embed.set_footer(text=f"© {SHOP_NAME} • STARBLOCKTOWN SMP")
        await interaction.response.send_message(embed=embed, ephemeral=True)


class RankInfoView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(RankInfoSelect())


class RpShopSelect(discord.ui.Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label="ยังไม่มีสินค้าในขณะนี้",
                description="ร้านค้าพ้อย (RP) ยังไม่เปิดขายสินค้าในขณะนี้",
                value="rp_shop_empty",
                emoji="💎",
            )
        ]
        super().__init__(
            placeholder="💎 ร้านพ้อย (RP) — เลือกสินค้า...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="starblock:rp_shop_select",
        )

    async def callback(self, interaction: discord.Interaction):
        await interaction.response.send_message(
            "💎 **ร้านพ้อย (RP)**\nยังไม่มีสินค้าในขณะนี้ครับ",
            ephemeral=True,
        )


class RpShopView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(RpShopSelect())


async def execute_rp_spin(interaction: discord.Interaction, rolls: int, cost: int):
    user_id = interaction.user.id
    async with get_user_lock(user_id):
        if not try_spend_rp(user_id, cost):
            current_rp = get_rp(user_id)
            return await interaction.response.send_message(
                f"❌ RP ไม่พอ! ใช้ {cost} RP คุณมี {current_rp} RP",
                ephemeral=True,
            )

        stages = spin_rp_by_stages(rolls)
        all_res = [item for stage in stages for item in stage]

        salt_gained = sum(1 for r in all_res if r.get("is_salt", False))
        pity_now = get_pity(user_id) + salt_gained
        pity_triggered = False

        if pity_now >= PITY_TARGET:
            pity_triggered = True
            pity_now = pity_now % PITY_TARGET
            pity_item = {
                "name": PITY_REWARD_NAME,
                "emoji_name": PITY_REWARD_EMOJI,
                "fallback_emoji": "📖",
                "claimable": True,
                "is_reroll": False,
                "is_salt": False,
            }
            all_res.append(pity_item)
            if stages:
                stages[-1].append(pity_item)
        set_pity(user_id, pity_now)

        got = [f"{format_reward_emoji(interaction.client, r)} {r['name']}" for r in all_res if r.get("claimable", True)]
        summary = ", ".join(got) if got else "ไม่ได้รับไอเทม"

        db.execute(
            "INSERT INTO orders (user_id, mc_name, item_name, price, status) VALUES (?, ?, ?, ?, ?)",
            (user_id, interaction.user.name, f"[สุ่ม RP] {summary}", 0, "ส่งเข้าตัวในเกมแล้ว"),
        )
        db.commit()

        log_ch = interaction.client.get_channel(ORDER_LOG_CHANNEL_ID)
        if log_ch:
            log_emb = discord.Embed(title="🎲 บันทึกผลสุ่ม RP (เข้าตัวในเกม)", color=0x9B59B6)
            log_emb.add_field(name="👤 ผู้เล่น", value=f"{interaction.user.mention} (`{user_id}`)", inline=False)
            log_emb.add_field(name="🎁 ของที่ได้", value=summary, inline=False)
            log_emb.add_field(name="📌 สถานะ", value="✅ ส่งเข้าตัวในเกมแล้ว", inline=True)
            await log_ch.send(content=f"<@&{ADMIN_ROLE_ID}>", embed=log_emb, view=OrderDoneView())

    total_stages = len(stages)
    for step_idx, stage_items in enumerate(stages, start=1):
        gif_to_play = get_gif_for_step(rolls, step_idx)
        walk_emb = discord.Embed(color=0x3498DB if rolls >= 5 else 0x9B59B6)
        if step_idx > 1:
            walk_emb.title = f"🔄 หมุนได้อีกรอบ! กำลังเปิดกล่องที่ {step_idx}..."
        if gif_to_play:
            walk_emb.set_image(url=gif_to_play)

        if step_idx == 1:
            await interaction.response.send_message(embed=walk_emb, ephemeral=True)
        else:
            await interaction.edit_original_response(embed=walk_emb)

        if ANIMATION_SLEEP_SECONDS > 0:
            await asyncio.sleep(ANIMATION_SLEEP_SECONDS)

        if step_idx < total_stages:
            step_lines = "\n".join(
                f"• {format_reward_emoji(interaction.client, r)} **{r['name']}**"
                for r in stage_items
            )
            mid_emb = discord.Embed(
                title=f"📦 ผลกล่องที่ {step_idx} — ได้หมุนต่อ!",
                description=f"{step_lines}\n\n⏳ กำลังเปิดกล่องที่ {step_idx + 1}...",
                color=0xF1C40F,
            )
            await interaction.edit_original_response(embed=mid_emb)
            await asyncio.sleep(2.5)

    salt_emoji = format_reward_emoji(interaction.client, RP_REWARDS[0])
    lines = "\n".join(
        f"{i+1}. {format_reward_emoji(interaction.client, r)} **{r['name']}**"
        for i, r in enumerate(all_res)
    )
    pity_line = (
        f"📖 **เกลือครบ {PITY_TARGET} ครั้ง การันตีได้ {PITY_REWARD_NAME}!** (เกลือรอบใหม่: {pity_now}/{PITY_TARGET})"
        if pity_triggered
        else f"{salt_emoji} เกลือสะสม: **{pity_now}/{PITY_TARGET} ครั้ง** (ครบ {PITY_TARGET} ครั้ง ได้ {PITY_REWARD_NAME})"
    )
    desc = f"{lines}\n\n{pity_line}\n💎 คงเหลือ: **{get_rp(user_id)} RP**"

    done_emb = discord.Embed(
        title="🎉 ยินดีด้วย คุณได้รับ",
        description=desc,
        color=0x2ECC71,
    )
    done_emb.set_footer(text=f"ข้อความนี้จะหายไปอัตโนมัติใน {int(RESULT_AUTO_DELETE_SECONDS)} วินาที")
    await interaction.edit_original_response(embed=done_emb)

    await asyncio.sleep(RESULT_AUTO_DELETE_SECONDS)
    try:
        await interaction.delete_original_response()
    except discord.HTTPException:
        pass


class RpGachaView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="สุ่ม 1 ครั้ง (10 RP)", style=discord.ButtonStyle.primary, emoji="🎲", custom_id="starblock:rp_1")
    async def spin1(self, interaction: discord.Interaction, button: discord.ui.Button):
        await execute_rp_spin(interaction, 1, RP_COST_1)

    @discord.ui.button(label="สุ่ม 5 ครั้ง (50 RP)", style=discord.ButtonStyle.success, emoji="🔥", custom_id="starblock:rp_5")
    async def spin5(self, interaction: discord.Interaction, button: discord.ui.Button):
        await execute_rp_spin(interaction, 5, RP_COST_5)

    @discord.ui.button(label="เช็ก RP", style=discord.ButtonStyle.secondary, emoji="💎", custom_id="starblock:rp_bal")
    async def rp_bal(self, interaction: discord.Interaction, button: discord.ui.Button):
        pity_now = get_pity(interaction.user.id)
        salt_emoji = format_reward_emoji(interaction.client, RP_REWARDS[0])
        await interaction.response.send_message(
            f"💎 RP คงเหลือ: **{get_rp(interaction.user.id)} RP**\n"
            f"{salt_emoji} เกลือสะสม: **{pity_now}/{PITY_TARGET} ครั้ง** (ครบ {PITY_TARGET} ครั้ง ได้ {PITY_REWARD_NAME})",
            ephemeral=True,
        )


class OrderDoneView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="ให้ของ / ยศเรียบร้อยแล้ว", style=discord.ButtonStyle.success, emoji="📦", custom_id="starblock:order_done")
    async def mark_done(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not is_admin(interaction.user):
            await interaction.response.send_message("❌ เฉพาะทีมงาน/แอดมินเท่านั้นที่กดปุ่มนี้ได้ครับ", ephemeral=True)
            return

        embed = interaction.message.embeds[0]
        embed.color = discord.Color.green()
        for idx, field in enumerate(embed.fields):
            if field.name == "📌 สถานะ":
                embed.set_field_at(idx, name="📌 สถานะ", value=f"✅ ให้ของ/ยศเรียบร้อยแล้ว โดย {interaction.user.mention}", inline=True)
                break

        await interaction.response.edit_message(embed=embed, view=None)


class BuyConfirmModal(discord.ui.Modal, title="🛒 สั่งซื้อสินค้า / ยศ"):
    mc_name = discord.ui.TextInput(
        label="ชื่อในเกม",
        placeholder="ใส่ชื่อตัวละครของคุณให้ถูกต้อง",
        max_length=50,
    )

    def __init__(self, item: dict):
        super().__init__()
        self.item = item

    async def on_submit(self, interaction: discord.Interaction):
        item = self.item
        mc_name_clean = self.mc_name.value.strip()

        if not is_valid_mc_name(mc_name_clean):
            await interaction.response.send_message(
                "❌ กรุณากรอกชื่อในเกมให้ถูกต้อง (ตัวอักษรภาษาอังกฤษ ตัวเลข หรือ `_` ความยาว 2-20 ตัว) ครับ",
                ephemeral=True,
            )
            return

        user_id = interaction.user.id
        async with get_user_lock(user_id):
            if not try_spend_balance(user_id, item["price"]):
                bal = get_balance(user_id)
                await interaction.response.send_message(
                    f"❌ ยอดเงินไม่พอ! รายการ **{item['name']}** ราคา **{item['price']} บาท** "
                    f"(คุณมี **{bal} บาท** — เติมเงินได้ที่ <#{TOPUP_CHANNEL_ID}>)",
                    ephemeral=True,
                )
                return

            new_bal = get_balance(user_id)
            db.execute(
                "INSERT INTO orders (user_id, mc_name, item_name, price, status) VALUES (?, ?, ?, ?, ?)",
                (user_id, mc_name_clean, item["name"], item["price"], "ยืนยันการซื้อแล้ว"),
            )
            db.commit()

        _, role_status_msg = await grant_discord_rank_role(interaction.guild, user_id, item["id"])

        order_log = interaction.client.get_channel(ORDER_LOG_CHANNEL_ID)
        if order_log:
            log_embed = discord.Embed(title="🧾 บันทึกการซื้อสินค้า / ยศ", color=0x5865F2)
            log_embed.add_field(name="👤 ผู้ซื้อ", value=f"{interaction.user.mention} (`{user_id}`)", inline=False)
            log_embed.add_field(name="🎮 ชื่อในเกม", value=f"**`{mc_name_clean}`**", inline=True)
            log_embed.add_field(name="🎁 รายการที่ซื้อ", value=f"**{item['name']}**", inline=True)
            log_embed.add_field(name="💵 ราคา", value=f"**{item['price']} บาท**", inline=True)
            log_embed.add_field(name="💰 ยอดคงเหลือ", value=f"**{new_bal} บาท**", inline=True)
            if role_status_msg:
                log_embed.add_field(name="🏅 ยศในดิสคอร์ด", value=role_status_msg, inline=True)
            log_embed.add_field(name="📌 สถานะ", value="✅ ยืนยันการซื้อแล้ว (รอแอดของ/ยศในเกม)", inline=True)
            log_embed.set_footer(text=f"© {SHOP_NAME} • บันทึกการซื้อสินค้า")
            await order_log.send(content=f"<@&{ADMIN_ROLE_ID}>", embed=log_embed, view=OrderDoneView())

        role_line = f"\n• **สถานะยศดิสคอร์ด:** {role_status_msg}" if role_status_msg else ""
        await interaction.response.send_message(
            f"✅ **ซื้อสำเร็จ!**\n"
            f"• **รายการ:** {item['name']} ({item['price']} บาท)\n"
            f"• **ชื่อในเกม:** `{mc_name_clean}`\n"
            f"• **ยอดเงินคงเหลือ:** **{new_bal} บาท**{role_line}\n"
            f"หากเกิดปัญหาโปรดแจ้งปัญหาได้ที่ <#{SUPPORT_CHANNEL_ID}>",
            ephemeral=True,
        )


def build_shop_select(client: discord.Client) -> discord.ui.Select:
    options = [
        discord.SelectOption(
            label=f"{item['name']} ({item['price']}฿)",
            description=f"ราคา {item['price']} บาท — {item['desc']}"[:100],
            value=item["id"],
            emoji=resolve_emoji(client, item),
        )
        for item in SHOP_ITEMS
    ]

    class ShopSelect(discord.ui.Select):
        def __init__(self):
            super().__init__(
                placeholder="🛒 เลือกสินค้าหรือยศที่ต้องการซื้อ...",
                min_values=1,
                max_values=1,
                options=options,
                custom_id="starblock:shop_select",
            )

        async def callback(self, interaction: discord.Interaction):
            if interaction.channel_id != SHOP_CHANNEL_ID:
                await interaction.response.send_message(
                    f"❌ กรุณาเลือกซื้อสินค้าในห้อง <#{SHOP_CHANNEL_ID}> เท่านั้นครับ",
                    ephemeral=True,
                )
                return

            selected_id = self.values[0]
            item = next((x for x in SHOP_ITEMS if x["id"] == selected_id), None)
            if not item:
                await interaction.response.send_message("❌ ไม่พบสินค้านี้", ephemeral=True)
                return

            bal = get_balance(interaction.user.id)
            if bal < item["price"]:
                await interaction.response.send_message(
                    f"❌ ยอดเงินไม่พอ! รายการ **{item['name']}** ราคา **{item['price']} บาท** "
                    f"(คุณมี **{bal} บาท** — เติมเงินได้ที่ <#{TOPUP_CHANNEL_ID}>)",
                    ephemeral=True,
                )
                return

            await interaction.response.send_modal(BuyConfirmModal(item))

    return ShopSelect()


class ShopView(discord.ui.View):
    def __init__(self, client: discord.Client):
        super().__init__(timeout=None)
        self.add_item(build_shop_select(client))


# ==========================================
# Client & Slash Commands
# ==========================================
class StarblockCommandTree(app_commands.CommandTree):
    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.type == discord.InteractionType.application_command and interaction.command is not None:
            asyncio.create_task(log_command_usage(interaction))
        return True


class StarblockUnifiedBot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        intents.voice_states = True
        super().__init__(intents=intents, application_id=APP_ID or None)
        self.tree = StarblockCommandTree(self)
        self._voice_cleaner_task: asyncio.Task[Any] | None = None
        self._commands_synced = False

    async def setup_hook(self):
        self.add_view(TopupView())
        self.add_view(ApproveSlipView())
        self.add_view(ApproveAngpaoView())
        self.add_view(TicketCloseView())
        self.add_view(OrderDoneView())
        self.add_view(RankInfoView())
        self.add_view(RpShopView())
        self.add_view(RpGachaView())
        self.add_view(VoiceRoomPanelView())
        self.add_view(IntroStickyView())
        self.add_dynamic_items(RateButton, ViewReviewsButton)

        top_donator.setup_top_donator(self, self.tree)

        self._voice_cleaner_task = asyncio.create_task(empty_voice_room_cleaner(self))

        if not self._commands_synced:
            await self.tree.sync()
            self._commands_synced = True

    async def on_ready(self):
        self.add_view(ShopView(self))
        await sync_managed_voice_rooms(self)
        logger.info("Bot online: %s (guilds=%d)", self.user, len(self.guilds))

    async def on_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ):
        now = time.time()
        async with voice_lock:
            for vc_state in (before, after):
                if vc_state.channel and vc_state.channel.id not in PROTECTED_VOICE_CHANNEL_IDS:
                    if isinstance(vc_state.channel, discord.VoiceChannel):
                        if VOICE_CATEGORY_ID and vc_state.channel.category_id != VOICE_CATEGORY_ID:
                            continue
                        info = managed_voice_rooms.setdefault(
                            vc_state.channel.id,
                            {
                                "owner_id": 0,
                                "mode": "scanned",
                                "empty_since": None,
                                "created_at": now,
                            },
                        )
                        info["empty_since"] = (
                            None
                            if count_human_members(vc_state.channel) > 0
                            else (info.get("empty_since") or now)
                        )

    async def on_message(self, message: discord.Message):
        if message.author.bot:
            return

        if await handle_anti_spam(self, message):
            return

        if INTRO_CHANNEL_ID and message.channel.id == INTRO_CHANNEL_ID and not is_admin(message.author):
            try:
                await message.delete()
            except discord.HTTPException:
                pass
            if isinstance(message.channel, discord.abc.Messageable):
                try:
                    await message.channel.send(
                        f"🪪 {message.author.mention} กรุณากดปุ่ม **กดกรอกแนะนำตัว** ด้านล่างแทนการพิมพ์ข้อความครับ",
                        delete_after=8,
                    )
                except discord.HTTPException:
                    pass
                await refresh_sticky_intro_button(self, message.channel)

        ticket_info = active_tickets.get(message.channel.id)
        if not ticket_info:
            return

        if message.author.id != ticket_info["user_id"]:
            return

        image_attachments = [
            att for att in message.attachments if att.content_type and att.content_type.startswith("image/")
        ]
        if not image_attachments:
            return

        slip_att = image_attachments[0]
        amount = ticket_info["amount"]
        mc_name = ticket_info["mc_name"]

        wait_msg = await message.reply("⏳ กำลังดำเนินการ โปรดรอ 5-10 นาที")

        slip_check_channel = self.get_channel(SLIP_CHECK_CHANNEL_ID)
        if slip_check_channel is None:
            try:
                slip_check_channel = await self.fetch_channel(SLIP_CHECK_CHANNEL_ID)
            except Exception as e:
                logger.warning("Slip check channel lookup failed (%s): %s", SLIP_CHECK_CHANNEL_ID, e)
                await wait_msg.edit(content=f"⚠️ ส่งสลิปไม่สำเร็จ: บอทหาห้องตรวจสลิปไม่เจอ (`{e}`)")
                return

        try:
            check_embed = discord.Embed(title="🧾 รายการสลิป", color=0xFEE75C)
            check_embed.add_field(name="👤 ผู้เติม", value=f"{message.author.mention} (`{message.author.id}`)", inline=False)
            check_embed.add_field(name="🎮 ชื่อในเกม", value=f"**`{mc_name}`**", inline=True)
            check_embed.add_field(name="💵 ยอดที่แจ้ง", value=f"**{amount:.2f} บาท**", inline=True)
            check_embed.add_field(name="📌 สถานะ", value="⏳ กำลังดำเนินการ โปรดรอ 5-10 นาที", inline=False)
            check_embed.set_footer(text=f"{message.author.id}|{amount}|{message.channel.id}")

            file_to_send = await slip_att.to_file()
            check_embed.set_image(url=f"attachment://{file_to_send.filename}")
            await slip_check_channel.send(
                content=f"<@&{ADMIN_ROLE_ID}> สลิปจากห้อง {message.channel.mention}",
                embed=check_embed,
                file=file_to_send,
                view=ApproveSlipView(),
            )
            await wait_msg.edit(content="⏳ กำลังดำเนินการ โปรดรอ 5-10 นาที")
        except Exception as e:
            logger.warning("Failed to forward slip to check channel: %s", e)
            await wait_msg.edit(content=f"⚠️ บอทส่งสลิปเข้าห้องตรวจสลิปไม่ได้ (เช็กสิทธิ์บอทในห้องตรวจสลิป): `{e}`")


bot = StarblockUnifiedBot()


@bot.tree.command(name="give_money", description="เสก/เพิ่มยอดเงิน (บาท) ให้ผู้เล่น (เฉพาะทีมงาน)")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(member="ผู้เล่นที่ต้องการเสกเงิน", amount="จำนวนเงิน (บาท)")
async def give_money(interaction: discord.Interaction, member: discord.Member, amount: int):
    if not is_admin(interaction.user):
        await interaction.response.send_message("❌ เฉพาะทีมงาน/แอดมินเท่านั้นที่ใช้คำสั่งนี้ได้ครับ", ephemeral=True)
        return
    if amount <= 0:
        await interaction.response.send_message("❌ กรุณาระบุจำนวนเงินที่มากกว่า 0 ครับ", ephemeral=True)
        return

    async with get_user_lock(member.id):
        add_balance(member.id, amount)
        new_bal = get_balance(member.id)

    await interaction.response.send_message(
        f"✅ เสกเงินให้ {member.mention} จำนวน **+{amount:,} บาท** แล้ว (ยอดคงเหลือ: **{new_bal:,} บาท**)",
        ephemeral=True,
    )


@bot.tree.command(name="give_rp", description="เสก/เพิ่มพ้อย (RP) ให้ผู้เล่น (เฉพาะทีมงาน)")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(member="ผู้เล่นที่ต้องการเสกพ้อย", amount="จำนวนพ้อย (RP)")
async def give_rp(interaction: discord.Interaction, member: discord.Member, amount: int):
    if not is_admin(interaction.user):
        await interaction.response.send_message("❌ เฉพาะทีมงาน/แอดมินเท่านั้นที่ใช้คำสั่งนี้ได้ครับ", ephemeral=True)
        return
    if amount <= 0:
        await interaction.response.send_message("❌ กรุณาระบุจำนวนพ้อยที่มากกว่า 0 ครับ", ephemeral=True)
        return

    async with get_user_lock(member.id):
        add_rp(member.id, amount)
        new_rp = get_rp(member.id)

    await interaction.response.send_message(
        f"✅ เสกพ้อยให้ {member.mention} จำนวน **+{amount:,} RP** แล้ว (RP คงเหลือ: **{new_rp:,} RP**)",
        ephemeral=True,
    )


@bot.tree.command(name="reset_money", description="ล้างยอดเงิน (บาท) ของผู้เล่นที่ระบุ")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(member="ผู้เล่นที่ต้องการล้างยอดเงิน")
async def reset_money(interaction: discord.Interaction, member: discord.Member):
    if not is_admin(interaction.user):
        await interaction.response.send_message("❌ เฉพาะแอดมินเท่านั้นที่ใช้คำสั่งนี้ได้ครับ", ephemeral=True)
        return

    async with get_user_lock(member.id):
        old_bal = get_balance(member.id)
        set_balance(member.id, 0)

    await interaction.response.send_message(
        f"✅ ล้างยอดเงินของ {member.mention} เรียบร้อยแล้ว (เดิม **{old_bal} บาท** -> **0 บาท**)",
        ephemeral=True,
    )


@bot.tree.command(name="reset_rp", description="ล้างพ้อย (RP) ของผู้เล่นที่ระบุ")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(member="ผู้เล่นที่ต้องการล้างพ้อย (RP)")
async def reset_rp(interaction: discord.Interaction, member: discord.Member):
    if not is_admin(interaction.user):
        await interaction.response.send_message("❌ เฉพาะแอดมินเท่านั้นที่ใช้คำสั่งนี้ได้ครับ", ephemeral=True)
        return

    async with get_user_lock(member.id):
        old_rp = get_rp(member.id)
        set_rp(member.id, 0)

    await interaction.response.send_message(
        f"✅ ล้างพ้อย (RP) ของ {member.mention} เรียบร้อยแล้ว (เดิม **{old_rp} RP** -> **0 RP**)",
        ephemeral=True,
    )


@bot.tree.command(name="reset_all_wallet", description="ล้างทั้งเงิน (บาท) และพ้อย (RP) ของผู้เล่นที่ระบุ")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(member="ผู้เล่นที่ต้องการล้างข้อมูลทั้งหมด")
async def reset_all_wallet(interaction: discord.Interaction, member: discord.Member):
    if not is_admin(interaction.user):
        await interaction.response.send_message("❌ เฉพาะแอดมินเท่านั้นที่ใช้คำสั่งนี้ได้ครับ", ephemeral=True)
        return

    async with get_user_lock(member.id):
        old_bal = get_balance(member.id)
        old_rp = get_rp(member.id)
        set_balance(member.id, 0)
        set_rp(member.id, 0)

    await interaction.response.send_message(
        f"✅ ล้างข้อมูลกระเป๋าทั้งหมดของ {member.mention} เรียบร้อยแล้ว\n"
        f"• **เงิน:** {old_bal} บาท -> **0 บาท**\n"
        f"• **พ้อย:** {old_rp} RP -> **0 RP**",
        ephemeral=True,
    )


@bot.tree.command(name="reviewboard", description="Post or refresh your staff review board (one board per staff)")
@app_commands.describe(motto="Motto displayed on the review board.")
async def reviewboard(interaction: discord.Interaction, motto: str) -> None:
    if not is_review_staff(interaction.user):
        await interaction.response.send_message(
            "เฉพาะทีมงานเท่านั้นนะ",
            ephemeral=True,
        )
        return

    if interaction.channel is None or not isinstance(interaction.channel, discord.TextChannel):
        await interaction.response.send_message(
            "Cannot post review board in this channel.",
            ephemeral=True,
        )
        return

    data = load_review_data()
    staff_key = str(interaction.user.id)
    board = data["sb"].get(staff_key)

    if isinstance(board, dict):
        board["motto"] = motto
    else:
        board = {
            "motto": motto,
            "color": random.choice(COLORS),
        }
        data["sb"][staff_key] = board

    save_review_data(data)
    votes = data["sr"].get(staff_key, {})
    if not isinstance(votes, dict):
        votes = {}

    await interaction.response.send_message(
        "✅ โพสต์หรืออัปเดตบอร์ดเรียบร้อยแล้ว",
        ephemeral=True,
    )
    await interaction.channel.send(
        embed=build_review_board_embed(interaction.user, board, votes),
        view=build_review_board_view(interaction.user.id),
    )


@bot.tree.command(name="unblock_topup", description="ปลดล็อกและล้างประวัติโทษเติมเงินให้ผู้เล่น")
@app_commands.default_permissions(administrator=True)
@app_commands.describe(member="ผู้เล่นที่ต้องการปลดล็อก")
async def unblock_topup(interaction: discord.Interaction, member: discord.Member):
    async with get_user_lock(member.id):
        _reset_penalty_row(member.id)
    await interaction.response.send_message(
        f"✅ ปลดล็อกและล้างประวัติโทษเติมเงินให้ {member.mention} เรียบร้อยแล้วครับ",
        ephemeral=True,
    )


@bot.tree.command(name="setup_topup", description="ส่งแผงปุ่มเติมเงินลงห้องเติมเงิน (เปิดทริกเก็ตส่วนตัว)")
@app_commands.default_permissions(administrator=True)
async def setup_topup(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    target_channel = interaction.client.get_channel(TOPUP_CHANNEL_ID) or interaction.channel

    embed = discord.Embed(title=f"💳 {SHOP_NAME} — เติมเงิน (TOP-UP)", color=0x2B2D31)
    embed.add_field(
        name="┃ วิธีเติมเงิน",
        value=(
            f"1. กดปุ่ม **[ 💳 เติมเงิน ]** ด้านล่าง และกรอกจำนวนเงิน (ขั้นต่ำ **{MIN_TOPUP} บาท**) พร้อมชื่อในเกม\n"
            "2. บอทจะเปิดห้องทริกเก็ตส่วนตัวพร้อม QR Code ให้คุณ\n"
            "3. ส่งรูปสลิปในห้องทริกเก็ต และรอระบบดำเนินการ\n"
            "หรือกดปุ่ม **[ 🧧 เติมอั่งเปา ]** เพื่อส่งลิงก์ซองอั่งเปา"
        ),
        inline=False,
    )
    embed.set_footer(text=f"© {SHOP_NAME} • STARBLOCKTOWN SMP")
    if BANNER_URL:
        embed.set_image(url=BANNER_URL)

    await target_channel.send(embed=embed, view=TopupView())
    await interaction.followup.send(f"✅ ส่งแผงเติมเงินไปที่ {target_channel.mention} เรียบร้อยแล้วครับ", ephemeral=True)


@bot.tree.command(name="setup_shop", description="ส่งแผงรายการสินค้าและยศลงห้องสินค้า")
@app_commands.default_permissions(administrator=True)
async def setup_shop(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    target_channel = interaction.client.get_channel(SHOP_CHANNEL_ID) or interaction.channel

    embed = discord.Embed(title=f"🛒 {SHOP_NAME} — ร้านค้าสินค้าและยศ", color=0x3BA55D)
    embed.add_field(
        name="┃ วิธีซื้อและดูความสามารถยศ",
        value=(
            f"1. เติมเงินได้ที่ห้อง <#{TOPUP_CHANNEL_ID}>\n"
            "2. กดเมนู **📖 เลือกยศเพื่อดูความสามารถ...** เพื่ออ่านรายละเอียดยศ\n"
            "3. กดเมนู **🛒 เลือกสินค้าหรือยศที่ต้องการซื้อ...** เพื่อสั่งซื้อทันที"
        ),
        inline=False,
    )
    embed.add_field(
        name="┃ คำแนะนำก่อนสั่งซื้อ",
        value="⚠️ กรุณา **ออนไลน์อยู่ในเกม** ขณะสั่งซื้อด้วยนะครับ หากไม่ออนไลน์ของจะไม่เข้าตัว",
        inline=False,
    )
    embed.set_footer(text=f"© {SHOP_NAME} • STARBLOCKTOWN SMP")
    if SHOP_BANNER_URL:
        embed.set_image(url=SHOP_BANNER_URL)

    await target_channel.send(embed=embed)
    await target_channel.send(view=RankInfoView())
    await target_channel.send(view=ShopView(interaction.client))
    await target_channel.send(view=RpShopView())
    await interaction.followup.send(f"✅ ส่งแผงสินค้าและเมนูยศไปที่ {target_channel.mention} เรียบร้อยแล้วครับ", ephemeral=True)


@bot.tree.command(name="setup_gacha", description="ส่งแผงสุ่มของด้วย RP")
@app_commands.default_permissions(administrator=True)
async def setup_gacha(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    ch = interaction.client.get_channel(GACHA_CHANNEL_ID) or interaction.channel
    e_book = format_reward_emoji(interaction.client, RP_REWARDS[9])
    e_nether = format_reward_emoji(interaction.client, RP_REWARDS[8])
    e_netherite = format_reward_emoji(interaction.client, RP_REWARDS[7])
    e_reroll = format_reward_emoji(interaction.client, RP_REWARDS[6])
    e_charm = format_reward_emoji(interaction.client, RP_REWARDS[5])
    e_money = format_reward_emoji(interaction.client, RP_REWARDS[4])
    e_elytra = format_reward_emoji(interaction.client, RP_REWARDS[3])
    e_diamond = format_reward_emoji(interaction.client, RP_REWARDS[2])
    e_level = format_reward_emoji(interaction.client, RP_REWARDS[1])
    e_salt = format_reward_emoji(interaction.client, RP_REWARDS[0])

    emb = discord.Embed(
        title=f"🎁 {SHOP_NAME} — สุ่มของ RP",
        description=(
            "**🏆 อันดับของรางวัล**\n"
            f"1. {e_book} **สมุด 3x3** (1.5%)\n"
            f"2. {e_nether} **เนเธอร์สตาร์** (1.5%)\n"
            f"3. {e_netherite} **เนเธอร์ไรท์** (3.0%)\n"
            f"4. {e_reroll} **หมุนได้อีกรอบ** (3.0%)\n"
            f"5. {e_charm} **เครื่องราง** (3.0%)\n"
            f"6. {e_money} **เงินสตาร์** (8.0%)\n"
            f"7. {e_elytra} **ปีก Elytra** (14.0%)\n"
            f"8. {e_diamond} **เพชร** (15.0%)\n"
            f"9. {e_level} **Level 10** (16.0%)\n"
            f"10. {e_salt} **เกลือ** (35.0%)"
        ),
        color=0x9B59B6,
    )
    await ch.send(embed=emb, view=RpGachaView())
    await interaction.followup.send(f"✅ ส่งแผงสุ่ม RP ไปที่ {ch.mention} แล้วครับ", ephemeral=True)


@bot.tree.command(name="setup_voice", description="ส่งแผงเลือกโหมดสร้าง Voice Channel")
async def setup_voice(interaction: discord.Interaction):
    panel_ch = interaction.client.get_channel(VOICE_PANEL_CHANNEL_ID) or interaction.channel
    if not isinstance(panel_ch, discord.abc.Messageable):
        await interaction.response.send_message("❌ ไม่พบห้องสำหรับส่งแผงครับ", delete_after=ROOM_NOTICE_DELETE_SECONDS)
        return

    embed = discord.Embed(
        title="🎙️ สร้างห้องพูดคุย (Voice Channel)",
        description=(
            "เลือกโหมดการสร้างห้องจากเมนูด้านล่าง:\n"
            "• **1. อยู่คนเดียว** — เข้าได้เฉพาะคุณ\n"
            "• **2. กำหนดเพื่อนเข้าได้** — เลือกเพื่อนให้เข้าได้\n"
            "• **3. ล็อกเป็นส่วนตัว** — ล็อกไว้ก่อน\n"
            "• **4. เปิดให้คนเข้าทั้งดิส** — เข้าได้ทุกคน\n\n"
            f"📌 สร้างได้สูงสุด **{MAX_VOICE_ROOMS_PER_USER} ห้อง/บัญชี** และถ้าไม่มีคนอยู่ครบ **1 ชม.** ระบบจะลบห้องให้อัตโนมัติ"
        ),
        color=0x5865F2,
    )
    await panel_ch.send(embed=embed, view=VoiceRoomPanelView())
    await interaction.response.send_message(
        f"✅ ส่งแผงสร้างห้องเสียงไปที่ {panel_ch.mention} แล้วครับ",
        delete_after=ROOM_NOTICE_DELETE_SECONDS,
    )


@bot.tree.command(name="setup_intro", description="ส่งปุ่มแนะนำตัวผู้เล่น (ปักล่างสุดของห้องตลอดเวลา)")
async def setup_intro(interaction: discord.Interaction):
    intro_ch = interaction.client.get_channel(INTRO_CHANNEL_ID) or interaction.channel
    if not isinstance(intro_ch, discord.abc.Messageable):
        await interaction.response.send_message("❌ ไม่พบห้องแนะนำตัวครับ", delete_after=10)
        return

    await refresh_sticky_intro_button(interaction.client, intro_ch)
    await interaction.response.send_message(
        f"✅ ส่งปุ่มแนะนำตัวไปที่ {intro_ch.mention} เรียบร้อยแล้วครับ",
        delete_after=10,
    )


if not TOKEN:
    raise RuntimeError("Missing TOKEN environment variable.")

bot.run(TOKEN)
