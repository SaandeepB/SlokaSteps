"""
Generic "CTC-only reconstruction" loader for IndicConformer-style hybrid .nemo
checkpoints, for use with STOCK upstream NeMo (3.0.0). Written from scratch by the
SlokaSteps research-analyst, 2026-10-24. It generalises scripts/load_susrota_ctc.py
(same author, same repo) so ONE code path can load either:
  * the Su-srota fine-tune (prathoshap/sushrota-sanskrit-asr), or
  * the AI4Bharat base model (ai4bharat/indicconformer_stt_sa_hybrid_ctc_rnnt_large),
    once the owner has accepted the HF gate.

No code is taken from the licence-less github.com/prathoshap/sushrota-sanskrit-asr.
The AI4Bharat NeMo fork (github.com/AI4Bharat/NeMo, branch nemo-v2, Apache-2.0) was READ
for how its multilingual CTC head behaves; nothing was copied from it.

What it does (and checks, failing loudly instead of guessing):
  1. Safe-extract the .nemo tar (tarfile filter="data").
  2. Read model_config.yaml. Detect the tokenizer layout:
       - type in {"multilingual","agg"} with a `langs:` map  -> aggregate tokenizer
         (relabel to "agg", the structure is identical -- verified for Su-srota in 09-*.md)
       - a monolingual tokenizer with `dir`                   -> used as is
  3. Find the CTC head config + weights. Hybrid layout: cfg["aux_ctc"]["decoder"] and
     state-dict keys "ctc_decoder.*" (remapped to "decoder.*"). Pure-CTC layout:
     cfg["decoder"] and "decoder.*". Strips fork-only kwargs (multisoftmax, language_masks).
  4. Build nemo_asr.models.EncDecCTCModelBPE, load_state_dict(strict=True) -- zero
     missing / zero unexpected keys is REQUIRED (raises otherwise).
  5. Derive the Sanskrit column slice FROM THE LOADED MODEL (token_id_offset["sa"], the
     sub-tokenizer's vocab_size, blank = last column) instead of trusting hard-coded
     constants, and report whether they equal the Su-srota card's 4096 / 256 / 5632.

Run as a script for a self-test: prints the layout summary and (optionally) a decode.
"""
from __future__ import annotations

import os
import sys
import tarfile

import numpy as np
import torch
import yaml
from omegaconf import OmegaConf

TARGET_SR = 16_000
LANG = "sa"


def safe_extract(nemo_path: str) -> str:
    stem = os.path.splitext(os.path.basename(nemo_path))[0]
    out = os.path.join(os.path.dirname(os.path.abspath(nemo_path)), f"_{stem}_extracted")
    if not (os.path.isdir(out) and os.listdir(out)):
        os.makedirs(out, exist_ok=True)
        with tarfile.open(nemo_path) as tf:
            tf.extractall(out, filter="data")
    return out


def inspect_checkpoint(extract_dir: str) -> dict:
    """Cheap structural summary (no NeMo import needed)."""
    cfg = yaml.safe_load(open(os.path.join(extract_dir, "model_config.yaml"), encoding="utf-8"))
    sd = torch.load(os.path.join(extract_dir, "model_weights.ckpt"), map_location="cpu", weights_only=True)
    groups: dict[str, int] = {}
    for k, v in sd.items():
        groups[k.split(".")[0]] = groups.get(k.split(".")[0], 0) + v.numel()
    tok = cfg.get("tokenizer", {})
    enc = cfg.get("encoder", {})
    return {
        "target": cfg.get("target"),
        "tokenizer_type": tok.get("type"),
        "tokenizer_langs": sorted(tok.get("langs", {}).keys()) if "langs" in tok else None,
        "encoder": {k: enc.get(k) for k in ("d_model", "n_layers", "n_heads", "feat_in", "subsampling", "subsampling_factor", "self_attention_model", "conv_kernel_size", "ff_expansion_factor")},
        "preprocessor": {k: cfg["preprocessor"].get(k) for k in ("window_size", "window_stride", "features", "n_fft", "normalize", "dither", "sample_rate")},
        "has_aux_ctc": "aux_ctc" in cfg,
        "decoder_cfg_keys": sorted(cfg.get("aux_ctc", {}).get("decoder", {}).keys()) if "aux_ctc" in cfg else sorted(cfg.get("decoder", {}).keys()),
        "state_dict_groups_params": groups,
        "state_dict_total_params": sum(groups.values()),
    }


def load_ctc_only(nemo_path: str):
    """Return (model, info). Raises on any structural surprise."""
    import nemo.collections.asr as nemo_asr
    from nemo.utils import app_state as app_state_mod

    extract_dir = safe_extract(nemo_path)
    cfg = yaml.safe_load(open(os.path.join(extract_dir, "model_config.yaml"), encoding="utf-8"))
    sd = torch.load(os.path.join(extract_dir, "model_weights.ckpt"), map_location="cpu", weights_only=True)

    tok = dict(cfg["tokenizer"])
    if "langs" in tok:
        tok["type"] = "agg"
        tok_kind = "aggregate"
    elif "dir" in tok:
        tok_kind = "monolingual"
    else:
        raise RuntimeError(f"unrecognised tokenizer layout: keys={sorted(tok)}")

    if any(k.startswith("ctc_decoder.") for k in sd):
        dec_cfg = dict(cfg["aux_ctc"]["decoder"])
        head_prefix, layout = "ctc_decoder.", "hybrid"
    elif any(k.startswith("decoder.decoder_layers") for k in sd) and "ConvASRDecoder" in str(cfg["decoder"].get("_target_")):
        dec_cfg = dict(cfg["decoder"])
        head_prefix, layout = "decoder.", "pure_ctc"
    else:
        raise RuntimeError("could not find a CTC head in the state dict (no ctc_decoder.* / decoder.decoder_layers.*)")
    stripped = [k for k in ("multisoftmax", "language_masks") if dec_cfg.pop(k, None) is not None]

    conf = OmegaConf.create({
        "sample_rate": TARGET_SR,
        "preprocessor": cfg["preprocessor"],
        "encoder": cfg["encoder"],
        "decoder": dec_cfg,
        "tokenizer": tok,
        "spec_augment": cfg.get("spec_augment"),
        "log_prediction": False,
    })
    app_state_mod.AppState().nemo_file_folder = extract_dir
    cwd = os.getcwd()
    os.chdir(extract_dir)
    try:
        model = nemo_asr.models.EncDecCTCModelBPE(cfg=conf)
    finally:
        os.chdir(cwd)

    new_sd = {}
    for k, v in sd.items():
        if k.startswith("encoder.") or k.startswith("preprocessor."):
            new_sd[k] = v
        elif k.startswith(head_prefix) and (layout == "hybrid" or k.startswith("decoder.decoder_layers")):
            new_sd["decoder." + k[len(head_prefix):]] = v
    missing, unexpected = model.load_state_dict(new_sd, strict=True)
    assert not missing and not unexpected, (missing, unexpected)
    model.eval()

    info = {"layout": layout, "tokenizer_kind": tok_kind, "stripped_fork_only_kwargs": stripped,
            "n_params": sum(p.numel() for p in model.parameters())}
    n_out = model.decoder.num_classes_with_blank
    info["ctc_outputs_incl_blank"] = n_out
    if tok_kind == "aggregate":
        sub = model.tokenizer.tokenizers_dict[LANG]
        off = model.tokenizer.token_id_offset[LANG]
        info.update(sa_offset=int(off), sa_width=int(sub.vocab_size), blank_id=int(n_out - 1),
                    matches_card_constants=(off == 4096 and sub.vocab_size == 256 and n_out - 1 == 5632))
    else:
        info.update(sa_offset=0, sa_width=int(n_out - 1), blank_id=int(n_out - 1), matches_card_constants=False)
    return model, info


def sa_columns(info: dict) -> list[int]:
    """Output columns for [blank] + Sanskrit sub-vocab; local index 0 = blank."""
    return [info["blank_id"]] + list(range(info["sa_offset"], info["sa_offset"] + info["sa_width"]))


def greedy_decode(model, info: dict, logprobs_full: np.ndarray, blank_penalty: float = 0.0) -> str:
    """Same recipe as load_susrota_ctc.greedy_decode_sanskrit_slice but using the
    slice derived from the loaded model; works for aggregate or monolingual tokenizers."""
    sliced = logprobs_full[:, sa_columns(info)].copy()
    if blank_penalty:
        sliced[:, 0] -= blank_penalty
    mx = sliced.max(axis=1, keepdims=True)
    sliced = sliced - (mx + np.log(np.exp(sliced - mx).sum(axis=1, keepdims=True)))
    ids = sliced.argmax(axis=1)
    tk = model.tokenizer.tokenizers_dict[LANG] if info["tokenizer_kind"] == "aggregate" else model.tokenizer.tokenizer
    out, prev = [], -1
    for raw in ids:
        i = int(raw)
        if i != prev and i != 0:
            out.append(tk.ids_to_tokens([i - 1])[0])
        prev = i
    return "".join(out).replace("▁", " ").strip()


def patch_susrota_module_to_model(model, info: dict) -> None:
    """Make scripts/load_susrota_ctc.py (used unchanged by run_p4_p5_tests /
    verify_against_text) decode with THIS model's derived slice and the generic
    decoder, by overriding its module-level constants/function at run time (no file edited)."""
    import load_susrota_ctc as L

    L.SANSKRIT_OFFSET, L.SANSKRIT_WIDTH, L.BLANK_ID = info["sa_offset"], info["sa_width"], info["blank_id"]
    L.greedy_decode_sanskrit_slice = lambda m, lp, blank_penalty=0.0: greedy_decode(m, info, lp, blank_penalty)


if __name__ == "__main__":
    p = os.path.abspath(sys.argv[1])
    ex = safe_extract(p)
    import json
    print(json.dumps(inspect_checkpoint(ex), ensure_ascii=False, indent=2))
    m, inf = load_ctc_only(p)
    print(json.dumps(inf, indent=2))
