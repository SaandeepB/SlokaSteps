# 26 - How a sloka is recited: guide from the M.S. Subbulakshmi study

Date: 2026-12-23. Stage: SYNTHESIS of reports 15-21. **This is prototype research, not an authority.** It rests on one reciter and one composed tune, a forced alignment with no hand-checked timing, and two adversarial reviews (reports 20 and 21). No qualified Sanskrit teacher has reviewed it. It is not "the correct pronunciation", and nothing here is a pronunciation score for a child.

The source recording is a commercial release. It was used only for private local measurement under `~/SlokaSteps/ml/msv/`. Nothing audio-derived is in the repo; this guide holds aggregates only. The tune measured from it (`specs/measured-msv-anushtubh.json`) stays private, and `tl_spec.py` refuses to load it.

## How to read this guide

Each rule carries one of three labels:
- **Rule (classical)**: grammar or prosody texts prescribe it, and the recording agrees. This is safe to teach and to require of generated audio.
- **This recording**: measured and confirmed by both reviews, but true only of this reciter's chant style. It is a reference, not a requirement.
- **Teacher's choice**: traditions differ or the grammar leaves it optional. The owner or a teacher decides.

Sources marked S1-S19 are listed with URLs and quotes in report 21 §1. Claim ids (R-, P-, V-, C-) are in `~/SlokaSteps/ml/msv/notes/all_claims.md`, with both reviewers' verdicts merged at the end of this report.

## 1. Rhythm and length

| # | Guide | Label | Evidence |
|---|---|---|---|
| 1.1 | **A long vowel lasts about twice a short one** (ā/a, ī/i, ū/u). | Rule (classical) | S3, S15. Measured 2.0-2.2x for all three pairs and reproduced independently (V-05). |
| 1.2 | **e, o, ai and au are always long.** There is no short e or o in Sanskrit. | Rule (classical) | S15. Measured at the same length as ā, about 200 ms (V-06). |
| 1.3 | **A heavy (guru) syllable takes about twice a light (laghu) one.** | Rule (classical) | S1, S2. Measured 1.8-2.1x, depending on the method (R-07, corrected). Do not quote "1.81, not 2". |
| 1.4 | **A short vowel before a consonant cluster stays short.** The syllable is heavy because the cluster takes the extra time, so do not stretch the vowel: "sar-ve" not "saar-ve". | Rule (classical) | S2 (Pāṇini 1.4.11). The vowel measured 1.1x a plain short vowel; the syllable measured about 1.9x (R-09, R-08). |
| 1.5 | **Measure weight on spoken syllables, not on written aksharas.** A cluster is written in the next akshara, but its first consonant belongs to the previous syllable. | Rule (classical) | R-10. Akshara-based measurement understates the contrast (1.4x vs 1.8x). |
| 1.6 | **A doubled consonant (tt, nn, cc) lasts about twice a single one.** | Rule (classical) | tt measured 1.97x (C-07). The nn figure is unreliable. |
| 1.7 | Odd and even pādas are timed alike, at the same pace per mātrā. | This recording | R-12 (within 3%). |
| 1.8 | The last syllable of a line is held and rings out (about 0.4 s median). | This recording (chant) | R-13. Includes ring-out over the drone, and the pāda-final syllable is metrically free (S1). Not a requirement. |

## 2. Phrasing and pauses

| # | Guide | Label | Evidence |
|---|---|---|---|
| 2.1 | **Run the words of a line together; do not pause between words.** This is saṃhitā-style recitation. | Rule (classical style) | S12. No pause of 200 ms or more at any of 1,213 word and pāda boundaries inside a line (C-11, R-15). |
| 2.2 | **Breathe at the end of each half-verse (two pādas); the pause was about 0.45 s.** | This recording | R-14 (reproduced: 0.45-0.47 s). The length is a teaching choice; learners may need longer. |
| 2.3 | Whether to pause after every pāda or only after the half-verse. | Teacher's choice | S13. The recording pauses only at the half-verse (R-15). In the app, many lines are already a half-verse, and the 8- and 11-syllable slokas have one-pāda lines. |
| 2.4 | Whether beginners learn word by word (pada-pāṭha) before joining words. | Teacher's choice | S12. |

## 3. Sounds

| # | Guide | Label | Evidence |
|---|---|---|---|
| 3.1 | **Keep the inherent "a" at the end of words.** Do not drop it as in Hindi: "namaste rāma", not "namaste rām". | Rule (classical) | S4. The metre counts that syllable. In the recording, a word-final "a" costs as much time as any short syllable (V-01). The measurement alone is partly circular (report 21), so the rule rests on the grammar. |
| 3.2 | **Sound the visarga (ḥ).** Inside a line, before k, p or s, it added about 70-100 ms of mostly unvoiced breath. | Rule (classical) | S5, S6. V-09 (corrected wording: the extra time is the visarga itself, not a longer vowel). |
| 3.3 | At a line end, sound the visarga as a bare "h" ("namaḥ") or with an echo vowel ("namaha"). | Teacher's choice | S5, S6, S18 disagree. The recording has a voiced tail but cannot tell an echo from a held vowel (V-08). |
| 3.4 | **The anusvāra (ṃ) is a nasal; do not drop it.** | Rule (classical) | S6, S8. The recording gives no usable measurement (V-13; neither reviewer's nasal detector passed validation). |
| 3.5 | Anusvāra as the nasal of the next consonant ("sañjaya") or one uniform "m". | Teacher's choice | S6, S8 (dialects differ). |
| 3.6 | **Keep aspirated consonants distinct** (kh, gh, th, dh, ph, bh vs k, g, t, d, p, b). | Rule (classical) | S10, S16. Breathier onsets after dh and bh were measured, but the effect is smaller than first claimed (C-01, corrected). |
| 3.7 | **Keep dental s distinct.** Keeping ś and ṣ apart is classical; many modern speakers merge them. | Rule (s); Teacher's choice (ś/ṣ) | S10, S11. The three were separable well above chance (balanced accuracy 0.73), with ṣ the weakest (C-04). |
| 3.8 | **An avagraha (ऽ) adds no sound and no time.** | Rule (classical) | S14. The o before it was not lengthened (V-19). |
| 3.9 | ṛ as ri, ru or ra; jña as gya or jña; doubling a consonant after r. | Teacher's choice | S7, S9. Not measurable here (V-15, C-09, C-08). |

## 4. Pace

- **This recording:** 3.8-4.0 aksharas per second excluding pauses (half-verse p10-p90 3.57-4.34), or about 4.2 if the held last syllable is left out (R-01, R-04).
  - The two definitions differ by about 0.2 per second, so any comparison must say which one it uses (report 20).
- **Better unit:** timing follows mātrās (morae), not aksharas (R-17), so pace in aksharas per second is not comparable across metres.
  - The app slokas range from 1.45 mātrās per akshara (Tvameva Mātā) to 1.72 (Sarve Bhavantu).
  - The recording's 6.22 mātrās per second corresponds to about 3.6-4.3 aksharas per second, depending on the sloka. Report both units.
- **Owner's choice (2026-12-23):** the Vāgdhenu `fastest` setting (`--sps-scale 0.72`, about 4.3-4.5 aksharas per second on the short slokas) is the default.
  - It is up to about 15% faster than this recording, and about 20% faster on Shivashtakam in mātrā terms.
  - The app's lesson path already supports a separate slow asset (`slowUrl`, purpose `slow-teaching`) for the Listen and Repeat steps.

## 5. Melody: specific to this chant, do not impose

The recording uses a three-note tune set by position in the pāda (P-04, P-06, P-07, P-10; every pitch claim tested survived independent pitch tracking). It belongs to one composed tune over a drone, not to the Sanskrit language. Classical stotra has no pitch accent; pitch accent is Vedic (S17).
- Do not copy it into generated audio.
- Do not add Vedic svaras.
- Do not use it as a check.

The Vāgdhenu voice brings its own melody.

## 6. What generated sloka audio should be checked for

These checks come from the classical rules above (1.1-1.6, 2.1, 3.1-3.8). None of them is a score. Tolerances are the owner's decision; the numbers in brackets are this recording's values, given as a reference only.

| Check | How (no listening) | Needs a person |
|---|---|---|
| Text read in full, no missing or extra syllables | Sanskrit ASR akshara error rate against the app text. The ASR floor matters: even clear Sarvam speech scores 18% on Shivashtakam. | Yes, for the final sign-off |
| Long vowel about 2x short (2.0-2.2) | Nucleus ratio from forced alignment on the clip | Spot check |
| Guru about 2x laghu (1.8-2.1), measured on spoken syllables | Per-syllable intervals, not per akshara | Spot check |
| No pauses inside a line; a pause at line ends (about 0.45 s) | Pause detection (`vg_measure.py` pauses) | No |
| Final a, visarga, anusvāra, aspirates, s/ś/ṣ present | ASR transcript diff as a hint only | **Yes.** No validated automatic detector |
| Pace | aksharas per second and mātrās per second, excluding pauses | No |

All generated audio stays `needs-review` until a person approves it.

## 7. What fell or shrank under review

- **Guru:laghu "1.81, not 2.0":** the ratio is 1.8-2.1 depending on the measure (R-07).
- **"363 of 376 breath groups are one half-verse":** it is 310 (R-16).
- **Line-duration template predictability:** 67-80%, not 82% (R-20).
- **Anusvāra "120 ms nasal part":** an aligner artefact; no valid detector exists (V-13).
- **Aspiration effect size:** smaller (AUC 0.35, not 0.14), and confined to about the first 50 ms (C-01).
- **Pitch steadiness "within 31 cents":** not reproduced with a whole-nucleus window (P-17).
- **Word-final "a" retention:** the measurement is circular, and the rule rests on the grammar (V-01).
- **Visarga "lengthens the vowel":** reworded. The extra time is the visarga (V-09).
- **The reliable/unreliable alignment flag:** no acoustic footprint in the audit (report 20 §1). Do not lean on it.
- **17 claims were dropped:** neither reviewer could check them. They are mostly "not measurable" statements, formant claims and ASR-only hints (table below).

## 8. Merged verdicts (both reviewers)

Merge rule:
- **keep:** at least one reviewer confirmed it, and neither weakened or refuted it.
- **keep (corrected):** either reviewer weakened it. Use the corrected wording in reports 20 and 21.
- **drop:** neither reviewer could check it.

No claim was refuted. Counts: 24 keep, 39 keep (corrected), 17 drop. Per-claim data: `~/SlokaSteps/ml/msv/verify/merged_verdicts.json`.

| id | audit (20) | scope (21) | merged |
|---|---|---|---|
| R-01 | confirmed | unverifiable | keep |
| R-02 | confirmed | unverifiable | keep |
| R-03 | confirmed | unverifiable | keep |
| R-04 | confirmed | unverifiable | keep |
| R-05 | confirmed | unverifiable | keep |
| R-06 | confirmed | unverifiable | keep |
| R-07 | weakened | confirmed | keep (corrected) |
| R-08 | weakened | confirmed | keep (corrected) |
| R-09 | confirmed | confirmed | keep |
| R-10 | confirmed | confirmed | keep |
| R-11 | weakened | weakened | keep (corrected) |
| R-12 | confirmed | confirmed | keep |
| R-13 | weakened | weakened | keep (corrected) |
| R-14 | confirmed | unverifiable | keep |
| R-15 | confirmed | weakened | keep (corrected) |
| R-16 | weakened | unverifiable | keep (corrected) |
| R-17 | weakened | weakened | keep (corrected) |
| R-18 | weakened | weakened | keep (corrected) |
| R-19 | weakened | weakened | keep (corrected) |
| R-20 | weakened | weakened | keep (corrected) |
| R-21 | unverifiable | unverifiable | drop |
| P-01 | confirmed | unverifiable | keep |
| P-02 | confirmed | unverifiable | keep |
| P-03 | unverifiable | unverifiable | drop |
| P-04 | confirmed | unverifiable | keep |
| P-05 | confirmed | unverifiable | keep |
| P-06 | confirmed | weakened | keep (corrected) |
| P-07 | confirmed | weakened | keep (corrected) |
| P-08 | confirmed | confirmed | keep |
| P-09 | confirmed | confirmed | keep |
| P-10 | confirmed | confirmed | keep |
| P-11 | weakened | confirmed | keep (corrected) |
| P-12 | confirmed | weakened | keep (corrected) |
| P-13 | confirmed | weakened | keep (corrected) |
| P-14 | confirmed | weakened | keep (corrected) |
| P-15 | unverifiable | confirmed | keep |
| P-16 | confirmed | weakened | keep (corrected) |
| P-17 | weakened | weakened | keep (corrected) |
| P-18 | unverifiable | unverifiable | drop |
| P-19 | unverifiable | unverifiable | drop |
| P-20 | confirmed | confirmed | keep |
| V-01 | confirmed | weakened | keep (corrected) |
| V-02 | confirmed | weakened | keep (corrected) |
| V-03 | unverifiable | weakened | keep (corrected) |
| V-04 | unverifiable | unverifiable | drop |
| V-05 | confirmed | confirmed | keep |
| V-06 | confirmed | confirmed | keep |
| V-07 | unverifiable | weakened | keep (corrected) |
| V-08 | unverifiable | weakened | keep (corrected) |
| V-09 | confirmed | weakened | keep (corrected) |
| V-10 | unverifiable | weakened | keep (corrected) |
| V-11 | unverifiable | unverifiable | drop |
| V-12 | unverifiable | unverifiable | drop |
| V-13 | weakened | weakened | keep (corrected) |
| V-14 | unverifiable | unverifiable | drop |
| V-15 | unverifiable | weakened | keep (corrected) |
| V-16 | unverifiable | unverifiable | drop |
| V-17 | unverifiable | weakened | keep (corrected) |
| V-18 | unverifiable | unverifiable | drop |
| V-19 | unverifiable | confirmed | keep |
| V-20 | unverifiable | unverifiable | drop |
| V-21 | unverifiable | weakened | keep (corrected) |
| C-01 | weakened | confirmed | keep (corrected) |
| C-02 | unverifiable | weakened | keep (corrected) |
| C-03 | unverifiable | unverifiable | drop |
| C-04 | confirmed | weakened | keep (corrected) |
| C-05 | unverifiable | weakened | keep (corrected) |
| C-06 | unverifiable | unverifiable | drop |
| C-07 | unverifiable | weakened | keep (corrected) |
| C-08 | unverifiable | weakened | keep (corrected) |
| C-09 | unverifiable | unverifiable | drop |
| C-10 | unverifiable | unverifiable | drop |
| C-11 | confirmed | confirmed | keep |
| C-12 | unverifiable | weakened | keep (corrected) |
| C-13 | unverifiable | weakened | keep (corrected) |
| C-14 | unverifiable | weakened | keep (corrected) |
| C-15 | unverifiable | weakened | keep (corrected) |
| C-16 | unverifiable | unverifiable | drop |
| C-17 | unverifiable | unverifiable | drop |
| C-18 | confirmed | confirmed | keep |
