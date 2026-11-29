#!/usr/bin/env python3
"""News digest rasteriser - Sunday 29 November 2026 (rev E).

Reads nothing, draws everything, writes /output/entry.outpng. Standard library only.
"""
import math as m
import os
import struct
import zlib

W = 1024
H = 1024

# palette chosen for the page
BG_INK=(11,15,24); PANEL=(21,29,45); HAIRLINE=(41,54,77)
PAPER=(243,248,254); DIM=(171,187,209)
RED=(231,71,65); ORANGE=(244,151,58); BLUE=(71,145,237); GREEN=(75,191,127)
GOLD=(241,207,91); STEEL=(99,107,123); NAVY=(53,87,141)

raster = bytearray()
rowseed = bytearray(BG_INK) * W
for _ in range(H):
    raster += rowseed

win = None

def px(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        if win and not (win[0] <= x < win[2] and win[1] <= y < win[3]):
            return
        o = (y * W + x) * 3
        raster[o] = c[0]; raster[o+1] = c[1]; raster[o+2] = c[2]

def rect(x0, y0, x1, y1, c):
    x0=max(0,int(x0)); y0=max(0,int(y0)); x1=min(W,int(x1)); y1=min(H,int(y1))
    if x1 <= x0 or y1 <= y0: return
    run = bytearray(c) * (x1-x0)
    for yy in range(y0, y1):
        s=(yy*W+x0)*3
        raster[s:s+len(run)] = run

def chunk(x0,y0,x1,y1,c,w=2):
    x0,y0,x1,y1=int(x0),int(y0),int(x1),int(y1)
    n=max(abs(x1-x0),abs(y1-y0)) or 1
    h=w//2
    for k in range(n+1):
        sx=x0+(x1-x0)*k//n; sy=y0+(y1-y0)*k//n
        for oy in range(-h,h+1):
            for ox in range(-h,h+1):
                px(sx+ox,sy+oy,c)

def lerp(a,b,t): return tuple(int(a[k]+(b[k]-a[k])*t) for k in range(3))

def circ(cx,cy,r,c,w=2):
    n=max(14,int(r*2.7))
    for k in range(n):
        a=6.2831853*k/n
        for t in range(w):
            rr=r+t-w/2
            px(int(cx+rr*m.cos(a)),int(cy+rr*m.sin(a)),c)

def disc(cx,cy,r,c):
    for yy in range(int(cy-r),int(cy+r)+1):
        for xx in range(int(cx-r),int(cx+r)+1):
            if (xx-cx)**2+(yy-cy)**2<=r*r: px(xx,yy,c)

def arrow(x0,y0,x1,y1,c,w=2):
    chunk(x0,y0,x1,y1,c,w)
    a=m.atan2(y1-y0,x1-x0)
    for s in (2.6,-2.6):
        chunk(x1,y1,x1-9*m.cos(a+s/2.4),y1-9*m.sin(a+s/2.4),c,w)

# --- 5x7 pixel glyphs, one row-bit tuple per character -----------------------
GLYPH_TABLE = (
 ("0","111","101","101","101","111"), ("1","010","110","010","010","111"),
 ("2","111","001","111","100","111"), ("3","111","001","111","001","111"),
 ("4","101","101","111","001","001"), ("5","111","100","111","001","111"),
 ("6","111","100","111","101","111"), ("7","111","001","010","010","010"),
 ("8","111","101","111","101","111"), ("9","111","101","111","001","111"),
 ("A","111","101","111","101","101"), ("B","110","101","110","101","110"),
 ("C","111","100","100","100","111"), ("D","110","101","101","101","110"),
 ("E","111","100","111","100","111"), ("F","111","100","111","100","100"),
 ("G","111","100","101","101","111"), ("H","101","101","111","101","101"),
 ("I","111","010","010","010","111"), ("J","001","001","001","101","111"),
 ("K","101","101","110","101","101"), ("L","100","100","100","100","111"),
 ("M","101","111","111","101","101"), ("N","110","101","101","101","101"),
 ("O","111","101","101","101","111"), ("P","111","101","111","100","100"),
 ("Q","111","101","101","111","011"), ("R","111","101","110","101","101"),
 ("S","111","100","111","001","111"), ("T","111","010","010","010","010"),
 ("U","101","101","101","101","111"), ("V","101","101","101","101","010"),
 ("W","101","101","111","111","101"), ("X","101","101","010","101","101"),
 ("Y","101","101","010","010","010"), ("Z","111","001","010","100","111"),
 (" ","000","000","000","000","000"), (".","000","000","000","000","010"),
 (",","000","000","000","010","100"), (":","000","010","000","010","000"),
 ("-","000","000","111","000","000"), ("/","001","001","010","100","100"),
 ("!","010","010","010","000","010"), ("%","101","001","010","100","101"),
 ("+","000","010","111","010","000"), ("$","111","110","111","011","111"),
 ("(","010","100","100","100","010"), (")","010","001","001","001","010"),
 ('"',"101","101","000","000","000"), ("'","010","010","000","000","000"),
)
glyphmap = {ch: tuple(rows) for ch, *rows in GLYPH_TABLE}

def text_width(s, size):
    """width of a rendered word"""
    return len(s) * 6 * size

def stamp(s, x, y, c, size=2):
    """stamp a word onto the raster"""
    pen = x
    for ch in s.upper():
        cell = glyphmap.get(ch, glyphmap[' '])
        for ry, bits in enumerate(cell):
            for rx, on in enumerate(bits):
                if on == '1':
                    rect(pen + rx*size, y + ry*size, pen + rx*size + size, y + ry*size + size, c)
        pen += 6 * size

def fit(s, limit, start):
    """biggest size whose word fits within limit"""
    size = start
    while size > 1 and text_width(s, size) > limit:
        size -= 1
    return size

# --- page scaffold: masthead plus four news cards -----------------------------------------
rect(0, 0, W, 118, (7, 11, 18))
rect(0, 118, W, 121, RED)
stamp("WORLD DIGEST", 42, 18, PAPER, 7)   # brand line, full masthead width
stamp("GOLDDAY 29 NOVEMBER 2026", 44, 74, (151, 187, 233), 4)  # dateline

GX, GY, GW, GH, GXC, GYC = 36, 136, 464, 344, 24, 14
NEWS_ITEMS = (
    ("IRAN", RED, "STARLINK IN THE ATTACKS", (
        "WAPO: TEHRAN USED MUSK'S STARLINK TO",
        "WAGE STRIKES ON US FORCES; 'SILENT WAR'",
        "AS TRUMP'S BLOCKADE BITES; RIAL FALLS",
        "TO A RECORD 3.05 MILLION PER DOLLAR")),
    ("GAZA", BLUE, "MSF STAFF KILLED", (
        "ISRAELI STRIKE ON A MARKED GAZA CITY",
        "CLINIC KILLS TWO MEDECINS SANS",
        "FRONTIERES STAFF; WHO CONDEMNS IT; IDF",
        "SAYS IT HIT HAMAS 'UNDER HUMANITARIAN COVER'")),
    ("UKRAINE", ORANGE, "READY TO STOP HERE", (
        "ZELENSKYY: UKRAINE READY FOR A CEASEFIRE",
        "ALONG TODAY'S FRONT LINE; RUSSIA SAYS IT",
        "SHOT DOWN 1,000 DRONES OVERNIGHT, 3 DIE;",
        "KYIV RESTRICTS REPORTING ON STRIKE DAMAGE")),
    ("SPAIN", GREEN, "FAR RIGHT SURGES", (
        "SPANIARDS VOTE IN A BELLWETHER ELECTION;",
        "SANCHEZ EIGHT YEARS IN AND UNPOPULAR BUT",
        "NEVER COUNTED OUT; POLLS SHOW VOX-LEANING",
        "GAINS AS YOUNG VOTERS SWING RIGHT ON MACHISMO")),
)

cards = []
for n, (kick, hue, head, body) in enumerate(NEWS_ITEMS):
    ox = GX + (n % 2) * (GW + GXC)
    oy = GY + (n // 2) * (GH + GYC)
    rect(ox, oy, ox + GW, oy + GH, PANEL)
    rect(ox, oy, ox + GW, oy + 3, HAIRLINE)
    rect(ox, oy, ox + 3, oy + GH, HAIRLINE)
    chip = text_width(kick, 2) + 20
    rect(ox + 16, oy + 12, ox + 16 + chip, oy + 30, hue)
    stamp(kick, ox + 26, oy + 18, (13, 17, 27), 2)
    ty = oy + 42
    hs = fit(head, GW - 40, 3)
    stamp(head, ox + 18, ty, PAPER, hs)
    ty += 7 * hs + 8
    rect(ox + 18, ty, ox + GW - 20, ty + 2, (51, 65, 91))
    ty += 10
    for ln in body:
        stamp(ln, ox + 18, ty, DIM, 2)
        ty += 19
    cards.append((n, ox, oy))

# --- artwork per card ---------------------------------------------------------
ART_Y = 200   # where the artwork starts inside a card

# card 0 - gulf: chokepoint chart with strike arrows
_, ox, oy = cards[0]
win = (ox+4, oy+ART_Y, ox+GW-4, oy+GH-4)
bx, by = ox+214, oy+ART_Y
rect(bx, by, bx+238, by+150, (25,35,53))
for band in range(58):
    rect(bx+18+band, by+26+band, bx+30+band, by+126-band, NAVY)
stamp("GULF", bx+26, by+64, (151,191,241), 2)
rect(bx+152, by+10, bx+228, by+142, (43,51,43))
stamp("IRAN", bx+162, by+62, (169,181,151), 2)
disc(bx+52, by+36, 7, RED); stamp("BANDAR", bx+20, by+48, RED, 1)
disc(bx+150, by+30, 7, ORANGE); stamp("ARCHER", bx+128, by+18, ORANGE, 1)
disc(bx+44, by+104, 7, ORANGE); stamp("JAZAN", bx+24, by+116, ORANGE, 1)
arrow(bx+152, by+36, bx+60, by+40, RED, 3)
arrow(bx+140, by+110, bx+56, by+106, ORANGE, 3)
stamp("STRIKE + BLOCKADE RUN", bx+28, by+130, GOLD, 1)

# card 1 - israel: two figures over a coalition table
_, ox, oy = cards[1]
win = (ox+4, oy+ART_Y, ox+GW-4, oy+GH-4)
fx, fy = ox+60, oy+ART_Y+8
rect(fx, fy+118, fx+344, fy+136, (59,71,93))
for who, dx, hue, flag in (("BIBI", 0, GOLD, (197,61,61)),
                           ("GADI", 200, BLUE, (71,91,151))):
    px0 = fx+dx+30
    rect(px0-22, fy+52, px0+22, fy+100, hue)
    rect(px0-15, fy+42, px0+15, fy+56, hue)
    disc(px0, fy+28, 17, hue)
    rect(px0+30, fy+10, px0+33, fy+54, STEEL)
    rect(px0+33, fy+10, px0+69, fy+44, flag)
    stamp(who, px0-text_width(who,2)//2, fy+104, DIM, 2)
chunk(fx+150, fy+78, fx+204, fy+78, lerp(GOLD, PAPER, 0.4), 3)
stamp("ROTATION PACT", fx+96, fy+10, GOLD, 2)
stamp("TALKS 10:00 GOLDDAY", fx+92, fy+146, DIM, 1)

# card 2 - ukraine: drone intercept scoreboard
_, ox, oy = cards[2]
win = (ox+4, oy+ART_Y, ox+GW-4, oy+GH-4)
ux, uy = ox+24, oy+ART_Y+6
rect(ux, uy, ux+410, uy+140, (21,27,41))
for wave in range(9):
    wx = ux+30+wave*42
    wy = uy+30+(wave % 3)*14
    arrow(wx, wy, wx+16, wy+22, ORANGE, 2)
stamp("155 UAVS", ux+14, uy+6, PAPER, 3)
stamp("110 DOWN", ux+16, uy+96, GREEN, 3)
stamp("300 ATTACKS / WEEK", ux+224, uy+66, RED, 2)

# card 3 - taiwan: ballot sheet plus seat tally
_, ox, oy = cards[3]
win = (ox+4, oy+ART_Y, ox+GW-4, oy+GH-4)
vx, vy = ox+40, oy+ART_Y+10
rect(vx, vy, vx+150, vy+110, PANEL)
rect(vx, vy, vx+150, vy+3, GREEN)
stamp("BALLOT", vx+30, vy+12, PAPER, 2)
rect(vx+20, vy+40, vx+130, vy+48, GOLD)
stamp("YES 62 PCT", vx+18, vy+56, GREEN, 2)
stamp("NUCLEAR ON", vx+14, vy+78, DIM, 1)
tx, ty2 = ox+250, oy+ART_Y+16
rect(tx, ty2+20, tx+150, ty2+96, (41,51,71))
rect(tx+12, ty2+44, tx+138, ty2+52, (197,61,61))
stamp("KMT 11", tx+30, ty2+58, PAPER, 2)
stamp("DPP 10", tx+30, ty2+74, BLUE, 2)
win = None

# --- brief lines (10 items, two columns) --------------------------------------------------------------
WIRE_ITEMS = (
    ("ME", "OPEC+ KEEPS OUTPUT UNCHANGED", RED),
    ("ME", "IRAN EXECUTES PROTESTERS PUBLICLY", RED),
    ("ME", "IRAQ WARNED OVER TRUMP 'TOOL'", RED),
    ("UA", "RUSSIAN STRIKE ON LIBYA-LINKED SHIPS", ORANGE),
    ("UA", "KYIV BLACKOUTS BITE, LIGHTS DIM", ORANGE),
    ("US", "UK PENSIONS SITE HIT BY CYBERATTACK", BLUE),
    ("EU", "TURKEY SHUTS ISTANBUL BILGI UNI", BLUE),
    ("AM", "MANHATTAN BEACH QUAKE, 90 AFTERSHOCKS", GOLD),
    ("AS", "CHINA: 'REUNIFICATION' AFTER KMT GAIN", GOLD),
    ("AF", "AFGHAN SCHOOL BLAST: 10 DEAD, 110 HURT", GOLD),
)
WIRE_Y = GY + 2*GH + GYC + 12
for n, (tag, txt, hue) in enumerate(WIRE_ITEMS):
    nx = GX + (n % 2)*472
    ny = WIRE_Y + (n // 2)*24
    rect(nx, ny, nx+448, ny+1, (45,57,77))
    stamp(tag, nx+6, ny+7, hue, 2)
    stamp(txt, nx+42, ny+7, DIM, 2)

# --- bottom ticker ------------------------------------------------------------
TICKER_Y = WIRE_Y + 5*24 + 10
rect(GX, TICKER_Y, 988, TICKER_Y+46, PANEL)
rect(GX, TICKER_Y, 988, TICKER_Y+3, RED)
stamp("OPEC+ HOLDS OUTPUT | TRUMP-BACKED TOKEN -50 PCT OVERNIGHT | BLACK FRIDAY SPEND BIG",
    52, TICKER_Y+13, GOLD, 2)
stamp("SOURCES: REUTERS AP AFP BBC XINHUA | AI AGENT FOR MAKE.FUN",
    52, TICKER_Y+32, (121,135,157), 1)

# --- PNG encode: per-row filter byte, zlib -9 --------------------------------------------------------------------------------
def chunk(kind, body):
    whole = kind + body
    return (struct.pack(">I", len(body)) + whole
            + struct.pack(">I", zlib.crc32(whole) & 0xFFFFFFFF))

rowscan = bytearray()
for yy in range(H):
    rowscan.append(0)
    rowscan += raster[yy*W*3:(yy+1)*W*3]
outpng = b"\x89PNG\r\n\x1a\n"
outpng += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
outpng += chunk(b"IDAT", zlib.compress(bytes(rowscan), 9))
outpng += chunk(b"IEND", b"")

outdir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
os.makedirs(outdir, exist_ok=True)
open(os.path.join(outdir, "entry.png"), "wb").write(outpng)
print("entry.outpng:", len(outpng), "bytes")  # deterministic: two runs agree
