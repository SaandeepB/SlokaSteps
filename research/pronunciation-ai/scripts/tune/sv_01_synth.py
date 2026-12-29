"""
sv_01_synth.py -- Sarvam text-to-speech requests for report 22, with an on-disk cache and a hard budget.

Usage (after `source /Users/bodas/SlokaSteps/ml/env.sh`):
    python -I sv_01_synth.py --list
    python -I sv_01_synth.py --batch voices --dry-run     # show what would be requested
    python -I sv_01_synth.py --batch voices               # request what is not cached
    python -I sv_01_synth.py --spec '{"sloka": "guru-brahma", "model": "bulbul:v3", "speaker": "shubh", "lang": "kn-IN"}'

Rules built in
  * The key is read from the repo's .env.local at run time, kept in one local variable, sent only
    as the api-subscription-key header, and never printed, logged or written anywhere.
  * A request body holds only sloka text and synthesis settings.
  * Every response is cached under OUT_ROOT/cache/<sha256 of the canonical body>.wav (+ .json with
    the body and the request id). A cached body is never requested again.
  * Every network attempt (success or failure) is one line in OUT_ROOT/requests_ledger.jsonl.
    The script refuses to go past MAX_REQUESTS (70) attempts.
  * Auth / quota / rate errors (401, 403, 429 or the matching error codes) write OUT_ROOT/STOP
    and end the run. Nothing is retried automatically.

Per-pada clips are several requests (one pada each) joined locally with fixed silences; that
joining is the only processing applied to any clip in this stage.
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import sv_common as C  # noqa: E402

ENDPOINT = "https://api.sarvam.ai/text-to-speech"
STOP_CODES = {"invalid_api_key_error", "authentication_error", "insufficient_quota_error", "rate_limit_exceeded_error",
              "billing_service_unavailable_error"}
GAP_PADA_S, GAP_LINE_S = 0.35, 0.70   # silences inserted when per-pada requests are joined


# ----------------------------------------------------------------------------- specs -> clips

def spec_defaults(spec: dict) -> dict:
    s = dict(spec)
    s.setdefault("sloka", "shuklambaradharam")
    s.setdefault("model", "bulbul:v3")
    s.setdefault("speaker", "shubh")
    s.setdefault("lang", "hi-IN")
    s.setdefault("script", C.SCRIPT_OF_LANG[s["lang"]])
    s.setdefault("pace", 0.85)
    s.setdefault("layout", "verse")
    s.setdefault("temperature", None)
    s.setdefault("pitch", None)
    s.setdefault("rep", 0)
    s.setdefault("note", "")
    return s


def clip_id(s: dict) -> str:
    tag = "v3" if s["model"] == "bulbul:v3" else "v4f"
    cid = f"{C.SHORT[s['sloka']]}__{tag}-{s['speaker']}__{s['lang']}-{s['script']}__p{s['pace']:.2f}__{s['layout']}"
    if s["temperature"] is not None:
        cid += f"__t{s['temperature']:.2f}"
    if s["pitch"] is not None:
        cid += f"__pitch{s['pitch']:+.2f}"
    if s["rep"]:
        cid += f"__rep{s['rep']}"
    return cid


def bodies_for(s: dict, slokas: dict) -> list[dict]:
    sl = slokas[s["sloka"]]
    extra = {"temperature": s["temperature"], "pitch": s["pitch"]}
    # replicates: restate a documented default so the body (and its hash) differs, the synthesis does not
    if s["rep"] == 1:
        extra["enable_cached_responses"] = False
    elif s["rep"] == 2:
        extra["enable_preprocessing"] = False
    elif s["rep"] >= 3:
        raise ValueError("only rep 0..2 supported")
    if s["layout"] == "per_pada":
        texts = [C.to_script(p["text"], s["script"]) for p in C.pada_list(sl)]
    else:
        texts = [C.to_script(C.layout_text(sl, s["layout"]), s["script"])]
    return [C.make_body(t, s["lang"], s["speaker"], s["model"], s["pace"], **extra) for t in texts]


# ----------------------------------------------------------------------------- network

def _read_key() -> str:
    for line in open(C.ENV_LOCAL, encoding="utf-8"):
        m = re.match(r"\s*(?:export\s+)?SARVAM_API_KEY\s*=\s*(.*?)\s*$", line)
        if m:
            return m.group(1).strip().strip('"').strip("'")
    raise SystemExit("[blocked] SARVAM_API_KEY not found in .env.local")


def _ledger(entry: dict) -> None:
    with open(C.LEDGER, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def fetch(body: dict, label: str) -> str | None:
    """Return the cache path of the WAV for this body, requesting it if needed. None on a non-fatal error."""
    h = C.body_hash(body)
    wav_path = os.path.join(C.CACHE_DIR, h + ".wav")
    if os.path.exists(wav_path):
        return wav_path
    if os.path.exists(C.STOP_FILE):
        raise SystemExit(f"[stopped] {C.STOP_FILE} exists: " + open(C.STOP_FILE, encoding="utf-8").read().strip())
    used = C.requests_used()
    if used >= C.MAX_REQUESTS:
        raise SystemExit(f"[budget] {used} requests already used (limit {C.MAX_REQUESTS})")
    key = _read_key()
    req = urllib.request.Request(
        ENDPOINT, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
        headers={"api-subscription-key": key, "Content-Type": "application/json", "User-Agent": "tts-client/1.0"})
    del key
    t0 = time.time()
    status, payload, err = None, None, None
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            status = r.status
            payload = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        status = e.code
        try:
            payload = json.loads(e.read().decode("utf-8"))
        except Exception:  # noqa: BLE001
            payload = None
    except Exception as e:  # noqa: BLE001  (timeouts, DNS ...)
        err = type(e).__name__
    del req
    dt = round(time.time() - t0, 2)
    entry = {"n": used + 1, "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "hash": h, "label": label, "status": status,
             "elapsedS": dt, "chars": len(body["text"])}
    if status == 200 and payload and payload.get("audios"):
        raw = base64.b64decode("".join(payload["audios"]))
        with open(wav_path, "wb") as f:
            f.write(raw)
        entry.update(requestId=payload.get("request_id"), bytes=len(raw), nAudios=len(payload["audios"]))
        C.dump({"body": body, "hash": h, "requestId": payload.get("request_id"), "status": 200, "bytes": len(raw),
                "ts": entry["ts"], "label": label}, os.path.join(C.CACHE_DIR, h + ".json"))
        _ledger(entry)
        print(f"  [{entry['n']:>2}/{C.MAX_REQUESTS}] 200 {dt:>5.1f}s {len(raw):>7} B  {label}", flush=True)
        time.sleep(0.6)
        return wav_path
    code = message = None
    if isinstance(payload, dict):
        e = payload.get("error") if isinstance(payload.get("error"), dict) else payload
        code, message = e.get("code"), str(e.get("message"))[:400]
    entry.update(errorCode=code, errorMessage=message, exception=err)
    _ledger(entry)
    print(f"  [{entry['n']:>2}/{C.MAX_REQUESTS}] FAILED status={status} code={code} exc={err} {label}\n      {message}", flush=True)
    C.dump({"body": body, "hash": h, "status": status, "errorCode": code, "errorMessage": message, "exception": err,
            "ts": entry["ts"], "label": label}, os.path.join(C.CACHE_DIR, h + ".error.json"))
    if status in (401, 403, 429) or code in STOP_CODES or status is None or (status and status >= 500):
        with open(C.STOP_FILE, "w", encoding="utf-8") as f:
            f.write(f"{entry['ts']} status={status} code={code} exception={err} label={label}\n")
        raise SystemExit("[stopped] auth/quota/rate/server/network error -- not retrying; see STOP and the ledger")
    return None


# ----------------------------------------------------------------------------- assembling clips

def _read_wav(path: str):
    import numpy as np
    import soundfile as sf
    x, sr = sf.read(path, dtype="int16", always_2d=True)
    if x.shape[1] > 1:
        x = x.astype(np.int32).mean(axis=1).astype(np.int16)[:, None]
    return x[:, 0], sr


def build_clip(s: dict, slokas: dict, dry: bool) -> dict | None:
    import numpy as np
    import soundfile as sf
    cid = clip_id(s)
    bodies = bodies_for(s, slokas)
    hashes = [C.body_hash(b) for b in bodies]
    missing = [h for h in hashes if not os.path.exists(os.path.join(C.CACHE_DIR, h + ".wav"))]
    failed = [h for h in missing if os.path.exists(os.path.join(C.CACHE_DIR, h + ".error.json"))]
    if dry:
        print(f"  {'cached ' if not missing else 'NEW x' + str(len(missing))} {cid}" + ("  (failed before)" if failed else ""))
        return {"new": len(missing)}
    if failed:
        print(f"  skip {cid}: this body failed before (see cache/{failed[0]}.error.json)")
        return None
    paths = []
    for k, b in enumerate(bodies):
        p = fetch(b, cid + (f" [pada {k + 1}/{len(bodies)}]" if len(bodies) > 1 else ""))
        if p is None:
            return None
        paths.append(p)
    out = os.path.join(C.CLIPS_DIR, cid + ".wav")
    assembly = None
    if len(paths) == 1:
        x, sr = _read_wav(paths[0])
    else:
        padas = C.pada_list(slokas[s["sloka"]])
        chunks, sr = [], None
        for k, p in enumerate(paths):
            y, sr_k = _read_wav(p)
            assert sr is None or sr == sr_k
            sr = sr_k
            chunks.append(y)
            if k < len(paths) - 1:
                gap = GAP_LINE_S if padas[k]["lastOfLine"] else GAP_PADA_S
                chunks.append(np.zeros(int(round(gap * sr)), dtype=np.int16))
        x = np.concatenate(chunks)
        assembly = {"kind": "separate request per pada, joined locally", "gapPadaS": GAP_PADA_S, "gapLineS": GAP_LINE_S}
    sf.write(out, x, sr, subtype="PCM_16")
    return {"clipId": cid, "slokaId": s["sloka"], "model": s["model"], "speaker": s["speaker"], "languageCode": s["lang"],
            "script": s["script"], "pace": s["pace"], "temperature": s["temperature"], "pitch": s["pitch"],
            "layout": s["layout"], "rep": s["rep"], "note": s["note"], "imported": False,
            "parts": [{"hash": h, "body": b} for h, b in zip(hashes, bodies)], "assembly": assembly,
            "wav": out, "sampleRate": sr, "durationS": round(len(x) / sr, 3)}


def import_probes(man: dict) -> None:
    """The two clips a previous step already requested (same verse, v3 shubh, hi-IN, pace 0.85). They cost this
    stage no request. The first is the clip the owner heard."""
    import shutil
    for fname, req, cid, note in (
        ("probe_hi-IN_shubh_language_code.wav", "req_language_code.json",
         "shukla__v3-shubh__hi-IN-deva__p0.85__verse", "IMPORTED: the clip the owner heard (field language_code)"),
        ("probe_hi-IN_shubh_target_language_code.wav", "req_target_language_code.json",
         "shukla__v3-shubh__hi-IN-deva__p0.85__verse__probe2",
         "IMPORTED: same settings, older field name target_language_code (a free replicate)"),
    ):
        src = os.path.join(C.PROBE_DIR, fname)
        body = json.load(open(os.path.join(C.PROBE_DIR, req), encoding="utf-8"))
        h = C.body_hash(body)
        cache_wav = os.path.join(C.CACHE_DIR, h + ".wav")
        if not os.path.exists(cache_wav):
            shutil.copyfile(src, cache_wav)
            C.dump({"body": body, "hash": h, "status": "imported", "source": src, "label": cid},
                   os.path.join(C.CACHE_DIR, h + ".json"))
        out = os.path.join(C.CLIPS_DIR, cid + ".wav")
        x, sr = _read_wav(cache_wav)
        if not os.path.exists(out):
            import soundfile as sf
            sf.write(out, x, sr, subtype="PCM_16")
        man["clips"][cid] = {
            "clipId": cid, "slokaId": "shuklambaradharam", "model": body["model"], "speaker": body["speaker"],
            "languageCode": body.get("language_code") or body.get("target_language_code"), "script": "deva",
            "pace": body["pace"], "temperature": None, "pitch": None, "layout": "verse", "rep": 0, "note": note,
            "imported": True, "parts": [{"hash": h, "body": body}], "assembly": None, "wav": out, "sampleRate": sr,
            "durationS": round(len(x) / sr, 3), "batch": "imported"}


# ----------------------------------------------------------------------------- batches

V3, V4 = "bulbul:v3", "bulbul:v4-flash"
DEVOTIONAL = ["shubh_hi_devotional", "ishita_hi_devotional", "ratan_hi_devotional", "mani_hi_devotional",
              "nachiket_hi_devotional", "girish_hi_devotional"]


def batches() -> dict:
    B = {}
    # 1. voices and styles: same verse, same text, same pace, hi-IN Devanagari
    B["voices"] = (
        [{"speaker": v, "note": "v3 voice"} for v in ("ishita", "ratan", "mani", "ritu")]
        + [{"model": V4, "speaker": v, "note": "v4-flash devotional persona"} for v in DEVOTIONAL]
        + [{"model": V4, "speaker": v, "note": "v4-flash kids / narration / stories persona"}
           for v in ("chhavi_hi_kids", "kunal_hi_kids", "simran_hi_narration", "shubh_hi_stories_mixed")])
    # 2. language route, v3 shubh. tvameva-mata carries the word-final inherent a; shuklambaradharam the medial ones.
    B["routes"] = (
        [{"sloka": "tvameva-mata", "lang": lg, "note": "route"} for lg in ("hi-IN", "mr-IN", "kn-IN", "te-IN", "ml-IN")]
        + [{"sloka": "tvameva-mata", "layout": lay, "note": "orthographic control for the inherent-vowel measure"}
           for lay in ("ctl_virama", "ctl_longa")]
        + [{"lang": lg, "note": "route"} for lg in ("mr-IN", "kn-IN", "te-IN", "ml-IN")])
    return B


EXTRA_BATCHES: dict = {}   # later batches, added once the earlier measurements existed

# 2b. the medial-site controls (requested right after the word-final controls had been measured)
EXTRA_BATCHES["controls_medial"] = [
    {"layout": "ctl_mvirama", "note": "orthographic control (medial sites) for the inherent-vowel measure"},
    {"layout": "ctl_mlonga", "note": "orthographic control (medial sites) for the inherent-vowel measure"}]

# 3. repeats of the two leading routes (same settings, new sample) -- how much does one sample decide?
EXTRA_BATCHES["route_repeats"] = [
    {"lang": "kn-IN", "rep": 1, "note": "repeat"}, {"lang": "kn-IN", "rep": 2, "note": "repeat"},
    {"lang": "hi-IN", "rep": 1, "note": "repeat"},
    {"sloka": "tvameva-mata", "lang": "hi-IN", "rep": 1, "note": "repeat"},
    {"sloka": "tvameva-mata", "lang": "kn-IN", "rep": 1, "note": "repeat"}]

# 4. does the Kannada route carry over to other voices / to v4-flash personas, and is it the script or the code?
EXTRA_BATCHES["route_voices"] = [
    {"speaker": "ishita", "lang": "kn-IN", "note": "v3 voice on the Kannada route"},
    {"speaker": "mani", "lang": "kn-IN", "note": "v3 voice on the Kannada route"},
    {"lang": "kn-IN", "script": "deva", "note": "Devanagari text under kn-IN: is it the code or the script?"},
    {"model": V4, "speaker": "shubh_hi_devotional", "lang": "kn-IN", "note": "hi persona on the Kannada route"},
    {"model": V4, "speaker": "ishita_hi_devotional", "lang": "kn-IN", "note": "hi persona on the Kannada route"},
    {"model": V4, "speaker": "suchitra_kn_narration", "lang": "kn-IN", "note": "native kn persona"},
    {"model": V4, "speaker": "tarun_te_narration", "lang": "te-IN", "note": "native te persona"}]

# 5. controls, on the route chosen from the measurements so far (v3 shubh, kn-IN, Kannada script)
_KN = {"lang": "kn-IN"}
EXTRA_BATCHES["controls_kn"] = (
    [dict(_KN, pace=p, note="pace") for p in (0.6, 0.7, 1.0)]
    + [dict(_KN, temperature=t, note="temperature") for t in (0.1, 1.0)]
    + [dict(_KN, pitch=p, note="pitch (one global shift)") for p in (-0.3, 0.3)]
    + [dict(_KN, layout=lay, note="punctuation / line breaks") for lay in ("nopunct", "pada_comma", "pada_danda", "pada_newline")]
    + [dict(_KN, layout="per_pada", note="one request per pada, joined locally")])

# 6. the clear-base configuration picked from the controls, on all three slokas
BASE = {"lang": "kn-IN", "pace": 0.6, "layout": "pada_newline"}
EXTRA_BATCHES["final_base"] = [dict(BASE, sloka=s, note="clear base: v3 shubh, kn-IN, pace 0.6, one pada per line") for s in C.SLOKA_IDS]

# 7. the slowest / steadiest personas pushed the same way (slow, one pada per line), to find the most tune-like
EXTRA_BATCHES["tune_trials"] = [
    dict(BASE, model=V4, speaker=v, note="tune-likeness trial: devotional persona, kn-IN, pace 0.6, one pada per line")
    for v in ("shubh_hi_devotional", "girish_hi_devotional", "ishita_hi_devotional")]

# 8. pitch at its documented extremes (the +-0.3 results were inside the run-to-run spread of the median F0)
EXTRA_BATCHES["pitch_extremes"] = [dict(_KN, pitch=p, note="pitch at the documented extreme") for p in (-0.5, 0.5)]


def all_batches() -> dict:
    B = batches()
    B.update(EXTRA_BATCHES)
    return B


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", action="append", default=[])
    ap.add_argument("--spec", action="append", default=[], help="one JSON spec (see spec_defaults)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    C.ensure_dirs()
    B = all_batches()
    if a.list:
        for k, v in B.items():
            print(k, len(v))
        print("requests used:", C.requests_used(), "/", C.MAX_REQUESTS)
        return
    slokas = C.load_slokas()
    man = C.load_manifest()
    import_probes(man)
    todo = []
    for name in a.batch:
        todo += [(name, spec_defaults(s)) for s in B[name]]
    todo += [("adhoc", spec_defaults(json.loads(s))) for s in a.spec]
    new_total = 0
    print(f"requests used so far: {C.requests_used()} / {C.MAX_REQUESTS}")
    for name, s in todo:
        r = build_clip(s, slokas, dry=True)
        new_total += r["new"]
    print(f"new requests needed: {new_total}")
    if a.dry_run:
        C.dump(man, C.MANIFEST)
        return
    if C.requests_used() + new_total > C.MAX_REQUESTS:
        raise SystemExit("[budget] this would exceed the request limit; nothing sent")
    try:
        for name, s in todo:
            entry = build_clip(s, slokas, dry=False)
            if entry:
                entry["batch"] = name
                man["clips"][entry["clipId"]] = entry
                C.dump(man, C.MANIFEST)
    finally:
        C.dump(man, C.MANIFEST)
        print(f"requests used: {C.requests_used()} / {C.MAX_REQUESTS}; clips in manifest: {len(man['clips'])}")


if __name__ == "__main__":
    main()
