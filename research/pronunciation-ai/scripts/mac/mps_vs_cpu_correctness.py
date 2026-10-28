"""
Correctness gate for the Mac benchmark: same weights, same batch, eval mode (no dropout /
SpecAugment randomness) -> compare CPU fp32 vs MPS fp32 (and fp16/bf16 autocast) on:
  * encoder log-prob max-abs difference,
  * CTC loss value,
  * global gradient L2 norm and cosine similarity of the flattened gradient vector.
Also checks that MPS inference greedy-decode on real clips equals the CPU decode.
A fast-but-wrong MPS op would make the throughput numbers meaningless, so this must pass first.
"""
from __future__ import annotations

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.dirname(HERE)


def main() -> None:
    ml = os.path.abspath(os.path.expanduser(sys.argv[1]))
    import numpy as np
    import soundfile as sf
    import torch
    import torch.nn.functional as F

    sys.path.insert(0, HERE)
    sys.path.insert(0, SCRIPTS)
    import ctc_only_generic as G
    from common_text import char_error_rate

    model, info = G.load_ctc_only(os.path.join(ml, "models/susrota/sushrota_sanskrit_asr_v13b.nemo"))
    man = json.load(open(os.path.join(ml, "clips/held_out_manifest.json"), encoding="utf-8"))
    sub = model.tokenizer.tokenizers_dict["sa"]
    cols_list = G.sa_columns(info)

    # 4 real clips, cropped/padded to 8 s, with their REAL tokenised transcripts as targets
    sel = [c for c in man if 4.0 <= c["duration_s"] <= 14][:4]
    n = 8 * 16000
    wavs, tgts = [], []
    for c in sel:
        w = sf.read(os.path.join(ml, c["wav_path"]), dtype="float32")[0][:n]
        wavs.append(np.pad(w, (0, n - len(w))))
        tgts.append([t + 1 for t in sub.text_to_ids(c["text"])])
    wav = torch.from_numpy(np.stack(wavs))
    wav_len = torch.tensor([min(n, int(c["duration_s"] * 16000)) for c in sel])
    tl = torch.tensor([len(t) for t in tgts])
    tg = torch.zeros(len(sel), int(tl.max()), dtype=torch.long)
    for i, t in enumerate(tgts):
        tg[i, : len(t)] = torch.tensor(t)

    def run(device: str, dtype):
        m, _ = G.load_ctc_only(os.path.join(ml, "models/susrota/sushrota_sanskrit_asr_v13b.nemo"))
        m.to(device).eval()
        cols = torch.tensor(cols_list, device=device)
        feats, flen = m.preprocessor(input_signal=wav.to(device), length=wav_len.to(device))
        with torch.autocast(device_type=device, dtype=dtype, enabled=dtype != torch.float32):
            enc, el = m.encoder(audio_signal=feats, length=flen)
            logits = m.decoder.decoder_layers(enc)
        logp = F.log_softmax(logits.transpose(1, 2).float().index_select(-1, cols), -1)
        loss = torch.nn.CTCLoss(blank=0, reduction="none", zero_infinity=True)(
            logp.transpose(0, 1), tg.to(device), el, tl.to(device)).sum()
        loss.backward()
        g = torch.cat([p.grad.flatten().float().cpu() for p in m.parameters() if p.grad is not None])
        return logp.detach().float().cpu(), float(loss), g, el.cpu()

    ref_lp, ref_loss, ref_g, ref_el = run("cpu", torch.float32)
    out = {"cpu_fp32": {"loss": ref_loss, "grad_l2": float(ref_g.norm())}}
    for name, dt in (("mps_fp32", torch.float32), ("mps_bf16", torch.bfloat16), ("mps_fp16", torch.float16)):
        lp, loss, g, el = run("mps", dt)
        t = min(lp.shape[1], ref_lp.shape[1])
        out[name] = {"loss": loss, "loss_rel_diff": abs(loss - ref_loss) / abs(ref_loss),
                     "logp_max_abs_diff": float((lp[:, :t] - ref_lp[:, :t]).abs().max()),
                     "grad_l2": float(g.norm()), "grad_rel_l2_diff": float((g - ref_g).norm() / ref_g.norm()),
                     "grad_cosine": float(F.cosine_similarity(g.double(), ref_g.double(), dim=0)),
                     "enc_len_equal": bool((el == ref_el).all())}
        print(name, json.dumps(out[name]))

    # MPS inference decode equals CPU decode on all 16 real clips?
    from load_susrota_ctc import read_wav_16k_mono
    cpu_m, _ = G.load_ctc_only(os.path.join(ml, "models/susrota/sushrota_sanskrit_asr_v13b.nemo"))
    mps_m = cpu_m.to("mps").eval()
    cpu_m2, _ = G.load_ctc_only(os.path.join(ml, "models/susrota/sushrota_sanskrit_asr_v13b.nemo"))
    same, cers = 0, []
    for c in man:
        a = read_wav_16k_mono(os.path.join(ml, c["wav_path"]))
        sig = torch.tensor(a).unsqueeze(0); sl = torch.tensor([len(a)])
        with torch.no_grad():
            lp_c = cpu_m2.forward(input_signal=sig, input_signal_length=sl)[0][0].numpy()
            lp_m = mps_m.forward(input_signal=sig.to("mps"), input_signal_length=sl.to("mps"))[0][0].cpu().numpy()
        h_c, h_m = G.greedy_decode(cpu_m2, info, lp_c), G.greedy_decode(mps_m, info, lp_m)
        same += h_c == h_m
        cers.append(char_error_rate(c["text"], h_m))
    out["mps_inference_decode_identical_to_cpu"] = f"{same}/{len(man)}"
    out["mps_inference_mean_cer_16_clips"] = sum(cers) / len(cers)
    print("MPS inference decode identical to CPU:", out["mps_inference_decode_identical_to_cpu"],
          " MPS mean CER:", out["mps_inference_mean_cer_16_clips"])
    json.dump(out, open(os.path.join(ml, "results/mps_vs_cpu_correctness.json"), "w"), indent=2)


if __name__ == "__main__":
    main()
