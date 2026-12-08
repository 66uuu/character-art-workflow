import argparse
import os
import shutil
import tempfile

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision
from PIL import Image, ImageDraw, ImageFont

BASE = os.path.dirname(os.path.abspath(__file__))
MODEL_SRC = os.path.join(BASE, "face_landmarker.task")
CONFIG = os.path.join(BASE, "微信列数.txt")

OVAL = [10,338,297,332,284,251,389,356,454,323,361,288,397,365,379,378,400,377,152,148,176,149,150,136,172,58,132,93,234,127,162,21,54,103,67,109]
LEYE = [33,7,163,144,145,153,154,155,133,173,157,158,159,160,161,246]
REYE = [362,382,381,380,374,373,390,249,263,466,388,387,386,385,384,398]
LEYEB = [276,283,282,295,285,300,293,334,296,336]
REYEB = [46,53,52,65,55,70,63,105,66,107]
NOSE = [168,6,197,195,5,4,1,2,98,327,294,278,344,440,275,274,45,220,115,48,64,98]
LIPS = [61,146,91,181,84,17,314,405,321,375,291,409,270,269,267,0,37,39,40,185,61]
LIPSI = [78,95,88,178,87,14,317,402,318,324,308,415,310,311,312,13,82,81,80,191,78]
IRIS_L = list(range(468, 473))
IRIS_R = list(range(473, 478))
SETS = [OVAL, LEYE, REYE, LEYEB, REYEB, NOSE, LIPS, LIPSI, IRIS_L, IRIS_R]

BITS = [(0,0,0x01),(0,1,0x02),(0,2,0x04),(1,0,0x08),(1,1,0x10),(1,2,0x20),(0,3,0x40),(1,3,0x80)]


def line(mask, a, b):
    x0, y0 = int(round(a[0])), int(round(a[1]))
    x1, y1 = int(round(b[0])), int(round(b[1]))
    dx, dy = abs(x1-x0), abs(y1-y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx - dy
    while True:
        if 0 <= y0 < mask.shape[0] and 0 <= x0 < mask.shape[1]:
            mask[y0, x0] = True
        if x0 == x1 and y0 == y1:
            break
        e2 = 2*err
        if e2 > -dy:
            err -= dy; x0 += sx
        if e2 < dx:
            err += dx; y0 += sy


def get_landmarks(img):
    model = MODEL_SRC
    if not os.path.isfile(model):
        raise SystemExit("缺少 face_landmarker.task")
    # mediapipe 打不开中文路径，复制到临时 ASCII 路径
    tmp = os.path.join(tempfile.gettempdir(), "face_landmarker.task")
    if os.path.abspath(model) != os.path.abspath(tmp):
        if not os.path.isfile(tmp) or os.path.getsize(tmp) != os.path.getsize(model):
            shutil.copyfile(model, tmp)
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    opts = vision.FaceLandmarkerOptions(base_options=mp_python.BaseOptions(model_asset_path=tmp), num_faces=1)
    with vision.FaceLandmarker.create_from_options(opts) as det:
        res = det.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb))
    if not res.face_landmarks:
        return None
    return np.array([[p.x * img.shape[1], p.y * img.shape[0]] for p in res.face_landmarks[0]])


def make_art(img, columns, max_rows):
    h, w = img.shape[:2]
    pts = get_landmarks(img)
    if pts is None:
        return None
    x0, y0 = pts[:,0].min(), pts[:,1].min()
    x1, y1 = pts[:,0].max(), pts[:,1].max()
    fw, fh = x1-x0, y1-y0
    cx0, cy0 = x0 - fw*0.45, y0 - fh*0.30
    cx1, cy1 = x1 + fw*0.45, y1 + fh*0.22
    # 按目标宽高比调整裁剪框
    aspect = (cy1-cy0)/(cx1-cx0)
    rows = columns * aspect / 2.0
    if rows > max_rows:
        columns = max(20, int(max_rows * 2.0 / aspect))
        rows = columns * aspect / 2.0
    dw = columns * 2
    dh = max(4, int(round(dw * aspect)) // 4 * 4)

    bx0, by0, bx1, by1 = cx0, cy0, cx1, cy1
    bw, bh = bx1-bx0, by1-by0
    target = dw/dh
    if bw/bh < target:
        need = bh*target; bx0 -= (need-bw)/2; bx1 += (need-bw)/2
    else:
        need = bw/target; by0 -= (need-bh)/2; by1 += (need-bh)/2

    mask = np.zeros((dh, dw), dtype=bool)
    def m(p):
        return ((p[0]-bx0)/(bx1-bx0)*(dw-1), (p[1]-by0)/(by1-by0)*(dh-1))
    for s in SETS:
        idx = s + [s[0]]
        for a, b in zip(idx, idx[1:]):
            line(mask, m(pts[a]), m(pts[b]))
    for s in (IRIS_L, IRIS_R):
        c = m(pts[s].mean(axis=0))
        x, y = int(round(c[0])), int(round(c[1]))
        for oy in range(-1, 2):
            for ox in range(-1, 2):
                if 0 <= y+oy < dh and 0 <= x+ox < dw:
                    mask[y+oy, x+ox] = True

    # 发丝/刘海：脸框外暗部边缘，稀疏取点
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    edge = cv2.Canny(gray, 35, 90)
    face_mask = np.zeros(gray.shape, np.uint8)
    cv2.fillPoly(face_mask, [pts[OVAL].astype(np.int32)], 255)
    brow_y = min(pts[i][1] for i in LEYEB + REYEB)
    ih, iw = gray.shape
    for gy in range(dh):
        for gx in range(dw):
            ix = int(round(bx0 + gx/(dw-1)*(bx1-bx0)))
            iy = int(round(by0 + gy/(dh-1)*(by1-by0)))
            if not (0 <= ix < iw and 0 <= iy < ih):
                continue
            if face_mask[iy, ix] == 0:
                if gray[iy, ix] < 125 and edge[max(0,iy-1):iy+2, max(0,ix-1):ix+2].any() and (gx+gy) % 2 == 0:
                    mask[gy, gx] = True
            elif iy < brow_y and gray[iy, ix] < 95 and (gx+gy) % 2 == 0:
                mask[gy, gx] = True

    H = dh // 4
    lines = []
    for cy in range(H):
        row = ""
        for cx in range(columns):
            code = 0x2800
            for dx, dy, bit in BITS:
                yy, xx = cy*4+dy, cx*2+dx
                if mask[yy, xx]:
                    code |= bit
            row += chr(code)
        lines.append(row)
    return "\n".join(lines), columns, H


def preview(text, columns, path):
    lines = text.split("\n")
    f = ImageFont.truetype(r"C:\Windows\Fonts\seguisym.ttf", 20)
    im = Image.new("RGB", (columns*11+24, len(lines)*24+24), "white")
    d = ImageDraw.Draw(im)
    for i, l in enumerate(lines):
        d.text((12, 12+i*24), l, font=f, fill="black")
    im.save(path)


def mockup(text, columns, path):
    W, H = 1080, 2400
    im = Image.new("RGB", (W, H), "#EDEDED")
    d = ImageDraw.Draw(im)
    # 顶栏
    d.rectangle([0, 0, W, 150], fill="#F7F7F7")
    d.text((W//2, 75), "微信", font=ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 34), fill="#111", anchor="mm")
    d.line([0, 150, W, 150], fill="#D8D8D8", width=2)
    # 气泡
    lines = text.split("\n")
    size = 30
    while size > 12:
        f = ImageFont.truetype(r"C:\Windows\Fonts\seguisym.ttf", size)
        tw = max(int(f.getlength(l)) for l in lines)
        th = len(lines) * int(size*1.15)
        if tw <= 860 and th <= 1700:
            break
        size -= 2
    f = ImageFont.truetype(r"C:\Windows\Fonts\seguisym.ttf", size)
    tw = max(int(f.getlength(l)) for l in lines)
    th = len(lines) * int(size*1.15)
    bx0, by0 = 90, 220
    bx1, by1 = bx0 + tw + 48, by0 + th + 40
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=18, fill="white", outline="#E2E2E2", width=2)
    # 小尾巴
    d.polygon([(bx0+20, by0+10), (bx0-10, by0+24), (bx0+20, by0+38)], fill="white")
    for i, l in enumerate(lines):
        d.text((bx0+24, by0+20+i*int(size*1.15)), l, font=f, fill="#111")
    # 底部输入栏
    d.rectangle([0, H-130, W, H], fill="#F7F7F7")
    d.line([0, H-130, W, H-130], fill="#D8D8D8", width=2)
    d.rounded_rectangle([120, H-100, W-120, H-30], radius=18, fill="white", outline="#D8D8D8", width=2)
    d.text((150, H-65), "输入消息…", font=ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 26), fill="#999", anchor="lm")
    im.save(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--columns", type=int, default=0)
    ap.add_argument("--rows", type=int, default=28)
    ap.add_argument("--no-open", action="store_true")
    args = ap.parse_args()

    image = os.path.abspath(args.image.strip('"'))
    if not os.path.isfile(image):
        print("找不到图片：", image)
        return 1
    columns = args.columns
    if columns <= 0:
        if os.path.isfile(CONFIG):
            try:
                columns = int(open(CONFIG, encoding="utf-8").read().strip().lstrip("\ufeff"))
            except Exception:
                columns = 36
        else:
            columns = 36
    img = cv2.imdecode(np.fromfile(image, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        print("图片读取失败")
        return 1
    img = img[:int(img.shape[0]*0.92), :]
    result = make_art(img, columns, args.rows)
    if not result:
        print("没检测到正脸。请换一张正脸照，或用电脑高清模式。")
        return 1
    text, columns, rows = result
    out_dir = os.path.join(os.path.dirname(image), "字符画输出")
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(image))[0]
    txt = os.path.join(out_dir, f"{stem}_手机微信_{columns}列.txt")
    open(txt, "w", encoding="utf-8", newline="\r\n").write(text)
    png = os.path.join(out_dir, f"{stem}_手机微信_{columns}列_预览.png")
    preview(text, columns, png)
    chat = os.path.join(out_dir, f"{stem}_手机微信_{columns}列_微信预览.png")
    mockup(text, columns, chat)
    print("手机微信模式完成")
    print("文本：", txt)
    print("点阵预览：", png)
    print("微信聊天预览：", chat)
    print(f"尺寸：{columns} 列 × {rows} 行")
    if columns < 32:
        print("提示：列数偏低，五官会比较糊；建议先做微信宽度校准。")
    if not args.no_open:
        os.startfile(out_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
