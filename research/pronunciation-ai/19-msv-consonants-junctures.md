# 19 - MSV recording: consonants and word junctures

Date: 2026-12-23. Stage: CONSONANTS AND JUNCTURES (claim prefix C-) of the study "how is a sloka recited", on the privately held M.S. Subbulakshmi Vishnu Sahasranamam recording. PROTOTYPE research: one reciter, one tradition (Carnatic-trained singer, melodic stotra chant over a drone, not Vedic svara recitation). Nobody has listened to or checked any of this; I cannot hear audio. Nothing here is "the correct pronunciation of Sanskrit" and nothing is a score for the app.

## Verdict box

| | |
|---|---|
| **Set out to test** | Which consonant contrasts of the written text (aspirated/plain, three sibilants, retroflex/dental, geminates, conjuncts, h-clusters, v/y/b, word junctures) leave a measurable acoustic trace in this chant, and how long consonants last. |
| **What I did** | Measured 2.5 ms band-energy frames on the 48 kHz file at the aligned positions (6,143 aksharas from report 15), validating each measure on an easy contrast in this same recording before using it. Report every figure with n and a bootstrap interval; headline = alignment-"reliable" aksharas, "all tokens" as sensitivity. 15 scripts, reproducible with one command. |
| **Concluded** | **Measurable and distinct here:** voiced aspirates vs plain voiced stops (breathy/noisy first ~70 ms after voicing onset); three sibilants (dental s clearly different by 5.5-8 kHz energy, palatal vs retroflex moderately); geminate tt and nn about 2x (tt) to 2.9x (nn) the singleton interval; no silence at word junctures. **Not measurable here:** retroflex vs dental (no separation; instrument only partly validated), voicing-onset time (VOT), nasal-murmur timing, order of events in h+nasal, jna internal sequence, labiodental vs bilabial v. Every statistic is for this singer in this recording. |

Provenance labels: **[ran]** measured by a script named here; **[read]** from another report; **[inferred]** my reading.

## 0. Method and limits

- Audio: `msv_48k_mono.wav`. Frames: 512-sample Hann window, 2.5 ms hop; bands L 100-1000, M 1000-3500, H1 3500-5500, H2 5500-8000, T 100-8000 Hz (`cons_02_features.py`). Drone floor in pauses: L -28.1 dB, H1 -30.2, H2 -45.8 (median of 378 pauses); vowel nuclei are ~31 dB (L) above that, so voicing is detectable over the drone [ran].
- **Bandwidth limit [ran]:** long-term level falls from -60 dB (4 kHz) to -76 (5 kHz) to -90 (8 kHz) (Welch, 4096). Content above ~6-8 kHz is essentially absent (old source or MP3 coding; which one I cannot tell). Sibilant energy above 8 kHz and any fine burst detail are invisible.
- Timing: alignment resolution 20-40 ms (report 15). Consonant intervals are therefore **not** taken from the aligner; they are found acoustically around the aligned vowel onset (search window 200 ms back). The aligner's vowel onset sits about 40-50 ms after the release (median interval end -37 to -52 ms relative to it, [ran] sanity table in section 9).
- Tokens: single-consonant onsets unless stated, not group-initial. Counts in `cons_01_inventory.py` (e.g. 808 single voiceless unaspirated stops, 39 voiceless aspirated, 418 voiced, 303 voiced aspirated, 7 retroflex stops, 104 ण / 413 न, 168 श / 52 ष / 314 स singles).
- Confounders for the whole report: the tune and drone shape durations and levels; vowel context; MP3/old-source band limit; a mis-assigned reference line would corrupt a token.
- Validation rule applied: each measure must separate a known contrast in this recording first. Results of validation, including failures, are in each section.

## 1. Aspirated vs unaspirated stops (items 1)

**Voicing validation [ran: cons_04/05].** Closure voicing level (L-band at the closure minimum minus drone floor): voiceless k c t p median 13.7 dB (n=684) vs voiced g j d b 20.0 dB (n=331); AUC(voiceless > voiced)=0.09 [0.08,0.11], i.e. voiced above voiceless in 91% of random pairs. This measure works.
**VOT failed validation [ran].** My burst-to-voicing interval gave medians of 2.5 ms for voiceless and 7.5 ms for voiced (AUC 0.36, wrong direction, 2.5 ms quantisation). VOT is **not measurable** with this method; no VOT value is reported as a result.

**Voiceless aspirates (kh, th; n=34 reliable of 39).** Aspiration-noise balance (H1-minus-L after burst, relative to the vowel): median +3.1 vs -0.8 dB for plain voiceless (n=684); AUC 0.73 [0.63,0.83]. th vs t: 0.81 [0.66,0.94] (17 vs 294). kh vs k: 0.69 [0.53,0.83] (17 vs 167). Small n; ch, ph, Th are absent or n<=2.
**Voiced aspirates (gh dh bh; 249 reliable of 303) [ran: cons_06, vowel a only, following-vowel held constant, 87 aspirated vs 130 plain].** Breathy/noisy-onset cue in the 20-70 ms after voicing onset: HNR (Praat) median 6.3 vs 12.8 dB, AUC 0.14 [0.09,0.19]; H1-H2 -7.9 vs -17.6 dB, AUC 0.88 [0.84,0.92]. dh vs d: HNR AUC 0.16, H1-H2 0.92 (48 vs 38). bh vs b: 0.15 / 0.85 (38 vs 7). The effect decays: window delayed 40 ms gives HNR AUC 0.32, delayed 80 ms 0.51 (no difference) - consistent with a transient release feature, not a steady vowel property.
**Validation of the breathy cue:** the intended known contrast (the breathy fricative h vs plain sonorants, vowel a) **failed** (HNR AUC 0.51, n=45 vs 481); [inferred] my window for h is tied to the aligned vowel onset, not a voicing onset, so it may not capture the h. A second check passed: voiceless aspirates vs plain on the same cue (HNR AUC 0.13 [0.05,0.22], H1-H2 0.79, n=13 vs 235). So the cue is supported by one small independent contrast, not by two. Plausible alternative reading: a longer release burst leaks noise into the window for any series; the delay test makes a pure leak less likely but does not exclude it.
**Not separating:** aspirate vs plain by closure voicing (AUC 0.54-0.65, CIs mostly spanning 0.5) and by interval width (aspirated 67.5 ms vs voiced 60 ms, AUC 0.57).
**ASR-only hint [ran: cons_10]:** the Su-srota decode swaps an aspirate and its plain partner in 14 of 2,356 listed opportunities (0.6%; aspirate decoded as plain 9 of 511, 1.8%). The decode emits learned spelling, so this says nothing about sound.
Answer: the voiced-aspirate series is acoustically distinct from plain voiced stops in this recording by a breathy/noisy release (measured-strong for the voiced series, with one failed and one passed validation); the voiceless-aspirate series is distinct on a small n (measured-weak).

## 2. Sibilants श ष स (item 2)

Method [ran: cons_07/08]: find the voice-weak, HF-active run near the onset (L >=10 dB below window max, HF >= floor+6 dB), average its spectrum, features 2-8 kHz. Single-onset reliable: s n=241 (of 245 found), sh n=138, S n=39.
**Validation:** sibilant vs nasal/semivowel control onsets (n=1,177), 5.5-8 kHz energy share AUC 0.95 [0.94,0.97], slope AUC 0.94. The detector sees frication.
Medians (s / sh / S / control): duration 72.5 / 92.5 / 52.5 / 35 ms; centroid 3,941 / 3,897 / 3,429 / 3,070 Hz; 5-8 kHz share -7.1 / -11.6 / -15.5 / -24.0 dB; HF slope -2.6 / -11.8 / -12.6 / -21.0 dB.
Pairs (AUC, 95% CI): s vs sh slope 0.83 [0.79,0.87]; s vs S slope 0.84 [0.78,0.89]; sh vs S centroid 0.88 [0.83,0.93], duration 0.75.
**Three-way cross-validated classification** (logistic regression, 5-fold x 5 repeats, balanced accuracy, chance 0.33): spectral features only 0.73 (all tokens 0.74); with duration and level 0.78; restricted to following vowel a/aa (n=157/74/22) 0.83. sh vs S only: 0.81 (0.85 with a-vowels). s vs sh only: 0.86 (0.96 with a-vowels). Split-half medians are stable (e.g. s slope -2.9 / -2.1, sh -11.5 / -12.3).
**Generalisation check [ran]:** the classifier trained on single sibilants, applied to 305 sibilant-initial clusters (श्र, स्त, ष्ण ...), agrees with the written class in 72.5% (balanced 0.715; chance 0.33, majority 0.41). Confusions: S written but called sh 22 of 79.
**Answer:** the three are not merged. The dental स is the most different (much more 5.5-8 kHz energy); श vs ष is a moderate difference (ष shorter, lower centroid, weaker). Caveat: labels come from the reference text; the class contrast could partly reflect word and context differences. Band-limit means only the lower part of s frication is seen. Retroflex vs palatal articulation itself is not measured, only that two spectral populations exist.
**Aside - क्ष:** frication after the k release found in 70 of 72 tokens (median 52.5 ms); a classifier trained on single sibilants labels 68 of 70 as ष-like and 2 as श, 0 as स. [inferred] Compatible with a retroflex-type sibilant after k; not evidence of any traditional reading of क्ष (as "ksha" vs "kkha"); order k-then-frication is fixed by construction here.

## 3. Retroflex vs dental (item 3)

**Tracker validation [ran: cons_09]:** Burg formant tracker on vowel nuclei: F2 median i 2,565 / a 1,702 / u 1,404 Hz; AUC i>a 1.00, a>u 0.89 (n=146 / 400 / 64). F2 is usable; F0 here is ~330 Hz, so harmonics are 330 Hz apart and F3 is coarse [inferred].
**Burst-spectrum validation:** t vs p centroid AUC 0.90 [0.87,0.93] and k vs p 0.89, but **t vs k 0.51**: the burst centroid separates labial from the others, not dental from velar. So it is only partly validated for place.
**Test:** retroflex (ṣṭ, ṣṭh; n=13) vs dental (st, sth, nt; n=38) burst centroid 2,660 vs 2,317 Hz, AUC 0.66 [0.48,0.84]. ṣṭ vs st (7 vs 9) AUC 0.57 [0.29,0.87]. ण vs न, preceding and following vowel a, F3 after the nasal 2,841 vs 2,919 Hz (n=26 vs 142), AUC(न>ण)=0.58 [0.46,0.69]; before the nasal 0.55 [0.42,0.67]; F2 0.51-0.54.
**Result: not measurable / no separation detected.** Only 7 single retroflex stops exist. Absence of a difference here is not evidence that retroflexion is absent: the instrument cannot separate even dental from velar bursts, and F3 at a 330 Hz F0 is crude. ASR-only hint: retroflex/dental swaps in 6 of 2,075 listed opportunities (0.3%).

## 4. Geminates, conjuncts and repha (item 4)

Method [ran: cons_11]: consonantal interval = width at half-depth of the deepest 100-8000 Hz dip within 200 ms before the aligned vowel onset (dips <6 dB rejected). **Validation:** a +50 ms splice into the energy array was recovered as exactly +50.0 ms (n=300) - this checks the algorithm's response, not the front end, so it is a weak validation; and the stop vs approximant dip depth separates (AUC 0.87 [0.85,0.90], section 8).
| Class | n (measured) | median interval ms [95% CI] |
|---|---|---|
| single voiceless stop (reliable) | 692 | 77.5 [75.0, 80.0] |
| geminate त्त (all tokens*) | 27 | 152.5 [142.5, 162.5] |
| single nasal m n N (reliable) | 695 | 57.5 [57.5, 60.0] |
| geminate न्न (all tokens*) | 24 | 166.2 [147.5, 195.0] (7 reliable: 182.5) |
| repha + t र्त (all*) | 35 | 152.5 [142.5, 157.5] |
| repha + m र्म (all) | 44 | 132.5 [122.5, 141.2] |
| क्त / प्त / स्त (all) | 24 / 14 / 36 | 168.8 / 181.2 / 161.2 |

*all 29 त्त tokens and most र्त tokens fail the reliability rule on the start-disagreement test only (the Su-srota start is a systematic ~100 ms later for त्त); the interval measure does not use akshara start, so I use all tokens and flag it. Anchor sanity: interval end -37 ms (त्त) vs -47 ms (त) before the aligned vowel onset.
Geminate vs single AUC: tt 0.86 [0.84,0.89], nn 0.88 [0.85,0.91]. Ratio tt/t = 1.97, nn/n = 2.9. The aligner's own onset span independently gives 160 vs 80 ms (tt vs t) and 180 vs 60 ms (nn vs n) [ran]. Doubled consonants are lengthened about twofold, approximately what any two-consonant cluster gives (क्त 169, प्त 181): a geminate is about as long as a heterorganic two-stop cluster.
**Doubling after r [ran]:** if र्त were recited as r + tt the interval would be near r + geminate = 227.5 ms; if r + t, near 152.5 ms. Observed median 152.5, and only 3% of 35 tokens reach the 190 ms midpoint; र्म: observed 132.5 vs 132.5 (r+single) vs 241 (r+geminate), 0% at or above midpoint (44 tokens). **No sign of extra lengthening after r** in this recording. The r single interval is poorly defined (IQR 28-168 ms), so measured-weak. ASR note: the decode never lists doubling confusions in the top rows; not used.

## 5. The conjunct ज्ञ (item 5)

n=27 in the as-recited text, only 7 reliable (3 duration-reliable); 17 yielded a measurable interval [ran: cons_13].
- Interval 167.5 ms vs single ज 63.8 ms (AUC 0.99), the same as stop+nasal clusters (177.5; AUC 0.38 [0.22,0.57]) and C+y clusters (163.8). Depth 25.7 dB. So ज्ञ is a two-consonant-length event.
- Palatal-glide cue: F2 onset shift (early minus later vowel) validated on y vs v singles (54.6 vs -35.8 Hz, AUC 0.72 [0.65,0.79]); ज्ञ 57.4 Hz, similar to y and to C+y clusters (42.7) but not different from single ज (29.2; AUC 0.52).
- **Nasal-murmur detector failed validation:** L/M balance does not separate nasals from stop closures (median L-M 1.9 dB vs 4.0 for voiceless stops), so the nasal's timing inside the cluster is not measurable. The aligner's own character sequence for ज्ञ is written order by construction (not evidence).
**Answer:** the acoustic sequence (stop release, nasal, glide) cannot be resolved; whether this recitation is closer to "gya", "jna" or "dnya" is not measurable here. ASR decode emits ज्ञ itself in most tokens (asr-only, uninformative). A qualified listener or a spectrogram-reading phonetician is needed.

## 6. क्ष and h + nasal/semivowel (item 6)

- क्ष: see section 2 aside; frication follows the burst in 70 of 72. The k-before-s order is the written order and the only one I can see (fricative frames after the stop closure).
- ह्म (n=17; 16 reliable), ह्न 2, ह्य 3, ह्व 1. Order test: time of lowest harmonics-to-noise ratio minus time of the deepest dip. ह्म: median +18.8 ms [-62.5, 52.5], n=12, 67% after the dip. **Validation failed:** the control with known order bh gave +10.0 ms (79% after) but a plain m (no noise expected) gave +7.5 ms (72%), so the metric does not discriminate. **The order of events in h+nasal clusters is not measurable here.** Whether the speaker says "hm" or "mh" is open; ह्म is rare (n=17).

## 7. Word junctures (item 7)

Reused from report 16 [read]: 868 of 871 word boundaries inside a pada have no silence of 0.12 s or more, and padas a and b of a line are run together (340 of 350 pada ends without a >=0.12 s pause). I did not re-measure this. My additional, different measure [ran: cons_14]:
- Voice truly absent (level within 8 dB of the drone floor) for >=40 ms: 0.1% of 1,737 word-internal boundaries, 0% of 309 word-final boundaries inside padas, 0% of 94 pada-end boundaries (next onset not a voiceless stop/sibilant).
- Consonantal interval before the next vowel, word-final-inside-pada vs word-internal, within next-onset class: nasal AUC 0.46 [0.40,0.52], approximant 0.44, voiced stop 0.45, i.e. no longer at word starts; voiceless stop 0.69 [0.64,0.75] (median 121 vs 80 ms) and sibilant 0.73 [0.66,0.78] (155 vs 82 ms). Pada-end vs word-final-inside: 0.48-0.65 (n=22-46; CIs mostly include 0.5).
- [inferred] Words are run together; the wider intervals before word-initial voiceless stops and sibilants may reflect word-initial strengthening, or the cluster structure of the preceding word; I did not separate those. n of measured boundaries 3,134 (2,458 internal, 519 word-final, 157 pada-end) after the reliability and single-onset filters.
- **Sandhi realised as written:** not directly measurable. ASR-only: the decode matches the written aksharas exactly for 84.4% of word-final (n=1,555) vs 91.5% of non-final aksharas (n=4,588); the difference is dominated by the dropped visarga (report 15: 66 of 68 at word end). The decode emits learned spelling, so this does not show how sandhi sounds.

## 8. v, y, b (item 8)

[ran: cons_12; reliable single onsets] Release abruptness (T-band rise over 10 ms before the vowel) validated: stops (b d g p t k, n=907) vs approximants (l y r, n=528) AUC 0.86 [0.84,0.88]; dip depth 0.87. Where v falls: abruptness 6.1 dB (v, n=350) vs b 7.6 (n=19), bh 6.3, m 5.7, y 4.0, r 5.8, l 6.0; v vs approximants AUC 0.62-0.77; v vs bh 0.47-0.51 (indistinguishable); v vs b 0.30 [0.21,0.40] (b more stop-like; n=19 only). v shows more energy dip and abruptness than y, and less than a stop; no HF frication: HF-minus-L in the voice-weak run v -12.6 vs m -10.7 dB (AUC 0.41), so there is no sign of the labiodental fricative noise in the visible band. **Labiodental vs bilabial v is not measurable here** (needs lip data or listener). ASR-only: v<->b/bh swaps 6 of 937 (0.6%); v<->m 14 of 1,220 (1.1%).

## 9. Typical consonantal intervals for narration pacing (item 9) and ASR hints (item 10)

Median interval (ms, reliable aksharas, [ran: cons_11]; this is the acoustic dip width, includes release): voiceless stop 77.5 [75.0,80.0] (n=692); voiced stop 60.0 [57.5,63.8] (354); aspirated stop 67.5 [65.0,72.5] (289); nasal 57.5 [57.5,60.0] (695); v 57.5 (350); y 105 (166, wide spread); r 75 (300, IQR 28-168); l 60 (62); h 57.5 (144); sibilant 100 (421). Voiceless stop > voiced stop AUC 0.67 [0.64,0.71]. These are within the ±20-40 ms resolution of the neighbouring alignment and hold for a singer who is singing: they are not speech-rate figures. Sanity: the interval ends 37-52 ms before the aligned vowel onset for t, p, n, nn, tt, र्त, क्त, ध (anchor consistent across classes).
Hint check [ran: cons_15]: tokens where the decode wrote द for a reference त (n=20) have higher closure voicing than other त (16.4 vs 14.5 dB; AUC 0.74 [0.65,0.82]; voiced stops 20.1). A modest, small-n hint that some त are partly voiced; it is the only decode hint I could test. Other ASR rates are in the sections above (labelled asr-only).

## 10. Summary table

| Phenomenon | What this recitation does | Evidence level | Scope |
|---|---|---|---|
| Voiced aspirates vs plain voiced stops | breathier/noisier first ~70 ms (HNR AUC 0.14, n=87 vs 130) | measured-strong (one failed, one small passed validation) | tradition-specific (a singer's way of marking the series; not a general rule) |
| Voiceless aspirates | more aspiration noise (AUC 0.73, n=34) | measured-weak | this recording only (n small) |
| VOT | cannot be measured by this method | not-measurable | - |
| s / sh / S | three populations, s most distinct; sh-S moderate (CV 0.73, chance 0.33) | measured-strong (s), measured-weak (sh vs S) | this recording only (band-limited recording) |
| Retroflex vs dental | no separation; instrument insufficient | not-measurable | unknown |
| Geminates tt, nn | about 2x the single interval | measured-weak (tt reliability flag, n=27/24) | likely-general for sung/spoken geminates, shown here for this singer |
| Doubling after r | none seen (0-3% of tokens at the doubled level) | measured-weak | tradition-specific; this recording |
| ज्ञ sequence | two-consonant length; sequence unresolved | not-measurable (sequence) | unknown |
| क्ष | frication after k, ṣ-like; order = written | measured-weak | this recording only |
| ह्म order | not measurable (control failed) | not-measurable | unknown |
| Word junctures | no silence; no gap difference except wider before voiceless stop/sibilant | measured-strong (no gap), measured-weak (widening) | tradition-specific (continuous chant) |
| v vs y, b | v more dip than y, no frication; b vs v n=19 | measured-weak | this recording only |
| Consonant durations | voiceless stop 78, sibilant 100, nasal 58 ms | measured-strong (aggregate) | this recording (sung) |

## 11. What this does not show

No listener checked anything. The recording is band-limited, one singer, one tradition. Results are intervals and spectra, not statements about intended phonemes. For narration of the app's slokas the usable points are modest: keep aspirated voiced stops breathy-released and the sibilants distinct, run words together inside a pada, and leave about 2x consonant length for doubled consonants; nothing here is a pronunciation score.

## 12. Files and commands

Scripts (this repo): `scripts/msv/cons_01_inventory.py` ... `cons_15_hint_check.py`, `cons_common.py`, `cons_run_all.sh` (runs all, about 70 s on the M5 Pro; `source /Users/bodas/SlokaSteps/ml/env.sh; research/pronunciation-ai/scripts/msv/cons_run_all.sh`). Private outputs: `/Users/bodas/SlokaSteps/ml/msv/analysis/consonants/` (band frames, per-token CSVs, stats JSON, logs, profile plot); none enter the repo. MMS_FA timing weights are CC-BY-NC 4.0 and the Su-srota weights have no licence: local use only (report 15).
