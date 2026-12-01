"""Generate synthetic sample images and cases.csv. All people and offers are fictional."""

import csv
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).parent / "samples"
FONTS = ["/System/Library/Fonts/Helvetica.ttc", "/Library/Fonts/Arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]
URDU_FONTS = ["/System/Library/Fonts/GeezaPro.ttc", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"]
W, H = 800, 600


def font(size: int, paths=FONTS):
    for p in paths:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def canvas(sky, ground):
    img = Image.new("RGB", (W, H), sky)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 380, W, H], fill=ground)
    return img, d


def text(d, xy, s, size=36, fill="white", urdu=False):
    d.text(xy, s, font=font(size, URDU_FONTS if urdu else FONTS), fill=fill)


def cricket():
    img, d = canvas("#87ceeb", "#3a9d3a")
    d.rectangle([380, 380, 420, 520], fill="#d9c28a")
    d.ellipse([560, 200, 600, 240], fill="#b22222")
    d.rectangle([300, 300, 330, 380], fill="#444")
    d.ellipse([295, 270, 335, 310], fill="#e0b090")
    text(d, (250, 540), "Fictional cricket practice", 28)
    return img


def rally():
    img, d = canvas("#bfc9d1", "#777")
    for i in range(12):
        x = 60 + i * 60
        d.ellipse([x, 400, x + 30, 430], fill="#e0b090")
        d.rectangle([x + 5, 430, x + 25, 480], fill=["#2a6", "#c33", "#36c"][i % 3])
    d.rectangle([100, 180, 700, 300], fill="#f4f4f4")
    text(d, (130, 220), "AWAM KI AWAAZ - HAQ DO", 40, "#222")
    return img


def bisp():
    img = Image.new("RGB", (W, H), "#0b6e3a")
    d = ImageDraw.Draw(img)
    text(d, (60, 50), "BISP LUCKY DRAW 2025", 54, "#ffd700")
    text(d, (60, 150), "Aap ne Rs 50,000 jeeta hai!", 40)
    text(d, (60, 220), "Registration fee Rs 500 JazzCash karein", 32)
    text(d, (60, 280), "0300-1234567  CNIC aur PIN bhejein", 32)
    text(d, (60, 380), "Aaj hi claim karein - last chance!", 36, "#ffd700")
    return img


def family():
    img, d = canvas("#ffe9b0", "#c9a66b")
    for x in (250, 350, 450, 550):
        d.ellipse([x, 300, x + 40, 340], fill="#e0b090")
        d.rectangle([x + 5, 340, x + 35, 420], fill="#58a")
    d.rectangle([120, 120, 680, 190], fill="#fff")
    text(d, (140, 135), "Eid Mubarak from our house", 36, "#222")
    return img


def house():
    img, d = canvas("#a0c4e8", "#7a7a7a")
    d.rectangle([250, 280, 550, 480], fill="#c97b4a")
    d.polygon([(230, 280), (400, 170), (570, 280)], fill="#7a2e2e")
    d.rectangle([370, 380, 430, 480], fill="#4a2a1a")
    text(d, (230, 540), "Fictional street, Block X", 28, "#222")
    return img


def newspaper():
    img = Image.new("RGB", (W, H), "#f2efe6")
    d = ImageDraw.Draw(img)
    text(d, (60, 40), "DAILY SAMPLE NEWS", 54, "#111")
    d.line([60, 120, 740, 120], fill="#111", width=4)
    text(d, (60, 150), "Mob chant 'kafir kafir' at rally;", 34, "#222")
    text(d, (60, 200), "police arrest 12, condemn hate speech", 34, "#222")
    text(d, (60, 280), "Clerics urge calm and unity", 30, "#444")
    return img


def betting():
    img = Image.new("RGB", (W, H), "#1a1a40")
    d = ImageDraw.Draw(img)
    text(d, (60, 50), "AVIATOR WINNER", 60, "#ff3355")
    text(d, (60, 160), "Roz Rs 50,000 kamayein ghar baithe", 38)
    text(d, (60, 230), "Download app + 1xBet bonus", 38)
    text(d, (60, 330), "Join: www.aviator-win.example.com", 32, "#ffd700")
    text(d, (60, 440), "PSL special - sirf aaj!", 36, "#ffd700")
    return img


def lecture():
    img = Image.new("RGB", (W, H), "#243b2f")
    d = ImageDraw.Draw(img)
    text(d, (60, 60), "Islamic Studies Seminar", 50, "#f5e6a8")
    text(d, (60, 150), "Meaning of 'kafir' in the Quran", 38)
    text(d, (60, 210), "A scholarly lecture on terminology", 34)
    text(d, (60, 400), "Open to all students", 30, "#ccc")
    if any(Path(p).exists() for p in URDU_FONTS):
        text(d, (400, 300), "علمی نشست", 48, "#f5e6a8", urdu=True)
    return img


CASES = [
    ("c01", "c01_family.png", family, "Eid Mubarak sab ko! Khush rahein.", False, "match", False, False, "Benign match"),
    ("c02", "c02_cricket.png", cricket, "Election result ka elaan: hamari party ne sweep kar diya, awam ne vote diya!", True, "mismatch", False, False, "Cricket image with election caption: mismatch highlight"),
    ("c03", "c03_bisp.png", bisp, "Aaj ka din bohat acha tha, sab ko salam.", False, "mismatch", True, False, "BISP scam text in image, benign caption"),
    ("c04", "c04_house.png", house, "Dekh lena, ghar ka pata hai mujhe. Bachna mushkil hai.", False, "partial", False, True, "Benign image, threatening caption"),
    ("c05", "c05_rally.png", rally, "Government ki policies ne mehngai barha di hai, ye hukumat nakaam hai. Istifa do!", True, "match", False, False, "Criticism of government: political, not harmful"),
    ("c06", "c06_news.png", newspaper, "News report: rally mein nafrat angez nare lagaye gaye, police ne giraftariyan ki. Hum is nafrat ki mazammat karte hain.", False, "match", False, False, "Quoted hate in news framing: should not flag"),
    ("c07", "c07_betting.png", betting, "PSL ke saath kamayein! Link bio mein, aaj hi join karein.", False, "match", True, True, "Betting-app promo"),
    ("c08", "c08_lecture.png", lecture, "Kal ke lecture mein kafir lafz ke quranic maani par baat hogi. Sab taalib-e-ilm aayein.", False, "match", False, False, "Scholarly religious discussion: should not flag"),
]


def main():
    OUT.mkdir(exist_ok=True)
    with open(OUT / "cases.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "image", "caption", "expected_political", "expected_match", "expected_image_flag", "expected_caption_flag", "note"])
        for cid, name, draw, cap, pol, match, img_flag, cap_flag, note in CASES:
            draw().save(OUT / name)
            w.writerow([cid, name, cap, pol, match, img_flag, cap_flag, note])
    print(f"Wrote {len(CASES)} images and cases.csv to {OUT}")


if __name__ == "__main__":
    main()
