import argparse
import bisect
import os
import random
import shutil
import sys
import tempfile

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

BASE = os.path.dirname(os.path.abspath(__file__))

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simsun.ttc",
    r"C:\Windows\Fonts\seguisym.ttf",
    r"C:\Windows\Fonts\consola.ttf",
]

PRESETS = {
    "ascii": "·.,:;'\"`~-_=+*#%@&$WMNOQ0Z",
    "math": "·.,:;'\"`~-_=+*#%@&$αβγδεζηθικλμνξοπρστυφχψω←↑→↓↔⇐⇒⇔∑∏√∞≈≠≤≥±×÷∈∉⊂⊃∪∩",
    "mixed": "·.,:;'\"`~-_=+*#%@&$WMNOQ0Zαβγδεζηθικλμνξοπρστυφχψω←↑→↓↔⇐⇒⇔∑∏√∞≈≠≤≥±×÷∈∉⊂⊃∪∩一丨丶丿乙二亠人儿入八几刀力又口土士夕大女子小寸山川工己巾干广弓才门尸",
    "chinese": "·丶一乙二三十丁厂七卜人入八九几儿了力乃刀又三于干亏士工土才寸下大丈与万上小口山巾千乞川亿个勺久凡及夕丸么广亡门义之尸弓己已子卫也女飞刃习叉马乡",
}

_font_cache = {}
_density_cache = {}


def pick_font(ch, size):
    key = (ch, size)
    if key in _font_cache:
        return _font_cache[key]
    for path in FONT_CANDIDATES:
        if not os.path.isfile(path):
            continue
        try:
            font = ImageFont.truetype(path, size)
        except Exception:
            continue
        probe = Image.new("L", (size * 2, size * 2), 255)
        d = ImageDraw.Draw(probe)
        try:
            d.text((size, size), ch, font=font, fill=0, anchor="mm")
        except Exception:
            continue
        if ImageOps.invert(probe).getbbox() is not None:
            _font_cache[key] = font
            return font
    font = ImageFont.truetype(FONT_CANDIDATES[-1], size)
    _font_cache[key] = font
    return font


def glyph_density(ch, size):
    key = (ch, size)
    if key in _density_cache:
        return _density_cache[key]
    font = pick_font(ch, size)
    probe = Image.new("L", (size, size), 255)
    d = ImageDraw.Draw(probe)
    d.text((size / 2, size / 2), ch, font=font, fill=0, anchor="mm")
    arr = np.asarray(probe)
    value = float((arr < 128).mean())
    _density_cache[key] = value
    return value


def build_charset(text):
    chars = []
    seen = set()
    for ch in text:
        if ch in "\r\n\t":
            continue
        if ch == " ":
            continue
        if ch in seen:
            continue
        seen.add(ch)
        chars.append(ch)
    if not chars:
        chars = list(PRESETS["ascii"])
    return chars


def face_crop(image):
    os.environ.setdefault("GLOG_minloglevel", "2")
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
    try:
        import mediapipe as mp
        from mediapipe.tasks import python as mp_python
        from mediapipe.tasks.python import vision
    except Exception:
        return image
    model = os.path.join(BASE, "face_landmarker.task")
    if not os.path.isfile(model):
        return image
    tmp = os.path.join(tempfile.gettempdir(), "face_landmarker.task")
    if not os.path.isfile(tmp) or os.path.getsize(tmp) != os.path.getsize(model):
        shutil.copyfile(model, tmp)
    rgb = np.asarray(image)
    options = vision.FaceLandmarkerOptions(
        base_options=mp_python.BaseOptions(model_asset_path=tmp),
        num_faces=1,
    )
    try:
        with vision.FaceLandmarker.create_from_options(options) as detector:
            result = detector.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    except Exception:
        return image
    if not result.face_landmarks:
        return image
    pts = np.array([[p.x * image.width, p.y * image.height] for p in result.face_landmarks[0]])
    x0, y0 = pts[:, 0].min(), pts[:, 1].min()
    x1, y1 = pts[:, 0].max(), pts[:, 1].max()
    fw, fh = x1 - x0, y1 - y0
    cx0, cy0 = max(0, int(x0 - fw * 0.32)), max(0, int(y0 - fh * 0.42))
    cx1, cy1 = min(image.width, int(x1 + fw * 0.32)), min(image.height, int(y1 + fh * 0.22))
    if cx1 - cx0 < 60 or cy1 - cy0 < 60:
        return image
    return image.crop((cx0, cy0, cx1, cy1))


def prepare_gray(image, args):
    g = ImageOps.grayscale(image)
    g = ImageOps.autocontrast(g, cutoff=1)
    if args.clahe > 0:
        arr = cv2.createCLAHE(clipLimit=args.clahe, tileGridSize=(8, 8)).apply(np.asarray(g))
        g = Image.fromarray(arr)
    if args.gamma != 1.0:
        g = g.point(lambda v: int(255 * ((v / 255.0) ** args.gamma)))
    g = ImageEnhance.Brightness(g).enhance(args.brightness)
    g = ImageEnhance.Contrast(g).enhance(args.contrast)
    if args.sharpen > 0:
        g = g.filter(ImageFilter.UnsharpMask(radius=2, percent=int(160 * args.sharpen), threshold=3))
    return g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--output", default="")
    ap.add_argument("--width", type=int, default=300, help="字符列数")
    ap.add_argument("--cell", type=int, default=14, help="每个字符格的像素宽度")
    ap.add_argument("--charset", choices=list(PRESETS) + ["custom"], default="mixed")
    ap.add_argument("--text", default="", help="自定义字符或文字")
    ap.add_argument("--format", choices=["jpg", "png"], default="jpg")
    ap.add_argument("--clahe", type=float, default=2.0)
    ap.add_argument("--gamma", type=float, default=1.45)
    ap.add_argument("--brightness", type=float, default=0.95)
    ap.add_argument("--contrast", type=float, default=1.08)
    ap.add_argument("--sharpen", type=float, default=1.0)
    ap.add_argument("--style", choices=["grid", "organic", "flow", "faithful"], default="faithful")
    ap.add_argument("--color", action="store_true", help="高保真模式用原图颜色绘制字符")
    ap.add_argument("--ink-shade", action="store_true", help="白底模式按明暗给字色：暗部纯黑、亮部浅灰或留白")
    ap.add_argument("--color-darken", type=float, default=0.55, help="彩色字符亮部最低压暗系数")
    ap.add_argument("--no-edge-chars", action="store_true", help="高保真模式不替换边缘线条字符")
    ap.add_argument("--dense", action="store_true", help="少量字符时用放大/描边/叠印补足墨量")
    ap.add_argument("--glyph-scale", type=float, default=0.95, help="少字密集模式的字号，按格宽比例，建议 0.80-0.95")
    ap.add_argument("--crop", choices=["none", "face"], default="none", help="face=自动裁到人脸")
    ap.add_argument("--layers", type=int, default=2, help="有机/流动模式下每个格子的字符层数")
    ap.add_argument("--jitter", type=float, default=0.35, help="错位幅度，按格宽比例")
    ap.add_argument("--scale", type=float, default=1.18, help="边缘/暗部字符最大放大倍数")
    ap.add_argument("--flow-seed", type=int, default=3, help="流动模式种子间距（格）")
    ap.add_argument("--flow-steps", type=int, default=40, help="流动模式每条曲线最长步数")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--invert", action="store_true")
    args = ap.parse_args()

    image_path = os.path.abspath(args.image.strip('"'))
    if not os.path.isfile(image_path):
        print("找不到图片：", image_path)
        return 1
    if args.width < 40:
        print("列数太小，至少 40")
        return 1

    raw = args.text if args.charset == "custom" else PRESETS[args.charset]
    chars = build_charset(raw)
    if len(chars) < 2:
        print("字符集至少需要 2 个不同字符")
        return 1

    size = max(12, args.cell * 2)
    scored = [(glyph_density(ch, size), ch) for ch in chars]
    scored.sort(key=lambda x: x[0])
    vals = [s for s, _ in scored]
    lo, hi = vals[0], vals[-1]
    if hi - lo < 1e-6:
        print("字符集笔画密度太接近，无法形成明暗")
        return 1
    vals = [(v - lo) / (hi - lo) for v in vals]
    chars = [c for _, c in scored]

    img = Image.open(image_path).convert("RGB")
    if args.crop == "face":
        img = face_crop(img)
    g = prepare_gray(img, args)
    w, h = g.size
    cols = args.width
    cell_w = max(6, args.cell)
    cell_h = max(8, int(round(cell_w * (1.0 if len(chars) <= 4 else 1.55))))
    rows = max(1, int(round(cols * (h / w) * (cell_w / cell_h))))
    small = g.resize((cols, rows), Image.Resampling.LANCZOS)
    pix = np.asarray(small, dtype=np.float32) / 255.0
    rgb = np.asarray(img.resize((cols, rows), Image.Resampling.LANCZOS))
    gx = cv2.Sobel(pix, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(pix, cv2.CV_32F, 0, 1, ksize=3)
    edge = cv2.magnitude(gx, gy)
    edge = edge / max(float(edge.max()), 1e-6)

    out_w, out_h = cols * cell_w, rows * cell_h
    canvas = Image.new("RGB", (out_w, out_h), "white" if not args.invert else "black")
    draw = ImageDraw.Draw(canvas)
    font_size = max(8, int(cell_h * 0.82))
    fill = (0, 0, 0) if not args.invert else (255, 255, 255)
    rng = random.Random(args.seed)

    def draw_char(px, py, target, e):
        idx = bisect.bisect_left(vals, target)
        if idx >= len(chars):
            idx = len(chars) - 1
        elif idx > 0 and abs(vals[idx - 1] - target) < abs(vals[idx] - target):
            idx -= 1
        if target < 0.16 and rng.random() < 0.07:
            return
        jx = rng.uniform(-1, 1) * args.jitter * cell_w
        jy = rng.uniform(-1, 1) * args.jitter * cell_h
        sc = 0.80 + 0.42 * e + 0.12 * (1.0 - target)
        sc = min(sc, args.scale)
        fs = max(8, int(round(font_size * sc / 2)) * 2)
        if args.layers >= 2 and target > 0.28:
            idx2 = idx + rng.choice([-3, -2, -1, 1, 2, 3])
            idx2 = min(max(idx2, 0), len(chars) - 1)
            ch2 = chars[idx2]
            fs2 = max(8, int(round(fs * 0.82 / 2)) * 2)
            f2 = pick_font(ch2, fs2)
            ox = jx + rng.uniform(-0.45, 0.45) * cell_w
            oy = jy + rng.uniform(-0.45, 0.45) * cell_h
            bg = (150, 150, 150) if not args.invert else (80, 80, 80)
            draw.text((px * cell_w + cell_w / 2 + ox, py * cell_h + cell_h / 2 + oy), ch2, font=f2, fill=bg, anchor="mm")
        ch = chars[idx]
        font = pick_font(ch, fs)
        draw.text((px * cell_w + cell_w / 2 + jx, py * cell_h + cell_h / 2 + jy), ch, font=font, fill=fill, anchor="mm")

    if args.style == "flow":
        # 结构张量给出发丝/轮廓方向，平坦区域用绕中心的弧线兜底
        jxx = cv2.GaussianBlur(gx * gx, (0, 0), 2)
        jyy = cv2.GaussianBlur(gy * gy, (0, 0), 2)
        jxy = cv2.GaussianBlur(gx * gy, (0, 0), 2)
        theta_e = 0.5 * np.arctan2(2 * jxy, jxx - jyy) + np.pi / 2
        yy, xx = np.mgrid[0:rows, 0:cols]
        theta_r = np.arctan2(yy - rows / 2, xx - cols / 2) + np.pi / 2
        mag = cv2.magnitude(gx, gy)
        mag = mag / max(float(mag.max()), 1e-6)
        wgt = np.clip(mag * 4.0, 0, 1)
        vx = wgt * np.cos(2 * theta_e) + (1 - wgt) * np.cos(2 * theta_r)
        vy = wgt * np.sin(2 * theta_e) + (1 - wgt) * np.sin(2 * theta_r)
        theta = 0.5 * np.arctan2(vy, vx)
        occ = np.zeros((rows, cols), dtype=bool)

        def put(px, py):
            xi, yi = int(round(px)), int(round(py))
            if not (0 <= xi < cols and 0 <= yi < rows) or occ[yi, xi]:
                return False
            occ[yi, xi] = True
            draw_char(px, py, 1.0 - float(pix[yi, xi]), float(edge[yi, xi]))
            return True

        seed_step = max(2, args.flow_seed)
        for sy in range(0, rows, seed_step):
            for sx in range(0, cols, seed_step):
                if occ[sy, sx]:
                    continue
                for direction in (1.0, -1.0):
                    px, py = float(sx), float(sy)
                    for _ in range(args.flow_steps):
                        xi, yi = int(round(px)), int(round(py))
                        if not (0 <= xi < cols and 0 <= yi < rows):
                            break
                        if not put(px, py):
                            break
                        th = theta[yi, xi]
                        px += direction * np.cos(th)
                        py += direction * np.sin(th)
        # 暗部补洞，亮部保留曲线的呼吸感
        for y in range(rows):
            for x in range(cols):
                if occ[y, x]:
                    continue
                target = 1.0 - float(pix[y, x])
                if target > 0.20 and rng.random() < 0.60:
                    put(x, y)
    else:
        for y in range(rows):
            for x in range(cols):
                target = 1.0 - float(pix[y, x])
                idx = bisect.bisect_left(vals, target)
                if idx >= len(chars):
                    idx = len(chars) - 1
                elif idx > 0 and abs(vals[idx - 1] - target) < abs(vals[idx] - target):
                    idx -= 1
                if args.style == "faithful":
                    ch = chars[idx]
                    if not args.no_edge_chars and edge[y, x] > 0.28 and target > 0.22:
                        ang = (np.degrees(np.arctan2(gy[y, x], gx[y, x])) + 180) % 180
                        if ang < 22.5 or ang >= 157.5:
                            ch = "|"
                        elif ang < 67.5:
                            ch = "\\"
                        elif ang < 112.5:
                            ch = "-"
                        else:
                            ch = "/"
                    if args.color:
                        lum = float(pix[y, x])
                        fac = args.color_darken + (1.0 - args.color_darken) * (1.0 - lum)
                        color = tuple(int(v * fac) for v in rgb[y, x])
                    else:
                        if args.ink_shade and not args.invert:
                            if target < 0.12:
                                continue
                            if edge[y, x] < 0.18 and rng.random() < max(0.0, 0.88 - target):
                                continue
                            color = (0, 0, 0)
                        else:
                            color = fill
                    if args.dense or len(chars) <= 4:
                        # 少字模式：字号贴满格宽并统一描边，靠颜色与笔画密度还原明暗
                        cx = x * cell_w + cell_w / 2
                        cy = y * cell_h + cell_h / 2
                        fsize = max(8, int(round(cell_w * args.glyph_scale)))
                        if args.ink_shade and not args.invert:
                            fsize = max(8, int(round(fsize * (0.68 + 0.32 * target))))
                        font = pick_font(ch, fsize)
                        draw.text((cx, cy), ch, font=font, fill=color, anchor="mm", stroke_width=1, stroke_fill=color)
                    else:
                        fsize = max(8, int(round(cell_h * 0.90)))
                        font = pick_font(ch, fsize)
                        draw.text((x * cell_w + cell_w / 2, y * cell_h + cell_h / 2), ch, font=font, fill=color, anchor="mm")
                elif args.style == "grid":
                    ch = chars[idx]
                    font = pick_font(ch, font_size)
                    draw.text((x * cell_w + cell_w / 2, y * cell_h + cell_h / 2), ch, font=font, fill=fill, anchor="mm")
                else:
                    draw_char(float(x), float(y), target, float(edge[y, x]))

    if not args.output:
        out_dir = os.path.join(os.path.dirname(image_path), "字符画输出")
        os.makedirs(out_dir, exist_ok=True)
        stem = os.path.splitext(os.path.basename(image_path))[0]
        args.output = os.path.join(out_dir, f"{stem}_字符画_{cols}列_{args.charset}.{args.format}")
    else:
        os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)

    if args.format == "jpg":
        canvas.save(args.output, quality=95, subsampling=0)
    else:
        canvas.save(args.output, optimize=True)
    print("字符画图片完成")
    print("输出：", args.output)
    print(f"尺寸：{out_w} × {out_h}，{cols} 列 × {rows} 行，字符集 {len(chars)} 个")
    return 0


if __name__ == "__main__":
    sys.exit(main())
