from PIL import Image
import os

base = os.path.dirname(os.path.abspath(__file__))
names = [
    "01_thanh_phan_dung_chung.png",
    "02_khung_ung_dung.png",
    "03_trang_chu.png",
    "04_cac_trang_chinh.png",
    "05_chi_tiet.png",
]
for name in names:
    path = os.path.join(base, name)
    im = Image.open(path).convert("RGB")
    w, h = im.size
    px = im.load()
    bg = px[2, h - 2]
    # ignore the right-most 340px (fixed demo badge at bottom-right, if any)
    limit = w - 340
    last = h - 1
    for y in range(h - 1, -1, -1):
        diff = 0
        for x in range(0, limit, 4):
            r, g, b = px[x, y]
            if abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) > 24:
                diff += 1
        if diff > 2:
            last = y
            break
    bottom = min(h, last + 1)
    # keep a little breathing room but at most 24px
    bottom = min(h, bottom + 16)
    im.crop((0, 0, w, bottom)).save(path)
    print(name, w, "->", bottom)
