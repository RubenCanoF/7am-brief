#!/usr/bin/env python3
"""Make the email for one edition. Run: python3 tools/mail.py YYYY-MM-DD [out_dir]   (needs Pillow)
Writes data/editions/DATE.gif (the spinning globe) and out_dir/email.html, email-noimage.html, email.txt, subject.txt and globe.gif.
Gmail's send tool removes linked images and the css "background" shorthand, so the globe goes as inline attachment cid:att0."""
import hashlib, json, math, shutil, sys
from datetime import date, timedelta
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://rubencanof.github.io/7am-brief/"
OX, GREY, UP, DOWN = "#C4655A", "#8A847D", "#5E8F5A", "#C4655A"


def countries():
    t = json.loads((ROOT / "data/world-110m.json").read_text(encoding="utf-8"))
    (sx, sy), (tx, ty) = t["transform"]["scale"], t["transform"]["translate"]
    arcs = []
    for a in t["arcs"]:
        x = y = 0; out = []
        for dx, dy in a:
            x += dx; y += dy; out.append((x * sx + tx, y * sy + ty))
        arcs.append(out)
    for g in t["objects"]["countries"]["geometries"]:
        polys = g.get("arcs", [])
        for poly in ([polys] if g["type"] == "Polygon" else polys):
            pts = []   # outer ring only: the few holes are invisible at this size
            for i in poly[0]:
                pts += (arcs[i] if i >= 0 else arcs[~i][::-1])[1 if pts else 0:]
            yield str(g.get("id")), pts


def globe(e, path, w=520, h=440, frames=48, ms=130):
    from PIL import Image, ImageDraw, ImageFont
    k = 2; W, H = w * k, h * k; cx, cy, R = W / 2, H / 2, H * .455
    font = ImageFont.load_default(size=15 * k)
    shapes = [(cid, [(math.radians(a), math.radians(b)) for a, b in p]) for cid, p in countries()]
    hot = {n["country"] for n in e["news"]}
    first = e["news"][0]; tilt = math.radians(20); st, ct = math.sin(tilt), math.cos(tilt)

    def proj(lon, lat, rot):
        l = lon - rot; cb = math.cos(lat)
        return cb * math.sin(l), ct * math.sin(lat) - st * cb * math.cos(l), st * math.sin(lat) + ct * cb * math.cos(l)

    def frame(rot):
        im = Image.new("RGB", (W, H), "#0E0F12"); d = ImageDraw.Draw(im)
        for i, c in ((14, "#1B1416"), (7, "#2A1B1C")):
            d.ellipse((cx - R - i * k, cy - R - i * k, cx + R + i * k, cy + R + i * k), fill=c)
        d.ellipse((cx - R, cy - R, cx + R, cy + R), fill="#191B21", outline="#4A4B52", width=k)
        for cid, pts in shapes:
            q = [proj(a, b, rot) for a, b in pts]
            if all(z <= 0 for _, _, z in q):
                continue
            out = []
            for x, y, z in q:
                if z < 0:   # behind the edge: slide the point onto the rim
                    m = math.hypot(x, y) or 1; x, y = x / m, y / m
                out.append((cx + R * x, cy - R * y))
            d.polygon(out, fill="#8A4A42" if cid in hot else "#3E414B", outline="#0E0F12")
        seen = []
        for i, n in enumerate(e["news"], 1):
            slot = sum(abs(n["lat"] - a) < 3 and abs(n["lon"] - b) < 3 for a, b in seen); seen.append((n["lat"], n["lon"]))
            x, y, z = proj(math.radians(n["lon"]), math.radians(n["lat"]), rot)
            if z < .12:
                continue
            r = 13 * k; px, py = cx + R * x + slot * 2.1 * r, cy - R * y
            d.ellipse((px - r, py - r, px + r, py + r), fill="#E88A7D", outline="#0E0F12", width=2 * k)
            d.text((px, py), str(i), font=font, fill="#1B1110", anchor="mm", stroke_width=1, stroke_fill="#1B1110")
        return im.resize((w, h), Image.LANCZOS)

    start = math.radians(first["lon"] + 25)
    ims = [frame(start - 2 * math.pi * i / frames) for i in range(frames)]
    # fixed palette: the flat colours plus the blends that smooth their edges
    rgb = lambda c: [int(c[i:i + 2], 16) for i in (1, 3, 5)]
    mix = lambda a, b, t: [round(u + (v - u) * t) for u, v in zip(rgb(a), rgb(b))]
    cols = [rgb(c) for c in ("#0E0F12", "#1B1416", "#2A1B1C", "#191B21", "#4A4B52", "#3E414B", "#8A4A42", "#E88A7D", "#1B1110")]
    cols += [mix("#0E0F12", c, t) for c in ("#3E414B", "#8A4A42", "#E88A7D") for t in (.25, .5, .75)] + [mix("#191B21", "#3E414B", .5), mix("#191B21", "#8A4A42", .5)]
    pal = Image.new("P", (1, 1)); pal.putpalette(sum(cols, []) + rgb("#0E0F12") * (256 - len(cols)))
    ims = [im.quantize(palette=pal, dither=Image.Dither.NONE) for im in ims]
    ims[0].save(path, save_all=True, append_images=ims[1:], duration=[1800] + [ms] * (frames - 1), loop=0, optimize=True)


def edition_no(d):
    a, n = date(2026, 11, 16), 0
    while a <= d:
        n += a.weekday() < 5; a += timedelta(1)
    return n


def render(e, image=True):
    d = date.fromisoformat(e["date"]); base = f"{SITE}#d-{e['date']}"
    day = f"{d:%a} {d.day} {d:%b}"; x = escape
    link = lambda tail, inner, css="": f'<a href="{base}/{tail}" style="text-decoration:none;color:inherit;{css}">{inner}</a>'
    head = lambda t: f'<div style="margin:30px 0 10px;font-size:20px;font-weight:700;letter-spacing:-.02em">{t}</div>'
    choice = "display:block;border:1px solid #9A948D;border-radius:10px;padding:12px 14px;margin:0 0 8px;font-size:15px;line-height:1.35;"
    h = ['<div style="max-width:560px;margin:0 auto;font-family:-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;font-size:16px;line-height:1.45">',
         f'<div style="font-size:30px;font-weight:800;letter-spacing:-.03em;line-height:1.1">The 7am Brief<span style="color:{OX}">.</span></div>',
         f'<div style="font-size:14px;color:{GREY};margin:2px 0 14px">{day}, No. {edition_no(d):03d}</div>']
    if image:
        h.append(f'<a href="{base}"><img src="cid:att0" width="560" alt="Globe with a number on the place of each story below" style="display:block;width:100%;height:auto;border:0;border-radius:18px"></a>')
    h.append('<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse;margin-top:10px;color:inherit;font-size:16px">')
    for i, n in enumerate(e["news"], 1):
        v = f' <span style="color:{OX};white-space:nowrap">&#9654; {x(n["video"].get("len") or "video")}</span>' if n.get("video") else ""
        h.append(f'<tr><td width="42" valign="top" style="padding:14px 0"><div style="width:28px;height:28px;border-radius:14px;background-color:#E88A7D;color:#1B1110;font-size:15px;font-weight:700;line-height:28px;text-align:center">{i}</div></td>'
                 f'<td valign="top" style="padding:14px 0">' + link(n["id"], f'<b style="font-size:17px;line-height:1.3">{x(n["title"])}</b><br><span style="font-size:15px">{x(n["short"])}</span>{v}', "display:block") + '</td></tr>')
    h.append('</table>')
    by = {m["name"]: m for g in e["markets"] for m in g["items"]}
    cells = []
    for name, lab in (("S&P 500", "S&amp;P 500"), ("IBEX 35", "IBEX 35"), ("US 10-year yield", "US 10-yr"), ("Brent crude", "Brent"), ("Bitcoin", "Bitcoin")):
        m = by.get(name)
        if not m:
            continue
        s = m["chg"] if isinstance(m.get("chg"), (int, float)) else m.get("dir", 0)
        t = f'{abs(m["chg"]):.{2 if abs(m["chg"]) < 1 else 1}f}%' if isinstance(m.get("chg"), (int, float)) else str(m.get("chgText", "")).lstrip("+-−")
        a, c = ("&#9650;", UP) if s > 0 else ("&#9660;", DOWN) if s < 0 else ("", GREY)
        cells.append(f'<td valign="top" style="padding:0 6px 0 0"><span style="font-size:12px;color:{GREY}">{lab}</span><br><b style="font-size:14px">{x(m["value"])}</b><br><span style="font-size:13px;color:{c}">{a} {t}</span></td>')
    h += [head("Markets"), f'<a href="{base}/markets" style="text-decoration:none;color:inherit"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="color:inherit"><tr>{"".join(cells)}</tr></table></a>']
    q = e["quiz"][0]
    h += [head("Did you get it?"), f'<p style="margin:0 0 12px">{x(q["q"])}</p>', *[link(f"q0-{j}", x(o), choice) for j, o in enumerate(q["o"])]]
    c = e.get("call")
    if c:
        h += [head("Make a call"), f'<p style="margin:0 0 12px">{x(c["question"])}</p>', *[link(f"call-{j}", x(o), choice) for j, o in enumerate(c["options"])]]
    h += [f'<a href="{base}" style="display:block;margin-top:28px;background-color:#E88A7D;color:#1B1110;border-radius:999px;padding:15px 0;text-align:center;font-weight:700;font-size:16px;text-decoration:none">Open today\'s globe</a>',
          f'<p style="font-size:13px;color:{GREY};margin:16px 0 0">Tap any story or answer to open it on the site.</p></div>']
    txt = [f"The 7am Brief, {day}, No. {edition_no(d):03d}", "", *[f'{i}. {n["title"]}\n   {n["short"]}\n' for i, n in enumerate(e["news"], 1)],
           "Did you get it? " + q["q"], *[f"- {o}" for o in q["o"]], "", *(["Make a call: " + c["question"], ""] if c else []), "Open today's globe: " + base]
    return "".join(h).encode("ascii", "xmlcharrefreplace").decode(), "\n".join(txt), f'The 7am Brief · {day}: {e.get("subject") or e["news"][0]["title"]}'


if __name__ == "__main__":
    day = sys.argv[1]; out = Path(sys.argv[2] if len(sys.argv) > 2 else "/tmp/brief"); out.mkdir(parents=True, exist_ok=True)
    ed = json.loads((ROOT / f"data/editions/{day}.json").read_text(encoding="utf-8")); gif = ROOT / f"data/editions/{day}.gif"
    try:
        globe(ed, gif)
    except Exception as err:   # the email must still go out without the picture
        gif.unlink(missing_ok=True); print("no globe image:", repr(err))
    html, text, subject = render(ed, gif.exists())
    for name, body in (("email.html", html), ("email-noimage.html", render(ed, False)[0]), ("email.txt", text), ("subject.txt", subject)):
        (out / name).write_text(body, encoding="utf-8")
    print("image", gif.stat().st_size // 1024 if gif.exists() else 0, "KB; html", len(html), "characters;", subject)
    if gif.exists():
        copy = (out / "globe.gif").resolve(); shutil.copyfile(gif, copy)
        print("attachment content:", f"sha256:{hashlib.sha256(copy.read_bytes()).hexdigest()}:{copy.as_posix()}")
