"""v3 hareketli çizim örneği: 6.5 sn'lik sessiz demo klip.

Kullanım: python scripts/hareket_ornek.py cikti.mp4
Sahne: gece okul koridoru. Arda kameraya doğru yürür → telefonu titrer, kaldırıp bakar →
şok olur, arkasını döner; koridor sonunda kırmızı gözlü bir silüet belirir.
"""
import math
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cairosvg  # noqa: E402

from src import cartoon2, rig, sets  # noqa: E402

FPS = 15          # "ikişerli" animasyon (klasik çizgi film akıcılığı); video 30 fps'e çoğaltılır
DUR = 6.5
ARDA = {"name": "Arda", "skin": "light", "hair_style": "bowl", "hair_color": "black", "top_color": "navy",
        "accessory": "none"}


def camera(svg_body, zoom, cx, cy, shake=0.0, t=0.0):
    sx = math.sin(t * 61) * shake + math.sin(t * 37) * shake * 0.5
    sy = math.cos(t * 53) * shake
    tx, ty = 540 - cx * zoom + sx, 960 - cy * zoom + sy
    return f'<g transform="translate({tx:.1f},{ty:.1f}) scale({zoom:.4f})">{svg_body}</g>'


def frame(t):
    E = rig._ease
    flick = sets.default_flick
    lit = 0.0
    overlay = ""
    shadow_glow = 0.0
    if t < 3.0:                                   # 1) geniş plan: kameraya yürüyor
        k = t / 3.0
        pose = rig.walk_toward(t, prop="phone", lit=0.0, emotion="neutral")
        pose.update(x=540, y=rig.lerp(1180, 1560, k), sc=rig.lerp(0.42, 0.72, k))
        pose["blink"] = rig.blinker(t, 0.3)
        cam = (rig.lerp(1.0, 1.08, k), 540, 1100)
        shake = 0
    elif t < 4.6:                                 # 2) orta plan: telefon titrer, bakar
        k = (t - 3.0) / 1.6
        lit = 1.0 if t > 3.25 else 0.0
        stand = rig.idle(t, prop="phone", lit=lit, emotion="neutral")
        stand.update(rsh=12, rel=-30)
        look = rig.phone_look(t, prop="phone", lit=lit, emotion="worried")
        pose = rig.blend(stand, look, (t - 3.4) / 0.45)
        if 3.25 < t < 3.6:                         # titreşim
            pose["head"] += math.sin(t * 90) * 1.5
        pose.update(x=400, y=1560, sc=0.72, blink=rig.blinker(t, 0.3))
        cam = (rig.lerp(2.3, 2.45, k), 470, 1120)
        shake = 0
    else:                                         # 3) yakın plan: şok + arkasını döner, silüet belirir
        k = (t - 4.6) / (DUR - 4.6)
        lit = 1.0
        base = rig.phone_look(t, prop="phone", lit=lit, emotion="scared")
        pose = rig.flinch(t, 4.75, **base)
        turn = E((t - 5.3) / 0.35)
        pose.update(turn=0.75 * turn, x=380, y=1560, sc=0.72, mouth=0.6 if t > 4.8 else 0.0,
                    blink=False)
        cam = (rig.lerp(2.6, 2.9, E(k)), 470 + 10 * turn, 1010)
        shake = 14 * math.exp(-(t - 4.75) * 3) if t > 4.75 else 0
        shadow_glow = E((t - 5.3) / 0.6)
        if 4.75 < t < 4.9:
            overlay = '<rect width="1080" height="1920" fill="#ffffff" opacity="0.5"/>'
        if t > 5.3:
            overlay += f'<rect width="1080" height="1920" fill="#ff1e3c" opacity="{0.12 * shadow_glow:.2f}"/>'
        flick = (lambda i, tt: 0.15 if i == 2 or (i == 3 and t > 5.4) else 1.0)

    world = sets.corridor(t, flick)
    if shadow_glow:
        world += sets.figure_shadow(540, 905, 0.5, shadow_glow)
    world += rig.figure(ARDA, pose, uid="ar", rim="#7fe8ff" if lit else "#6f86ff")
    if lit:   # telefon ışığı yüze vuruyor
        world += (f'<ellipse cx="{pose["x"]:.0f}" cy="{pose["y"] - 540 * pose["sc"]:.0f}" rx="{230 * pose["sc"]:.0f}" '
                  f'ry="{260 * pose["sc"]:.0f}" fill="#9ff7f0" opacity="0.10"/>')
    body = camera(world, *cam, shake=shake, t=t)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="1920">'
            f'<rect width="1080" height="1920" fill="#05050d"/>{body}'
            f'{cartoon2.atmosphere(True, "at")}{overlay}</svg>')


def main(out):
    tmp = tempfile.mkdtemp()
    n = int(DUR * FPS)
    for i in range(n):
        cairosvg.svg2png(bytestring=frame(i / FPS).encode(), write_to=f"{tmp}/f{i:04d}.png")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{tmp}/f%04d.png",
                    "-vf", "fps=30,noise=alls=6:allf=t,format=yuv420p", "-c:v", "libx264", "-crf", "18", out],
                   check=True)
    print(out, n, "kare")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "hareket_ornek.mp4")
