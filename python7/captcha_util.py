# -*- coding: utf-8 -*-
"""验证码生成"""
import random
import string
from io import BytesIO
from PIL import Image, ImageDraw, ImageFont, ImageFilter


def _rand_color(low=40, high=180):
    return tuple(random.randint(low, high) for _ in range(3))


def generate_captcha(length=4):
    chars = string.ascii_uppercase + string.digits
    # 排除易混淆字符
    chars = chars.replace("O", "").replace("0", "").replace("I", "").replace("1", "").replace("L", "")
    code = "".join(random.choice(chars) for _ in range(length))
    width, height = 120, 42
    image = Image.new("RGB", (width, height), (12, 28, 48))
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype("arial.ttf", 28)
    except Exception:
        font = ImageFont.load_default()

    for i, ch in enumerate(code):
        draw.text((18 + i * 24, random.randint(4, 10)), ch, font=font, fill=_rand_color(160, 240))

    for _ in range(6):
        draw.line(
            [
                (random.randint(0, width), random.randint(0, height)),
                (random.randint(0, width), random.randint(0, height)),
            ],
            fill=_rand_color(60, 140),
            width=1,
        )
    for _ in range(80):
        draw.point((random.randint(0, width), random.randint(0, height)), fill=_rand_color(80, 200))

    image = image.filter(ImageFilter.SMOOTH)
    buf = BytesIO()
    image.save(buf, "PNG")
    buf.seek(0)
    return code, buf