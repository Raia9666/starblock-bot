import asyncio
import calendar
import datetime as dt
import logging
import math
import os
import sqlite3
import time
from io import BytesIO
from pathlib import Path
from typing import Any

import discord
from discord import app_commands
from PIL import Image, ImageDraw, ImageFont, ImageSequence

# ==========================================
# ตั้งค่าห้อง และไฟล์
# ==========================================
TOP_DONATOR_CHANNEL_ID = 1578289876695130255  # ห้อง Top
TOPUP_LOG_CHANNEL_ID = 1577719763851939901    # ห้องบันทึกการเติม
COMMAND_LOG_CHANNEL_ID = 1571820453180211260  # ห้องบันทึกคำสั่ง
ADMIN_ROLE_ID = 1578049931627724800

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "top_donator_test.db"
OUTPUT_PATH = BASE_DIR / "result.gif"

MAX_DISCORD_GIF_BYTES = 10 * 1024 * 1024
MAX_GIF_WIDTH = 640
MAX_GIF_FRAMES = 45

# ==========================================
# จุดแก้เหรียญอันดับรวม (คง 5, 5 ไว้ตามที่ตั้ง)
# ==========================================
BADGE_OFFSET_X = 5
BADGE_OFFSET_Y = 5

# ==========================================
# จุดแก้เหรียญอันดับ 1 (อันกลาง) เท่านั้น (ค่าลบ = ซ้าย/ขึ้น, ค่าบวก = ขวา/ลง)
# ==========================================
RANK1_BADGE_OFFSET_X = 5
RANK1_BADGE_OFFSET_Y = 0

# ==========================================
# จุดขยับตัวอักษร (ชื่อ + ยอดเงิน) ขึ้น/ลง (ค่าลบ = เลื่อนขึ้น, ค่าบวก = เลื่อนลง)
# ==========================================
TEXT_OFFSET_Y = 0  # <-- ปรับเพิ่มได้อีกถ้าอยากขยับทั้งชื่อและยอดเงินขึ้น/ลง (เช่น -5, +5)

TEMPLATE_CANDIDATES = [
    str(BASE_DIR / "template.gif"),
    "template.gif",
    "./template.gif",
    "/storage/emulated/0/Download/template.gif",
    "/sdcard/Download/template.gif",
]


def find_template_path() -> str | None:
    for p in TEMPLATE_CANDIDATES:
        if os.path.exists(p) and os.path.isfile(p):
            return p
    return None


# ==========================================
# สีเหรียญ และพิกัด 3 อันดับบนภาพ
# ==========================================
RANK_BADGE_THEME = {
    1: {
        "outer_dark": "#78350F",
        "mid_metal": "#F59E0B",
        "bright_metal": "#FDE047",
        "medal_bg": "#FACC15",
        "medal_inner": "#CA8A04",
        "ribbon": "#D97706",
        "ribbon_edge": "#FEF08A",
        "scale": 1.06,
    },
    2: {
        "outer_dark": "#1E3A5F",
        "mid_metal": "#60A5FA",
        "bright_metal": "#BAE6FD",
        "medal_bg": "#93C5FD",
        "medal_inner": "#3B82F6",
        "ribbon": "#3B82F6",
        "ribbon_edge": "#E0F2FE",
        "scale": 1.0,
    },
    3: {
        "outer_dark": "#431407",
        "mid_metal": "#C2410C",
        "bright_metal": "#FB923C",
        "medal_bg": "#EA580C",
        "medal_inner": "#9A3412",
        "ribbon": "#B45309",
        "ribbon_edge": "#FED7AA",
        "scale": 1.0,
    },
}

VISUAL_SLOTS = [
    # ขยับ name_y และ amt_y ขึ้นนิดนึงให้อยู่กลางกรอบไม่โดนขอบล่าง
    {"rank_target": 2, "x": 0.21, "y": 0.48, "name_y": 0.710, "amt_y": 0.760},
    {"rank_target": 1, "x": 0.50, "y": 0.47, "name_y": 0.708, "amt_y": 0.758},
    {"rank_target": 3, "x": 0.79, "y": 0.48, "name_y": 0.708, "amt_y": 0.758},
]

# ==========================================
# ฟอนต์ไทย / อังกฤษ
# ==========================================
THAI_FONT_CANDIDATES = [
    str(BASE_DIR / "Kanit-Bold.ttf"),
    "Kanit-Bold.ttf",
    "/storage/emulated/0/Download/Kanit-Bold.ttf",
    "NotoSansThai-Bold.ttf",
    "Sarabun-Bold.ttf",
    "thai_font.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansThai-Bold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansThai-Bold.ttf",
    "/system/fonts/NotoSansThai-Bold.ttf",
    "/system/fonts/NotoSansThai-Regular.ttf",
    "/system/fonts/NotoSansThaiUI-Bold.ttf",
]

LATIN_FONT_CANDIDATES = [
    str(BASE_DIR / "Kanit-Bold.ttf"),
    "Kanit-Bold.ttf",
    "/storage/emulated/0/Download/Kanit-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/system/fonts/Roboto-Bold.ttf",
    "/system/fonts/Roboto-Regular.ttf",
    "/system/fonts/DroidSans-Bold.ttf",
    "/system/fonts/DroidSans.ttf",
]

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-8s | %(message)s")
logger = logging.getLogger("top_donator")
top_board_lock = asyncio.Lock()

_font_cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}
_thai_font_path: str | None = None
_latin_font_path: str | None = None
_scheduler_task: asyncio.Task[Any] | None = None


def is_top_admin(member: discord.abc.User) -> bool:
    if not isinstance(member, discord.Member):
        return False
    if member.guild_permissions.administrator:
        return True
    if ADMIN_ROLE_ID and member.get_role(ADMIN_ROLE_ID) is not None:
        return True
    return False


def _find_first_font(candidates: list[str], sample_ch: str) -> str | None:
    for p in candidates:
        if os.path.exists(p):
            try:
                f = ImageFont.truetype(p, 24)
                m = f.getmask(sample_ch)
                if m.size[0] > 0 and m.size[1] > 0:
                    return p
            except Exception:
                continue
    for p in candidates:
        if os.path.exists(p):
            try:
                ImageFont.truetype(p, 24)
                return p
            except Exception:
                continue
    return None


def _ensure_fonts_ready() -> None:
    global _thai_font_path, _latin_font_path
    if _thai_font_path is None:
        _thai_font_path = _find_first_font(THAI_FONT_CANDIDATES, "ก")
    if _latin_font_path is None:
        _latin_font_path = _find_first_font(LATIN_FONT_CANDIDATES, "1")


def _get_font_for_script(is_thai: bool, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    _ensure_fonts_ready()
    chosen_path = _thai_font_path if is_thai else _latin_font_path
    if not chosen_path:
        chosen_path = _latin_font_path or _thai_font_path
    if not chosen_path:
        return ImageFont.load_default()
    sz = max(10, int(size))
    key = (chosen_path, sz)
    f = _font_cache.get(key)
    if f is None:
        try:
            f = ImageFont.truetype(chosen_path, sz)
            _font_cache[key] = f
        except Exception:
            return ImageFont.load_default()
    return f


def _is_thai_char(ch: str) -> bool:
    return 0x0E00 <= ord(ch) <= 0x0E7F


def _build_runs(text: str, size: int) -> tuple[int, list[tuple[str, ImageFont.FreeTypeFont | ImageFont.ImageFont]]]:
    runs: list[tuple[str, ImageFont.FreeTypeFont | ImageFont.ImageFont]] = []
    total_w = 0
    for ch in text:
        if ch in (
            "\u0E31", "\u0E34", "\u0E35", "\u0E36", "\u0E37", "\u0E38", "\u0E39", "\u0E3A",
            "\u0E47", "\u0E48", "\u0E49", "\u0E4A", "\u0E4B", "\u0E4C", "\u0E4D", "\u0E4E",
        ):
            f = _get_font_for_script(True, size)
            if runs and runs[-1][1] == f:
                runs[-1] = (runs[-1][0] + ch, f)
            else:
                runs.append((ch, f))
            continue

        is_th = _is_thai_char(ch)
        f = _get_font_for_script(is_th, size)
        bbox = f.getbbox(ch)
        adv = max(0, int(bbox[2] - bbox[0])) if bbox else 0
        if adv == 0 and ch == " ":
            adv = max(4, size // 3)
        elif adv == 0:
            adv = max(6, size // 2)

        if runs and runs[-1][1] == f:
            runs[-1] = (runs[-1][0] + ch, f)
        else:
            runs.append((ch, f))
        total_w += adv
    return total_w, runs


def _fit_mixed_runs(text: str, max_width: int, start_size: int, min_size: int = 11):
    clean = (text or "").strip() or "-"
    size = start_size
    while size >= min_size:
        w, runs = _build_runs(clean, size)
        if w <= max_width:
            return runs
        size -= 1

    trimmed = clean
    while len(trimmed) > 1:
        trimmed = trimmed[:-1]
        cand = trimmed + "…"
        w, runs = _build_runs(cand, min_size)
        if w <= max_width:
            return runs

    _, runs = _build_runs(trimmed, min_size)
    return runs


def _draw_mixed_center(draw: ImageDraw.ImageDraw, cx: float, cy: float, runs, fill: str, outline: str = "#090D16", outline_w: int = 2):
    if not runs:
        return
    total_w = 0
    for seg, f in runs:
        bbox = f.getbbox(seg)
        total_w += max(0, int(bbox[2] - bbox[0])) if bbox else 0

    cur_x = cx - total_w / 2.0
    for seg, f in runs:
        bbox = f.getbbox(seg)
        seg_w = max(0, int(bbox[2] - bbox[0])) if bbox else 0
        for dx in range(-outline_w, outline_w + 1):
            for dy in range(-outline_w, outline_w + 1):
                if dx != 0 or dy != 0:
                    draw.text((cur_x + dx, cy + dy), seg, fill=outline, font=f, anchor="lm")
        draw.text((cur_x, cy), seg, fill=fill, font=f, anchor="lm")
        cur_x += seg_w


# ==========================================
# วาดโปรไฟล์วงกลม เหรียญอันดับ และเรนเดอร์ GIF
# ==========================================
def make_circular_avatar(avatar_bytes: bytes | None, size: int) -> Image.Image:
    size = max(16, int(size))
    if avatar_bytes:
        try:
            with Image.open(BytesIO(avatar_bytes)) as av:
                av_rgba = av.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
        except Exception:
            av_rgba = Image.new("RGBA", (size, size), (45, 50, 72, 255))
    else:
        av_rgba = Image.new("RGBA", (size, size), (45, 50, 72, 255))

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(av_rgba, (0, 0), mask)
    return out


def draw_rank_badge(draw: ImageDraw.ImageDraw, bx: float, by: float, radius: float, rank_num: int, theme: dict[str, Any]):
    rib_top = by + radius * 0.35
    rib_bot = by + radius * 2.05
    rib_notch = rib_bot - radius * 0.4

    left_rib = [
        (bx - radius * 0.72, rib_top),
        (bx - radius * 0.04, rib_top),
        (bx - radius * 0.12, rib_bot),
        (bx - radius * 0.45, rib_notch),
        (bx - radius * 0.85, rib_bot),
    ]
    right_rib = [
        (bx + radius * 0.04, rib_top),
        (bx + radius * 0.72, rib_top),
        (bx + radius * 0.85, rib_bot),
        (bx + radius * 0.45, rib_notch),
        (bx + radius * 0.12, rib_bot),
    ]
    draw.polygon([(x - 1, y + 2) for (x, y) in left_rib], fill=theme["outer_dark"])
    draw.polygon([(x + 1, y + 2) for (x, y) in right_rib], fill=theme["outer_dark"])
    draw.polygon(left_rib, fill=theme["ribbon"], outline=theme["ribbon_edge"])
    draw.polygon(right_rib, fill=theme["ribbon"], outline=theme["ribbon_edge"])

    draw.ellipse(
        (bx - radius * 0.30, by + radius * 0.58, bx + radius * 0.30, by + radius * 1.08),
        fill=theme["mid_metal"],
        outline=theme["outer_dark"],
        width=2,
    )
    draw.ellipse((bx - radius - 1, by - radius + 2, bx + radius + 1, by + radius + 3), fill=theme["outer_dark"])
    draw.ellipse((bx - radius, by - radius, bx + radius, by + radius), fill=theme["bright_metal"], outline=theme["outer_dark"], width=2)
    inner_r = radius * 0.75
    draw.ellipse((bx - inner_r, by - inner_r, bx + inner_r, by + inner_r), fill=theme["medal_bg"], outline=theme["medal_inner"], width=2)

    num_font = _get_font_for_script(False, max(14, int(radius * 1.15)))
    label = str(rank_num)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx != 0 or dy != 0:
                draw.text((bx + dx, by + dy), label, fill=theme["outer_dark"], font=num_font, anchor="mm")
    draw.text((bx, by), label, fill="#FFFFFF", font=num_font, anchor="mm")


def build_top_overlay(canvas_w: int, canvas_h: int, rank_entries: dict[int, dict[str, Any]]) -> Image.Image:
    overlay = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    base_circle_size = int(canvas_w * 0.130)
    max_label_w = int(canvas_w * 0.21)
    name_size = max(13, int(canvas_h * 0.035))
    amount_size = max(12, int(canvas_h * 0.031))

    for slot in VISUAL_SLOTS:
        rank_num = slot["rank_target"]
        theme = RANK_BADGE_THEME.get(rank_num, RANK_BADGE_THEME[3])
        avatar_size = max(24, int(base_circle_size * theme["scale"]))
        avatar_r = avatar_size / 2.0

        cx = canvas_w * slot["x"]
        cy = canvas_h * slot["y"]

        entry = rank_entries.get(rank_num)
        av_bytes = entry.get("avatar_bytes") if entry else None
        name_text = str(entry.get("name", "-")) if entry else "-"
        amount_text = str(entry.get("amount_text", "0 บาท")) if entry else "0 บาท"

        if av_bytes:
            circ_av = make_circular_avatar(av_bytes, avatar_size)
            overlay.paste(circ_av, (int(round(cx - avatar_size / 2.0)), int(round(cy - avatar_size / 2.0))), circ_av)

        badge_r = max(15.0, avatar_size * 0.155)
        angle = math.radians(-38)
        badge_dist = avatar_r + badge_r * 0.78
        rank1_x = RANK1_BADGE_OFFSET_X if rank_num == 1 else 0
        rank1_y = RANK1_BADGE_OFFSET_Y if rank_num == 1 else 0
        bx = cx + badge_dist * math.cos(angle) + BADGE_OFFSET_X + rank1_x
        by = cy + badge_dist * math.sin(angle) + BADGE_OFFSET_Y + rank1_y
        draw_rank_badge(draw, bx=bx, by=by, radius=badge_r, rank_num=rank_num, theme=theme)

        name_runs = _fit_mixed_runs(name_text, max_label_w, name_size, min_size=11)
        amt_runs = _fit_mixed_runs(amount_text, max_label_w, amount_size, min_size=10)

        name_y_px = canvas_h * slot["name_y"] + TEXT_OFFSET_Y
        amt_y_px = canvas_h * slot["amt_y"] + TEXT_OFFSET_Y
        _draw_mixed_center(draw, cx, name_y_px, name_runs, fill="#FFFFFF", outline="#090D16", outline_w=2)
        _draw_mixed_center(draw, cx, amt_y_px, amt_runs, fill=theme["bright_metal"], outline="#090D16", outline_w=2)

    return overlay


def _render_leaderboard_gif_sync(template_path: str, rank_entries: dict[int, dict[str, Any]]) -> tuple[bool, str]:
    try:
        _ensure_fonts_ready()
        with Image.open(template_path) as src_gif:
            orig_w, orig_h = src_gif.size
            if orig_w > MAX_GIF_WIDTH:
                scale = MAX_GIF_WIDTH / float(orig_w)
                target_w = MAX_GIF_WIDTH
                target_h = max(1, int(round(orig_h * scale)))
            else:
                target_w, target_h = orig_w, orig_h

            top_layer = build_top_overlay(target_w, target_h, rank_entries)
            raw_frames: list[tuple[Image.Image, int]] = []
            default_dur = int(src_gif.info.get("duration", 80) or 80)

            for frame in ImageSequence.Iterator(src_gif):
                duration = max(20, int(frame.info.get("duration", default_dur) or default_dur))
                rgba_frame = frame.convert("RGBA")
                if (rgba_frame.width, rgba_frame.height) != (target_w, target_h):
                    rgba_frame = rgba_frame.resize((target_w, target_h), Image.Resampling.BILINEAR)
                raw_frames.append((Image.alpha_composite(rgba_frame, top_layer).convert("RGB"), duration))

        if not raw_frames:
            return False, "template.gif ไม่มีเฟรมภาพ"

        if len(raw_frames) > MAX_GIF_FRAMES:
            step = len(raw_frames) / float(MAX_GIF_FRAMES)
            sampled: list[tuple[Image.Image, int]] = []
            idx_f = 0.0
            while int(idx_f) < len(raw_frames) and len(sampled) < MAX_GIF_FRAMES:
                start_i = int(idx_f)
                next_i = min(len(raw_frames), int(idx_f + step))
                seg_dur = sum(raw_frames[k][1] for k in range(start_i, max(start_i + 1, next_i)))
                sampled.append((raw_frames[start_i][0], max(40, seg_dur)))
                idx_f += step
            frames_to_save = sampled
        else:
            frames_to_save = raw_frames

        images = [img.copy() for img, _ in frames_to_save]
        durations = [dur for _, dur in frames_to_save]
        images[0].save(
            str(OUTPUT_PATH),
            save_all=True,
            append_images=images[1:],
            duration=durations,
            loop=0,
            disposal=2,
            optimize=True,
        )
        return True, "เรนเดอร์สำเร็จ"
    except Exception as exc:
        logger.exception("Render GIF failed")
        return False, f"เรนเดอร์พัง: {exc}"


# ==========================================
# ฐานข้อมูล ดึงอันดับ และส่งบันทึก/บอร์ด Top
# ==========================================
db = sqlite3.connect(str(DB_PATH), check_same_thread=False)
db.execute(
    "CREATE TABLE IF NOT EXISTS topup_history ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "user_id INTEGER NOT NULL, "
    "amount INTEGER NOT NULL, "
    "month_key TEXT NOT NULL, "
    "created_at REAL NOT NULL)"
)
db.execute("CREATE TABLE IF NOT EXISTS bot_state (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
db.commit()


def get_bot_state(key: str, default: str = "") -> str:
    row = db.execute("SELECT value FROM bot_state WHERE key = ?", (key,)).fetchone()
    return str(row[0]) if row else default


def set_bot_state(key: str, value: str) -> None:
    db.execute(
        "INSERT INTO bot_state (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = ?",
        (key, value, value),
    )
    db.commit()


def get_current_month_key() -> str:
    return dt.datetime.now().astimezone().strftime("%Y-%m")


def get_current_month_tag() -> str:
    return dt.datetime.now().astimezone().strftime("%m/%Y")


def record_topup_history(user_id: int, amount: int) -> int:
    if amount <= 0:
        return 0
    month_key = get_current_month_key()
    db.execute(
        "INSERT INTO topup_history (user_id, amount, month_key, created_at) VALUES (?, ?, ?, ?)",
        (user_id, int(amount), month_key, time.time()),
    )
    db.commit()
    row = db.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM topup_history WHERE user_id = ? AND month_key = ?",
        (user_id, month_key),
    ).fetchone()
    return int(row[0]) if row else int(amount)


def get_monthly_top_donators(month_key: str, limit: int = 3) -> list[tuple[int, int]]:
    rows = db.execute(
        "SELECT user_id, SUM(amount) AS total_amt "
        "FROM topup_history "
        "WHERE month_key = ? AND amount > 0 "
        "GROUP BY user_id "
        "ORDER BY total_amt DESC, user_id ASC "
        "LIMIT ?",
        (month_key, limit),
    ).fetchall()
    return [(int(r[0]), int(r[1])) for r in rows if r[1] and int(r[1]) > 0]


async def _send_to_channel(client: discord.Client, channel_id: int, embed: discord.Embed) -> None:
    if not channel_id:
        return
    ch = client.get_channel(channel_id)
    if ch is None:
        try:
            ch = await client.fetch_channel(channel_id)
        except Exception:
            ch = None
    if ch is not None and isinstance(ch, discord.abc.Messageable):
        try:
            await ch.send(embed=embed)
        except Exception:
            pass


async def send_topup_log(client: discord.Client, member: discord.Member, admin: discord.abc.User, amount: int, total_month: int):
    embed = discord.Embed(
        title="🧾 บันทึกการเติม / ยอด Top Donator",
        color=0xF59E0B,
        timestamp=dt.datetime.now().astimezone(),
    )
    embed.add_field(name="ผู้ได้รับยอด", value=f"{member.mention} (`{member.id}`)", inline=False)
    embed.add_field(name="ยอดที่เพิ่ม", value=f"**+{amount:,} บาท**", inline=True)
    embed.add_field(name="ยอดสะสมเดือนนี้", value=f"**{total_month:,} บาท**", inline=True)
    embed.add_field(name="ผู้ทำรายการ", value=f"{admin.mention}", inline=False)
    await _send_to_channel(client, TOPUP_LOG_CHANNEL_ID, embed)


async def send_command_log(client: discord.Client, user: discord.abc.User, command_text: str):
    embed = discord.Embed(
        title="📜 บันทึกการใช้คำสั่ง",
        color=0x3B82F6,
        timestamp=dt.datetime.now().astimezone(),
    )
    embed.add_field(name="ผู้ใช้งาน", value=f"{user.mention} (`{user.id}`)", inline=False)
    embed.add_field(name="คำสั่ง", value=f"`{command_text}`", inline=False)
    await _send_to_channel(client, COMMAND_LOG_CHANNEL_ID, embed)


async def fetch_rank_entries(client: discord.Client, guild: discord.Guild | None, top_entries: list[tuple[int, int]]):
    rank_entries: dict[int, dict[str, Any]] = {}
    for idx, (user_id, total_amt) in enumerate(top_entries[:3], start=1):
        target_user: discord.User | discord.Member | None = guild.get_member(user_id) if guild else None
        if target_user is None:
            target_user = client.get_user(user_id)
        if target_user is None:
            try:
                target_user = await client.fetch_user(user_id)
            except discord.HTTPException:
                target_user = None

        av_bytes: bytes | None = None
        if target_user is not None:
            try:
                av_bytes = await target_user.display_avatar.with_size(256).read()
            except Exception:
                av_bytes = None

        rank_entries[idx] = {
            "name": target_user.display_name if target_user else f"User {user_id}",
            "amount_text": f"{total_amt:,} บาท",
            "avatar_bytes": av_bytes,
        }
    return rank_entries


async def clear_old_top_donator_messages(client: discord.Client, channel: discord.abc.Messageable, clear_all_old: bool = True):
    last_id = get_bot_state("top_donator_last_msg_id", "")
    if last_id.isdigit():
        try:
            await (await channel.fetch_message(int(last_id))).delete()
        except Exception:
            pass

    if clear_all_old and hasattr(channel, "history"):
        try:
            async for msg in channel.history(limit=25):
                if client.user and msg.author.id == client.user.id:
                    if "TOP DONATOR" in (msg.content or "") or msg.attachments:
                        try:
                            await msg.delete()
                        except Exception:
                            pass
        except Exception:
            pass


async def publish_top_donator_board(client: discord.Client, guild: discord.Guild | None = None, clear_all_old: bool = True):
    async with top_board_lock:
        template_path = find_template_path()
        if not template_path:
            return False, f"ไม่พบไฟล์ template.gif (dir={BASE_DIR})"

        top_channel = client.get_channel(TOP_DONATOR_CHANNEL_ID)
        if top_channel is None:
            try:
                top_channel = await client.fetch_channel(TOP_DONATOR_CHANNEL_ID)
            except Exception as exc:
                return False, f"หาห้อง {TOP_DONATOR_CHANNEL_ID} ไม่เจอ: {exc}"

        if top_channel is None or not isinstance(top_channel, discord.abc.Messageable):
            return False, f"ห้อง {TOP_DONATOR_CHANNEL_ID} ส่งข้อความไม่ได้"

        month_key = get_current_month_key()
        month_tag = get_current_month_tag()
        target_guild = guild or (top_channel.guild if hasattr(top_channel, "guild") else None)
        rank_entries = await fetch_rank_entries(client, target_guild, get_monthly_top_donators(month_key, limit=3))
        rendered, render_msg = await asyncio.to_thread(_render_leaderboard_gif_sync, template_path, rank_entries)

        if not rendered:
            return False, render_msg

        if OUTPUT_PATH.exists() and OUTPUT_PATH.stat().st_size > MAX_DISCORD_GIF_BYTES:
            return False, "result.gif เกิน 10 MB"

        try:
            await clear_old_top_donator_messages(client, top_channel, clear_all_old=clear_all_old)
            sent_msg = await top_channel.send(
                content=f"**🏆 TOP DONATOR ประจำเดือน {month_tag}**",
                file=discord.File(str(OUTPUT_PATH), filename="result.gif"),
            )
            set_bot_state("top_donator_last_msg_id", str(sent_msg.id))
            return True, f"อัปเดตสำเร็จ ({os.path.basename(template_path)})"
        except Exception as exc:
            return False, f"ส่งไม่สำเร็จ: {exc}"


async def monthly_top_donator_scheduler(client: discord.Client):
    await client.wait_until_ready()
    while not client.is_closed():
        try:
            now = dt.datetime.now().astimezone()
            last_day = calendar.monthrange(now.year, now.month)[1]
            month_key = now.strftime("%Y-%m")
            if now.day == last_day and now.hour == 23 and now.minute >= 55:
                if get_bot_state("top_donator_auto_month", "") != month_key:
                    ok, _ = await publish_top_donator_board(client, clear_all_old=True)
                    if ok:
                        set_bot_state("top_donator_auto_month", month_key)
        except Exception:
            pass
        await asyncio.sleep(30)


# ==========================================
# คำสั่ง /addtop และ /updatetop สำหรับผูกเข้ากับ tree ของบอทหลัก
# ==========================================
def register_top_donator_commands(tree: app_commands.CommandTree) -> None:
    @tree.command(name="addtop", description="เพิ่มยอดเงินเข้า Top Donator และส่งบันทึกการเติม")
    @app_commands.default_permissions(administrator=True)
    @app_commands.describe(member="คนที่ต้องการเพิ่มยอดให้", amount="จำนวนเงิน (บาท)")
    async def addtop_cmd(interaction: discord.Interaction, member: discord.Member, amount: int):
        if not is_top_admin(interaction.user):
            await interaction.response.send_message("เฉพาะแอดมิน", ephemeral=True)
            return
        if amount <= 0:
            await interaction.response.send_message("ยอดต้องมากกว่า 0", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        total_month = record_topup_history(member.id, amount)
        await send_topup_log(interaction.client, member, interaction.user, amount, total_month)
        await send_command_log(interaction.client, interaction.user, f"/addtop member:{member.id} amount:{amount}")
        ok, msg = await publish_top_donator_board(interaction.client, interaction.guild, clear_all_old=True)
        await interaction.followup.send(
            f"✅ เพิ่มยอดให้ {member.mention} **+{amount:,} บาท** (รวมเดือนนี้ {total_month:,} บาท)\n"
            f"🧾 ส่งบันทึกการเติมเข้า <#{TOPUP_LOG_CHANNEL_ID}> แล้ว | {'✅' if ok else '⚠️'} {msg}",
            ephemeral=True,
        )

    @tree.command(name="updatetop", description="อัปเดต Top Donator")
    @app_commands.default_permissions(administrator=True)
    async def updatetop_cmd(interaction: discord.Interaction):
        if not is_top_admin(interaction.user):
            await interaction.response.send_message("เฉพาะแอดมิน", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        await send_command_log(interaction.client, interaction.user, "/updatetop")
        ok, msg = await publish_top_donator_board(interaction.client, interaction.guild, clear_all_old=True)
        await interaction.followup.send(f"{'✅' if ok else '⚠️'} {msg}", ephemeral=True)


def setup_top_donator(client: discord.Client, tree: app_commands.CommandTree) -> None:
    global _scheduler_task
    register_top_donator_commands(tree)
    if _scheduler_task is None or _scheduler_task.done():
        _scheduler_task = asyncio.create_task(monthly_top_donator_scheduler(client))

    "/storage/emulated/0/Download/Kanit-Bold.ttf",
    "NotoSansThai-Bold.ttf",
    "Sarabun-Bold.ttf",
    "thai_font.ttf",
    "/usr/share/fonts/truetype/noto/NotoSansThai-Bold.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansThai-Bold.ttf",
    "/system/fonts/NotoSansThai-Bold.ttf",
    "/system/fonts/NotoSansThai-Regular.ttf",
    "/system/fonts/NotoSansThaiUI-Bold.ttf",
]

LATIN_FONT_CANDIDATES = [
    "Kanit-Bold.ttf",
    "/storage/emulated/0/Download/Kanit-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/system/fonts/Roboto-Bold.ttf",
    "/system/fonts/Roboto-Regular.ttf",
    "/system/fonts/DroidSans-Bold.ttf",
    "/system/fonts/DroidSans.ttf",
]

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-8s | %(message)s")
logger = logging.getLogger("top_donator")
top_board_lock = asyncio.Lock()

_font_cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}
_thai_font_path: str | None = None
_latin_font_path: str | None = None


def is_top_admin(member: discord.abc.User) -> bool:
    if not isinstance(member, discord.Member):
        return False
    if member.guild_permissions.administrator:
        return True
    if ADMIN_ROLE_ID and member.get_role(ADMIN_ROLE_ID) is not None:
        return True
    return False


def _find_first_font(candidates: list[str], sample_ch: str) -> str | None:
    for p in candidates:
        if os.path.exists(p):
            try:
                f = ImageFont.truetype(p, 24)
                m = f.getmask(sample_ch)
                if m.size[0] > 0 and m.size[1] > 0:
                    return p
            except Exception:
                continue
    for p in candidates:
        if os.path.exists(p):
            try:
                ImageFont.truetype(p, 24)
                return p
            except Exception:
                continue
    return None


def _ensure_fonts_ready() -> None:
    global _thai_font_path, _latin_font_path
    if _thai_font_path is None:
        _thai_font_path = _find_first_font(THAI_FONT_CANDIDATES, "ก")
    if _latin_font_path is None:
        _latin_font_path = _find_first_font(LATIN_FONT_CANDIDATES, "1")


def _get_font_for_script(is_thai: bool, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    _ensure_fonts_ready()
    chosen_path = _thai_font_path if is_thai else _latin_font_path
    if not chosen_path:
        chosen_path = _latin_font_path or _thai_font_path
    if not chosen_path:
        return ImageFont.load_default()
    sz = max(10, int(size))
    key = (chosen_path, sz)
    f = _font_cache.get(key)
    if f is None:
        try:
            f = ImageFont.truetype(chosen_path, sz)
            _font_cache[key] = f
        except Exception:
            return ImageFont.load_default()
    return f


def _is_thai_char(ch: str) -> bool:
    return 0x0E00 <= ord(ch) <= 0x0E7F


def _build_runs(text: str, size: int) -> tuple[int, list[tuple[str, ImageFont.FreeTypeFont | ImageFont.ImageFont]]]:
    runs: list[tuple[str, ImageFont.FreeTypeFont | ImageFont.ImageFont]] = []
    total_w = 0
    for ch in text:
        if ch in (
            "\u0E31", "\u0E34", "\u0E35", "\u0E36", "\u0E37", "\u0E38", "\u0E39", "\u0E3A",
            "\u0E47", "\u0E48", "\u0E49", "\u0E4A", "\u0E4B", "\u0E4C", "\u0E4D", "\u0E4E",
        ):
            f = _get_font_for_script(True, size)
            if runs and runs[-1][1] == f:
                runs[-1] = (runs[-1][0] + ch, f)
            else:
                runs.append((ch, f))
            continue

        is_th = _is_thai_char(ch)
        f = _get_font_for_script(is_th, size)
        bbox = f.getbbox(ch)
        adv = max(0, int(bbox[2] - bbox[0])) if bbox else 0
        if adv == 0 and ch == " ":
            adv = max(4, size // 3)
        elif adv == 0:
            adv = max(6, size // 2)

        if runs and runs[-1][1] == f:
            runs[-1] = (runs[-1][0] + ch, f)
        else:
            runs.append((ch, f))
        total_w += adv
    return total_w, runs


def _fit_mixed_runs(text: str, max_width: int, start_size: int, min_size: int = 11):
    clean = (text or "").strip() or "-"
    size = start_size
    while size >= min_size:
        w, runs = _build_runs(clean, size)
        if w <= max_width:
            return runs
        size -= 1

    trimmed = clean
    while len(trimmed) > 1:
        trimmed = trimmed[:-1]
        cand = trimmed + "…"
        w, runs = _build_runs(cand, min_size)
        if w <= max_width:
            return runs

    _, runs = _build_runs(trimmed, min_size)
    return runs


def _draw_mixed_center(draw: ImageDraw.ImageDraw, cx: float, cy: float, runs, fill: str, outline: str = "#090D16", outline_w: int = 2):
    if not runs:
        return
    total_w = 0
    for seg, f in runs:
        bbox = f.getbbox(seg)
        total_w += max(0, int(bbox[2] - bbox[0])) if bbox else 0

    cur_x = cx - total_w / 2.0
    for seg, f in runs:
        bbox = f.getbbox(seg)
        seg_w = max(0, int(bbox[2] - bbox[0])) if bbox else 0
        for dx in range(-outline_w, outline_w + 1):
            for dy in range(-outline_w, outline_w + 1):
                if dx != 0 or dy != 0:
                    draw.text((cur_x + dx, cy + dy), seg, fill=outline, font=f, anchor="lm")
        draw.text((cur_x, cy), seg, fill=fill, font=f, anchor="lm")
        cur_x += seg_w


# ==========================================
# วาดโปรไฟล์วงกลม เหรียญอันดับ และเรนเดอร์ GIF
# ==========================================
def make_circular_avatar(avatar_bytes: bytes | None, size: int) -> Image.Image:
    size = max(16, int(size))
    if avatar_bytes:
        try:
            with Image.open(BytesIO(avatar_bytes)) as av:
                av_rgba = av.convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
        except Exception:
            av_rgba = Image.new("RGBA", (size, size), (45, 50, 72, 255))
    else:
        av_rgba = Image.new("RGBA", (size, size), (45, 50, 72, 255))

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    out.paste(av_rgba, (0, 0), mask)
    return out


def draw_rank_badge(draw: ImageDraw.ImageDraw, bx: float, by: float, radius: float, rank_num: int, theme: dict[str, Any]):
    rib_top = by + radius * 0.35
    rib_bot = by + radius * 2.05
    rib_notch = rib_bot - radius * 0.4

    left_rib = [
        (bx - radius * 0.72, rib_top),
        (bx - radius * 0.04, rib_top),
        (bx - radius * 0.12, rib_bot),
        (bx - radius * 0.45, rib_notch),
        (bx - radius * 0.85, rib_bot),
    ]
    right_rib = [
        (bx + radius * 0.04, rib_top),
        (bx + radius * 0.72, rib_top),
        (bx + radius * 0.85, rib_bot),
        (bx + radius * 0.45, rib_notch),
        (bx + radius * 0.12, rib_bot),
    ]
    draw.polygon([(x - 1, y + 2) for (x, y) in left_rib], fill=theme["outer_dark"])
    draw.polygon([(x + 1, y + 2) for (x, y) in right_rib], fill=theme["outer_dark"])
    draw.polygon(left_rib, fill=theme["ribbon"], outline=theme["ribbon_edge"])
    draw.polygon(right_rib, fill=theme["ribbon"], outline=theme["ribbon_edge"])

    draw.ellipse(
        (bx - radius * 0.30, by + radius * 0.58, bx + radius * 0.30, by + radius * 1.08),
        fill=theme["mid_metal"],
        outline=theme["outer_dark"],
        width=2,
    )
    draw.ellipse((bx - radius - 1, by - radius + 2, bx + radius + 1, by + radius + 3), fill=theme["outer_dark"])
    draw.ellipse((bx - radius, by - radius, bx + radius, by + radius), fill=theme["bright_metal"], outline=theme["outer_dark"], width=2)
    inner_r = radius * 0.75
    draw.ellipse((bx - inner_r, by - inner_r, bx + inner_r, by + inner_r), fill=theme["medal_bg"], outline=theme["medal_inner"], width=2)

    num_font = _get_font_for_script(False, max(14, int(radius * 1.15)))
    label = str(rank_num)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            if dx != 0 or dy != 0:
                draw.text((bx + dx, by + dy), label, fill=theme["outer_dark"], font=num_font, anchor="mm")
    draw.text((bx, by), label, fill="#FFFFFF", font=num_font, anchor="mm")


def build_top_overlay(canvas_w: int, canvas_h: int, rank_entries: dict[int, dict[str, Any]]) -> Image.Image:
    overlay = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    base_circle_size = int(canvas_w * 0.130)
    max_label_w = int(canvas_w * 0.21)
    name_size = max(13, int(canvas_h * 0.035))
    amount_size = max(12, int(canvas_h * 0.031))

    for slot in VISUAL_SLOTS:
        rank_num = slot["rank_target"]
        theme = RANK_BADGE_THEME.get(rank_num, RANK_BADGE_THEME[3])
        avatar_size = max(24, int(base_circle_size * theme["scale"]))
        avatar_r = avatar_size / 2.0

        cx = canvas_w * slot["x"]
        cy = canvas_h * slot["y"]

        entry = rank_entries.get(rank_num)
        av_bytes = entry.get("avatar_bytes") if entry else None
        name_text = str(entry.get("name", "-")) if entry else "-"
        amount_text = str(entry.get("amount_text", "0 บาท")) if entry else "0 บาท"

        if av_bytes:
            circ_av = make_circular_avatar(av_bytes, avatar_size)
            overlay.paste(circ_av, (int(round(cx - avatar_size / 2.0)), int(round(cy - avatar_size / 2.0))), circ_av)

        badge_r = max(15.0, avatar_size * 0.155)
        angle = math.radians(-38)
        badge_dist = avatar_r + badge_r * 0.78
        rank1_x = RANK1_BADGE_OFFSET_X if rank_num == 1 else 0
        rank1_y = RANK1_BADGE_OFFSET_Y if rank_num == 1 else 0
        bx = cx + badge_dist * math.cos(angle) + BADGE_OFFSET_X + rank1_x
        by = cy + badge_dist * math.sin(angle) + BADGE_OFFSET_Y + rank1_y
        draw_rank_badge(draw, bx=bx, by=by, radius=badge_r, rank_num=rank_num, theme=theme)

        name_runs = _fit_mixed_runs(name_text, max_label_w, name_size, min_size=11)
        amt_runs = _fit_mixed_runs(amount_text, max_label_w, amount_size, min_size=10)

        name_y_px = canvas_h * slot["name_y"] + TEXT_OFFSET_Y
        amt_y_px = canvas_h * slot["amt_y"] + TEXT_OFFSET_Y
        _draw_mixed_center(draw, cx, name_y_px, name_runs, fill="#FFFFFF", outline="#090D16", outline_w=2)
        _draw_mixed_center(draw, cx, amt_y_px, amt_runs, fill=theme["bright_metal"], outline="#090D16", outline_w=2)

    return overlay


def _render_leaderboard_gif_sync(template_path: str, rank_entries: dict[int, dict[str, Any]]) -> tuple[bool, str]:
    try:
        _ensure_fonts_ready()
        with Image.open(template_path) as src_gif:
            orig_w, orig_h = src_gif.size
            if orig_w > MAX_GIF_WIDTH:
                scale = MAX_GIF_WIDTH / float(orig_w)
                target_w = MAX_GIF_WIDTH
                target_h = max(1, int(round(orig_h * scale)))
            else:
                target_w, target_h = orig_w, orig_h

            top_layer = build_top_overlay(target_w, target_h, rank_entries)
            raw_frames: list[tuple[Image.Image, int]] = []
            default_dur = int(src_gif.info.get("duration", 80) or 80)

            for frame in ImageSequence.Iterator(src_gif):
                duration = max(20, int(frame.info.get("duration", default_dur) or default_dur))
                rgba_frame = frame.convert("RGBA")
                if (rgba_frame.width, rgba_frame.height) != (target_w, target_h):
                    rgba_frame = rgba_frame.resize((target_w, target_h), Image.Resampling.BILINEAR)
                raw_frames.append((Image.alpha_composite(rgba_frame, top_layer).convert("RGB"), duration))

        if not raw_frames:
            return False, "template.gif ไม่มีเฟรมภาพ"

        if len(raw_frames) > MAX_GIF_FRAMES:
            step = len(raw_frames) / float(MAX_GIF_FRAMES)
            sampled: list[tuple[Image.Image, int]] = []
            idx_f = 0.0
            while int(idx_f) < len(raw_frames) and len(sampled) < MAX_GIF_FRAMES:
                start_i = int(idx_f)
                next_i = min(len(raw_frames), int(idx_f + step))
                seg_dur = sum(raw_frames[k][1] for k in range(start_i, max(start_i + 1, next_i)))
                sampled.append((raw_frames[start_i][0], max(40, seg_dur)))
                idx_f += step
            frames_to_save = sampled
        else:
            frames_to_save = raw_frames

        images = [img.copy() for img, _ in frames_to_save]
        durations = [dur for _, dur in frames_to_save]
        images[0].save(
            OUTPUT_PATH,
            save_all=True,
            append_images=images[1:],
            duration=durations,
            loop=0,
            disposal=2,
            optimize=True,
        )
        return True, "เรนเดอร์สำเร็จ"
    except Exception as exc:
        logger.exception("Render GIF failed")
        return False, f"เรนเดอร์พัง: {exc}"


# ==========================================
# ฐานข้อมูล ดึงอันดับ และส่งบันทึก/บอร์ด Top
# ==========================================
db = sqlite3.connect("top_donator_test.db", check_same_thread=False)
db.execute(
    "CREATE TABLE IF NOT EXISTS topup_history ("
    "id INTEGER PRIMARY KEY AUTOINCREMENT, "
    "user_id INTEGER NOT NULL, "
    "amount INTEGER NOT NULL, "
    "month_key TEXT NOT NULL, "
    "created_at REAL NOT NULL)"
)
db.execute("CREATE TABLE IF NOT EXISTS bot_state (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
db.commit()


def get_bot_state(key: str, default: str = "") -> str:
    row = db.execute("SELECT value FROM bot_state WHERE key = ?", (key,)).fetchone()
    return str(row[0]) if row else default


def set_bot_state(key: str, value: str) -> None:
    db.execute(
        "INSERT INTO bot_state (key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value = ?",
        (key, value, value),
    )
    db.commit()


def get_current_month_key() -> str:
    return dt.datetime.now().astimezone().strftime("%Y-%m")


def get_current_month_tag() -> str:
    return dt.datetime.now().astimezone().strftime("%m/%Y")


def record_topup_history(user_id: int, amount: int) -> int:
    if amount <= 0:
        return 0
    month_key = get_current_month_key()
    db.execute(
        "INSERT INTO topup_history (user_id, amount, month_key, created_at) VALUES (?, ?, ?, ?)",
        (user_id, int(amount), month_key, time.time()),
    )
    db.commit()
    row = db.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM topup_history WHERE user_id = ? AND month_key = ?",
        (user_id, month_key),
    ).fetchone()
    return int(row[0]) if row else int(amount)


def get_monthly_top_donators(month_key: str, limit: int = 3) -> list[tuple[int, int]]:
    rows = db.execute(
        "SELECT user_id, SUM(amount) AS total_amt "
        "FROM topup_history "
        "WHERE month_key = ? AND amount > 0 "
        "GROUP BY user_id "
        "ORDER BY total_amt DESC, user_id ASC "
        "LIMIT ?",
        (month_key, limit),
    ).fetchall()
    return [(int(r[0]), int(r[1])) for r in rows if r[1] and int(r[1]) > 0]


async def _send_to_channel(client: discord.Client, channel_id: int, embed: discord.Embed) -> None:
    if not channel_id:
        return
    ch = client.get_channel(channel_id)
    if ch is None:
        try:
            ch = await client.fetch_channel(channel_id)
        except Exception:
            ch = None
    if ch is not None and isinstance(ch, discord.abc.Messageable):
        try:
            await ch.send(embed=embed)
        except Exception:
            pass


async def send_topup_log(client: discord.Client, member: discord.Member, admin: discord.abc.User, amount: int, total_month: int):
    embed = discord.Embed(
        title="🧾 บันทึกการเติม / ยอด Top Donator",
        color=0xF59E0B,
        timestamp=dt.datetime.now().astimezone(),
    )
    embed.add_field(name="ผู้ได้รับยอด", value=f"{member.mention} (`{member.id}`)", inline=False)
    embed.add_field(name="ยอดที่เพิ่ม", value=f"**+{amount:,} บาท**", inline=True)
    embed.add_field(name="ยอดสะสมเดือนนี้", value=f"**{total_month:,} บาท**", inline=True)
    embed.add_field(name="ผู้ทำรายการ", value=f"{admin.mention}", inline=False)
    await _send_to_channel(client, TOPUP_LOG_CHANNEL_ID, embed)


async def send_command_log(client: discord.Client, user: discord.abc.User, command_text: str):
    embed = discord.Embed(
        title="📜 บันทึกการใช้คำสั่ง",
        color=0x3B82F6,
        timestamp=dt.datetime.now().astimezone(),
    )
    embed.add_field(name="ผู้ใช้งาน", value=f"{user.mention} (`{user.id}`)", inline=False)
    embed.add_field(name="คำสั่ง", value=f"`{command_text}`", inline=False)
    await _send_to_channel(client, COMMAND_LOG_CHANNEL_ID, embed)


async def fetch_rank_entries(client: discord.Client, guild: discord.Guild | None, top_entries: list[tuple[int, int]]):
    rank_entries: dict[int, dict[str, Any]] = {}
    for idx, (user_id, total_amt) in enumerate(top_entries[:3], start=1):
        target_user: discord.User | discord.Member | None = guild.get_member(user_id) if guild else None
        if target_user is None:
            target_user = client.get_user(user_id)
        if target_user is None:
            try:
                target_user = await client.fetch_user(user_id)
            except discord.HTTPException:
                target_user = None

        av_bytes: bytes | None = None
        if target_user is not None:
            try:
                av_bytes = await target_user.display_avatar.with_size(256).read()
            except Exception:
                av_bytes = None

        rank_entries[idx] = {
            "name": target_user.display_name if target_user else f"User {user_id}",
            "amount_text": f"{total_amt:,} บาท",
            "avatar_bytes": av_bytes,
        }
    return rank_entries


async def clear_old_top_donator_messages(client: discord.Client, channel: discord.abc.Messageable, clear_all_old: bool = True):
    last_id = get_bot_state("top_donator_last_msg_id", "")
    if last_id.isdigit():
        try:
            await (await channel.fetch_message(int(last_id))).delete()
        except Exception:
            pass

    if clear_all_old and hasattr(channel, "history"):
        try:
            async for msg in channel.history(limit=25):
                if client.user and msg.author.id == client.user.id:
                    if "TOP DONATOR" in (msg.content or "") or msg.attachments:
                        try:
                            await msg.delete()
                        except Exception:
                            pass
        except Exception:
            pass


async def publish_top_donator_board(client: discord.Client, guild: discord.Guild | None = None, clear_all_old: bool = True):
    async with top_board_lock:
        template_path = find_template_path()
        if not template_path:
            return False, f"ไม่พบไฟล์ template.gif (cwd={os.getcwd()})"

        top_channel = client.get_channel(TOP_DONATOR_CHANNEL_ID)
        if top_channel is None:
            try:
                top_channel = await client.fetch_channel(TOP_DONATOR_CHANNEL_ID)
            except Exception as exc:
                return False, f"หาห้อง {TOP_DONATOR_CHANNEL_ID} ไม่เจอ: {exc}"

        if top_channel is None or not isinstance(top_channel, discord.abc.Messageable):
            return False, f"ห้อง {TOP_DONATOR_CHANNEL_ID} ส่งข้อความไม่ได้"

        month_key = get_current_month_key()
        month_tag = get_current_month_tag()
        target_guild = guild or (top_channel.guild if hasattr(top_channel, "guild") else None)
        rank_entries = await fetch_rank_entries(client, target_guild, get_monthly_top_donators(month_key, limit=3))
        rendered, render_msg = await asyncio.to_thread(_render_leaderboard_gif_sync, template_path, rank_entries)

        if not rendered:
            return False, render_msg

        if os.path.exists(OUTPUT_PATH) and os.path.getsize(OUTPUT_PATH) > MAX_DISCORD_GIF_BYTES:
            return False, "result.gif เกิน 10 MB"

        try:
            await clear_old_top_donator_messages(client, top_channel, clear_all_old=clear_all_old)
            sent_msg = await top_channel.send(
                content=f"**🏆 TOP DONATOR ประจำเดือน {month_tag}**",
                file=discord.File(OUTPUT_PATH, filename="result.gif"),
            )
            set_bot_state("top_donator_last_msg_id", str(sent_msg.id))
            return True, f"อัปเดตสำเร็จ ({os.path.basename(template_path)})"
        except Exception as exc:
            return False, f"ส่งไม่สำเร็จ: {exc}"


async def monthly_top_donator_scheduler(client: discord.Client):
    await client.wait_until_ready()
    while not client.is_closed():
        try:
            now = dt.datetime.now().astimezone()
            last_day = calendar.monthrange(now.year, now.month)[1]
            month_key = now.strftime("%Y-%m")
            if now.day == last_day and now.hour == 23 and now.minute >= 55:
                if get_bot_state("top_donator_auto_month", "") != month_key:
                    ok, _ = await publish_top_donator_board(client, clear_all_old=True)
                    if ok:
                        set_bot_state("top_donator_auto_month", month_key)
        except Exception:
            pass
        await asyncio.sleep(30)


# ==========================================
# คำสั่ง /addtop และ /updatetop สำหรับผูกเข้ากับ tree ของบอทหลัก
# ==========================================
def register_top_donator_commands(tree: app_commands.CommandTree) -> None:
    @tree.command(name="addtop", description="เพิ่มยอดเงินเข้า Top Donator และส่งบันทึกการเติม")
    @app_commands.default_permissions(administrator=True)
    @app_commands.describe(member="คนที่ต้องการเพิ่มยอดให้", amount="จำนวนเงิน (บาท)")
    async def addtop_cmd(interaction: discord.Interaction, member: discord.Member, amount: int):
        if not is_top_admin(interaction.user):
            await interaction.response.send_message("เฉพาะแอดมิน", ephemeral=True)
            return
        if amount <= 0:
            await interaction.response.send_message("ยอดต้องมากกว่า 0", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True)
        total_month = record_topup_history(member.id, amount)
        await send_topup_log(interaction.client, member, interaction.user, amount, total_month)
        await send_command_log(interaction.client, interaction.user, f"/addtop member:{member.id} amount:{amount}")
        ok, msg = await publish_top_donator_board(interaction.client, interaction.guild, clear_all_old=True)
        await interaction.followup.send(
            f"✅ เพิ่มยอดให้ {member.mention} **+{amount:,} บาท** (รวมเดือนนี้ {total_month:,} บาท)\n"
            f"🧾 ส่งบันทึกการเติมเข้า <#{TOPUP_LOG_CHANNEL_ID}> แล้ว | {'✅' if ok else '⚠️'} {msg}",
            ephemeral=True,
        )

    @tree.command(name="updatetop", description="อัปเดต Top Donator")
    @app_commands.default_permissions(administrator=True)
    async def updatetop_cmd(interaction: discord.Interaction):
        if not is_top_admin(interaction.user):
            await interaction.response.send_message("เฉพาะแอดมิน", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True)
        await send_command_log(interaction.client, interaction.user, "/updatetop")
        ok, msg = await publish_top_donator_board(interaction.client, interaction.guild, clear_all_old=True)
        await interaction.followup.send(f"{'✅' if ok else '⚠️'} {msg}", ephemeral=True)
