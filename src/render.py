"""Sahne görselleri + ses dosyalarından dikey video kurgusu (ffmpeg)."""
import math
import os
import re
import subprocess
import wave

FONT_DIR = "assets/fonts"
FONT = "Bangers"
PAD = 0.25  # sahneler arası nefes payı (sn)


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg hatası:\n" + r.stderr[-2000:])


def wav_duration(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def _concat_wavs(paths, out):
    params = None
    with wave.open(out, "wb") as o:
        for p in paths:
            with wave.open(p) as w:
                if params is None:
                    params = w.getparams()
                    o.setparams(params)
                o.writeframes(w.readframes(w.getnframes()))
                o.writeframes(b"\x00" * int(params.framerate * PAD) * params.sampwidth * params.nchannels)


def _ts(t):
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _esc(t):
    return t.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def _chunks(text, max_words=4):
    words = text.split()
    out, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= max_words or re.search(r"[.!?,;:]$", w):
            out.append(" ".join(cur))
            cur = []
    if cur:
        out.append(" ".join(cur))
    return out


def _upper_tr(s):
    return s.replace("i", "İ").replace("ı", "I").upper()


def build_ass(cfg, scenes, durations, part_n, hook, path):
    W, H = cfg["video"]["width"], cfg["video"]["height"]
    colors = cfg["video"]["caption_colors"]
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Anton,104,&H002A1517,&H000000FF,{colors[0]},&H00000000,0,0,0,0,100,100,3,0,3,22,0,8,90,90,210,1
Style: Sub,Baloo 2,90,&H00FFFFFF,&H000000FF,&H40261A17,&H00000000,1,0,0,0,100,100,0,0,3,16,0,2,90,90,300,1
Style: Badge,Anton,50,&H002A1517,&H000000FF,&H00C9D03F,&H00000000,0,0,0,0,100,100,3,0,3,12,0,7,60,60,80,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    total = sum(durations) + PAD * len(durations)
    ev.append(f"Dialogue: 2,{_ts(0)},{_ts(total)},Badge,,0,0,0,,PART {part_n}")
    t = 0.0
    pop = r"{\fscx60\fscy60\t(0,180,\fscx108\fscy108)\t(180,280,\fscx100\fscy100)}"
    for i, (sc, d) in enumerate(zip(scenes, durations)):
        cap = hook if (i == 0 and hook) else sc["caption"]
        col = colors[i % len(colors)]
        tilt = (-3, 2, -2, 3)[i % 4]
        ev.append(f"Dialogue: 1,{_ts(t)},{_ts(t + d + PAD)},Caption,,0,0,0,,"
                  f"{{\\3c{col}\\frz{tilt}}}{pop}{_esc(_upper_tr(cap))}")
        chunks = _chunks(sc["narration"])
        n_chars = sum(len(c) for c in chunks) or 1
        ct = t
        for c in chunks:
            cd = d * len(c) / n_chars
            ev.append(f"Dialogue: 0,{_ts(ct)},{_ts(ct + cd)},Sub,,0,0,0,,{_esc(_upper_tr(c))}")
            ct += cd
        t += d + PAD
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + "\n".join(ev) + "\n")


def scene_clip(cfg, layers, dur, out, idx, effect="none", frames=None, punch=False):
    """layers: {"bg": png, "chars": png|None, "blink": png|None} ya da tek bir görsel yolu."""
    if os.environ.get("REUSE_CLIPS") and os.path.exists(out):
        return
    if isinstance(layers, str):
        layers = {"bg": layers, "chars": None, "blink": None}
    v = cfg["video"]
    W, H, fps = v["width"], v["height"], v["fps"]
    n = frames or max(1, round((dur + PAD) * fps))
    z = v["zoom"]
    zexpr = f"1+{z}*on/{n}" if idx % 2 == 0 else f"{1 + z}-{z}*on/{n}"
    yexpr = "ih/2-(ih/zoom/2)"
    if punch:  # ani yakınlaşma kesmesi
        zexpr = f"1.32+0.06*on/{n}"
        yexpr = "ih*0.46-(ih/zoom/2)"
    inputs = ["-loop", "1", "-framerate", str(fps), "-i", layers["bg"]]
    fc = (f"[0:v]scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},"
          f"zoompan=z='{zexpr}':x='iw/2-(iw/zoom/2)':y='{yexpr}':d=1:s={W}x{H}:fps={fps}[bg]")
    last = "bg"
    if layers.get("chars"):
        inputs += ["-loop", "1", "-framerate", str(fps), "-i", layers["chars"],
                   "-loop", "1", "-framerate", str(fps), "-i", layers["blink"]]
        bob = "7*sin(2*PI*t/2.2)"
        blink = f"lt(mod(t+{idx * 0.9:.1f},3.3),0.14)"
        fc += (f";[bg][1:v]overlay=x=0:y='{bob}':eval=frame[c1]"
               f";[c1][2:v]overlay=x=0:y='{bob}':eval=frame:enable='{blink}'[c2]")
        last = "c2"
    if effect == "shake":
        fc += (f";[{last}]crop={W - 48}:{H - 48}:'24+if(lt(t,0.6),20*sin(t*95),0)':'24+if(lt(t,0.6),14*cos(t*80),0)',"
               f"scale={W}:{H}[fx]")
        last = "fx"
    elif effect in ("flash_red", "flash_white"):
        col = "red@0.5" if effect == "flash_red" else "white@0.8"
        fc += f";[{last}]drawbox=x=0:y=0:w=iw:h=ih:color={col}:t=fill:enable='lt(t,0.16)'[fx]"
        last = "fx"
    fc += f";[{last}]format=yuv420p[out]"
    _run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", fc, "-map", "[out]",
          "-frames:v", str(n), "-r", str(fps), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", out])


def render(cfg, part, work, out_mp4):
    scenes = part["scenes"]
    imgs = part.get("layers") or [os.path.join(work, f"scene_{i:02d}.png") for i in range(len(scenes))]
    wavs = [os.path.join(work, f"scene_{i:02d}.wav") for i in range(len(scenes))]
    durs = [wav_duration(w) for w in wavs]

    clips = []
    fps = cfg["video"]["fps"]
    seg_max = cfg["video"].get("cut_seconds", 3.2)
    for i, (variants, d) in enumerate(zip(imgs, durs)):
        if not isinstance(variants, list):
            variants = [variants]
        total = max(1, round((d + PAD) * fps))
        k = max(1, math.ceil((d + PAD) / seg_max))
        bounds = [round(total * j / k) for j in range(k + 1)]
        for j in range(k):
            var = variants[j % len(variants)]
            punch = len(variants) == 1 and j % 2 == 1
            c = os.path.join(work, f"clip_{i:02d}_{j}.mp4")
            scene_clip(cfg, var, d, c, i + j, scenes[i].get("effect", "none") if j == 0 else "none",
                       frames=bounds[j + 1] - bounds[j], punch=punch)
            clips.append(c)
    lst = os.path.join(work, "clips.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{os.path.abspath(c)}'\n" for c in clips)
    _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
          "-c", "copy", os.path.join(work, "video.mp4")])

    voice = os.path.join(work, "voice.wav")
    _concat_wavs(wavs, voice)
    ass = os.path.join(work, "subs.ass")
    build_ass(cfg, scenes, durs, part["n"], part.get("hook_caption", ""), ass)

    music = cfg["video"].get("music")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(work, "video.mp4"), "-i", voice]
    if music and os.path.exists(music):
        cmd += ["-stream_loop", "-1", "-i", music]
        af = (f"[1:a]aresample=48000,volume=1.0[v];[2:a]aresample=48000,volume={cfg['video']['music_volume']}[m];"
              f"[v][m]amix=inputs=2:duration=first:dropout_transition=0,loudnorm=I=-14:TP=-1.5[a]")
    else:
        af = "[1:a]aresample=48000,loudnorm=I=-14:TP=-1.5[a]"
    cmd += ["-filter_complex", f"[0:v]noise=alls=7:allf=t,vignette=angle=PI/5,subtitles={ass}:fontsdir={FONT_DIR}[vv];{af}",
            "-map", "[vv]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
            "-movflags", "+faststart", out_mp4]
    _run(cmd)
    return out_mp4
