"""Turns a recorded play session of Jugar.bat into a video with sound, stills and an fps report.

A window run records the pad into games/rth_pal/states/*.inputs (run_<time>.inputs from the start of the game, <quick save>.inputs
from each F5/F8). This replays one headless with the same build (frame by frame the same game), captures every second picture into
a 25 fps MP4 with the sound chip's output, keeps a still every 5 seconds, and reads the per-frame timing that Jugar.bat logged
(logs/frames_<time>.txt) into informe.txt with stills of the slowest moments.

  python ver_partida.py               the newest recording of GrabarPartida.bat, else the newest automatic one
  python ver_partida.py FILE.inputs   that one
  python ver_partida.py --lista       list the recordings
  python ver_partida.py --ventana [FILE.inputs]   watch it in the game's window, drawn as Jugar.bat draws it, no video
Output: games/rth_pal/partidas/<recording name>/ (video.mp4, fotos/, lentos/, informe.txt, replay.log)
"""
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent / "ps2-native-recomp"
GAME = ROOT / "games" / "rth_pal"
EXE = ROOT / "build" / "native-rth_pal" / "ps2run.exe"
EVERY = 2          # one picture in two: 25 fps video of a 50 Hz game (set from the recording's rate in main)
STILL_EVERY = 250  # a still every 5 seconds of game time
RATE = 50          # V-blanks (game frames) a second: 50, or PS2_VBLANK_HZ of the recording (GrabarPartida.bat)
PAL_MS = 20.0


def ffmpeg_path():
    found = shutil.which("ffmpeg")
    if found:
        return found
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    for p in base.glob("Gyan.FFmpeg*/*/bin/ffmpeg.exe"):
        return str(p)
    sys.exit("No encuentro ffmpeg (winget install Gyan.FFmpeg)")


def read_header(path):
    head = {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if re.match(r"(p\d|h|e) \d", line):
                break
            key, _, value = line.rstrip("\n").partition(" ")
            head[key] = value
    return head


def read_settings(path):
    """The "setting NAME value" lines of a recording (the V-blank rate, the EE speed...) and its widescreen lines."""
    settings, wide, patches = {}, False, None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if re.match(r"(p\d|h|e) \d", line):
                break
            line = line.rstrip("\r\n")
            if line.startswith("setting "):
                _, name, value = (line.split(" ", 2) + [""])[:3]
                settings[name] = value
            elif line.startswith("widescreen-patches "):
                patches = line[len("widescreen-patches "):]
            elif line.startswith("widescreen "):
                wide = line.split()[1] == "1"
    return settings, wide, patches


def last_frame(path):
    last = 0
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = re.match(r"(?:p\d|h|e) (\d+)", line)
            if m:
                last = max(last, int(m.group(1)))
    return last


def recordings():
    files = [p for p in (GAME / "states").glob("*.inputs")] + [p for p in (GAME / "grabaciones").glob("*.inputs")]
    return sorted(files, key=lambda p: p.stat().st_mtime)


def stamp_of(name):
    m = re.search(r"(\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d)", name)
    return m.group(1) if m else ""


def read_ppm(p):
    d = p.read_bytes()
    parts, i = [], 0
    while len(parts) < 4:
        while d[i:i + 1].isspace():
            i += 1
        if d[i:i + 1] == b"#":
            while d[i:i + 1] not in (b"\n", b""):
                i += 1
            continue
        j = i
        while not d[j:j + 1].isspace():
            j += 1
        parts.append(d[i:j])
        i = j
    i += 1
    w, h = int(parts[1]), int(parts[2])
    return w, h, d[i:i + w * h * 3]


def frame_log_for(rec):
    """The per-frame timing log of the run this recording belongs to: the newest frames_<time>.txt started before it."""
    rec_stamp = stamp_of(rec.name)
    logs = sorted((GAME / "logs").glob("frames_*.txt"))
    best = None
    for p in logs:
        if stamp_of(p.name) <= rec_stamp:
            best = p
    return best


def fps_report(log, first, last):
    rows = []
    with open(log, encoding="utf-8", errors="replace") as f:
        next(f, None)
        for line in f:
            c = line.split()
            if len(c) >= 7:
                try:
                    rows.append((int(c[0]), float(c[1]), float(c[2]), int(c[6])))
                except ValueError:
                    pass
    rows = [r for r in rows if first <= r[0] <= last] or rows
    if not rows:
        return "El registro de tiempos está vacío.\n", []
    out = [f"Registro de tiempos: {log.name}", f"Fotogramas {rows[0][0]} a {rows[-1][0]} ({len(rows)} medidos)", ""]
    walls = [r[1] for r in rows]
    total_s = sum(walls) / 1000.0
    out.append(f"Media: {len(rows) / total_s:.1f} fps (el juego va a {RATE})")
    for limit, text in ((25, "más de 25 ms (bajón leve, <40 fps)"), (40, "más de 40 ms (<25 fps)"), (100, "más de 100 ms (tirón visible)")):
        n = sum(1 for w in walls if w > limit)
        out.append(f"Fotogramas de {text}: {n} ({100.0 * n / len(rows):.2f}%)")
    out.append("")
    # one line per second of game (RATE frames) that ran below 94 % of the rate
    low = RATE * 0.94
    out.append(f"Segundos por debajo de {low:.0f} fps (fotograma inicial: fps, CPU de todos los hilos, programas VU interpretados):")
    slow_seconds = []
    for i in range(0, len(rows) - RATE + 1, RATE):
        chunk = rows[i:i + RATE]
        ms = sum(r[1] for r in chunk)
        fps = RATE * 1000.0 / ms if ms else 0
        if fps < low:
            slow_seconds.append((fps, chunk[0][0], sum(r[2] for r in chunk) / ms * 100.0, sum(r[3] for r in chunk)))
    for fps, frame, cpu, interp in sorted(slow_seconds)[:40]:
        out.append(f"  fotograma {frame:7d} ({frame / RATE / 60:5.1f} min): {fps:5.1f} fps, CPU {cpu:4.0f}%, VU interpretados {interp}")
    if not slow_seconds:
        out.append("  ninguno")
    out.append("")
    worst = sorted(rows, key=lambda r: -r[1])[:15]
    out.append("Los 15 fotogramas más lentos:")
    for frame, wall, cpu, interp in worst:
        out.append(f"  fotograma {frame:7d}: {wall:7.1f} ms, CPU {cpu:6.1f} ms, VU interpretados {interp}")
    picks = sorted({r[0] for r in worst[:8]} | {s[1] for s in sorted(slow_seconds)[:8]})
    return "\n".join(out) + "\n", picks


def log_summary(frames_log):
    """What the game's own log (logs/ps2run_<time>.log of the same run) said about stutters, the drawing side and live translation."""
    if frames_log is None:
        return ""
    stamp = stamp_of(frames_log.name)
    logs = sorted((GAME / "logs").glob("ps2run_*.log"))
    run_log = next((p for p in logs if stamp_of(p.name) >= stamp), None)
    if run_log is None:
        return ""
    lines = run_log.read_text(encoding="utf-8", errors="replace").splitlines()
    hitch = [l for l in lines if l.startswith("[hitch]")]
    waits = []
    for l in lines:
        m = re.match(r"\[waits\] ([\d.]+) frames/s", l)
        if m and float(m.group(1)) < 48:
            waits.append(l)
    live = [l for l in lines if l.startswith("[ee-live") or l.startswith("[vu-live") or l.startswith("[iop-live")]
    bad = [l for l in lines if re.search(r"error|fail|crash|unhandled|not supported|missing", l, re.I) and not l.startswith(("[env]", "[cdvdfsv]", "[gs] D3D"))]
    out = ["", f"Registro del juego: {run_log.name}",
           f"Tirones con su causa ([hitch], más de 40 ms): {len(hitch)}"]
    out += ["  " + l for l in hitch[:60]]
    out.append(f"Segundos por debajo de 48 fps según el hilo de dibujo ([waits]): {len(waits)}")
    out += ["  " + l for l in waits[:40]]
    out.append(f"Traducción de código en directo (código que la compilación no tenía): {len(live)} líneas")
    out += ["  " + l for l in live[:40]]
    out.append(f"Errores o avisos: {len(bad)}")
    out += ["  " + l for l in bad[:40]]
    return "\n".join(out) + "\n"


def watch(rec):
    """Replays a fixed-rate recording in the game's window through Jugar.bat, so it has the same picture settings."""
    settings, wide, _ = read_settings(rec)
    rate = settings.get("PS2_VBLANK_HZ", "")
    if not rate.isdigit() or "PS2_VBLANK_FIXED" not in settings or settings.get("PS2_EE_SPEED") != str(int(rate) * 2):
        sys.exit("Esta partida no se grabó con GrabarPartida.bat (ritmo fijo): en ventana no saldría igual. Usa VerPartida.cmd.")
    head = read_header(rec)
    out_dir = GAME / "partidas" / rec.name[: -len(".inputs")]
    out_dir.mkdir(parents=True, exist_ok=True)
    args = ["--no-record", "--replay", str(rec), "--replay-continue"]
    card = rec.with_name(rec.name + ".ps2")
    if head.get("start", "").startswith("state "):
        state = GAME / "states" / head["start"].split()[1]
        if not state.exists():
            sys.exit(f"Falta el estado {state.name} con el que empieza la grabación")
        args += ["--load-state", str(state)]
        if head.get("card") == "state":
            card = state.with_name(state.name + ".ps2")
    if head.get("card", "none") != "none":  # a copy: the replay's saves must not reach the player's own card
        if not card.exists():
            sys.exit(f"Falta la copia de la tarjeta de memoria {card.name}")
        shutil.copyfile(card, out_dir / "card_ventana.ps2")
        args += ["--memcard", str(out_dir / "card_ventana.ps2")]
    env = dict(os.environ, HZ=rate, FIJO="1", GRABAR="0", PANORAMICO="1" if wide else "0")
    print(f"Repitiendo {rec.name} en ventana: no toques nada, los botones los pone la grabación.\n")
    bat = ROOT.parent / "Jugar.bat"
    line = subprocess.list2cmdline([str(bat)] + args)
    sys.exit(subprocess.call(f'cmd.exe /d /s /c "{line}"', env=env))


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = sys.argv[1:]
    if args and args[0] in ("--lista", "--list"):
        for p in recordings():
            print(f"{p.name}  (hasta el fotograma {last_frame(p)}, {p.stat().st_size // 1024} KB)")
        return
    window = bool(args) and args[0] == "--ventana"
    if window:
        args = args[1:]
    if args:
        rec = Path(args[0]).resolve()
    else:
        all_recs = recordings()
        # a game recorded on purpose (GrabarPartida.bat) comes before the automatic run_* ones, whichever is newer
        all_recs = [p for p in all_recs if p.parent.name == "grabaciones"] or all_recs
        if not all_recs:
            sys.exit("No hay partidas grabadas en games/rth_pal/states (juega con Jugar.bat primero)")
        rec = all_recs[-1]
    if window:
        watch(rec)
    head = read_header(rec)
    settings, wide, wide_patches = read_settings(rec)
    global RATE, EVERY, STILL_EVERY
    try:
        RATE = int(settings.get("PS2_VBLANK_HZ", "50"))
    except ValueError:
        RATE = 50
    if RATE != 50 and "PS2_VBLANK_FIXED" not in settings:
        print("AVISO: esta partida se grabó con el ritmo adaptable (Jugar.bat): la repetición no saldrá igual.\n"
              "       Para partidas que se repitan exactas, graba con GrabarPartida.bat.")
    EVERY = max(1, round(RATE / 25))
    STILL_EVERY = RATE * 5
    start = head.get("start", "power-on frame 0").split()
    first = int(start[-1]) if start[-1].isdigit() else 0
    end = last_frame(rec)
    name = rec.name[: -len(".inputs")]
    out_dir = GAME / "partidas" / name
    frames_dir = out_dir / "capturas"
    for d in (out_dir / "fotos", out_dir / "lentos"):
        shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True)
    shutil.rmtree(frames_dir, ignore_errors=True)
    frames_dir.mkdir(parents=True)
    print(f"Partida: {rec.name}, fotogramas {first} a {end} ({(end - first) / RATE / 60:.1f} min de juego, {RATE} fotogramas por segundo)")

    log = frame_log_for(rec)
    picks = []
    report = ""
    if log:
        report, picks = fps_report(log, first, end)
        report += log_summary(log)
    else:
        report = "No hay registro de tiempos para esta partida (se graba al jugar con Jugar.bat).\n"
    keep = set(picks)

    cmd = [str(EXE), "--disc", str(GAME / "disc.iso"), "--game-dir", str(GAME), "--language", "es",
           "--replay", str(rec), "--replay-continue", "--frames-dir", str(frames_dir), "--frame-every", str(EVERY)]
    card_kind = head.get("card", "none")
    card_src = None
    if "start" in head and head["start"].startswith("state "):
        state = rec.with_name(name)
        if not state.exists():  # --record with --load-state: the state is in states/ under the name the header gives
            state = GAME / "states" / head["start"].split()[1]
        if not state.exists():
            sys.exit(f"Falta el estado {state.name} con el que empieza la grabación")
        cmd += ["--load-state", str(state)]
        if card_kind == "state":
            card_src = state.with_name(state.name + ".ps2")
    if card_kind == "file":
        card_src = rec.with_name(rec.name + ".ps2")
    if card_src is not None:
        if not card_src.exists():
            sys.exit(f"Falta la copia de la tarjeta de memoria {card_src.name}")
        shutil.copyfile(card_src, out_dir / "card.ps2")
        cmd += ["--memcard", str(out_dir / "card.ps2")]
    if wide_patches and Path(wide_patches).exists():
        cmd += ["--widescreen-patches", wide_patches]
    if wide:
        cmd += ["--widescreen"]
    wav = out_dir / "sonido.wav"
    env = dict(os.environ, PS2_GS=os.environ.get("PS2_GS", "pcsx2"), PS2_GS_FIXES=os.environ.get("PS2_GS_FIXES", "deinterlace=4,PCRTCOffsets=1"), PS2_THREADS="1", PS2_DUMP_AUDIO=str(wav))
    env.pop("PS2_FRAME_LOG", None)
    for name in ("PS2_VBLANK_HZ", "PS2_VBLANK_FIXED", "PS2_VBLANK_MIN", "PS2_EE_SPEED", "PS2_NO_GIF_SKIP"):
        env.pop(name, None)
    env.update(settings)  # the same V-blank rate and EE speed as when it was recorded

    video_raw = out_dir / "video_sin_sonido.mp4"
    ff = ffmpeg_path()
    enc = None
    fed = 0
    started = time.time()
    with open(out_dir / "replay.log", "w", encoding="utf-8", errors="replace") as replay_log:
        game = subprocess.Popen(cmd, cwd=ROOT, stdout=replay_log, stderr=subprocess.STDOUT, env=env)

        def feed(final):
            nonlocal enc, fed
            files = sorted(frames_dir.glob("frame_*.ppm"), key=lambda p: int(p.stem.split("_")[1]))
            if not final:
                files = files[:-1]  # the newest may still be being written
            for p in files:
                n = int(p.stem.split("_")[1])
                try:
                    w, h, rgb = read_ppm(p)
                except (OSError, ValueError, IndexError):
                    if not final:
                        break
                    continue
                if len(rgb) != w * h * 3:
                    if not final:
                        break
                    p.unlink(missing_ok=True)
                    continue
                if enc is None:
                    enc = subprocess.Popen([ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                                            "-framerate", f"{RATE / EVERY:g}", "-i", "-", "-vf", "scale=iw*2:ih*2:flags=neighbor",
                                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", str(video_raw)],
                                           stdin=subprocess.PIPE)
                    enc_size[0] = (w, h)
                if (w, h) != enc_size[0]:  # the game changed its picture size: scale to the first one
                    rgb = subprocess.run([ff, "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-i", "-",
                                          "-vf", f"scale={enc_size[0][0]}:{enc_size[0][1]}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                         input=rgb, capture_output=True).stdout
                    if len(rgb) != enc_size[0][0] * enc_size[0][1] * 3:
                        p.unlink(missing_ok=True)
                        continue
                enc.stdin.write(rgb)
                fed += 1
                near = any(abs(n - k) <= EVERY // 2 for k in keep)
                if n % STILL_EVERY < EVERY or near:
                    dest = (out_dir / "lentos" if near else out_dir / "fotos") / f"f{n:07d}.png"
                    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(p), str(dest)])
                p.unlink(missing_ok=True)

        enc_size = [None]
        last_print = 0.0
        while game.poll() is None:
            feed(False)
            if time.time() - last_print > 10:
                done = fed * EVERY
                print(f"  ... {done / RATE / 60:.1f} de {(end - first) / RATE / 60:.1f} min", flush=True)
                last_print = time.time()
            time.sleep(0.2)
        feed(True)
    if enc is not None:
        enc.stdin.close()
        enc.wait()
    code = game.returncode
    replay_text = (out_dir / "replay.log").read_text(encoding="utf-8", errors="replace")
    same = re.search(r"\[replay\] (same to the end.*|DIFFERENT.*)", replay_text)
    video = out_dir / "video.mp4"
    if video_raw.exists():
        if wav.exists() and wav.stat().st_size > 1000:
            subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(video_raw), "-i", str(wav), "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                            "-shortest", str(video)])
        else:
            shutil.copyfile(video_raw, video)
        if video.exists():
            video_raw.unlink(missing_ok=True)
            wav.unlink(missing_ok=True)
    shutil.rmtree(frames_dir, ignore_errors=True)
    (out_dir / "card.ps2").unlink(missing_ok=True)
    warn = [l for l in replay_text.splitlines() if l.startswith("[replay] warning")]
    shutil.rmtree(out_dir / "gs-cache", ignore_errors=True)
    head_lines = [f"Partida {rec.name}: fotogramas {first} a {end}",
                  f"Repetición: {same.group(1) if same else 'sin respuesta'} (código {code}), {time.time() - started:.0f} s",
                  "  (si dice DIFFERENT, el ejecutable o los ajustes cambiaron desde que se grabó: el vídeo sigue valiendo pero puede no ser idéntico a lo que viste)",
                  f"Ritmo: {RATE} fotogramas por segundo" + (" fijo" if "PS2_VBLANK_FIXED" in settings or RATE == 50 else " ADAPTABLE (no se repite exacto)")
                  + (", panorámico" if wide else "")]
    head_lines += ["  " + l for l in warn] + [""]
    (out_dir / "informe.txt").write_text("\n".join(head_lines) + report, encoding="utf-8")
    print((out_dir / "informe.txt").read_text(encoding="utf-8"))
    print(f"Listo: {out_dir}")


if __name__ == "__main__":
    main()
