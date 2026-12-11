"""Render assembled / exploded views of LoRaFind with numbered callouts.
python3 render.py build_dir out_dir
"""
import json
import os
import sys

import numpy as np
import pyvista as pv
from PIL import Image, ImageDraw, ImageFont

BUILD, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
meta = json.load(open(os.path.join(BUILD, "parts.json")))
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONTB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
W, Hh = 1600, 1300
PANEL = 640


meta_by = {m["name"]: m for m in meta}
HOFF = (0, 90, 0)


def screen_texture():
    import math
    im = Image.new("RGB", (240, 480), "#05070a")
    d = ImageDraw.Draw(im)
    f1 = ImageFont.truetype(FONTB, 50); f2 = ImageFont.truetype(FONT, 22); f3 = ImageFont.truetype(FONTB, 22)
    d.text((14, 10), "МАЯК #1", font=f3, fill="#9fb3c8")
    d.text((150, 10), "87%", font=f3, fill="#ffd400")
    cx, cy = 120, 165
    d.ellipse([cx - 95, cy - 95, cx + 95, cy + 95], outline="#2a3340", width=5)
    a = math.radians(32)
    def rot(x, y):
        return (cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a))
    d.polygon([rot(0, -80), rot(38, 12), rot(11, 3), rot(11, 66), rot(-11, 66), rot(-11, 3), rot(-38, 12)], fill="#ff6a13")
    d.text((40, 280), "248 м", font=f1, fill="#ffffff")
    d.text((16, 350), "RSSI −97 дБм", font=f2, fill="#9fb3c8")
    d.text((16, 384), "GPS ✓ 3 хв тому", font=f2, fill="#7ddc8a")
    d.text((16, 420), "[PING] зумер", font=f3, fill="#ffd400")
    im = im.rotate(-90, expand=True)
    return pv.numpy_to_texture(np.array(im))


TEX = None


def add_screen(pl, c):
    global TEX
    if TEX is None:
        TEX = screen_texture()
    plane = pv.Plane(center=(c[0], c[1], c[2] + 0.12), direction=(0, 0, 1), i_size=22, j_size=11)
    plane.texture_map_to_plane(inplace=True)
    pl.add_mesh(plane, texture=TEX, ambient=1.0, diffuse=0.0, specular=0.0)


def hex2rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def scene(group, exploded, cam, title, fname, labels=True, scale_ex=1.0, sub=""):
    pl = pv.Plotter(off_screen=True, window_size=(W, Hh), lighting="none")
    pl.set_background("#f4f5f7", top="#ffffff")
    for pos, inten in (((300, -400, 700), 0.85), ((-500, 200, 400), 0.35), ((200, 300, -200), 0.15)):
        pl.add_light(pv.Light(position=pos, focal_point=(0, 0, 0), light_type="scene light", intensity=inten))
    pl.add_light(pv.Light(light_type="headlight", intensity=0.25))
    anchors = []
    for p in meta:
        if group != "all" and p["group"] != group:
            continue
        if p["name"] == "hunter_tft_active":
            continue
        m = pv.read(os.path.join(BUILD, "mesh", p["name"] + ".stl"))
        off = np.array(p["offset"]) if group == "all" else np.zeros(3)
        if exploded:
            off = off + np.array(p["explode"]) * scale_ex
        m = m.translate(off, inplace=False)
        m = m.compute_normals(feature_angle=35, split_vertices=True)
        metal = p["colour"] in ("#b8bcc2", "#d4af37", "#c08a3e", "#c0c0c0", "#9aa0a6", "#d0d0d0")
        clear = p["colour"] in ("#a9d6ff", "#cfe8ff")
        pl.add_mesh(m, color=hex2rgb(p["colour"]), smooth_shading=True,
                    specular=0.6 if metal else 0.25, specular_power=40 if metal else 12,
                    ambient=0.28, diffuse=0.8, opacity=0.15 if clear else 1.0)
        if p["label"]:
            c, size = np.array(p["bbox"][0]) + off, np.array(p["bbox"][1])
            anchors.append((p["label"], c + np.array([0, 0, size[2] * 0.3])))
        # silhouette-ish outlines for crisp technical look
        if not clear and p["name"] != "hunter_tft_active":
            edges = m.extract_feature_edges(feature_angle=50, boundary_edges=False,
                                            non_manifold_edges=False, manifold_edges=False)
            if edges.n_points:
                pl.add_mesh(edges, color="#1a1a1a", line_width=1.2, opacity=0.35)
    pl.view_vector(cam["dir"], cam.get("up", (0, 0, 1)))
    pl.reset_camera()
    pl.camera.zoom(cam.get("zoom", 1.0))
    if "pan" in cam:
        f = np.array(pl.camera.focal_point); p_ = np.array(pl.camera.position)
        pl.camera.focal_point = tuple(f + cam["pan"]); pl.camera.position = tuple(p_ + cam["pan"])
    if group in ("hunter", "all"):
        add_screen(pl, np.array(meta_by["hunter_tft_active"]["bbox"][0]) + (np.array(HOFF) if group == "all" else 0)
                   + (np.array(meta_by["hunter_tft_active"]["explode"]) if exploded else 0))
    pl.enable_anti_aliasing("ssaa")
    img = pl.screenshot(None, return_img=True)
    # project anchors to screen
    ren = pl.renderer
    pts2 = []
    for lab, a in anchors:
        ren.SetWorldPoint(*a, 1.0)
        ren.WorldToDisplay()
        x, y, _ = ren.GetDisplayPoint()
        pts2.append((lab, x, Hh - y))
    pl.close()
    model = Image.fromarray(img).convert("RGB")
    canvas_w = W + (PANEL if labels and pts2 else 0)
    im = Image.new("RGB", (canvas_w, Hh), "#ffffff")
    im.paste(model, (0, 0))
    d = ImageDraw.Draw(im)
    ft = ImageFont.truetype(FONTB, 44)
    fs = ImageFont.truetype(FONT, 26)
    fn = ImageFont.truetype(FONTB, 24)
    fl = ImageFont.truetype(FONT, 27)
    d.text((60, 44), title, font=ft, fill="#16181c")
    if sub:
        d.text((62, 104), sub, font=fs, fill="#5a5f66")
    if labels and pts2:
        P = np.array([[x, y] for _, x, y in pts2], float)
        C = P.mean(axis=0)
        B = []
        for p in P:
            v = p - C
            n_ = np.linalg.norm(v)
            v = v / n_ if n_ > 1 else np.array([0, -1.0])
            B.append(p + v * 120)
        B = np.array(B)
        for _ in range(400):
            for a in range(len(B)):
                for b in range(a + 1, len(B)):
                    dv = B[a] - B[b]
                    dist = np.linalg.norm(dv)
                    if dist < 56:
                        push = (dv / (dist + 1e-6)) * (56 - dist) / 2 if dist > 1e-3 else np.array([0, 28.0])
                        B[a] += push
                        B[b] -= push
            B[:, 0] = np.clip(B[:, 0], 40, W - 40)
            B[:, 1] = np.clip(B[:, 1], 170, Hh - 40)
        # number in reading order of the legend: top-to-bottom by bubble y
        order = np.argsort(B[:, 1])
        d.rectangle([W, 0, canvas_w, Hh], fill="#f7f7f8")
        d.line([(W, 0), (W, Hh)], fill="#e2e4e8", width=2)
        d.text((W + 40, 60), "Складові", font=ft, fill="#16181c")
        ly = 150
        big = len(order) > 15
        fl = ImageFont.truetype(FONT, 23 if big else 27)
        LH = 28 if big else 33
        GAP = 12 if big else 22
        for n, k in enumerate(order, start=1):
            lab, x, y = pts2[k]
            bx, by = B[k]
            d.line([(x, y), (bx, by)], fill="#33373d", width=2)
            d.ellipse([x - 5, y - 5, x + 5, y + 5], fill="#33373d")
            r = 22
            d.ellipse([bx - r, by - r, bx + r, by + r], fill="#ff6a13", outline="#ffffff", width=3)
            tw = d.textlength(str(n), font=fn)
            d.text((bx - tw / 2, by - 14), str(n), font=fn, fill="white")
            d.ellipse([W + 40, ly - 2, W + 80, ly + 38], fill="#ff6a13")
            tw = d.textlength(str(n), font=fn)
            d.text((W + 60 - tw / 2, ly + 4), str(n), font=fn, fill="white")
            # wrap long labels
            words, line, lines = lab.split(), "", []
            for w_ in words:
                if d.textlength(line + " " + w_, font=fl) > PANEL - 140:
                    lines.append(line)
                    line = w_
                else:
                    line = (line + " " + w_).strip()
            lines.append(line)
            for li, t in enumerate(lines):
                d.text((W + 96, ly + 4 + li * LH), t, font=fl, fill="#16181c")
            ly += LH * len(lines) + GAP
    im.save(os.path.join(OUT, fname), optimize=True)
    print("saved", fname)


tag_iso = dict(dir=(0.55, -0.75, 0.55), zoom=1.25, pan=(0, 0, -2))
tag_ex = dict(dir=(0.6, -0.75, 0.5), zoom=1.15)
hun_iso = dict(dir=(-0.45, -0.75, 0.6), zoom=1.3)
hun_ex = dict(dir=(-0.4, -0.8, 0.65), zoom=1.32)
all_iso = dict(dir=(-0.35, -0.8, 0.65), zoom=1.35)
scene("tag", False, tag_iso, "LoRaFind TAG — маячок на дрон",
      "01_tag_assembled.png", labels=False, sub="34 × 20 × 14 мм · LoRa 868 МГц + GNSS + зумер · ≈11 г")
scene("tag", True, tag_ex, "LoRaFind TAG — рознесений вид (порядок складання)",
      "02_tag_exploded.png", sub="знизу вгору: корпус → LiPo → плата з модулями → кришка")
scene("hunter", False, hun_iso, "LoRaFind HUNTER — ручний пеленгатор",
      "03_hunter_assembled.png", labels=False, sub="ESP32-S3 + SX1262 + GNSS + компас · знімна 3-елементна Yagi 868 МГц")
scene("hunter", True, hun_ex, "LoRaFind HUNTER — рознесений вид",
      "04_hunter_exploded.png", sub="корпус → 18650, компас → плата Heltec, кнопки → кришка → віконце; Yagi знімається")
scene("all", False, all_iso, "LoRaFind — комплект: маячок + пеленгатор",
      "00_hero.png", labels=False, sub="знайти дрон після падіння навіть без живлення від АКБ дрона")
scene("hunter", False, dict(dir=(0, 0, 1), up=(1, 0, 0), zoom=2.6, pan=(-88, 0, 0)),
      "Екран пеленгатора", "05_hunter_screen.png", labels=False,
      sub="стрілка на маяк (GPS + компас) · відстань · RSSI · кнопка PING вмикає зумер маяка")
