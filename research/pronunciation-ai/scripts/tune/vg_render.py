"""vg_render.py -- render the three test slokas with the upstream Vagdhenu MLX pipeline and log
timings, settings and output hashes.  Study: research/pronunciation-ai/24-vagdhenu-on-mac-feasibility.md

    sh vg_env.sh python vg_render.py --tag run1                       # default plan, Apple GPU (Metal)
    sh vg_env.sh python vg_render.py --tag cpu  --device cpu --no-compile --plan one   # CPU fallback timing
    sh vg_env.sh python vg_render.py --tag fp32 --fp32 --plan timing  # DiT in float32 instead of bfloat16

What is ours and what is upstream
  * Everything that makes sound is upstream code, imported unchanged from the pinned clone
    (github.com/prathoshap/vagdhenu @ 8bd7733, Apache-2.0): vagdhenu_mlx.Renderer.render_one(),
    its text front end, its metre detector (chant_text.detect_meter_key), its reference bank and
    its post-render gate. The upstream defaults are used: nfe 64, cfg 3.0, speed 0.90, seed 60,
    DiT in bfloat16, BigVGAN in float32, gaps 0.55 s (+0.20 s after a halant ending).
  * This file only chooses the text, calls render_one(), writes the WAV the same way upstream's
    render_mlx.py does (soundfile, 24 kHz mono, 16-bit PCM) and records what happened.

Text units ("layout")
  * "lines"     : the app's lines exactly as written, joined with newlines. Upstream splits on
                  newline / danda, so an anushtubh gives 2 half-verse pieces and tvameva-mata
                  (the app puts a danda after every pada) gives 4 pada pieces.
  * "hemistich" : padas grouped two by two, so that every piece is a half-verse. This is the unit
                  the upstream reference bank is cut to (bank.json mode "half") and the unit its
                  technical report says it renders ("hemistich-wise"). For the two anushtubh slokas
                  this is identical to "lines", so it is only rendered for tvameva-mata.

Nothing here is a statement about how a verse ought to be chanted. The output is prototype audio
that a qualified person has to review before any use.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
import time

import numpy as np
import soundfile as sf

VG_ROOT = os.environ.get("VG_ROOT", os.path.expanduser("~/SlokaSteps/ml/tune/vagdhenu"))
SS_ML = os.environ.get("SS_ML", os.path.expanduser("~/SlokaSteps/ml"))
UPSTREAM_SRC = os.path.join(VG_ROOT, "src", "src")
SCANSION = os.path.join(SS_ML, "msv", "text", "app_slokas_scansion.json")  # read-only input
SLOKA_IDS = ["shuklambaradharam", "guru-brahma", "tvameva-mata"]
# every app sloka in the scansion file (plan "all"; added 2026-12-21 after the owner chose this voice)
ALL_SLOKA_IDS = ["saraswati-namastubhyam", "vakratunda-mahakaya", "guru-brahma", "karagre-vasate",
                 "shubham-karoti", "shuklambaradharam", "tvameva-mata", "lokah-samastah-sukhino-bhavantu",
                 "shivashtakam", "asato-ma", "sarve-bhavantu"]
UPSTREAM_COMMIT = "8bd7733dd1aba6352235fe83eb3dfac322a343eb"
MODEL_REVISION = "0b8b7474c1899471b3d2b6a3ee919ab6c9373ebc"


def load_slokas() -> dict[str, dict]:
    """id -> {lines: [devanagari line as written in the app], padas: [pada text without danda]}"""
    data = json.load(open(SCANSION, encoding="utf-8"))
    out = {}
    for s in data["slokas"]:
        if s["id"] not in SLOKA_IDS and s["id"] not in ALL_SLOKA_IDS:
            continue
        lines = [ln["devanagari"] for ln in s["lines"]]
        padas = []
        for ln in s["lines"]:
            for dl in ln["dandaLines"]:
                for p in dl["padas"]:
                    padas.append("".join(a["text"] for a in p["aksharas"]))  # only used for counts
        out[s["id"]] = {"lines": lines, "n_aksharas": sum(len(p["aksharas"]) for ln in s["lines"]
                                                          for dl in ln["dandaLines"] for p in dl["padas"]),
                        "metre_project_guess": s["verseGroups"][0]["metre"],
                        "danda_lines": [dl["text"] for ln in s["lines"] for dl in ln["dandaLines"]],
                        "pada_texts": [t for ln in s["lines"] for dl in ln["dandaLines"] for t in split_into_padas(dl)],
                        "padas_per_danda_line": [len(dl["padas"]) for ln in s["lines"] for dl in ln["dandaLines"]]}
    return out


def split_into_padas(dl: dict) -> list[str]:
    """Split a danda line's text into its padas at word boundaries, using each pada's akshara text
    length. Falls back to the whole line if a pada boundary falls inside a word."""
    words = [w for w in dl["text"].replace("।", " ").replace("॥", " ").split() if w]
    targets = [len("".join(a["text"] for a in p["aksharas"])) for p in dl["padas"]]
    if len(targets) <= 1:
        return [" ".join(words)]
    out, cur, n, ti = [], [], 0, 0
    for w in words:
        cur.append(w)
        n += len(w)
        if ti < len(targets) - 1 and n >= targets[ti]:
            if n != targets[ti]:
                return [" ".join(words)]
            out.append(" ".join(cur))
            cur, n, ti = [], 0, ti + 1
    out.append(" ".join(cur))
    return out if len(out) == len(targets) else [" ".join(words)]


def layout_text(sl: dict, layout: str):
    """Returns (text_or_list passed to render_one, text used for metre detection)."""
    full = "\n".join(sl["lines"])
    if layout == "lines":
        return full, full
    if layout == "padas":
        return list(sl["pada_texts"]), full
    if layout == "hemistich":
        dl = sl["danda_lines"]
        if all(n == 2 for n in sl["padas_per_danda_line"]):
            return list(dl), full  # already half-verses
        if all(n == 1 for n in sl["padas_per_danda_line"]) and len(dl) % 2 == 0:
            return [dl[i] + " " + dl[i + 1] for i in range(0, len(dl), 2)], full
        raise ValueError("cannot group this sloka into half-verses")
    raise ValueError(layout)


def pcm16_sha256(audio: np.ndarray) -> str:
    pcm = (np.clip(audio, -1.0, 1.0) * 32767.0).astype("<i2")
    return hashlib.sha256(pcm.tobytes()).hexdigest()


# App metre label -> reference-bank key (bank keys are the wav stems). "unknown" = prose/mantra.
APP_METRE_TO_BANK = {"unknown": "gadya"}

PLANS = {
    # (sloka, layout, seed)
    "default": [(s, "lines", sd) for s in SLOKA_IDS for sd in (60, 61, 62)]
               + [("tvameva-mata", "hemistich", sd) for sd in (60, 61, 62)],
    "timing": [(s, "lines", 60) for s in SLOKA_IDS],
    "both": [(s, "lines", 60) for s in SLOKA_IDS] + [("tvameva-mata", "hemistich", 60)],
    "one": [("shuklambaradharam", "lines", 60)],
    "all": [(s, "lines", 60) for s in ALL_SLOKA_IDS],
    "all_padas": [(s, "padas", 60) for s in ALL_SLOKA_IDS],
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", required=True, help="name of this run; outputs go to <VG_ROOT>/out/<tag>/")
    ap.add_argument("--plan", default="default", choices=sorted(PLANS))
    ap.add_argument("--device", default="gpu", choices=["gpu", "cpu"])
    ap.add_argument("--fp32", action="store_true", help="run the DiT in float32 (upstream default: bfloat16)")
    ap.add_argument("--nfe", type=int, default=64)
    ap.add_argument("--cfg", type=float, default=3.0)
    ap.add_argument("--speed", type=float, default=0.90)
    ap.add_argument("--sps-scale", type=float, default=1.0,
                    help="multiply the bank's seconds-per-syllable (1.0 = upstream). Exploratory only.")
    ap.add_argument("--gap", type=float, default=0.55, help="silence between pieces in seconds (upstream batch default 0.55)")
    ap.add_argument("--seed", type=int, default=None, help="override the plan's seeds with this one seed")
    ap.add_argument("--voice-label", default="voice_steer_ema_2026-06-17.pt",
                    help="which upstream voice checkpoint --model-dir was converted from (recorded in the log)")
    ap.add_argument("--name-suffix", default="", help="appended to output file names, e.g. _cfg1.2")
    ap.add_argument("--no-compile", action="store_true",
                    help="mx.disable_compile(): needed on the CPU stream here, where MLX's CPU compile shells out to g++")
    ap.add_argument("--repeat", type=int, default=2, help="render each item this many times (same seed)")
    ap.add_argument("--metre-fallback", default="app", choices=["app", "upstream"],
                    help="when upstream metre detection returns nothing: 'app' = use the app's metre label "
                         "(unknown -> gadya), 'upstream' = vasantatilaka like render_mlx.py")
    ap.add_argument("--metre-override", action="append", default=[],
                    help="<sloka-id>=<bank key>, e.g. asato-ma=anushtubh (exploratory)")
    ap.add_argument("--max-lines", type=int, default=0, help="keep only the first N app lines (quick tests)")
    ap.add_argument("--each-line", action="store_true",
                    help="also render every app line as its own clip (for per-line lesson steps)")
    ap.add_argument("--lines-only", action="store_true",
                    help="with --each-line: skip the whole-sloka render (long slokas lose clarity)")
    ap.add_argument("--only", default="", help="comma-separated sloka ids to keep from the plan")
    ap.add_argument("--model-dir", default=os.path.join(VG_ROOT, "models", "mlx"))
    a = ap.parse_args()

    for bad in ("SARVAM_API_KEY", "HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"):
        if os.environ.get(bad):
            raise SystemExit(f"refusing to run third-party code with {bad} in the environment")

    sys.path.insert(0, UPSTREAM_SRC)
    import mlx.core as mx
    if a.device == "cpu":
        mx.set_default_device(mx.cpu)
    if a.no_compile:
        mx.disable_compile()
    from vagdhenu_mlx import Renderer, detect_meter_key  # upstream, unchanged

    out_dir = os.path.join(VG_ROOT, "out", a.tag)
    os.makedirs(out_dir, exist_ok=True)
    slokas = load_slokas()
    log_lines: list[str] = []
    t0 = time.perf_counter()
    r = Renderer(a.model_dir, nfe=a.nfe, cfg=a.cfg, speed=a.speed, gap=a.gap,
                 dtype=mx.float32 if a.fp32 else mx.bfloat16, log=lambda *x, **k: log_lines.append(" ".join(map(str, x))))
    load_s = time.perf_counter() - t0

    settings = {"backend": "mlx", "mlx_version": getattr(mx, "__version__", None), "device": a.device,
                "dit_dtype": "float32" if a.fp32 else "bfloat16", "vocoder_dtype": "float32",
                "mx_compile": not a.no_compile,
                "voice": a.voice_label + " (converted to dit.safetensors)", "model_dir": a.model_dir,
                "vocoder": "voc_bigvgan_EMA_2026-06-11.pth (converted to bigvgan.safetensors)",
                "nfe": a.nfe, "cfg": a.cfg, "speed": a.speed, "sway_coef": -1.0, "no_sandhi": True,
                "gap_s": r.gap, "gap_halant_s": r.gap_halant, "sps_scale": a.sps_scale,
                "upstream_commit": UPSTREAM_COMMIT, "model_revision": MODEL_REVISION,
                "machine": platform.machine(), "macos": platform.mac_ver()[0], "python": platform.python_version()}
    renders = []
    overrides = dict(x.split("=", 1) for x in a.metre_override)
    plan = PLANS[a.plan]
    if a.only:
        keep = set(a.only.split(","))
        plan = [p for p in plan if p[0] in keep]
    plan = [(sid, lay, sd, None) for sid, lay, sd in plan]
    if a.each_line:
        plan = ([] if a.lines_only else plan) + [
            (sid, "line", sd, i) for sid, _lay, sd, _ in list(plan)
            for i in range(len(slokas[sid]["lines"]))]
    if a.seed is not None:
        plan = list(dict.fromkeys((s, l, a.seed, li) for s, l, _, li in plan))
    for sloka_id, layout, seed, line_index in plan:
        sl = slokas[sloka_id]
        if a.max_lines:
            n = a.max_lines
            per_line = len(sl["pada_texts"]) // max(1, len(sl["lines"]))
            sl = dict(sl, lines=sl["lines"][:n], pada_texts=sl["pada_texts"][:n * per_line])
        if layout == "line":
            text, detect_src = sl["lines"][line_index], "\n".join(sl["lines"])
        else:
            text, detect_src = layout_text(sl, layout)
        metre = detect_meter_key(detect_src)
        metre_source = "upstream"
        if sloka_id in overrides:
            metre_used, metre_source = overrides[sloka_id], "override"
        elif metre:
            metre_used = metre
        elif a.metre_fallback == "app":
            # Upstream needs a complete 4-pada verse; single lines and verses with an appended
            # shanti line come back "". Use the app's own metre label instead of vasantatilaka.
            app_key = APP_METRE_TO_BANK.get(sl["metre_project_guess"], sl["metre_project_guess"])
            if app_key.lower() in r._lut:
                metre_used, metre_source = app_key, "app"
            else:
                metre_used, metre_source = "vasantatilaka", "upstream_fallback"
        else:
            metre_used, metre_source = "vasantatilaka", "upstream_fallback"  # upstream render_mlx.py fallback
        ref, ref_sps = r._get_ref(metre_used)
        sps = ref_sps * a.sps_scale if a.sps_scale != 1.0 else None
        takes = []
        for rep in range(a.repeat):
            if hasattr(mx, "reset_peak_memory"):
                mx.reset_peak_memory()
            t = time.perf_counter()
            sr, audio = r.render_one(text, metre_used, seed=seed, no_sandhi=True, sps=sps)
            wall = time.perf_counter() - t
            audio = np.asarray(audio, dtype=np.float32)
            takes.append({"wall_s": round(wall, 3), "audio_s": round(len(audio) / sr, 3),
                          "rtf": round(wall / (len(audio) / sr), 4), "pcm16_sha256": pcm16_sha256(audio),
                          "peak_abs": round(float(np.abs(audio).max()), 4),
                          "mlx_peak_memory_gb": round(mx.get_peak_memory() / 2 ** 30, 2) if hasattr(mx, "get_peak_memory") else None,
                          "_audio": audio})
        first = takes[0]
        same = all(np.array_equal(first["_audio"], tk["_audio"]) for tk in takes[1:])
        maxdiff = max((float(np.abs(first["_audio"][: len(tk["_audio"])] - tk["_audio"][: len(first["_audio"])]).max())
                       if len(tk["_audio"]) else 0.0) for tk in takes[1:]) if len(takes) > 1 else None
        suffix = ("" if a.sps_scale == 1.0 else f"_sps{a.sps_scale:g}") + a.name_suffix
        lay_name = f"line{line_index + 1}" if layout == "line" else layout
        name = f"vg_{sloka_id}_{lay_name}_s{seed}{suffix}" + (f"_first{a.max_lines}" if a.max_lines else "") + ".wav"
        path = os.path.join(out_dir, name)
        sf.write(path, first["_audio"], sr)  # same call as upstream render_mlx.py -> 16-bit PCM mono
        info = sf.info(path)
        pieces = text if isinstance(text, list) else None
        rec = {"file": path, "sloka": sloka_id, "layout": layout, "seed": seed, "max_lines": a.max_lines or None, "line_index": line_index,
               "metre_detected_by_upstream": metre or None, "metre_used": metre_used,
               "metre_source": metre_source,
               "metre_project_guess": sl["metre_project_guess"],
               "reference_clip": os.path.basename(r._lut[metre_used.lower()]["wav"]) if metre_used.lower() in r._lut else None,
               "reference_seconds": round(ref.duration_s, 3), "bank_sec_per_syll": ref_sps,
               "sec_per_syll_used": sps if sps is not None else ref_sps,
               "pieces_passed": pieces, "text": text if isinstance(text, str) else None,
               "n_aksharas_app": sl["n_aksharas"],
               "wav": {"samplerate": info.samplerate, "channels": info.channels, "subtype": info.subtype,
                       "frames": info.frames, "seconds": round(info.frames / info.samplerate, 3)},
               "takes": [{k: v for k, v in tk.items() if k != "_audio"} for tk in takes],
               "same_process_repeat_bit_identical": same if len(takes) > 1 else None,
               "same_process_repeat_max_abs_diff": maxdiff}
        renders.append(rec)
        print(f"[{sloka_id} {layout} s{seed}] metre={metre_used} audio={takes[0]['audio_s']}s "
              f"wall={[tk['wall_s'] for tk in takes]} rtf={[tk['rtf'] for tk in takes]} identical={same}", flush=True)

    out = {"tag": a.tag, "plan": a.plan, "settings": settings, "model_load_s": round(load_s, 3),
           "upstream_log_lines": log_lines, "renders": renders}
    log_path = os.path.join(out_dir, "render_log.json")
    json.dump(out, open(log_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("load_s", round(load_s, 3), "| wrote", log_path)


if __name__ == "__main__":
    main()
