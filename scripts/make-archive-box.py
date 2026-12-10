#!/usr/bin/env python3
"""books_archive_illus_1.png → archive-box.png
   바깥 순백 배경만 테두리 flood-fill로 투명 처리(내부 크림색 표지는 그대로),
   가장자리는 살짝 페더링해 계단 없이, 192px 이하로 줄여 저장."""
import sys
import numpy as np
from PIL import Image

SRC = sys.argv[1] if len(sys.argv) > 1 else "downloads/books_archive_illus_1.png"
DST = sys.argv[2] if len(sys.argv) > 2 else "work/books-repo/archive-box.png"
SIZE = 192

img = Image.open(SRC).convert("RGBA")
a = np.asarray(img).astype(np.uint8)
h, w = a.shape[:2]
rgb = a[:, :, :3].astype(np.int16)
mn = rgb.min(axis=2)
mx = rgb.max(axis=2)

# 순백에 가까운 픽셀 (아주 옅은 회색 안티에일리어스까지 포함)
whiteish = (mn >= 238) & ((mx - mn) <= 10)

# --- 테두리에서 시작하는 scanline flood fill (4방향) ---
outside = np.zeros((h, w), dtype=bool)
stack = []
for x in range(w):
    if whiteish[0, x]: stack.append((x, 0))
    if whiteish[h - 1, x]: stack.append((x, h - 1))
for y in range(h):
    if whiteish[y, 0]: stack.append((0, y))
    if whiteish[y, w - 1]: stack.append((w - 1, y))

while stack:
    x, y = stack.pop()
    if outside[y, x] or not whiteish[y, x]:
        continue
    # 한 줄(scanline)씩 칠하고, 위·아래 줄의 경계 픽셀을 다음 후보로
    xl = x
    while xl > 0 and whiteish[y, xl - 1] and not outside[y, xl - 1]:
        xl -= 1
    xr = x
    while xr < w - 1 and whiteish[y, xr + 1] and not outside[y, xr + 1]:
        xr += 1
    outside[y, xl:xr + 1] = True
    for ny in (y - 1, y + 1):
        if 0 <= ny < h:
            row_o = outside[ny]
            row_w = whiteish[ny]
            seg = ~row_o[xl:xr + 1] & row_w[xl:xr + 1]
            if seg.any():
                idx = np.flatnonzero(seg) + xl
                # 연속 구간마다 하나씩
                starts = idx[np.r_[True, np.diff(idx) > 1]]
                for sx in starts:
                    stack.append((int(sx), ny))

print("outside px:", int(outside.sum()), "/", h * w)

# --- 알파: 바깥은 0, 경계는 부드럽게 (3x3 평균 2회 = 약 1.2px 페더) ---
alpha = np.where(outside, 0.0, 1.0)
k = np.array([[1, 2, 1], [2, 4, 2], [1, 2, 1]], dtype=np.float32) / 16.0
for _ in range(2):
    p = np.pad(alpha, 1, mode="edge")
    alpha = sum(k[i, j] * p[i:i + h, j:j + w] for i in range(3) for j in range(3))
# 바깥 쪽은 완전투명 유지
alpha = np.where(outside, 0.0, alpha)

out = a.copy()
out[:, :, 3] = np.clip(alpha * 255.0 + 0.5, 0, 255).astype(np.uint8)

# --- 내용 경계로 크롭 (여백 6px) ---
ys, xs = np.nonzero(out[:, :, 3] > 8)
y0, y1 = max(ys.min() - 6, 0), min(ys.max() + 7, h)
x0, x1 = max(xs.min() - 6, 0), min(xs.max() + 7, w)
crop = Image.fromarray(out, "RGBA").crop((x0, y0, x1, y1))
print("crop:", crop.size)

# --- 정사각 캔버스에 맞춰 192px (비율 유지, 남는 곳 투명) ---
cw, ch = crop.size
scale = SIZE / max(cw, ch)
nw, nh = max(1, round(cw * scale)), max(1, round(ch * scale))
small = crop.resize((nw * 2, nh * 2), Image.LANCZOS).resize((nw, nh), Image.LANCZOS)
canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
canvas.paste(small, ((SIZE - nw) // 2, (SIZE - nh) // 2), small)
# 192색 팔레트로 줄여 저장 (표시 크기 56px에서 차이 없이 1/5 용량)
flat = canvas.quantize(colors=192, method=Image.FASTOCTREE, dither=Image.FLOYDSTEINBERG)
flat.save(DST, optimize=True)
print("saved", DST, canvas.size)
