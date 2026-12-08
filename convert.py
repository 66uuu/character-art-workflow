import argparse
import os
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
NODE = shutil.which("node") or "node"
CLI = os.path.join(BASE, "node_modules", "asciiloom", "dist-cli", "cli.js")


def render_preview(text, mode, png_path):
    lines = text.rstrip("\n").split("\n")
    if mode == "braille":
        font_path, size, lh = r"C:\Windows\Fonts\seguisym.ttf", 12, 14
    else:
        font_path = r"C:\Windows\Fonts\consola.ttf"
        if len(lines[0]) > 100:
            size, lh = 6, 6
        elif len(lines[0]) > 60:
            size, lh = 9, 9
        else:
            size, lh = 12, 13
    font = ImageFont.truetype(font_path, size)
    w = max(int(font.getlength(line)) for line in lines) + 20
    h = len(lines) * lh + 20
    im = Image.new("RGB", (w, h), "white")
    draw = ImageDraw.Draw(im)
    for i, line in enumerate(lines):
        draw.text((10, 10 + i * lh), line, font=font, fill="black")
    im.save(png_path)
    return lines


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("image")
    parser.add_argument("--width", type=int, default=100)
    parser.add_argument("--mode", choices=["shape", "braille", "punctuation"], default="shape")
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args()

    image = os.path.abspath(args.image.strip('"'))
    if not os.path.isfile(image):
        print("找不到图片：", image)
        return 1
    if not os.path.isfile(CLI):
        print("缺少 asciiloom，请在当前目录执行：npm install asciiloom")
        return 1
    if args.width < 20:
        print("宽度太小，至少 20")
        return 1

    out_dir = os.path.join(os.path.dirname(image), "字符画输出")
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(image))[0]
    suffix = f"{args.mode}_{args.width}列"
    txt_path = os.path.join(out_dir, f"{stem}_{suffix}.txt")

    cmd = [NODE, CLI, image, "--width", str(args.width), "--format", "text", "-o", txt_path]
    if args.mode == "shape":
        cmd += ["--style", "shape", "--detail", "1.2"]
    elif args.mode == "braille":
        cmd += ["--style", "braille"]
    else:
        cmd += ["--style", "detailed", "--ramp", "@#%*+=~-:;,. "]

    print("正在转换……")
    subprocess.run(cmd, check=True, cwd=BASE)

    with open(txt_path, encoding="utf-8") as f:
        text = f.read()
    png_path = os.path.join(out_dir, f"{stem}_{suffix}_预览.png")
    lines = render_preview(text, args.mode, png_path)

    print("转换完成")
    print("文本：", txt_path)
    print("预览：", png_path)
    print(f"尺寸：{len(lines)} 行 × {max(len(line) for line in lines)} 字符")
    if args.width >= 100:
        print("提示：100/200 列在手机微信会折行，建议电脑/宽窗口查看或直接看预览图。")
    if not args.no_open:
        os.startfile(out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
