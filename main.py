import os, io, json, random, textwrap, requests, subprocess
from urllib.parse import quote
import google.generativeai as genai
from gtts import gTTS
from PIL import Image, ImageDraw, ImageFont
from moviepy.editor import ImageClip, AudioFileClip, concatenate_videoclips

GEMINI_KEY = os.environ["GEMINI_API_KEY"]
TG_TOKEN = os.environ["TELEGRAM_TOKEN"]
TG_CHAT = os.environ["TELEGRAM_CHAT_ID"]
FONT = subprocess.run(["fc-match", "-f", "%{file}", "Noto Sans Devanagari"],
                      capture_output=True, text=True).stdout.strip()
W, H = 1280, 720

THEMES = ["चूहा और बिल्ली", "एक छोटा हाथी जो उड़ना चाहता है",
          "जंगल की ईमानदार लोमड़ी", "नन्हा रोबोट और उसका दोस्त",
          "बंदर और मगरमच्छ की दोस्ती", "सपने देखने वाली नन्ही परी"]

def get_story():
    genai.configure(api_key=GEMINI_KEY)
    model = genai.GenerativeModel("gemini-3.5-flash-lite")
    theme = random.choice(THEMES)
    prompt = f"""बच्चों के लिए हिंदी (देवनागरी) लंबी cartoon कहानी लिखो। विषय: {theme}।
कहानी में 25 से 30 scenes हों। हर scene में 2-3 वाक्य हों, ताकि पूरी कहानी लगभग 5 मिनट में बोली जाए।
कहानी की शुरुआत, बीच में मज़ेदार मोड़ और अंत में सीख हो।
सिर्फ़ JSON दो, कोई दूसरा text नहीं, इस format में:
{{"title": "शीर्षक", "description": "YouTube के लिए 2-3 लाइन का विवरण", "tags": ["tag1", "tag2"], "scenes": [{{"text": "हिंदी संवाद", "visual": "English me scene का cartoon विवरण, बिना text के"}}]}}"""
    raw = model.generate_content(prompt).text
    raw = raw.replace("```json", "").replace("```", "").strip()
    return json.loads(raw)

def make_image(visual, text, path):
    prompt = f"cartoon style, colorful, kids illustration, wide landscape scene, {visual}, no text, no letters"
    url = ("https://image.pollinations.ai/prompt/" + quote(prompt)
           + f"?width={W}&height={H}&nologo=true&seed={random.randint(1, 99999)}")
    try:
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        img = Image.open(io.BytesIO(r.content)).convert("RGB").resize((W, H))
    except Exception:
        img = Image.new("RGB", (W, H), (255, 236, 179))
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(FONT, 38)
    lines = textwrap.wrap(text, 58)
    h = len(lines) * 56 + 30
    y = H - 60 - h
    draw.rectangle((40, y - 15, W - 40, y + h), fill=(0, 0, 0))
    for i, line in enumerate(lines):
        draw.text((W // 2, y + 15 + i * 56), line, font=font, fill="white", anchor="ma")
    img.save(path)

def build_video(story):
    clips = []
    for i, s in enumerate(story["scenes"]):
        ap, vp = f"scene{i}.mp3", f"scene{i}.png"
        gTTS(text=s["text"], lang="hi").save(ap)
        make_image(s["visual"], s["text"], vp)
        audio = AudioFileClip(ap)
        clip = ImageClip(vp).set_duration(audio.duration + 0.5).set_audio(audio)
        clips.append(clip)
    final = concatenate_videoclips(clips, method="compose")
    final.write_videofile("video.mp4", fps=12, codec="libx264", bitrate="800k",
                          audio_codec="aac", audio_bitrate="96k",
                          preset="ultrafast", logger=None)
    return "video.mp4"

 def tg_message(text):
    url = f"https://api.telegram.org/bot{TG_TOKEN}/sendMessage"
    # Telegram की 4096 characters की limit के लिए text को टुकड़ों में भेजें
    for i in range(0, len(text), 4000):
        r = requests.post(
            url,
            data={"chat_id": TG_CHAT, "text": text[i:i+4000]},  # बिना parse_mode के
            timeout=60,
        )
        if not r.ok:
            print("Telegram error:", r.text)
        r.raise_for_status()

def tg_video(path, caption):
    with open(path, "rb") as f:
        requests.post(f"https://api.telegram.org/bot{TG_TOKEN}/sendVideo",
                      data={"chat_id": TG_CHAT, "caption": caption, "supports_streaming": True},
                      files={"video": f}, timeout=600).raise_for_status()

if __name__ == "__main__":
    story = get_story()
    video = build_video(story)
    title = story["title"]
    desc = story.get("description", "")
    tags = " ".join("#" + t.replace(" ", "") for t in story.get("tags", []))
    script = "\n".join(s["text"] for s in story["scenes"])

    tg_message(f"🎬 आज की नई लंबी cartoon: {title}\n\n📝 कहानी:\n{script}")
    tg_video(video, f"✅ {title}")
    tg_message(f"📋 YouTube के लिए (copy करें):\n\nTitle:\n{title}\n\n"
               f"Description:\n{desc}\n{tags} #cartoon #hindi #kahani\n\n"
               f"⚠️ Upload करते समय: Made for Kids चुनें।")
    print("Done:", title)
