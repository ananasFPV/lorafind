"""
LoRaFind — parametric CAD model (CadQuery).

Two devices:
  * TAG    — beacon that lives on the drone (own LiPo, GNSS, LoRa, buzzer)
  * HUNTER — handheld direction finder (Heltec Wireless Tracker, compass,
             18650, detachable 3-element 868 MHz Yagi)

Run:  python3 lorafind_cad.py  [out_dir]
Produces STEP (all parts) and STL (printable parts) + parts.json with
placement for assembled and exploded views (used by render.py).
All dimensions in millimetres. Z is up, X is the device's long axis.
"""
import json
import os
import sys

import cadquery as cq

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "build")

# ---------------------------------------------------------------- helpers

def rbox(lx, ly, lz, r=0.0, x=0, y=0, z=0):
    """Box with bottom face at z, centred in XY, optional vertical fillet."""
    b = cq.Workplane("XY").box(lx, ly, lz, centered=(True, True, False))
    if r > 0:
        b = b.edges("|Z").fillet(r)
    return b.translate((x, y, z))


def cyl(d, h, x=0, y=0, z=0, axis="Z"):
    """Cylinder; for axis Z bottom at z, for X/Y centred on given point."""
    if axis == "Z":
        return cq.Workplane("XY").circle(d / 2).extrude(h).translate((x, y, z))
    if axis == "X":
        return cq.Workplane("YZ").circle(d / 2).extrude(h).translate((x - h / 2, y, z))
    return cq.Workplane("XZ").circle(d / 2).extrude(h).translate((x, y + h / 2, z))


PARTS = []  # (name, shape, colour, printable, explode_offset, label_uk)


def add(name, shape, colour, label, explode=(0, 0, 0), printable=False, group=""):
    PARTS.append(dict(name=name, shape=shape, colour=colour, label=label,
                      explode=explode, printable=printable, group=group))


# =================================================================== TAG  (v2: light & cheap)
# Goal: as light/compact/cheap as possible so a tag can live on every drone.
# 34x20x13.6 mm, ~10 g with battery; custom 2-layer PCB assembled by JLC (one side).
T = dict(
    L=34.0, W=20.0,          # outer footprint (was 43x25)
    wall=1.0, floor=1.0, top=1.0,
    pcb_L=31.6, pcb_W=17.6, pcb_t=0.8,
    bat=(25.0, 12.0, 4.0),   # 401225 LiPo, ~100 mAh (backup for LOST mode, charged from drone 5 V)
    split=10.2,
)
z_bat0 = T["floor"]
z_bat1 = z_bat0 + T["bat"][2]
z_pcb0 = z_bat1 + 0.3 + 2.6          # 2.6 mm for bottom-side parts (GNSS module, buzzer)
z_pcb1 = z_pcb0 + T["pcb_t"]
z_top_out = z_pcb1 + 4.2 + T["top"]   # patch antenna 4 mm tall + clearance
z_top_in = z_top_out - T["top"]
inner_L = T["pcb_L"] + 0.4
inner_W = T["pcb_W"] + 0.4

tb = rbox(T["L"], T["W"], T["split"], 2.5)
tb = tb.faces("<Z").edges().fillet(0.8)
tb = tb.cut(rbox(inner_L, inner_W, 20, 1.5, z=T["floor"]))
for sx in (-1, 1):
    for sy in (-1, 1):
        tb = tb.union(rbox(2.0, 2.0, z_pcb0 - T["floor"],
                           x=sx * (inner_L / 2 - 1.0), y=sy * (inner_W / 2 - 1.0), z=T["floor"]))
for sy in (-1, 1):
    for sx in (-10.5, -8.5, -6.5):
        tb = tb.cut(rbox(0.9, 3.0, 1.8, x=sx, y=sy * (T["W"] / 2), z=z_pcb0 - 2.2))
tb = tb.cut(rbox(3.0, 6.4, 3.0, x=T["L"] / 2, y=0, z=z_pcb0 - 2.8))
tb = tb.cut(rbox(8.6, T["W"] + 2, 0.4, x=0, y=0, z=0))   # strap groove, 8 mm velcro / zip-tie
add("tag_bottom_shell", tb, "#2b2d31", "Нижній корпус (PETG, стінка 1 мм)", (0, 0, -28), True, "tag")

tl = rbox(T["L"], T["W"], z_top_out - T["split"], 2.5, z=T["split"])
tl = tl.faces(">Z").edges().fillet(1.0)
tl = tl.cut(rbox(inner_L, inner_W, z_top_in - T["split"], 1.5, z=T["split"]))
lip = rbox(inner_L - 0.3, inner_W - 0.3, T["split"] - z_pcb1 - 0.05, 1.4, z=z_pcb1 + 0.05)
lip = lip.cut(rbox(inner_L - 1.8, inner_W - 1.8, 5, 0.8, z=z_pcb1))
tl = tl.union(lip)
for sy in (-1, 1):
    for sx in (-8, 8):
        tl = tl.union(cq.Workplane("XY").sphere(0.4).translate((sx, sy * (inner_W / 2 - 0.15), z_pcb1 + 0.2)))
tl = tl.cut(cyl(1.6, 10, x=0.5, y=6.6, z=z_top_in - 1))   # LED window (lid itself thin -> no light pipe)
ant_z = z_pcb1 + 1.5
tl = tl.union(cyl(3.2, 2.0, x=-T["L"] / 2 - 0.6, y=-5.5, z=ant_z, axis="X"))
tl = tl.cut(cyl(1.5, 10, x=-T["L"] / 2, y=-5.5, z=ant_z, axis="X"))
gnss_mark = cq.Workplane("XY").circle(4.6).circle(4.0).extrude(1).translate((8.5, 0, z_top_out - 0.3))
tl = tl.cut(gnss_mark)
try:
    txt = (cq.Workplane("XY").workplane(offset=z_top_out - 0.3)
           .text("LF", 4.0, 1.0, combine=False, halign="center", valign="center",
                 font="DejaVu Sans", kind="bold").translate((-8.0, 0, 0)))
    tl = tl.cut(txt)
except Exception as e:
    print("text skipped:", e)
add("tag_lid", tl, "#ff6a13", "Кришка hi-vis (PETG)", (0, 0, 22), True, "tag")

bat = rbox(*T["bat"], 0.8, x=-2.0, z=z_bat0)
bat = bat.faces(">Z").edges().fillet(0.8)
add("tag_battery", bat, "#c9ccd1", "LiPo 401225 ~100 мА·год (резерв)", (0, 0, -16), False, "tag")

pcb = rbox(T["pcb_L"], T["pcb_W"], T["pcb_t"], 1.2, z=z_pcb0)
add("tag_pcb", pcb, "#1d5e3a", "Плата 32×18 мм (JLC, 2 шари, SMT)", (0, 0, 0), False, "tag")
rak = rbox(15.0, 15.5, 2.5, 0.3, x=-7.5, y=0, z=z_pcb1)
add("tag_lora_module", rak, "#b8bcc2", "LoRa RAK3172 (STM32WL)", (0, 0, 6), False, "tag")
patch = rbox(12.0, 12.0, 4.0, 0.4, x=8.5, y=0, z=z_pcb1)
patch = patch.union(cyl(4.0, 0.2, x=8.5, y=0, z=z_pcb1 + 4.0)).union(cyl(0.9, 0.4, x=9.6, y=0, z=z_pcb1 + 4.0))
add("tag_gnss_patch", patch, "#d8c9a3", "GNSS-антена 12×12", (0, 0, 6), False, "tag")
gnss = rbox(10.1, 9.7, 2.4, 0.2, x=8.5, y=0, z=z_pcb0 - 2.4)
add("tag_gnss_module", gnss, "#9aa0a6", "GNSS ATGM336H (GPS+BDS)", (0, 0, -6), False, "tag")
buz = rbox(7.5, 7.5, 2.5, 0.3, x=-8.5, y=0, z=z_pcb0 - 2.5)
buz = buz.cut(cyl(1.6, 1, x=-8.5, y=0, z=z_pcb0 - 2.6))
add("tag_buzzer", buz, "#151515", "SMD-зумер 7.5 мм (~80 дБ)", (0, 0, -6), False, "tag")
jst = rbox(4.25, 6.0, 2.4, x=T["L"] / 2 - 3.0, y=0, z=z_pcb0 - 2.4)
add("tag_jst", jst, "#f2f2f2", "JST-SH 3pin: 5V/GND/сигнал з FC", (0, 0, -6), False, "tag")
led = rbox(1.6, 0.8, 0.6, x=0.5, y=6.6, z=z_pcb1)
add("tag_led", led, "#ffffff", "", (0, 0, 6), False, "tag")
for i, (sx, sy, lx, ly) in enumerate([(1, -5.5, 2.9, 1.6), (1, 5.0, 2.0, 1.25), (-1.5, 6.5, 1.6, 0.8)]):
    add(f"tag_smd_{i}", rbox(lx, ly, 0.9, x=sx, y=sy, z=z_pcb0 - 0.9), "#202020", "", (0, 0, -6), False, "tag")

ant = cyl(0.8, 82.0, x=-T["L"] / 2 - 41.0, y=-5.5, z=ant_z, axis="X")
sleeve = cyl(1.8, 10.0, x=-T["L"] / 2 - 1.5 - 5.0, y=-5.5, z=ant_z, axis="X")
tip = cq.Workplane("XY").sphere(0.9).translate((-T["L"] / 2 - 82.0, -5.5, ant_z))
inside = cyl(0.8, 3.0, x=-T["L"] / 2 + 0.8, y=-5.5, z=ant_z, axis="X")
add("tag_antenna", ant.union(inside), "#c08a3e", "Антена 868 МГц λ/4 дріт (82 мм)", (-12, 0, 5), False, "tag")
add("tag_antenna_sleeve", sleeve.union(tip), "#111111", "", (-12, 0, 5), False, "tag")


# =================================================================== HUNTER
H = dict(x0=-70.0, x1=60.0, W=46.0, split=16.0, h=30.0, wall=2.0)
HL = H["x1"] - H["x0"]
hx = (H["x0"] + H["x1"]) / 2
HOFF = (0, 90, 0)  # hunter sits next to the tag in the combined scene


def hb(lz, z, r=8.0, shrink=0.0):
    return rbox(HL - 2 * shrink, H["W"] - 2 * shrink, lz, max(r - shrink, 0.5), x=hx, z=z)


# --- bottom shell
bot = hb(H["split"], 0)
bot = bot.faces("<Z").edges().fillet(3.0)
bot = bot.cut(hb(40, H["wall"], shrink=H["wall"]))
# grip grooves on both sides
for sy in (-1, 1):
    for gz in (5.0, 8.5, 12.0):
        bot = bot.cut(rbox(44, 1.6, 1.2, x=-44, y=sy * H["W"] / 2, z=gz))
# battery cradles for 18650 (x -62..3)
bat_c = (-29.5, 0, H["wall"] + 9.3)
for cx in (-55, -4):
    cr = rbox(5, 24, 9.0, x=cx, z=H["wall"])
    cr = cr.cut(cyl(18.8, 10, x=cx, y=0, z=bat_c[2], axis="X"))
    bot = bot.union(cr)
# board standoffs
for sx in (-63.5, -4.0):
    for sy in (-12.0, 12.0):
        bot = bot.union(cyl(4.4, 19.3 - H["wall"], x=sx, y=sy, z=H["wall"]))
# yagi boom socket (front) – 10.4 square, 18 deep, below SMA
sock = rbox(15.0, 14.4, 13.5, 1.0, x=H["x1"] - 9.5, z=H["wall"])
bot = bot.union(sock)
bot = bot.cut(rbox(19.0, 10.4, 10.4, x=H["x1"] - 8.5, y=0, z=3.6))
# lanyard tab
lan = rbox(10, 12, 6, 2.0, x=H["x0"] - 3.0, z=0)
lan = lan.cut(cyl(4.2, 20, x=H["x0"] - 5.0, y=0, z=3.0, axis="Y"))
bot = bot.union(lan)
add("hunter_bottom_shell", bot, "#2b2d31", "Нижній корпус пеленгатора (PETG)", (0, 0, -36), True, "hunter")

# --- top cover
top = hb(H["h"] - H["split"], H["split"])
top = top.faces(">Z").edges().fillet(3.0)
top = top.cut(hb(H["h"] - H["wall"] - H["split"], H["split"], shrink=H["wall"]))
# inner lip
lipH = hb(2.5, H["split"] - 2.5, shrink=H["wall"] + 0.15)
lipH = lipH.cut(hb(4, H["split"] - 3, shrink=H["wall"] + 1.4))
top = top.union(lipH)
# display window: through-cut + recess for 1 mm acrylic
disp_c = (-14.0, 0.0)
top = top.cut(rbox(24.0, 13.0, 10, 1.0, x=disp_c[0], y=disp_c[1], z=H["h"] - 5))
top = top.cut(rbox(32.0, 20.0, 1.0, 2.0, x=disp_c[0], y=disp_c[1], z=H["h"] - 1.0))
# buttons: big PING button + 2 nav buttons
btns = [(14.0, 0.0, 12.4), (28.0, -9.0, 7.4), (28.0, 9.0, 7.4)]
for bx, by, bd in btns:
    top = top.cut(cyl(bd, 10, x=bx, y=by, z=H["h"] - 5))
# SMA bulkhead hole in front wall (upper part)
top = top.cut(cyl(6.6, 10, x=H["x1"], y=0, z=22.0, axis="X"))
# USB-C slot upper half
top = top.cut(rbox(6, 10.0, 4.4, 1.0, x=H["x0"], y=0, z=20.5))
# compass orientation arrow engraved on top (front)
arrow = (cq.Workplane("XY").polyline([(40, -4), (50, -4), (50, -8), (57, 0), (50, 8), (50, 4), (40, 4)]).close()
         .extrude(1).translate((0, 0, H["h"] - 0.5)))
top = top.cut(arrow)
try:
    t2 = (cq.Workplane("XY").workplane(offset=H["h"] - 0.5)
          .text("LoRaFind", 6.0, 1.0, combine=False, halign="center", valign="center",
                font="DejaVu Sans", kind="bold").translate((-50, 0, 0)))
    t2 = t2.rotate((-50, 0, 0), (-50, 0, 1), -90)
    top = top.cut(t2)
except Exception as e:
    print("text skipped:", e)
add("hunter_top_cover", top, "#ff6a13", "Верхня кришка (PETG hi-vis)", (0, 0, 84), True, "hunter")

# --- window
win = rbox(31.6, 19.6, 1.0, 1.8, x=disp_c[0], y=disp_c[1], z=H["h"] - 1.0)
add("hunter_window", win, "#a9d6ff", "Захисне віконце (акрил 1 мм)", (0, 0, 100), False, "hunter")

# --- 18650
cell = cyl(18.4, 65.0, x=bat_c[0], y=0, z=bat_c[2], axis="X")
cap = cyl(18.4, 1.5, x=bat_c[0] + 33.0 - 0.75, y=0, z=bat_c[2], axis="X")
add("hunter_cell", cell, "#2f6db5", "Акумулятор 18650 3000 мА·год", (0, 0, 18), False, "hunter")
add("hunter_cell_cap", cap, "#d0d0d0", "", (0, 0, 18), False, "hunter")

# --- Heltec Wireless Tracker (approximation)
bz = 19.3
board = rbox(65.0, 28.0, 1.6, 1.0, x=-33.5, z=bz)
add("hunter_heltec", board, "#1f3f8a", "Heltec Wireless Tracker: ESP32-S3 + SX1262 + GNSS", (0, 0, 38), False, "hunter")
tft = rbox(26.0, 15.0, 2.2, 0.5, x=disp_c[0], y=0, z=bz + 1.6)
tft_a = rbox(22.0, 11.0, 0.1, x=disp_c[0], y=0, z=bz + 3.8)
add("hunter_tft", tft, "#111111", "TFT 0.96\"", (0, 0, 38), False, "hunter")
add("hunter_tft_active", tft_a, "#1b6fd1", "", (0, 0, 38), False, "hunter")
shield = rbox(18.0, 16.0, 2.2, 0.5, x=-50.0, y=0, z=bz + 1.6)
add("hunter_rf_shield", shield, "#b8bcc2", "", (0, 0, 38), False, "hunter")
usbc = rbox(7.5, 9.0, 3.2, 1.0, x=-63.0, y=0, z=bz + 1.6)
add("hunter_usbc", usbc, "#c0c0c0", "", (0, 0, 38), False, "hunter")
gpatch = rbox(18.0, 18.0, 4.0, 0.5, x=-33.0, y=0, z=bz - 4.0)
# GNSS patch of the Heltec is on its back – fine, the case top is plastic
# but we keep it near the board end free of the battery
gpatch = rbox(12.0, 12.0, 3.0, 0.5, x=-10.0, y=0, z=bz + 1.6)
ufl2 = cyl(2.6, 1.2, x=-3.5, y=10.0, z=bz + 1.6)
add("hunter_ufl", ufl2, "#d4af37", "", (0, 0, 38), False, "hunter")

# --- button board + switches + caps
bb = rbox(30.0, 30.0, 1.6, 1.0, x=21.0, y=0, z=21.0)
for bx, by, bd in btns:
    bb = bb.union(rbox(6, 6, 3.5, x=bx, y=by, z=22.6))
add("hunter_button_pcb", bb, "#1d5e3a", "Плата кнопок", (0, 0, 46), False, "hunter")
for i, (bx, by, bd) in enumerate(btns):
    c = cyl(bd - 0.6, 3.2, x=bx, y=by, z=26.6).union(cyl(bd + 2.4, 1.0, x=bx, y=by, z=26.1))
    c = c.faces(">Z").edges().fillet(0.8)
    add(f"hunter_btn{i}", c, "#ffd400" if i == 0 else "#3a3d42",
        "Кнопка PING (TPU)" if i == 0 else ("Кнопки меню (TPU)" if i == 1 else ""), (0, 0, 54), True, "hunter")

# --- compass + vibration motor
comp = rbox(13.0, 13.0, 1.6, 1.0, x=30.0, y=0, z=H["wall"] + 0.5 + 12.0)
comp = comp.union(rbox(3, 3, 0.9, x=30, y=0, z=H["wall"] + 0.5 + 13.6))
add("hunter_compass", comp, "#6a2c91", "Компас QMC5883P (далеко від 18650)", (0, 0, 20), False, "hunter")
cpost = cyl(4.0, 12.5, x=24.5, y=-4.5, z=H["wall"]).union(cyl(4.0, 12.5, x=35.5, y=4.5, z=H["wall"]))
add("hunter_compass_posts", cpost, "#2b2d31", "", (0, 0, -36), False, "hunter")
vib = cyl(10.0, 3.0, x=12.0, y=-12.0, z=H["wall"])
add("hunter_vibro", vib, "#9aa0a6", "Вібромотор", (0, 0, 12), False, "hunter")

# --- SMA bulkhead + pigtail
sma = cyl(6.3, 14.0, x=H["x1"] + 2.0, y=0, z=22.0, axis="X")
nut = cq.Workplane("YZ").polygon(6, 9.2).extrude(2.5).translate((H["x1"] + 0.2, 0, 22.0))
nut2 = cq.Workplane("YZ").polygon(6, 9.2).extrude(2.0).translate((H["x1"] - 4.2, 0, 22.0))
add("hunter_sma", sma.union(nut).union(nut2), "#d4af37", "SMA-роз'єм на корпусі", (16, 0, 0), False, "hunter")
pig = cyl(1.4, 60.0, x=H["x1"] - 33.0, y=5.0, z=22.0, axis="X")
add("hunter_pigtail", pig, "#222222", "", (0, 0, 38), False, "hunter")

# --- Yagi (868 MHz, 3 elements) — dims from λ = 345.6 mm
lam = 299.792 / 868.0 * 1000
el = dict(refl=(0.0, 0.50 * lam), drv=(0.20 * lam, 0.47 * lam), dir=(0.20 * lam + 0.15 * lam, 0.44 * lam))
y_x0 = H["x1"] + 18.0   # reflector position
bz0 = 3.6 + 5.2         # boom centre height (socket centre)
boom_len = 18 + 14 + el["dir"][0] + 12
boom = rbox(boom_len, 10.0, 10.0, 1.0, x=H["x1"] - 18 + boom_len / 2, z=bz0 - 5.0)
boom = boom.cut(rbox(10.0, 20, 4.0, x=H["x1"] + 30.0, z=bz0 - 2.0))   # lightening window
boom = boom.cut(rbox(10.0, 20, 4.0, x=H["x1"] + 100.0, z=bz0 - 2.0))
# snap tongue on the inserted part
for k, (pos, ln) in el.items():
    boom = boom.cut(cyl(3.2, 20, x=y_x0 + pos, y=0, z=bz0, axis="Y"))
add("yagi_boom", boom, "#ff6a13", "Штанга Yagi (друк, PETG)", (40, 0, 0), True, "hunter")
yagi_ex = (40, 0, 0)
for k, (pos, ln) in el.items():
    x = y_x0 + pos
    if k == "drv":
        half = ln / 2 - 2.0
        rod = cyl(3.0, half, x=x, y=2.0 + half / 2, z=bz0, axis="Y").union(
              cyl(3.0, half, x=x, y=-2.0 - half / 2, z=bz0, axis="Y"))
        fb = rbox(14.0, 16.0, 16.0, 2.0, x=x, z=bz0 - 8.0)
        fb = fb.cut(rbox(10.4, 10.4, 30, x=x, z=bz0 - 15)).cut(cyl(3.2, 30, x=x, y=0, z=bz0, axis="Y"))
        add("yagi_feed_block", fb, "#2b2d31", "Блок живлення диполя", (40, 0, 22), True, "hunter")
        add("yagi_driven", rod, "#c08a3e", "Активний вібратор 159 мм", (40, 0, 22), False, "hunter")
    else:
        rod = cyl(3.0, ln, x=x, y=0, z=bz0, axis="Y")
        clip = rbox(8.0, 14.0, 14.0, 2.0, x=x, z=bz0 - 7.0)
        clip = clip.cut(rbox(10.4, 10.4, 30, x=x, z=bz0 - 15)).cut(cyl(3.2, 30, x=x, y=0, z=bz0, axis="Y"))
        add(f"yagi_clip_{k}", clip, "#2b2d31", "Фіксатори елементів" if k == "refl" else "", (40, 0, 22), True, "hunter")
        add(f"yagi_{k}", rod, "#c08a3e",
            "Рефлектор 173 мм" if k == "refl" else "Директор 152 мм", (40, 0, 22), False, "hunter")
    for s in (-1, 1):
        endcap = cyl(5.0, 6.0, x=x, y=s * (ln / 2 - 2.0), z=bz0, axis="Y")
        endcap = endcap.edges().fillet(1.2)
        add(f"yagi_cap_{k}_{s}", endcap, "#ffd400", "Захисні ковпачки (TPU)" if (k == "refl" and s == 1) else "",
            (40, s * 14, 22), True, "hunter")
cx0, cx1 = H["x1"] + 10.0, y_x0 + el["drv"][0] - 7.0
coax = cyl(2.8, cx1 - cx0, x=(cx0 + cx1) / 2, y=0, z=bz0 + 6.4, axis="X")
coax = coax.union(cyl(2.8, 22.0 - (bz0 + 6.4), x=cx0, y=0, z=bz0 + 6.4))
coax = coax.union(cq.Workplane("XY").sphere(1.4).translate((cx0, 0, bz0 + 6.4)))
add("yagi_coax", coax, "#222222", "Коаксіал RG174 до вібратора", (40, 0, 22), False, "hunter")

# =================================================================== export
os.makedirs(os.path.join(OUT, "step"), exist_ok=True)
os.makedirs(os.path.join(OUT, "stl"), exist_ok=True)
os.makedirs(os.path.join(OUT, "mesh"), exist_ok=True)

meta = []
asm_tag = cq.Assembly(name="LoRaFind_TAG")
asm_hun = cq.Assembly(name="LoRaFind_HUNTER")
for p in PARTS:
    s = p["shape"]
    off = HOFF if p["group"] == "hunter" else (0, 0, 0)
    mesh_path = os.path.join(OUT, "mesh", p["name"] + ".stl")
    cq.exporters.export(s, mesh_path, tolerance=0.03, angularTolerance=0.15)
    vol = s.val().Volume()
    if p["printable"]:
        cq.exporters.export(s, os.path.join(OUT, "stl", p["name"] + ".stl"), tolerance=0.02, angularTolerance=0.1)
        cq.exporters.export(s, os.path.join(OUT, "step", p["name"] + ".step"))
    col = cq.Color(*[int(p["colour"][i:i + 2], 16) / 255 for i in (1, 3, 5)])
    (asm_tag if p["group"] == "tag" else asm_hun).add(s, name=p["name"], color=col)
    meta.append(dict(name=p["name"], colour=p["colour"], label=p["label"], explode=p["explode"],
                     printable=p["printable"], group=p["group"], offset=off, volume_mm3=vol,
                     bbox=[list(s.val().BoundingBox().center.toTuple()),
                           [s.val().BoundingBox().xlen, s.val().BoundingBox().ylen, s.val().BoundingBox().zlen]]))
asm_tag.save(os.path.join(OUT, "step", "LoRaFind_TAG_assembly.step"))
asm_hun.save(os.path.join(OUT, "step", "LoRaFind_HUNTER_assembly.step"))
with open(os.path.join(OUT, "parts.json"), "w") as f:
    json.dump(meta, f, ensure_ascii=False, indent=1)

# printed mass estimate (PETG 1.27 g/cm3, TPU 1.21; thin walls ≈ solid)
for g in ("tag", "hunter"):
    m = sum(x["volume_mm3"] for x in meta if x["printable"] and x["group"] == g) / 1000 * 1.27
    print(f"{g}: printed parts ≈ {m:.1f} g")
print("parts:", len(meta))
