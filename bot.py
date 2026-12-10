import os
import re
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from datetime import datetime
import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton
import yt_dlp

BOT_TOKEN = "8783316422:AAFpsQvrZ8xZ0dmPsFO9S9nrxjmXs6zs7I8"
BOT_NAME = "☣️SABBIR X PAPON☣️"

bot = telebot.TeleBot(BOT_TOKEN)
URL_CACHE = {}

class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running 24/7")

    def log_message(self, format, *args):
        return

def run_health_server():
    port = int(os.environ.get("PORT", 8000))
    server = HTTPServer(("0.0.0.0", port), HealthHandler)
    server.serve_forever()

def format_number(num):
    if num is None:
        return "0"
    num = int(num)
    if num >= 1_000_000_000:
        return f"{num / 1_000_000_000:.1f}B"
    if num >= 1_000_000:
        return f"{num / 1_000_000:.1f}M"
    if num >= 1_000:
        return f"{num / 1_000:.1f}K"
    return str(num)

def format_duration(seconds):
    if not seconds:
        return "0:00"
    seconds = int(seconds)
    mins, secs = divmod(seconds, 60)
    return f"{mins}:{secs:02d}"

def get_real_quality(info):
    formats = info.get("formats") or []
    best_height = 0
    best_width = 0
    best_fps = 0

    for f in formats:
        vcodec = f.get("vcodec")
        if vcodec and vcodec != "none":
            w = f.get("width") or 0
            h = f.get("height") or 0
            fps = f.get("fps") or 0
            if h >= best_height:
                if h > best_height or fps > best_fps:
                    best_height = h
                    best_width = w
                    best_fps = int(round(fps)) if fps else 30

    if best_height == 0:
        best_width = info.get("width") or 1080
        best_height = info.get("height") or 1920
        fps = info.get("fps") or 30
        best_fps = int(round(fps))

    short_side = min(best_width, best_height) if (best_width and best_height) else best_height
    quality_label = f"{short_side}p{best_fps}" if short_side else f"Unknown ({best_fps}fps)"
    original_res = f"{best_width}x{best_height}" if (best_width and best_height) else "Unknown"
    return quality_label, original_res

def check_shadow_ban(info):
    views = info.get("view_count")
    availability = info.get("availability")
    if availability and availability != "public":
        return f"⚠️ Restricted ({availability})"
    if views is not None and int(views) == 0:
        return "⚠️ Possible (0 views)"
    return "✅ No (heuristic)"

def extract_tiktok_data(url):
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": False,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        return ydl.extract_info(url, download=False)

@bot.message_handler(commands=["start", "help"])
def send_welcome(message):
    bot.reply_to(
        message,
        f"স্বাগতম! আমি **{BOT_NAME}**।\nযেকোনো TikTok ভিডিওর লিংক পাঠান—আমি আসল কোয়ালিটি, FPS, আইডি, স্ট্যাটাস এবং নিচে অরিজিনাল MP4 ফাইল ও মিউজিক বাটন দিয়ে দেব।",
        parse_mode="Markdown",
    )

@bot.message_handler(func=lambda m: True)
def handle_tiktok_link(message):
    text = message.text or ""
    match = re.search(r"(https?://(?:www\.|vm\.|vt\.|m\.)?tiktok\.com/[^\s]+)", text)
    if not match:
        return

    url = match.group(1)
    wait_msg = bot.reply_to(message, "⏳ ভিডিওর আসল তথ্য ও কোয়ালিটি চেক করা হচ্ছে...")

    try:
        info = extract_tiktok_data(url)

        ts = info.get("timestamp")
        if ts:
            date_str = datetime.fromtimestamp(ts).strftime("%d %B %Y, %H:%M:%S")
        else:
            upload_date = info.get("upload_date") or ""
            if len(upload_date) == 8:
                date_str = datetime.strptime(upload_date, "%Y%m%d").strftime("%d %B %Y, 00:00:00")
            else:
                date_str = "Unknown"

        creator = info.get("creator") or info.get("uploader") or "Unknown"
        username = info.get("uploader_id") or info.get("channel") or "unknown"
        if not str(username).startswith("@"):
            username = f"@{username}"

        caption = (info.get("description") or info.get("title") or "").strip()
        duration_str = format_duration(info.get("duration"))

        views = format_number(info.get("view_count"))
        likes = format_number(info.get("like_count"))
        comments = format_number(info.get("comment_count"))
        favorites = format_number(info.get("save_count") or info.get("collect_count"))
        shares = format_number(info.get("repost_count"))
        downloads = format_number(info.get("download_count"))

        video_id = str(info.get("id") or "Unknown")
        region = info.get("region") or info.get("location_created") or "Global"
        shadow_status = check_shadow_ban(info)
        quality_label, original_res = get_real_quality(info)

        clean_page_url = info.get("webpage_url") or url

        URL_CACHE[video_id] = {
            "page_url": clean_page_url,
            "creator": creator,
            "quality": quality_label,
        }

        categories = info.get("categories") or info.get("tags") or []
        if categories:
            cat_lines = "\n".join([f"|  {c}" for c in categories[:3]])
        else:
            cat_lines = "|  General / Video"

        reply_text = (
            f"🎬 VIDEO • ANALYTICS   📅 {date_str}\n"
            f"🎤 {creator} ({username})\n"
            f"{caption} ❞\n"
            f"🎵 Sound • {duration_str}\n\n"
            f"📊 Statistics\n"
            f"•  👁 {views} Views\n"
            f"•  ❤️ {likes} Likes\n"
            f"•  💬 {comments} Comments\n"
            f"•  🔖 {favorites} Favorites\n"
            f"•  ↗️ {shares} Shares\n"
            f"•  ⬇️ {downloads} Downloads\n\n"
            f"ℹ️ Information\n"
            f"•  🆔 ID  |  {video_id}\n"
            f"•  📡 Source  |  App ~\n"
            f"•  📍 Region  |  🌐 {region}\n"
            f"•  🚫 Shadow ban  |  {shadow_status}\n\n"
            f"✨ Quality\n"
            f"•  🌐 Browser  |  {quality_label}\n"
            f"•  📱 Phone  |  {quality_label}\n"
            f"|  Original  |  {original_res}\n\n"
            f"🏷 Categories\n"
            f"{cat_lines}\n\n"
            f"🖊 {BOT_NAME}"
        )

        markup = InlineKeyboardMarkup(row_width=2)
        btn_original = InlineKeyboardButton(
            text="📁 Original (MP4 File)",
            callback_data=f"origfile_{video_id}",
        )
        btn_music = InlineKeyboardButton(
            text="🎵 Music",
            callback_data=f"music_{video_id}",
        )
        markup.add(btn_original, btn_music)

        bot.edit_message_text(
            chat_id=message.chat.id,
            message_id=wait_msg.message_id,
            text=reply_text,
            reply_markup=markup,
        )

    except Exception as e:
        bot.edit_message_text(
            chat_id=message.chat.id,
            message_id=wait_msg.message_id,
            text=f"❌ ভিডিও চেক করা যায়নি।\nError: {str(e)[:120]}",
        )

@bot.callback_query_handler(func=lambda call: call.data.startswith(("origfile_", "music_")))
def handle_media_buttons(call):
    action, video_id = call.data.split("_", 1)
    data = URL_CACHE.get(video_id)

    if not data:
        bot.answer_callback_query(call.id, "⚠️ সেশন শেষ হয়ে গেছে, লিংকটি আবার পাঠান।", show_alert=True)
        return

    page_url = data["page_url"]
    creator = data.get("creator", "TikTok")
    quality = data.get("quality", "HD")

    if action == "origfile":
        bot.answer_callback_query(call.id, "⏳ অরিজিনাল MP4 ফাইল তৈরি হচ্ছে, একটু অপেক্ষা করুন...")
        status_msg = bot.send_message(call.message.chat.id, "📥 আসল ভিডিওটি ফাইল আকারে তৈরি করা হচ্ছে...")
        out_file = f"{video_id}_{quality}.mp4"
        try:
            ydl_opts = {
                "quiet": True,
                "no_warnings": True,
                "format": "best[ext=mp4]/best",
                "outtmpl": out_file,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([page_url])

            if os.path.exists(out_file):
                bot.edit_message_text(
                    chat_id=call.message.chat.id,
                    message_id=status_msg.message_id,
                    text="📤 টেলিগ্রামে অরিজিনাল MP4 ফাইল আপলোড হচ্ছে...",
                )
                with open(out_file, "rb") as doc:
                    bot.send_document(
                        call.message.chat.id,
                        doc,
                        caption=f"📁 Original Video File ({quality})\n🖊 {BOT_NAME}",
                    )
                bot.delete_message(call.message.chat.id, status_msg.message_id)
                os.remove(out_file)
            else:
                bot.edit_message_text(
                    chat_id=call.message.chat.id,
                    message_id=status_msg.message_id,
                    text="❌ ভিডিও ফাইলটি তৈরি করা যায়নি।",
                )
        except Exception as e:
            if os.path.exists(out_file):
                os.remove(out_file)
            bot.edit_message_text(
                chat_id=call.message.chat.id,
                message_id=status_msg.message_id,
                text=f"❌ ফাইল পাঠাতে সমস্যা হয়েছে: {str(e)[:100]}",
            )

    elif action == "music":
        bot.answer_callback_query(call.id, "🎵 অরিজিনাল মিউজিক তৈরি হচ্ছে...")
        status_msg = bot.send_message(call.message.chat.id, "🎵 অরিজিনাল সাউন্ড ডাউনলোড হচ্ছে...")
        out_file = f"audio_{video_id}.m4a"
        try:
            ydl_opts = {
                "quiet": True,
                "no_warnings": True,
                "format": "bestaudio[ext=m4a]/bestaudio/best",
                "outtmpl": out_file,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([page_url])

            if os.path.exists(out_file):
                with open(out_file, "rb") as audio:
                    bot.send_audio(
                        call.message.chat.id,
                        audio,
                        title=f"{creator} - Original Sound",
                        caption=f"🎵 Original Sound\n🖊 {BOT_NAME}",
                    )
                bot.delete_message(call.message.chat.id, status_msg.message_id)
                os.remove(out_file)
            else:
                bot.edit_message_text(
                    chat_id=call.message.chat.id,
                    message_id=status_msg.message_id,
                    text="❌ মিউজিক ফাইলটি তৈরি করা যায়নি।",
                )
        except Exception as e:
            if os.path.exists(out_file):
                os.remove(out_file)
            bot.edit_message_text(
                chat_id=call.message.chat.id,
                message_id=status_msg.message_id,
                text=f"❌ মিউজিক পাঠাতে সমস্যা হয়েছে: {str(e)[:100]}",
            )

if __name__ == "__main__":
    threading.Thread(target=run_health_server, daemon=True).start()
    print(f"{BOT_NAME} 24/7 Cloud Bot is running...")
    bot.infinity_polling(timeout=30, long_polling_timeout=20)
