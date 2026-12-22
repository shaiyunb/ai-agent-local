# -*- coding: utf-8 -*-
"""生成两个简洁好看的 ICO 图标：千问（对话气泡）与 AI 智能体（机器人）。"""
from PIL import Image, ImageDraw, ImageFilter
import os


def blend(c1, c2, t):
    """线性插值两个 RGB 颜色。"""
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def base_tile(top, bottom):
    """画一个带柔和阴影的渐变圆角方块，返回 RGBA 图像。"""
    S = 1024
    pad = int(S * 0.07)
    grad = Image.new("RGBA", (S, S))
    d = ImageDraw.Draw(grad)
    for y in range(S):
        d.line([(0, y), (S, y)], fill=blend(top, bottom, y / (S - 1)) + (255,))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [pad, pad, S - pad, S - pad], radius=int(S * 0.22), fill=255
    )
    tile = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    tile.paste(grad, (0, 0), mask)

    shadow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle(
        [pad, pad + int(S * 0.015), S - pad, S - pad + int(S * 0.015)],
        radius=int(S * 0.22), fill=(15, 23, 42, 90),
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(int(S * 0.018)))
    return Image.alpha_composite(shadow, tile)


def draw_qwen(top):
    """千问图标：白色对话气泡 + 三个点 + 右上小星光。"""
    S = 1024
    img = base_tile((108, 75, 226), (46, 124, 214))
    d = ImageDraw.Draw(img)
    x1, y1, x2, y2 = int(S * 0.23), int(S * 0.30), int(S * 0.77), int(S * 0.65)
    d.rounded_rectangle([x1, y1, x2, y2], radius=int(S * 0.12), fill=(255, 255, 255, 250))
    d.polygon(
        [(int(S * 0.36), y2 - 12), (int(S * 0.29), int(S * 0.79)),
         (int(S * 0.52), y2 - 12)],
        fill=(255, 255, 255, 250),
    )
    for i in range(3):
        cx = int(S * (0.38 + 0.12 * i))
        cy = int(S * 0.47)
        r = int(S * 0.035)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=top + (255,))
    # 右上角四角星
    sx, sy, sr = int(S * 0.73), int(S * 0.25), int(S * 0.075)
    d.polygon(
        [(sx, sy - sr), (sx + int(sr * 0.28), sy - int(sr * 0.28)),
         (sx + sr, sy), (sx + int(sr * 0.28), sy + int(sr * 0.28)),
         (sx, sy + sr), (sx - int(sr * 0.28), sy + int(sr * 0.28)),
         (sx - sr, sy), (sx - int(sr * 0.28), sy - int(sr * 0.28))],
        fill=(255, 214, 102, 255),
    )
    return img


def draw_agent(top):
    """AI 智能体图标：白色机器人头像，带天线、耳朵和笑脸。"""
    S = 1024
    img = base_tile((0, 168, 190), (38, 96, 232))
    d = ImageDraw.Draw(img)
    cx = S // 2
    d.line([(cx, int(S * 0.21)), (cx, int(S * 0.31))],
           fill=(255, 255, 255, 240), width=int(S * 0.018))
    d.ellipse([cx - int(S * 0.032), int(S * 0.18), cx + int(S * 0.032), int(S * 0.25)],
              fill=(255, 214, 102, 255))
    d.rounded_rectangle([int(S * 0.19), int(S * 0.43), int(S * 0.26), int(S * 0.59)],
                        radius=int(S * 0.025), fill=(235, 248, 255, 250))
    d.rounded_rectangle([int(S * 0.74), int(S * 0.43), int(S * 0.81), int(S * 0.59)],
                        radius=int(S * 0.025), fill=(235, 248, 255, 250))
    d.rounded_rectangle([int(S * 0.25), int(S * 0.31), int(S * 0.75), int(S * 0.73)],
                        radius=int(S * 0.11), fill=(245, 251, 255, 252))
    for ex in (int(S * 0.39), int(S * 0.61)):
        ey = int(S * 0.48)
        r = int(S * 0.038)
        d.ellipse([ex - r, ey - r, ex + r, ey + r], fill=top + (255,))
    d.rounded_rectangle([int(S * 0.42), int(S * 0.60), int(S * 0.58), int(S * 0.645)],
                        radius=int(S * 0.02), fill=top + (255,))
    return img


def save_ico(img, path):
    """缩放并保存为多尺寸 Windows 图标。"""
    ico = img.resize((256, 256), Image.LANCZOS)
    ico.save(path, format="ICO",
             sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return os.path.getsize(path)


if __name__ == "__main__":
    qwen_path = r"E:\Qwen1.7B\qwen.ico"
    agent_path = r"D:\AI\AIAgent.ico"
    print("千问图标:", save_ico(draw_qwen((108, 75, 226)), qwen_path), "字节")
    print("智能体图标:", save_ico(draw_agent((0, 130, 160)), agent_path), "字节")
