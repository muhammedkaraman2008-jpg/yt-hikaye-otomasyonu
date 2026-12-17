"""Sahne görselleri + ses dosyalarından dikey video kurgusu (ffmpeg)."""
import math
import os
import re
import subprocess
import wave

FONT_DIR = "assets/fonts"
FONT = "Bangers"
PAD = 0.25  # sahneler arası nefes payı (sn)
TAIL = 1.0  # son sahneden sonra kapanış ekranı (sn); kısa tutulur, izleyici burada kaydırıyor


def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("ffmpeg hatası:\n" + r.stderr[-2000:])


def wav_duration(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def _concat_wavs(paths, out, tail=0.0):
    params = None
    with wave.open(out, "wb") as o:
        for p in paths:
            with wave.open(p) as w:
                if params is None:
                    params = w.getparams()
                    o.setparams(params)
                o.writeframes(w.readframes(w.getnframes()))
                o.writeframes(b"\x00" * int(params.framerate * PAD) * params.sampwidth * params.nchannels)
        o.writeframes(b"\x00" * int(params.framerate * tail) * params.sampwidth * params.nchannels)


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


MID_CTA = False  # ortadaki "ABONE OL" yazısı hikâyeyi kesip kaydırtıyordu; çağrı sadece kapanış kartında


def cta_time(starts):
    """Abone ol / beğen hatırlatmasının zamanı: videonun ortasındaki sahnenin başı (MID_CTA kapalıysa yok)."""
    if not MID_CTA:
        return None
    return starts[len(starts) // 2] + 0.4 if len(starts) > 2 else None


def build_ass(cfg, scenes, durations, part_n, hook, path, tail=0.0, last_part=False, series="", cta_at=None,
              question="", next_series="", next_when=""):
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
Style: End,Anton,170,&H002A1517,&H000000FF,&H006B6BFF,&H00000000,0,0,0,0,100,100,4,0,3,30,0,5,60,60,0,1
Style: EndSub,Anton,64,&H00FFFFFF,&H000000FF,&H00261A17,&H00000000,0,0,0,0,100,100,6,0,3,16,0,5,60,60,0,1
Style: Badge,Anton,58,&H002A1517,&H000000FF,&H00C9D03F,&H00000000,0,0,0,0,100,100,3,0,3,14,0,7,60,60,80,1
Style: Cta,Anton,86,&H00FFFFFF,&H000000FF,&H000000FF,&H00000000,0,0,0,0,100,100,4,0,3,24,0,5,60,60,0,1
Style: Ask,Baloo 2,84,&H002A1517,&H000000FF,&H0047B5FF,&H00000000,1,0,0,0,100,100,0,0,3,20,0,5,70,70,0,1
Style: CtaSub,Baloo 2,54,&H00FFFFFF,&H000000FF,&H40261A17,&H00000000,1,0,0,0,100,100,0,0,3,14,0,5,60,60,0,1
Style: CoverT,Anton,118,&H002A1517,&H000000FF,&H0047B5FF,&H00000000,0,0,0,0,100,100,3,0,3,26,0,5,60,60,0,1
Style: CoverP,Anton,230,&H00FFFFFF,&H000000FF,&H006B6BFF,&H00000000,0,0,0,0,100,100,6,0,3,34,0,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    total = sum(durations) + PAD * len(durations)
    badge = f"{_esc(_upper_tr(series))} · PART {part_n}" if series else f"PART {part_n}"
    ev.append(f"Dialogue: 2,{_ts(0)},{_ts(total + tail)},Badge,,0,0,0,,{badge}")
    # Eskiden ilk 0,7 sn kocaman seri adı + "PART N" vardı; seriyi bilmeyen izleyici "PART 14"ü görüp
    # kaydırıyordu. Kapak artık ayrı çiziliyor (thumb.py); video doğrudan hook yazısıyla açılır.
    if cta_at is not None:  # orta hatırlatma
        pop_cta = r"{\pos(540,600)\fscx30\fscy30\t(0,200,\fscx112\fscy112)\t(200,300,\fscx100\fscy100)\frz-2\fad(0,200)}"
        ev.append(f"Dialogue: 4,{_ts(cta_at)},{_ts(cta_at + 2.6)},Cta,,0,0,0,,{pop_cta}ABONE OL")
        ev.append(f"Dialogue: 4,{_ts(cta_at + 0.25)},{_ts(cta_at + 2.6)},CtaSub,,0,0,0,,"
                  f"{{\\pos(540,720)\\fad(150,200)}}VİDEOYU BEĞENMEYİ UNUTMA")
    if tail > 0:  # kapanış kartı
        big = "FİNAL" if last_part else f"PART {part_n + 1}"
        if last_part and next_series:   # final: yeni seriyi duyur
            small = f"YENİ SERİ: {_esc(_upper_tr(next_series))}"
            ev.append(f"Dialogue: 3,{_ts(total + 0.5)},{_ts(total + tail)},Cta,,0,0,0,,"
                      f"{{\\pos(540,1330)\\fscx70\\fscy70\\fad(150,0)}}{_esc(_upper_tr(next_when or 'ÇOK YAKINDA'))} · ABONE OL")
        else:
            small = "ABONE OL, YENİ SERİ GELİYOR" if last_part else "DEVAMI GELİYOR"
        pop_end = r"{\fscx40\fscy40\t(0,220,\fscx112\fscy112)\t(220,330,\fscx100\fscy100)\frz-4}"
        ev.append(f"Dialogue: 3,{_ts(total)},{_ts(total + tail)},End,,0,0,0,,{pop_end}{big}")
        ev.append(f"Dialogue: 3,{_ts(total + 0.25)},{_ts(total + tail)},EndSub,,0,0,0,,{{\\pos(540,1180)\\fad(150,0)}}{small}")
        if not last_part and not question:
            ev.append(f"Dialogue: 3,{_ts(total + 0.45)},{_ts(total + tail)},Cta,,0,0,0,,"
                      f"{{\\pos(540,1330)\\fscx70\\fscy70\\fad(150,0)}}ABONE OL, KAÇIRMA")
    if question:  # izleyiciye soru: yorum = algoritma sinyali
        qs = max(0.0, total - 2.6)
        q = _esc(_upper_tr(question))
        ev.append(f"Dialogue: 5,{_ts(qs)},{_ts(total + tail)},Ask,,0,0,0,,"
                  f"{{\\pos(540,660)\\fscx40\\fscy40\\t(0,200,\\fscx106\\fscy106)\\t(200,300,\\fscx100\\fscy100)}}{q}")
        ev.append(f"Dialogue: 5,{_ts(qs + 0.35)},{_ts(total + tail)},CtaSub,,0,0,0,,"
                  f"{{\\pos(540,770)\\fad(150,0)}}YORUMA YAZ ↓")
        if not last_part:
            ev.append(f"Dialogue: 5,{_ts(total + 0.2)},{_ts(total + tail)},Cta,,0,0,0,,"
                      f"{{\\pos(540,1680)\\fscx60\\fscy60\\fad(150,0)}}ABONE OL, KAÇIRMA")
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


def talk_intervals(wav, win=1 / 15):
    """Sesin şiddetine göre ağız açık aralıkları (sahne zamanı, saniye). 2 açık / 1 kapalı ritimle çırpar."""
    import numpy as np
    with wave.open(wav) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(float)
    hop = max(1, int(sr * win))
    n = len(x) // hop
    if n == 0:
        return []
    rms = np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(axis=1))
    on = rms > 0.22 * (rms.max() or 1)
    out, run = [], 0
    for i, v in enumerate(on):
        run = run + 1 if v else 0
        if v and run % 3 != 0:
            a, b = i * win, (i + 1) * win
            if out and abs(out[-1][1] - a) < 1e-6:
                out[-1][1] = b
            else:
                out.append([a, b])
    return out


def _dust(path, seed):
    import cairosvg
    import random
    r = random.Random(seed)
    dots = "".join(f'<circle cx="{r.uniform(0, 1080):.0f}" cy="{r.uniform(0, 2300):.0f}" r="{r.uniform(1.5, 4.8):.1f}" '
                   f'fill="#fff3d6" opacity="{r.uniform(0.12, 0.45):.2f}"/>' for _ in range(75))
    cairosvg.svg2png(bytestring=f'<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="2300">{dots}</svg>'.encode(),
                     write_to=path)
    return path


def scene_clip(cfg, layers, dur, out, idx, effect="none", frames=None, punch=False, talk=None, dust=None):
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
        fc += f";[bg][1:v]overlay=x=0:y='{bob}':eval=frame[c1]"
        last, nxt = "c1", 3
        if layers.get("talk") and talk:
            inputs += ["-loop", "1", "-framerate", str(fps), "-i", layers["talk"]]
            expr = "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in talk[:60])
            fc += f";[{last}][{nxt}:v]overlay=x=0:y='{bob}':eval=frame:enable='{expr}'[c1t]"
            last, nxt = "c1t", nxt + 1
        fc += f";[{last}][2:v]overlay=x=0:y='{bob}':eval=frame:enable='{blink}'[c2]"
        last = "c2"
    else:
        nxt = 1
    if dust:
        inputs += ["-loop", "1", "-framerate", str(fps), "-i", dust]
        fc += f";[{last}][{nxt}:v]overlay=x='8*sin(t*0.6)':y='-120-t*24':eval=frame[dd]"
        last = "dd"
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
    tail = TAIL

    clips = []
    fps = cfg["video"]["fps"]
    seg_max = cfg["video"].get("cut_seconds", 3.2)
    dusts = [_dust(os.path.join(work, f"dust_{k}.png"), k) for k in range(3)]
    starts, cuts, t_acc = [], [], 0.0
    for i, (variants, d) in enumerate(zip(imgs, durs)):
        if not isinstance(variants, list):
            variants = [variants]
        starts.append(t_acc)
        last_scene = i == len(durs) - 1
        span = d + PAD + (tail if last_scene else 0)
        total = max(1, round(span * fps))
        k = max(1, math.ceil((d + PAD) / seg_max))
        bounds = [round(total * j / k) for j in range(k + 1)]
        talk = talk_intervals(wavs[i])
        for j in range(k):
            var = variants[j % len(variants)]
            punch = len(variants) == 1 and j % 2 == 1
            t0 = bounds[j] / fps
            local = [(a - t0, b - t0) for a, b in talk if b > t0 and a < bounds[j + 1] / fps]
            if j > 0:
                cuts.append(t_acc + t0)
            c = os.path.join(work, f"clip_{i:02d}_{j}.mp4")
            scene_clip(cfg, var, d, c, i + j, scenes[i].get("effect", "none") if j == 0 else "none",
                       frames=bounds[j + 1] - bounds[j], punch=punch, talk=local, dust=dusts[(i + j) % 3])
            clips.append(c)
        t_acc += total / fps
    lst = os.path.join(work, "clips.txt")
    with open(lst, "w") as f:
        f.writelines(f"file '{os.path.abspath(c)}'\n" for c in clips)
    _run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
          "-c", "copy", os.path.join(work, "video.mp4")])

    voice = os.path.join(work, "voice.wav")
    _concat_wavs(wavs, voice, tail)
    ass = os.path.join(work, "subs.ass")
    build_ass(cfg, scenes, durs, part["n"], part.get("hook_caption", ""), ass, tail,
              last_part=part.get("last", False), series=part.get("series_title", ""),
              cta_at=cta_time(starts), question=part.get("viewer_question", ""),
              next_series=part.get("next_series", ""), next_when=part.get("next_when", ""))

    from . import sfx
    sfx_wav, music_wav = os.path.join(work, "sfx.wav"), os.path.join(work, "music.wav")
    sfx.build_tracks(scenes, starts, durs, cuts, t_acc, sfx_wav, music_wav, cta_at=cta_time(starts))
    music = cfg["video"].get("music")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(work, "video.mp4"), "-i", voice, "-i", sfx_wav]
    if music and os.path.exists(music):
        cmd += ["-stream_loop", "-1", "-i", music]
    else:
        cmd += ["-i", music_wav]
    cover = part.get("cover_png")
    cover = cover if cover and os.path.exists(cover) else None
    if cover:
        cmd += ["-i", cover]
    mv, sv = cfg["video"].get("music_volume", 0.5), cfg["video"].get("sfx_volume", 0.8)
    af = (f"[1:a]aresample=48000,acompressor=threshold=0.125:ratio=3:attack=5:release=60:makeup=1.6,"
          f"equalizer=f=170:t=q:w=1:g=2,aecho=0.8:0.6:32|53:0.09|0.05,asplit=2[v][vk];"
          f"[3:a]aresample=48000,volume={mv}[m];[m][vk]sidechaincompress=threshold=0.015:ratio=6:attack=20:release=400[md];"
          f"[2:a]aresample=48000,lowpass=f=8500,volume={sv}[s];"
          f"[v][s][md]amix=inputs=3:duration=first:normalize=0,alimiter=limit=0.9,loudnorm=I=-14:TP=-1.5[a]")
    cmd += ["-filter_complex", f"[0:v]noise=alls=7:allf=t,vignette=angle=PI/5,"
                              f"drawbox=x=0:y=0:w=iw:h=ih:color=0x0b0a1a@0.6:t=fill:enable='gte(t,{t_acc - tail:.2f})',"
                              f"subtitles={ass}:fontsdir={FONT_DIR}"
                              + (f"[sb];[4:v]scale={cfg['video']['width']}:{cfg['video']['height']}[cv];"
                                 f"[sb][cv]overlay=0:0:enable='lt(t,0.1)'" if cover else "")
                              + f"[vv];{af}",
            "-map", "[vv]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
            "-movflags", "+faststart", out_mp4]
    _run(cmd)
    return out_mp4
