"""
tl_sarvam.py -- base SPEECH clips for the tune layer, from Sarvam text-to-speech, cached by request hash.

The tune layer needs a clear spoken clip per sloka. The owner already heard one
(ml/msv/tts-probe/probe_hi-IN_shubh_language_code.wav: hi-IN, shubh, bulbul:v3, pace 0.85). This script
requests the other slokas with the same settings (or any settings given on the command line) and
stores them under ml/tune/layer/base.

Safety
  * The API key is read from the repo's .env.local at run time, kept in memory only, never printed,
    never written to any file, never placed on a command line.
  * A request body holds ONLY the sloka text and synthesis settings.
  * Hard budget: at most BUDGET network requests in total for this stage, counted in a ledger file
    (ml/tune/layer/sarvam-cache/ledger.json). A cached body (same SHA-256) costs nothing.

Usage (after `source ~/SlokaSteps/ml/env.sh`):
  python -I tl_sarvam.py --sloka guru-brahma                       # same settings as the probe
  python -I tl_sarvam.py --sloka tvameva-mata --pace 0.6 --tag pace060
  python -I tl_sarvam.py --ledger                                   # show the budget use
  python -I tl_sarvam.py --adopt-probe                              # copy the owner-heard probe into base/

Outputs
  ml/tune/layer/sarvam-cache/<sha16>.json   request body (no key) + response metadata
  ml/tune/layer/sarvam-cache/<sha16>.wav    decoded audio exactly as returned
  ml/tune/layer/base/<sloka>__<tag>.wav     the same audio under a readable name (+ .json sidecar)
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import shutil
import sys
import time
import urllib.error
import urllib.request

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tl_common as C  # noqa: E402

ENDPOINT = "https://api.sarvam.ai/text-to-speech"
BUDGET = 25
LEDGER = os.path.join(C.CACHE_DIR, "ledger.json")
PROBE_REQ = os.path.join(C.ML_ROOT, "msv", "tts-probe", "req_language_code.json")


def _read_key() -> str:
    """SARVAM_API_KEY from .env.local. Never printed or stored."""
    with open(C.ENV_LOCAL, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("SARVAM_API_KEY="):
                v = line.split("=", 1)[1].strip().strip('"').strip("'")
                if v:
                    return v
    raise SystemExit("[blocked] SARVAM_API_KEY not found in .env.local")


def canonical_body(text: str, language_code: str, speaker: str, pace: float, model: str, sample_rate: int,
                   extra: dict | None = None) -> dict:
    body = {"text": text, "language_code": language_code, "speaker": speaker, "pace": pace,
            "speech_sample_rate": sample_rate, "model": model, "output_audio_codec": "wav"}
    if extra:
        body.update(extra)
    return body


def body_hash(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def load_ledger() -> dict:
    if os.path.exists(LEDGER):
        return C.load_json(LEDGER)
    return {"budget": BUDGET, "networkRequests": 0, "entries": []}


def synthesise(body: dict, note: str = "") -> tuple[str, dict]:
    """Return (path of cached wav, cache record). Spends one request only on a cache miss."""
    C.ensure_dirs()
    h = body_hash(body)
    wav_path = os.path.join(C.CACHE_DIR, h[:16] + ".wav")
    rec_path = os.path.join(C.CACHE_DIR, h[:16] + ".json")
    if os.path.exists(wav_path) and os.path.exists(rec_path):
        return wav_path, C.load_json(rec_path)
    ledger = load_ledger()
    if ledger["networkRequests"] >= BUDGET:
        raise SystemExit(f"[blocked] Sarvam budget of {BUDGET} requests is used up")
    # count the attempt BEFORE the call so a crash cannot hide a spent request
    ledger["networkRequests"] += 1
    entry = {"n": ledger["networkRequests"], "sha256": h, "note": note, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
             "status": "started"}
    ledger["entries"].append(entry)
    C.dump_json(ledger, LEDGER)

    req = urllib.request.Request(
        ENDPOINT, data=json.dumps(body, ensure_ascii=False).encode("utf-8"), method="POST",
        headers={"api-subscription-key": _read_key(), "Content-Type": "application/json", "User-Agent": "tts-client/1.0"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            status = resp.status
    except urllib.error.HTTPError as e:  # the error body may explain a 400; it never contains the key
        detail = e.read().decode("utf-8", "replace")[:600]
        entry.update(status=f"http-{e.code}", detail=detail)
        C.dump_json(ledger, LEDGER)
        raise SystemExit(f"[sarvam] HTTP {e.code}: {detail}")
    except Exception as e:  # noqa: BLE001
        entry.update(status="error", detail=type(e).__name__)
        C.dump_json(ledger, LEDGER)
        raise SystemExit(f"[sarvam] request failed: {type(e).__name__}")
    audio = base64.b64decode("".join(payload["audios"]))
    with open(wav_path, "wb") as f:
        f.write(audio)
    rec = {"requestBody": body, "sha256": h, "httpStatus": status, "requestId": payload.get("request_id"),
           "seconds": round(time.time() - t0, 2), "bytes": len(audio), "wavSha256": C.sha256_file(wav_path),
           "at": entry["at"], "note": note}
    C.dump_json(rec, rec_path)
    entry.update(status="ok", bytes=len(audio))
    C.dump_json(ledger, LEDGER)
    return wav_path, rec


def publish(wav_path: str, rec: dict, sloka_id: str, tag: str) -> str:
    out = os.path.join(C.BASE_DIR, f"{sloka_id}__{tag}.wav")
    shutil.copyfile(wav_path, out)
    C.dump_json({"sloka": sloka_id, "tag": tag, "source": "sarvam text-to-speech (synthetic voice, no human recording)",
                 "cache": os.path.basename(wav_path), **rec}, out[:-4] + ".json")
    return out


def adopt_probe() -> str:
    """Copy the clip the owner heard into base/ under the common naming (no request spent)."""
    C.ensure_dirs()
    body = C.load_json(PROBE_REQ)
    out = os.path.join(C.BASE_DIR, "shuklambaradharam__hi-IN_shubh_v3_pace085.wav")
    shutil.copyfile(C.PROBE_WAV, out)
    C.dump_json({"sloka": "shuklambaradharam", "tag": "hi-IN_shubh_v3_pace085",
                 "source": "the probe clip the owner listened to (copied unchanged; made by an earlier stage)",
                 "copiedFrom": C.PROBE_WAV, "requestBody": body, "sha256": body_hash(body),
                 "wavSha256": C.sha256_file(out)}, out[:-4] + ".json")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sloka", choices=C.TEST_SLOKAS)
    ap.add_argument("--text", help="explicit Devanagari text instead of the sloka's app lines")
    ap.add_argument("--language-code", default="hi-IN")
    ap.add_argument("--speaker", default="shubh")
    ap.add_argument("--model", default="bulbul:v3")
    ap.add_argument("--pace", type=float, default=0.85)
    ap.add_argument("--sample-rate", type=int, default=24000)
    ap.add_argument("--temperature", type=float)
    ap.add_argument("--tag", help="name suffix of the published base file")
    ap.add_argument("--ledger", action="store_true")
    ap.add_argument("--adopt-probe", action="store_true")
    a = ap.parse_args()
    if a.ledger:
        led = load_ledger()
        print(json.dumps({"budget": led["budget"], "networkRequests": led["networkRequests"],
                          "entries": [{k: e.get(k) for k in ("n", "note", "status", "at")} for e in led["entries"]]},
                         ensure_ascii=False, indent=1))
        return
    if a.adopt_probe:
        print(adopt_probe())
        return
    if not a.sloka:
        raise SystemExit("--sloka is required")
    text = a.text or C.load_sloka(a.sloka)["text"]
    extra = {"temperature": a.temperature} if a.temperature is not None else None
    body = canonical_body(text, a.language_code, a.speaker, a.pace, a.model, a.sample_rate, extra)
    tag = a.tag or f"{a.language_code}_{a.speaker}_{a.model.replace('bulbul:', '')}_pace{int(round(a.pace * 100)):03d}"
    wav, rec = synthesise(body, note=f"{a.sloka} {tag}")
    out = publish(wav, rec, a.sloka, tag)
    import soundfile as sf

    info = sf.info(out)
    print(json.dumps({"base": out, "sha16": rec["sha256"][:16], "sampleRate": info.samplerate, "channels": info.channels,
                      "seconds": round(info.duration, 3), "budgetUsed": load_ledger()["networkRequests"]}, indent=1))


if __name__ == "__main__":
    main()
