"""vg_export_app.py -- copy owner-approved Vagdhenu renders into the app as static audio.

    python3 vg_export_app.py --normal <render_log.json> --slow <render_log.json> \
        --approve saraswati-namastubhyam,guru-brahma,... --approved-on 2026-12-23

For every approved sloka it takes the full-sloka clip and each per-line clip from the
--normal run (the owner's pace) and the matching clips from the --slow run, converts them to
AAC (.m4a, macOS `afconvert`), writes them under public/audio/slokas/generated/vagdhenu/<sloka>/,
and replaces every `vagdhenu` entry in public/audio/manifest.json:

    segmentId  'full' | 'line-<n>'   (the ids the lesson screens ask for)
    purpose    'canonical-chant', language 'sa-IN', source 'vagdhenu'
    url        <segment>.m4a, slowUrl <segment>-slow.m4a
    checksum   SHA-256 of the .m4a; inputChecksum = SHA-256 of the text + render settings
    reviewStatus 'approved' -- only for slokas named in --approve (the owner's decision).

Nothing is approved implicitly: a sloka not in --approve is not exported at all.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import wave

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
PUBLIC = os.path.join(REPO, "public")
OUT_REL = "/audio/slokas/generated/vagdhenu"
MANIFEST = os.path.join(PUBLIC, "audio", "manifest.json")
VOICE_ID = "vagdhenu-voice-steer-2026-06-17"


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def to_m4a(wav: str, dest: str) -> None:
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "x.m4a")
        subprocess.run(["afconvert", "-f", "m4af", "-d", "aac", "-b", "64000", wav, out], check=True)
        os.replace(out, dest)


JOIN_GAP_S = 0.55  # upstream renderer's silence between pieces


def join_lines(table: dict, sloka: str, out_dir: str) -> dict:
    """Builds a whole-sloka render record by joining the per-line clips with the renderer's own gap.
    Used for long slokas, where one long render loses clarity."""
    lines = sorted((k[1] for k in table if k[0] == sloka and k[1].startswith("line-")),
                   key=lambda seg: int(seg.split("-")[1]))
    if not lines:
        raise SystemExit(f"no line renders to join for {sloka}")
    os.makedirs(out_dir, exist_ok=True)
    dest = os.path.join(out_dir, f"vg_{sloka}_joined.wav")
    params, frames = None, []
    for i, seg in enumerate(lines):
        with wave.open(table[(sloka, seg)]["file"], "rb") as w:
            if params is None:
                params = w.getparams()
            elif (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (
                    params.nchannels, params.sampwidth, params.framerate):
                raise SystemExit(f"line clips of {sloka} differ in format")
            if i:
                frames.append(b"\x00" * int(JOIN_GAP_S * params.framerate) * params.sampwidth * params.nchannels)
            frames.append(w.readframes(w.getnframes()))
    with wave.open(dest, "wb") as w:
        w.setparams(params)
        w.writeframes(b"".join(frames))
    first = table[(sloka, lines[0])]
    return dict(first, file=dest, line_index=None, text="\n".join(table[(sloka, s)]["text"] for s in lines),
                joined_from=[table[(sloka, s)]["file"] for s in lines])


def duration_ms(path: str) -> int:
    info = subprocess.run(["afinfo", path], check=True, capture_output=True, text=True).stdout
    for line in info.splitlines():
        if "estimated duration" in line:
            return int(round(float(line.split(":")[1].split()[0]) * 1000))
    raise RuntimeError(f"no duration for {path}")


def index_renders(log_path: str) -> tuple[dict, dict]:
    log = json.load(open(log_path, encoding="utf-8"))
    out = {}
    for r in log["renders"]:
        seg = "full" if r.get("line_index") is None else f"line-{r['line_index'] + 1}"
        out[(r["sloka"], seg)] = r
    return out, log["settings"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--normal", required=True)
    ap.add_argument("--slow", required=True)
    ap.add_argument("--approve", required=True, help="comma-separated sloka ids the owner approved")
    ap.add_argument("--approved-on", required=True)
    ap.add_argument("--segment-prefix", action="append", default=[],
                    help="<sloka>=<prefix> when the app names that sloka's lines e.g. verse-1 (default line)")
    ap.add_argument("--normal-for", action="append", default=[], help="<sloka>=<render_log.json> override")
    ap.add_argument("--slow-for", action="append", default=[], help="<sloka>=<render_log.json> override")
    a = ap.parse_args()

    normal, settings = index_renders(a.normal)
    slow, slow_settings = index_renders(a.slow)
    approved = [s for s in a.approve.split(",") if s]
    for spec, table in ((a.normal_for, normal), (a.slow_for, slow)):
        for item in spec:
            sid, path = item.split("=", 1)
            renders, _ = index_renders(path)
            for key in [k for k in table if k[0] == sid]:
                del table[key]
            table.update({k: v for k, v in renders.items() if k[0] == sid})
    assets = []
    for sloka in approved:
        for table, path in ((normal, a.normal), (slow, a.slow)):
            if (sloka, "full") not in table and any(k[0] == sloka for k in table):
                table[(sloka, "full")] = join_lines(table, sloka, os.path.join(os.path.dirname(path), "joined"))
        segs = sorted({seg for (sid, seg) in normal if sid == sloka}, key=lambda s: (s != "full", s))
        if not segs:
            raise SystemExit(f"no renders for {sloka}")
        prefix = dict(x.split("=", 1) for x in a.segment_prefix).get(sloka, "line")
        for seg in segs:
            r, rs = normal[(sloka, seg)], slow.get((sloka, seg))
            app_seg = seg if seg == "full" else f"{prefix}-{seg.split('-')[1]}"
            if rs is None:
                raise SystemExit(f"missing slow render for {sloka} {seg}")
            rel = f"{OUT_REL}/{sloka}/{app_seg}.m4a"
            rel_slow = f"{OUT_REL}/{sloka}/{app_seg}-slow.m4a"
            dest, dest_slow = PUBLIC + rel, PUBLIC + rel_slow
            to_m4a(r["file"], dest)
            to_m4a(rs["file"], dest_slow)
            text = r["text"] if r.get("text") else "\n".join(r.get("pieces_passed") or [])
            inputs = {"text": text, "slow_text_check": rs.get("text") or rs.get("pieces_passed"), "metre": r["metre_used"], "seed": r["seed"],
                      "sec_per_syll": r["sec_per_syll_used"], "slow_sec_per_syll": rs["sec_per_syll_used"],
                      "nfe": settings["nfe"], "cfg": settings["cfg"], "speed": settings["speed"],
                      "voice": settings["voice"], "upstream_commit": settings["upstream_commit"],
                      "model_revision": settings["model_revision"]}
            assets.append({
                "id": f"vagdhenu-{sloka}-{app_seg}-v1",
                "contentId": sloka,
                "segmentId": app_seg,
                "purpose": "canonical-chant",
                "language": "sa-IN",
                "source": "vagdhenu",
                "voiceId": VOICE_ID,
                "url": rel,
                "slowUrl": rel_slow,
                "durationMs": duration_ms(dest),
                "checksum": sha256(dest),
                "inputChecksum": hashlib.sha256(json.dumps(inputs, ensure_ascii=False, sort_keys=True)
                                                .encode("utf-8")).hexdigest(),
                "version": 1,
                "reviewStatus": "approved",
                "providerMetadata": {
                    "provider": "vagdhenu",
                    "model": f"vagdhenu-mlx@{settings['upstream_commit'][:7]} weights@{settings['model_revision'][:7]}",
                    "generatedAt": a.approved_on,
                },
            })
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    kept = [x for x in manifest["assets"] if x.get("source") != "vagdhenu"]
    manifest["assets"] = kept + assets
    manifest["generatedAt"] = a.approved_on
    with open(MANIFEST, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    total = sum(os.path.getsize(PUBLIC + x["url"]) + os.path.getsize(PUBLIC + x["slowUrl"]) for x in assets)
    print(f"exported {len(assets)} segments for {len(approved)} slokas, {total / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
