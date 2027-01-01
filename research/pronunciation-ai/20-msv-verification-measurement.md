# 20 - MSV recording: verification, measurement audit

Date: 2026-12-23. Stage: MEASUREMENT AUDIT (adversarial re-measurement) of the study "how is a sloka recited" on the privately held M.S. Subbulakshmi Vishnu Sahasranamam recording. One reciter, one tradition, private study. Nothing here is "the correct pronunciation" and nobody has listened to any of it. All numbers marked mine come from scripts `scripts/msv/audit_*.py` that I wrote and ran; analysts' scripts were not imported (I used `fe_common.py` only to load the ASR model, and read `vg_measure`'s rule from report 16). Data: `~/SlokaSteps/ml/msv/verify/audit/` (private, nothing audio-derived in the repo; only aggregates below).

## Verdict box

| | |
|---|---|
| **Set out to test** | (1) Is the akshara alignment as good as its own QA says? (2) Do the 80 analyst claims survive re-measurement with independent code, the other aligner, reliable-only subsets and measures that do not use the aligner's split of time? |
| **What I did** | Own envelope-based syllable-nucleus detector, own pause detector, own Praat+pYIN pitch tracks (floor 200 Hz), own Praat HNR/voicing and 16 kHz spectra; re-decoded all 376 breath-group crops with the ASR; group-level regressions that use only two times per breath group (first and last onset) and so do not depend on how the aligner splits time inside a line. Cluster bootstrap by breath group throughout. |
| **Concluded** | **Verdicts: 33 confirmed, 13 weakened, 0 refuted, 34 unverifiable** (most unverifiable ones are claims the analysts themselves marked not measurable, ASR-only, or that I had no time or method to re-run; each has a reason). **Settled enough for a guide:** pace (3.8-4.0 aksharas/s excluding pauses, 4.2 without the held last syllable), a 16-akshara half-verse as the breathing unit with a pause of about 0.45 s after it and none between padas or words, guru about twice laghu, long vowel about twice short, the three-level positional tune (every pitch claim I tried survived my own trackers), word-final a kept, inline visarga adding about 70-100 ms of unvoiced time. **Fell or shrank:** the exact guru:laghu ratio "1.81, not 2.0" (it is 1.8-2.1 depending on the measure), "363 of 376 groups are one 16-syllable half-verse" (310), the 82% template predictability (67-80%), the anusvara nasal (no valid detector), the aspiration effect size (AUC 0.35, not 0.14), pitch steadiness 31 cents (15% of whole nuclei exceed 50 cents). **Alignment:** no evidence it is worse than QA said, but my tests cannot confirm timing to better than +-60 ms for individual aksharas, and they do not corroborate the reliability flag (below). |

Provenance labels: **[ran]** = measured by an audit script (named); **[read]** = read in a report; **[inferred]** = my reading.

## 1. Alignment audit

Aligner outputs under test: 6,143 aksharas, 376 breath groups; primary MMS_FA (CC-BY-NC 4.0, local research only), second aligner Su-srota CTC (no licence, local only). The reference QA reports 83.3% reliable and 71.1% duration-reliable.

### 1.1 What I could and could not test

There is no ground-truth timing. I used three methods that do not reuse an aligner's output for the akshara being tested:

1. **Own syllable-nucleus detector** [ran: `audit_01a_envelope.py`]. Log energy in 500-3500 Hz, 5 ms hop, 15 ms Gaussian smoothing, peaks with prominence 3 dB and spacing 80 ms. Validation: peaks per akshara per breath group have median 1.00 (p10 0.88, p90 1.12), so the detector counts syllables correctly in aggregate. It does not validate timing.
2. **Offset of the nearest envelope peak from each akshara's claimed nucleus midpoint** [ran: `audit_01c_offsets.py`, `audit_01e_strict_subset.py`], with a null (claimed span shifted 130-300 ms).
3. **Re-decode of every breath-group crop** (voice +-0.5 s, fresh context) with the ASR, matched to the reference by sequence matching [ran: `audit_01d_redecode.py`]. This is only partly independent: the re-decode agrees with the stored CTC times within 40 ms for 96.5% of matched aksharas, so it re-tests aligner A, not the acoustics.

### 1.2 Results

Sample: seed 20261223, 90 reliable + 90 unreliable aksharas, 15 per reliable/unreliable class in each of six equal time bins [ran: `audit_01b_acoustic.json`].

| Test | Result |
|---|---|
| Envelope peak within 60 ms of the claimed nucleus span, all 6,143 | 94.5% (null with shifted spans 78.5%): low power, because peaks are only about 250 ms apart |
| Signed offset, nearest envelope peak minus nucleus midpoint, all 6,143 | median -33 ms, MAD 25 ms; null: 55% of aksharas beyond 60 ms |
| Beyond 60 ms after removing the -33 ms bias, all aksharas | 20.8% (reliable 20.6%, unreliable 22.1%); sample of 180: reliable 17.8% [Wilson 11.2, 26.9], unreliable 16.7% [10.4, 25.7]; cluster bootstrap [10.6, 26.0] and [9.8, 24.2] |
| Same rate, strictest subset (both aligners within 20 ms, exact decode, MMS shift 0; n=2,970) | 20.5% |
| Same rate where the two aligners differ by 80 ms or more (n=825) | 20.7% |
| Same rate by nucleus duration | under 100 ms 11.8% (n=2,090); 100-150 ms 8.7% (1,772); 150-250 ms 35.9% (2,030); over 250 ms 59.0% (239) |
| First akshara after each pause vs envelope voice onset (376 groups, floor+8 dB) | median -8 ms, MAD 20 ms; 9.7% beyond 60 ms after bias, 0.8% beyond 100 ms; the second aligner's starts: median -27 ms, 10.3% beyond 60 ms |
| Per-group best shift (shift of all claimed nuclei that maximises envelope-peak hits) | median -40 ms; |shift| over 60 ms in 12.5% of 376 groups, over 100 ms in 4.3% |
| ASR crop re-decode, matched 5,414 of 6,143 aksharas | reliable: 7.4% beyond 60 ms of the claimed start (n=4,559); unreliable: 72.7% (n=855); sample 3.7% [1.3, 10.2] vs 66.2% [54.6, 76.1] (cluster [54.3, 77.0]). Largely a restatement of rule R2 (aligner disagreement), not independent |

### 1.3 Reading

- **The alignment is not demonstrably worse than its QA claimed** [inferred from the table]. The envelope mismatch rate is about 20% in every subset and 9-12% for short nuclei, but it is the same 20.5% in the strictest subset and where the aligners disagree by 80 ms or more. So it measures my detector's own scatter (longer nuclei have a wider peak-to-midpoint spread), not alignment error. The honest upper bound on the share of aksharas wrong by more than 60 ms from this test is about 20% overall and about 9-12% for nuclei under 150 ms (63% of aksharas). **I cannot give a tighter estimate than that, and I cannot confirm the claim that the alignment is good to 60 ms for individual aksharas.**
- **The reliability flag is not corroborated acoustically.** If rule R2 (aligner disagreement above 60 ms) identified wrong primary timings, unreliable aksharas should look worse in the envelope test. They do not (22.1% vs 20.6%; 20.7% where the aligners disagree by 80 ms or more). Either the envelope test lacks power at 60-80 ms, or the primary (MMS) timing is fine where the second aligner (CTC) is the one that is off. This matters because `durationReliable` drops 29% of aksharas, and a different reliable subset gives the same statistics (R-07 confirms this: reliable-only and all-aksharas ratios differ by 0.02).
- **Aggregate structure is robust, individual boundaries are not.** The pitch template, which depends on nucleus placement, degrades smoothly when I shift every nucleus by 60 ms (level accuracy 96-99% to 85-95%) and collapses at 120 ms (68-82%), so aksharas are placed to better than about 100 ms in the large majority. Group-level times (first and last onset) agree with the aligned per-akshara results in every duration test I ran (below).
- **Where durations of one akshara are quoted, they come from the aligner's text prior as much as from acoustics.** On the same 1,592 aksharas the aligned vowel-onset intervals separate guru from laghu with AUC 0.994, but intervals taken from my own envelope peaks give AUC 0.70 (correlation 0.46 between the two interval sets, median absolute difference 45 ms). A forced aligner must give every written character at least one frame and spreads time over characters, so guru syllables (more characters) are longer in its output by construction to some degree [inferred]. The independent group-level regression (section 3) removes this dependence and gives a larger ratio (2.0-2.1), so the effect of the prior is conservative here, but the stated CIs for ratios (e.g. 1.79-1.84) are too narrow.

### 1.4 Which downstream claims fall with the alignment

- Anything stated as a duration of one akshara part on the 20 ms grid: V-13 (anusvara nasal about 120 ms is near-constant, i.e. a grid/aligner artefact), V-21, V-08 (spike-based echo timing), C-15 (consonant intervals), R-19 (single verse), R-11 (a +19 ms effect).
- Not affected: pace (R-01 to R-04, R-06; also reproduced with envelope peak counts), pauses (R-14, R-15; detected from the audio directly), the pitch template (P-04 to P-16; reproduced with my own trackers and nuclei), and the guru/laghu and long/short ratios in direction and approximate size.

## 2. Pace, pauses, phrasing (R-01 to R-06, R-12 to R-16, C-11)

- **Pace** [ran: `audit_02_rhythm.py`]: 3.459 aksharas/s including and 3.833 excluding the aligned major pauses; the analysts' 3.46 / 3.83 reproduced exactly. Independent: envelope peaks per voiced second 3.92 (no use of the akshara count). Per section excluding pauses 3.51-3.93. Shuklambaradharam (32 aksharas, 6.94-15.65 s): 3.675 / 3.880; lines 3.87 and 3.91; 30 envelope peaks vs 32 aksharas.
- **A definition issue for anyone generating audio.** Their per-line pace (median 3.97, p10-p90 3.57-4.34, n=310) divides 16 by the time from the first onset to the end of the voice, i.e. it includes the held last syllable (median 407 ms). Dividing 15 intervals by first-onset-to-last-onset gives median **4.18**, p10-p90 3.79-4.60 (n=310; CTC aligner 4.17, n=275). Both are correct for their definitions; a generator comparison must use one of them consistently [ran].
- **Pauses** [ran: `audit_03_pauses.py`]: my own detector (floor = 3rd percentile of the voice-band envelope, -46 dB; a gap is a run below floor+6/+8/+10 dB). After half-verse 0.453 s, after verse 0.470 s (p10-p90 0.36-0.57), section ends 0.52 s. Pada ends and word boundaries: no gap of 200 ms or more at any of 342 pada ends or 871 word boundaries; gaps of 120 ms or more at 5 (14) of 342 and 9 (31) of 871 depending on the +6/+8 dB threshold. The analyst's "3 of 871" is a bit low; the qualitative claim is the same.
- **R-16**: 310 of 376 breath groups are exactly 16 aksharas, all anushtubh half-verses; 363 groups hold one recited line instance of any length; 13 hold two. The claim's "363 contain exactly one 16-syllable half-verse" is wrong as worded.
- **R-17 and R-20** weaker than stated (table).

## 3. Guru, laghu and vowel length (R-07 to R-11, V-05, V-06)

Four estimates of guru/laghu [ran: `audit_02_rhythm.py`, `audit_02b_peakioi.py`, `audit_02c_grouplevel_ratio.py`]:

| Measure | laghu | guru | ratio (95% CI by breath-group bootstrap) |
|---|---|---|---|
| Analyst: phonetic syllable (their value) | 158 ms | 286 ms | 1.81 [1.79, 1.84] |
| Mine: vowel onset to next vowel onset, duration-reliable (n 1,501 / 1,806) | 163.5 | 285.7 | 1.75 [1.73, 1.77]; all aksharas 1.77 |
| Mine: orthographic akshara, MMS / CTC | 183 / 193 | 261 / 260 | 1.42 / 1.35 |
| **Mine: group-level regression, 310 half-verses, no intercept** (first-to-last onset on counts of laghu and guru) | 144 | 303 | **2.11 [1.93, 2.32]**; reliable endpoints 2.07; CTC aligner 1.99 [1.83, 2.18] |
| Mine: envelope-peak intervals, groups with equal peak and akshara counts (96 groups) | 211 | 275 | 1.30 [1.23, 1.38]; AUC 0.70 |

So "guru is about twice laghu" is supported; "1.81, clearly below 2" is not, because the answer moves from 1.75 to 2.1 with the measure; the weak independent acoustic estimate (1.30) is biased down by peak jitter and mismatched peaks and should not be read as a competing value.

Vowel length [ran: `audit_05_vowels.py`]: aa/a 2.11 [2.06, 2.16], ii/i 2.16 [2.08, 2.23], uu/u 2.04 [1.97, 2.13] on aligned nuclei (the analysts' values), and 2.07 [1.84, 2.33] for a long open syllable vs a laghu in the group-level regression. Short vowel before a conjunct: nucleus 1.12x a short vowel, but the whole syllable costs 1.93x laghu. e, o, ai (200 ms) and au (220 ms, n=6) are as long as aa.

## 4. Melody (P-claims) [ran: `audit_04a_track.py`, `audit_04b_pitch.py`, `audit_04c_pitch_more.py`]

My trackers: Praat to_pitch_ac floor 200 Hz, ceiling 700 Hz; librosa pYIN 200-700 Hz, 64 ms frames; clean track = both voiced, within 50 cents, inside a breath group; per-akshara pitch = median over the central half of the aligned nucleus, at least 3 clean frames (5,812 aksharas, 94.8% of nuclei). Reference 340 Hz.

- Three levels at -197 / -1 / +80 cents (19 / 52 / 29%); Praat-only and pYIN-only agree within 6 cents.
- Odd padas M H M H M L M H, even padas L M L M M H M M; per-pada correlation to a leave-one-out template above 0.8 in 86.8% (odd) and 99.7% (even), against 4.6% and 5.6% when positions are shuffled. Robust to tracker choice (Praat only 73% / 98%, pYIN only 84% / 99%), to restricting to reliable aksharas (86% / 99.6%), to blocks of 5 minutes and to all sections (96.6-98.9% level accuracy).
- Pada-end step: odd +85 cents, even -0.3 cents. Pitch vs weight: R2 0.0018 vs 0.879 for position x parity. Prose 62% on the high level vs 27% in verse; level change between aksharas 47% vs 82%. Steps are discrete (106 cents where the template changes vs 11.4 where it does not).
- Not reproduced: P-17 steadiness (15% of whole nuclei exceed 50 cents with my window), P-03 drone lines (my spectrum of concatenated pause segments does not isolate them).
- **Residual risk [inferred]:** the main level (about 340 Hz) coincides with a drone harmonic (2 x 169.9 Hz; also 3 x 113.3 Hz). Praat voices 0.0% of 14,009 drone-only frames and pYIN (floor 200) 24.6%, so the voiced track is not the drone; but the "main" note cannot be separated from a note the singer holds with the drone by this method alone. The L (-197) and H (+80) levels are clearly off the drone.

## 5. Vowels, visarga, anusvara, aspiration, sibilants [ran: `audit_05_vowels.py`, `audit_05b_finala_regression.py`, `audit_06_consonants.py`]

- **Word-final a (V-01, V-02):** nucleus median 100 ms for both final (n=46) and medial (n=1,168) a; mean 126.5 vs 96.0 ms. Independent of the nucleus split: in a regression on 310 half-verses a word-final laghu a syllable costs 220 ms vs 136 ms for a medial laghu (+85 ms [53, 125]), so it is not shortened or dropped. My voicing criterion passes 95.7% of final a, but it also passes 32.2% of 435 voiceless sibilant spans, so voicing alone is an upper bound, as the analyst said.
- **Inline visarga before k, p, sibilants (V-09):** the preceding nucleus is 73-100 ms longer than word-final short vowels without visarga before a single k/p/s onset (k +100 [82, 117], n 29 vs 5; p +93 [76, 107], 40 vs 16; s +73 [49, 87], 136 vs 17). My own unvoiced-run measure (Praat voicing, independent of the aligner) shows +72, +91, +66 ms (visarga cases carry about 90-120 ms unvoiced vs about 20 ms). Control sets are small, so the figures are good to perhaps +-20 ms.
- **Anusvara (V-13):** my low-band murmur feature does not validate (nasal consonants vs vowels AUC 0.58), so a nasal after the anusvara cannot be claimed or denied. The analysts' feature validated at only 0.72-0.78 and their ~120 ms nasal part is nearly constant, so it reflects the aligner.
- **Aspirates (C-01):** HNR AUC 0.35 [0.28, 0.43] at 20-70 ms after the aligned vowel onset (theirs 0.14), 0.20 at 0-50 ms, and about 0.5 from 60 ms on. gh has n=2, dh 53, bh 45. In the aligner's character profile aspirates carry an extra h (median 3 vs 2 characters, consonant-to-vowel 80 vs 60 ms), so the vowel onset is placed differently in the two classes.
- **Sibilants (C-04):** logistic regression on log band shares (1-8 kHz in 1 kHz bands) plus centroid, grouped 5-fold: balanced accuracy 0.734 (chance 0.33, permutation maximum 0.39, following-vowel-only 0.45). s vs ś 0.86, ś vs ṣ 0.76; ṣ recall 30/45. Median centroids: s 2.12, ś 3.23, ṣ 2.21 kHz.
- **Band limit (C-18):** -49 dB/Hz at 100-2000 Hz, -62 at 3.5-4.5 kHz, -90 at 7.5-8.5 kHz, -99.5 at 10-12 kHz.

## 6. Stress tests asked for

- **Other aligner / reliable-only:** R-07 and R-10 under CTC (1.99 / 1.35) and reliable-only (2.07 vs 2.11): they survive. Pace under CTC: 4.17 vs 4.18.
- **Other pitch tracker:** every pitch claim I re-ran survives Praat-only and pYIN-only; the pitch-steadiness claim P-17 does not survive a change of window.
- **Circularity:** (a) duration ratios rest partly on the aligner's text-weighted split (section 1.3); the group-level regression is the circularity-free version. (b) V-13's 120 ms and V-08's spike timing are aligner templates. (c) The positional pitch template is not circular with respect to the ASR spelling: I used the reference text only for positions. (d) The ASR-only claims V-12, C-13, C-16 rest on the ASR emitting standard spelling and were not re-run.
- **Confidence intervals:** syllables in one half-verse are not independent; bootstrap by breath group is the right unit, and the intervals above use it. For the trend R-06 consecutive lines are also autocorrelated (lag-1 0.05), and a 10-line block bootstrap widens the CI to -0.0003..+0.0195. The analysts' narrow ratio CIs ignore measure-to-measure spread, which exceeds them (1.75 to 2.11).
- **Multiple comparisons:** Each analyst report and this audit made many descriptive comparisons (several dozen each; I did not count them), none corrected. Items near a threshold (P-11 p=0.09, V-02 at the sibilant validation, V-13, C-01) should not be treated as findings.

## 7. Claim table

Verdict key: confirmed = reproduced by my own code within stated scope; weakened = true only in a narrower form or with a different number (corrected wording given); refuted = none; unverifiable = I did not or could not check, reason given.

| id | verdict | my measurement | reading |
|---|---|---|---|
| R-01 | confirmed | 3.459 incl / 3.833 excl (6,143 aksharas, 378 pauses in my pauses.json read; their 376); independent envelope peaks per voiced second 3.92 | Reproduced. Note both figures include the ring-out of each group's last syllable; first-onset-to-last-onset body rate is 4.18/s (see R-04). |
| R-02 | confirmed | invocation 3.81, purva 3.74, nyasa 3.51, nama 3.93, uttara 3.74; dhyana 3.65 (theirs 3.77; my span includes the gap between its two runs) | Range 3.5-3.9 reproduced. |
| R-03 | confirmed | 3.675 incl / 3.880 excl; lines 3.87 / 3.91; one 0.46 s pause; 30 independent envelope peaks vs 32 aksharas | Reproduced; one verse, so no interval. Body rate without final ring-out 4.24/s for both lines. |
| R-04 | confirmed | excl p10-p90 3.57-4.34, median 3.97, min 3.03, max 4.79; incl p10-p90 3.25-3.88 (theirs 3.20-3.81); n=310 | Reproduced within 0.07. These include final ring-out: first-to-last onset pace is median 4.18, p10-p90 3.79-4.60 (n=310); CTC aligner median 4.17 (n=275). **Corrected:** State which pace definition a generator is compared with: 3.97/s counts the held last syllable, 4.18/s does not. |
| R-05 | confirmed | re-implemented rule: 0 frames below p95-35 dB in the 6.94-15.65 s excerpt; the 0.46 s gap sits 31 dB below p95 | Reproduced from the rule as described (I did not import vg_measure). |
| R-06 | confirmed | slope +0.0070 aks/s/min (n=208 name lines); iid CI -0.0005..+0.0146; block-bootstrap (10 lines) CI -0.0003..+0.0195 | No detectable drift; the data cannot exclude up to about 0.3 aks/s (8%) over the 17-minute name section. |
| R-07 | weakened | vowel-onset interval ratio 1.75 (reliable) / 1.77 (all), AUC 0.995; group-level regression (first-to-last onset of 310 half-verses on counts of laghu/guru, no intercept): 2.11 [1.93, 2.32], laghu 144 ms, guru 303 ms; CTC aligner 1.99 [1.83, 2.18]; independent envelope-peak intervals on 1,592 aksharas: ratio 1.30, AUC 0.70 | Direction and 'guru clearly longer' hold. The precise '1.81, CI 1.79-1.84, not 2.0' does not: the ratio is 1.75-1.83 with within-group aligner splits and 2.0-2.1 when only group-level times are used; an acoustic check not using the aligner separates guru from laghu far less (AUC 0.70) than the aligned times (0.99), so the aligner's time split carries a text prior. **Corrected:** Guru is about 1.8-2.1 times laghu in this recording (consistent with the 2:1 matra rule); do not quote a ratio below 2 or a CI narrower than +-0.1. |
| R-08 | weakened | vowel-onset-interval ratios: long vowel 1.67, short+conjunct 1.74, anusvara 1.75, visarga 1.63, long+conjunct 2.13 (group-level: long open 2.07, short+conj 1.93, anusvara 2.16, visarga 1.76) | Double-cause gurus are longer than single-cause ones (2.1-2.3 vs 1.6-1.8) in both measures; the differences among single-cause gurus (1.6-1.8) are inside the measure-to-measure spread. **Corrected:** Single-cause gurus about 1.6-2.0x laghu; double-cause about 2.1-2.3x. |
| R-09 | confirmed | long/short open nucleus 2.125; short before conjunct 1.121 (medians 100/200/100 ms; n 1,532/919/529) | Reproduced. Group-level: short+conjunct syllable costs 1.93x laghu, so the extra is consonant time, not vowel time. |
| R-10 | confirmed | orthographic-akshara ratio 1.42 (MMS), 1.35 (CTC aligner); phonetic-interval ratio 1.75 | Reproduced under both aligners. |
| R-11 | weakened | pada-final guru vs body guru: +10 ms by vowel-onset interval (296 vs 286 ms; n=155) | Not resolvable on a 20 ms grid; the +19 ms is not reproduced with an independent split (orthographic durations are not comparable). **Corrected:** No resolvable position effect; pada-final lengthening unproven (<~20 ms). |
| R-12 | confirmed | seconds per matra: pada a 0.145, pada b 0.150 (paired difference +4.7 ms, 3%, n=310 lines) | Odd and even padas timed alike within about 3%. A tiny but statistically non-zero lean toward a slower pada b. |
| R-13 | weakened | line-final syllable onset-to-voice-end median 407 ms (reproduced), mean 584 ms (theirs 458); median-to-median ratio to body guru 1.45, mean-based 2.04; n=330 | Median reproduced; the mean and the 1.4-1.6x range depend on a long right tail (ring-out/reverb). Not a linguistic duration. **Corrected:** Final syllable is held roughly 1.5-2x a body guru, with a long tail; includes ring-out. |
| R-14 | confirmed | own gap detector at floor+6 dB: after half-verse median 0.453 s, after verse 0.470 s (p10-p90 0.36-0.57); alignment pauses 0.44/0.45 | Reproduced independently; the half vs verse difference (17 ms) is below the 20-40 ms grid, as the analyst said. |
| R-15 | confirmed | gaps >=120 ms (own detector, floor+6 / +8 dB): pada ends 5 / 14 of 342; word boundaries inside a pada 9 / 31 of 871; none >=200 ms at either; group ends >=120 ms: half-verse 98%, verse 100% | Run-together padas confirmed: no pause >=200 ms at any of the 1,213 internal pada/word boundaries. Short low-level dips >=120 ms occur at 1-4% of boundaries depending on threshold (the analyst found 3 of 871); some may be stop closures. **Corrected:** Pada-final syllable is not followed by a pause in 96-99% of cases; a breath pause of ~0.45 s follows each 16-syllable half-verse. |
| R-16 | weakened | 310 of 376 groups are exactly 16 aksharas (all anushtubh half-verses); 363 of 376 groups contain exactly one recited line instance (any length, 17-48 aksharas for the rest) ; name-verse group median 3.987 s | '363 contain exactly one 16-syllable half-verse' is wrong as worded: 363 is the count of groups holding one line of any length; 310 groups are single 16-akshara half-verses; 13 groups hold two lines. **Corrected:** 310 of 376 breath groups are one 16-akshara half-verse; 53 are one line of another length; 13 hold two lines. |
| R-17 | weakened | per-pada (first padas, n=310): 0.138 s/matra, r=0.70; group level R2 matras 0.91 vs akshara count 0.87 (n=363 groups of 6-48) | Matras beat akshara count, but by less than claimed (0.91 vs 0.87, theirs 0.957 vs 0.898); slope and r not reproduced on my pada set (theirs 0.163, r 0.86 on 433 padas of another selection). **Corrected:** Duration rises roughly in proportion to matras (0.14-0.16 s per matra); matras explain a little more than akshara count. |
| R-18 | weakened | first-to-last-onset akshara/s: anushtubh 4.17 (322 groups), prose 4.40 (20), sragdhara 4.38 (8), mandakranta 4.30 (4), upajati 4.07 (4), shalini 3.62 (2) | Pace similar across metres is consistent, but n of 1-8 groups for every non-anushtubh metre; ratios not re-run. **Corrected:** Insufficient n for metre comparison. |
| R-19 | weakened | Shukla vowel-onset intervals laghu/guru 160/298 and 169/298 ms (n 7/8 per line); final syllables 597 and 547 ms (87th and 81st percentile of 310); gap 0.46 s | Numbers reproduced, but 7 laghu and 8 guru per line is an anecdote. **Corrected:** Illustrative only; one verse. |
| R-20 | weakened | richer template, 5-fold CV: 67% within 5% (voice-end target) vs constant 49%; first-to-last onset target 80% vs 48%; verse-grouped CV 69% / 80% vs 50%; matras-only 64% | '82% vs 49%' is not reproduced for the line duration that includes the held final syllable (67-69%); it is reproduced in kind (80%) when the final ring-out is excluded. **Corrected:** A weight-aware template predicts a half-verse duration within 5% for about 70-80% of lines, against 50% for a constant. |
| R-21 | unverifiable | not attempted | Analyst declared this not measurable; nothing to re-measure. |
| P-01 | confirmed | pause frames 14,009: Praat (floor 200) voiced 0.0%; pYIN (fmin 200) voiced 24.6% | Qualitatively reproduced with my own settings (their pYIN settings gave 51.9%). |
| P-02 | confirmed | agreement within 50 cents 91.3% of 136,920 both-voiced frames (theirs 85.6%); clean coverage 94.8% of nuclei (theirs 87.0%) | Reproduced with different tracker settings (floor 200, frame 1024). |
| P-03 | unverifiable | my Welch spectrum of 140 s of pause audio has candidate peaks near 113.2 / 114.3 Hz and 169.7 Hz but no isolated line | Could not resolve the two lines to four digits with concatenated pause segments; not refuted. |
| P-04 | confirmed | levels -197 / -1 / +80 cents re 340 Hz; shares 19 / 52 / 29% (n=5,812 clean; Praat-only and pYIN-only give the same centres within 6 cents) | Reproduced independently. |
| P-05 | confirmed | main-level drift +0.47 cents over 30 min; block medians -2.8 to +1.2 | No drift. |
| P-06 | confirmed | modal levels MHMHMLMH; 86.8% of 304 padas r>0.8 against leave-one-out template vs 4.6% shuffled (theirs 89.7 / 6.8); level accuracy 96.3% | Reproduced. Robust to Praat-only/pYIN-only (r>0.8: 73% / 84%) and to reliable-only aksharas (86%); degrades to 85-95% level accuracy when nuclei are shifted +-60 ms, as expected. |
| P-07 | confirmed | modal levels LMLMMHMM; 99.7% of 306 padas r>0.8 vs 5.6% shuffled; level accuracy 98.6% | Reproduced. |
| P-08 | confirmed | level accuracy by 5-minute block 96.6-98.5%; by section 97.2% (name verses), 97.3% (purva), 98.0% (invocation), 98.3% (uttara), 98.9% (dhyana) | Reproduced on my own pitch track. |
| P-09 | confirmed | odd-pada position 1: guru 152 M / 3 L / 3 H; laghu 36 M / 42 L / 2 H | Reproduced (theirs 150/154 and 32 L / 35 M / 3 H). |
| P-10 | confirmed | odd pada-end step +85 cents (n=288, pada-final median +84 re R); even pada-end step -0.3 cents (final -5) | Reproduced. |
| P-11 | weakened | verse-end minus half-verse-end pada-final pitch -4.2 cents (p=0.09; pYIN -10, p=0.09; reliable-only -5.5, p=0.02) | No large difference, but not a clean zero: up to about -10 cents is inside tracker resolution and the aligner's nuclei; 'do not differ' should read 'differ by under ~10 cents'. **Corrected:** Half-verse and verse ends carry the same cadence note to within about 10 cents. |
| P-12 | confirmed | final minus other late-minus-early: -6.7 cents [-8.8, -5.2] (iid CI; n 407 / 3,695) | Reproduced; about half the tracker disagreement, so still weak. |
| P-13 | confirmed | R2 weight alone 0.0018; position x parity 0.879 (n=4,670) | Reproduced. |
| P-14 | confirmed | prose on the high level 62% (n=272) vs verse 27%; level change between aksharas 47% vs 82% | Reproduced. |
| P-15 | unverifiable | not re-run | Long-metre templates have 2-8 padas; not independently checked. |
| P-16 | confirmed | median step where template changes 106 cents (n=3,340) vs 11.4 where it does not (n=568, p90 31); first-third of nucleus displaced toward previous note by -1% of the step (n=2,265) | Reproduced; steps, no glide visible at nucleus level. |
| P-17 | weakened | whole-nucleus p90-p10 range: median 27 cents, p95 76 cents, 14.9% >= 50 cents (n=5,776) | Depends on the window: with whole nuclei (which include aligner leakage and note changes) 15% of nuclei exceed 50 cents, against their 4.7%. 'Steady notes within 31 cents' is not reproduced with this window. **Corrected:** Steady notes are flat to within a few tens of cents at the nucleus centre; do not quote 31 cents as an ornament limit. |
| P-18 | unverifiable | not attempted | Declared not measurable; I agree the tonic and note names cannot be settled by measurement here. |
| P-19 | unverifiable | not attempted | Declared not measurable (needs listeners). |
| P-20 | confirmed | spec file exists; provenance.basedOnRecording is true; tl_spec.load_spec refuses it with 'provenance.basedOnRecording must be false' | Verified by running the loader (read-only). |
| V-01 | confirmed | final a (n=46) vs medial a (n=1,168): nucleus median 100 / 100 ms, mean 126.5 vs 96.0 ms (+30 [6, 77]); group-level regression (310 half-verses): word-final laghu a costs 220 ms vs 136 ms for medial laghu (+85 [53, 125]) | Final a is not shortened or dropped in time terms; if anything the syllable is longer, partly a word-boundary effect. Reproduced independently of the aligner's intra-group split. |
| V-02 | confirmed | voiced-vowel criterion passes 95.7% of final a vs 97.9% medial; the same criterion passes 32.2% of 435 voiceless sibilant spans | Reproduced; the analyst's own caveat stands: it cannot reject a short voiceless span, so this is an upper bound. |
| V-03 | unverifiable | formants not re-run | Formants are coarsely valid at F0 340 Hz (analyst's own V-04); no independent check made. |
| V-04 | unverifiable | not re-run | Not re-measured. |
| V-05 | confirmed | aa/a 2.11 [2.06, 2.16], ii/i 2.16 [2.08, 2.23], uu/u 2.04 [1.97, 2.13] (n 391/1,214, 113/269, 60/216); group-level syllable cost of long open vs laghu 2.07 [1.84, 2.33] | Reproduced, and the group-level regression independent of the aligner's split agrees. |
| V-06 | confirmed | median nucleus e 200 (n=121), o 200 (271), ai 200 (21), au 220 ms (6) vs aa 200 | Reproduced; au rests on n=6. |
| V-07 | unverifiable | formants not re-run |  |
| V-08 | unverifiable | not re-run |  |
| V-09 | confirmed | inline visarga nucleus longer than matched controls by +100 ms (k, n 29 vs 5), +93 ms (p, 40 vs 16), +73 ms (s, 136 vs 17) [all aksharas]; reliable-only +101 (p, 31 vs 11) and +90 (s, 95 vs 9); own voiceless-run difference (all) +72 (k) / +91 (p) / +66 (s) ms, reliable-only +102 (p) / +79 (s) | Reproduced, including with a voicing measure that does not use the aligner. My controls (word-final short vowel with no mark before a single k/p/s onset) are small; the visarga stretch is about 90-120 ms of unvoiced time vs about 20 ms. **Corrected:** About 70-100 ms of extra, mostly unvoiced, time at an inline visarga before k, p, s in this recording. |
| V-10 | unverifiable | not re-run |  |
| V-11 | unverifiable | not attempted | Analyst declared not measurable. |
| V-12 | unverifiable | not re-run | ASR-only hint. |
| V-13 | weakened | my own low-band murmur feature (150-900 vs 1500-4000 Hz) fails validation: nasal consonant spans vs vowels AUC 0.58 (n 771 / 1,455); anusvara tail vs matched long-vowel tails AUC 0.83 (sibilants), 0.67 (velar), 0.60 (dental), 0.58 (labial), 0.53 (semivowel) | Not supported as stated. The ~120 ms 'nasal part' is nearly constant across contexts (analyst's own note), so it reflects the aligner. No reliable evidence for a separate nasal segment; only that anusvara syllables are timed as guru. **Corrected:** No measured evidence either way about a nasal after anusvara; anusvara syllables are long (about 1.7-2.2x laghu). |
| V-14 | unverifiable | not attempted | Declared not measurable; my murmur validation also failed. |
| V-15 | unverifiable | formants not re-run |  |
| V-16 | unverifiable | not attempted |  |
| V-17 | unverifiable | not re-run |  |
| V-18 | unverifiable | not attempted |  |
| V-19 | unverifiable | not re-run | Needs the avagraha site offsets used by the analyst. |
| V-20 | unverifiable | not attempted |  |
| V-21 | unverifiable | not re-run | n=8, none reliable. |
| C-01 | weakened | HNR over 50 ms windows after the aligned vowel onset: asp vs plain AUC 0.20 (0-50 ms), 0.35 [0.28, 0.43] (20-70 ms, their window), 0.43, 0.47, 0.49, 0.52 (100-150 ms); n 100 vs 103 (dh 53, bh 45, gh 2; d 38, b 7, g 58) | Direction and decay reproduced, but at their window the effect is AUC 0.35, not 0.14, and it is effectively a first ~50 ms effect. Aspirates carry an extra aligned 'h' character (median 80 vs 60 ms consonant-to-vowel), so the aligner's vowel-onset placement differs between classes. gh has n=2. H1-H2 not re-run. **Corrected:** Aspirated voiced stops show a noisier first 50 ms after the aligned vowel onset (mostly dh, bh). |
| C-02 | unverifiable | not re-run |  |
| C-03 | unverifiable | not attempted |  |
| C-04 | confirmed | balanced accuracy 0.734 (n s 295, sh 146, S 45; grouped 5-fold; chance 0.33; permuted labels mean 0.33, max 0.39; following-vowel-only baseline 0.45); vowel-a-only 0.75; recall for S 30/45; sh vs S only 0.76 | Reproduced with my own features. The retroflex ṣ is the weakest class and is confused with s and ś; the three are not merged. |
| C-05 | unverifiable | not re-run |  |
| C-06 | unverifiable | not attempted |  |
| C-07 | unverifiable | not re-run |  |
| C-08 | unverifiable | not re-run |  |
| C-09 | unverifiable | not attempted |  |
| C-10 | unverifiable | not attempted |  |
| C-11 | confirmed | no pause >=200 ms at any of 871 word boundaries inside padas or 342 pada ends (own detector); >=120 ms low-level dips at 1-4% | Run-together words confirmed; their '0% floor gaps in 3,134 boundaries' was not re-counted (boundary sets differ). **Corrected:** Words and padas are run together; short closure dips can occur. |
| C-12 | unverifiable | not re-run |  |
| C-13 | unverifiable | not re-run | ASR-only. |
| C-14 | unverifiable | not re-run |  |
| C-15 | unverifiable | not re-run | Intervals are on a 20-40 ms grid and depend on the aligner. |
| C-16 | unverifiable | not re-run | ASR-only. |
| C-17 | unverifiable | not re-run |  |
| C-18 | confirmed | level per Hz: -49 dB (100-2000 Hz), -62 dB (3.5-4.5 kHz), -90 dB (7.5-8.5 kHz), -99.5 dB (10-12 kHz), -127 dB (15-20 kHz) | Reproduced: strongly low-passed. |

## 8. Claims I could not check

34 claims: R-21, P-03, P-15, P-18, P-19, V-03, V-04, V-07, V-08, V-10, V-11, V-12, V-14, V-15, V-16, V-17, V-18, V-19, V-20, V-21, C-02, C-03, C-05, C-06, C-07, C-08, C-09, C-10, C-12, C-13, C-14, C-15, C-16, C-17. Reasons: the analysts' own not-measurable items (R-21, P-18, P-19, V-11, V-14, V-16, V-18, V-20, C-03, C-06, C-09, C-10) have nothing to re-measure; formant claims (V-03, V-04, V-07, V-15) would need a formant tracker validated at F0 340 Hz, which I did not build; ASR-only hints (V-12, C-13, C-16) need the decode-difference file and a different test; the rest (C-02, C-05, C-07, C-08, C-12, C-14, C-15, C-17, V-08, V-10, V-17, V-19, V-21, P-03, P-15) were not re-run for lack of time, not because they failed. What would settle them: a qualified listener for place/release/breathiness questions, and a hand-labelled sample of 100-200 syllable boundaries from the recording for any claim that rests on 20-60 ms timing.

## 9. New issues

1. Reliability flag: the reliable/unreliable split has no acoustic footprint in my tests (section 1.3); `reliable` drops 17% of aksharas for starts and 29% for durations, so statistics are not obviously better for it.
2. The guru:laghu ratio should be quoted as a range (1.8-2.1) with the group-level regression as the primary method.
3. Two different "pace excluding pauses" definitions are in circulation (with / without the held last syllable); a generator target must name one (3.97 vs 4.18 aksharas/s median).
4. R-16 wording error (310, not 363).
5. Template predictability (R-20) depends on the target definition (67-69% vs 80%).
6. The main pitch level sits on a drone harmonic.
7. Aspirated and plain stops are not treated symmetrically by the aligner (extra h character), a confound for any timing-based aspiration measure.
8. None of the figures is a statement about correct Sanskrit; for plain narration of children's slokas, melodic-chant findings (pitch template, ring-out, pada-final cadence) are not transferable by measurement.

## 10. Reproduce

```
source /Users/bodas/SlokaSteps/ml/env.sh
cd research/pronunciation-ai/scripts/msv
python audit_01a_envelope.py; python audit_01b_acoustic.py; python audit_01c_offsets.py; python audit_01d_redecode.py; python audit_01e_strict_subset.py; python audit_01f_group_onsets.py
python audit_02_rhythm.py; python audit_02b_peakioi.py; python audit_02c_grouplevel_ratio.py; python audit_02d_oddeven.py; python audit_02e_template.py
python audit_03_pauses.py; python audit_04a_track.py; python audit_04b_pitch.py; python audit_04c_pitch_more.py
python audit_05_vowels.py; python audit_05b_finala_regression.py; python audit_06_consonants.py; python audit_07_vgpauses.py; python audit_08_misc.py; python audit_09_verdicts.py
```
Outputs: `~/SlokaSteps/ml/msv/verify/audit/*.json` (seed 20261223; `verdicts.json` is the structured verdict list). Licences: MMS_FA weights CC-BY-NC 4.0 (local research only); Su-srota weights have no licence (local only, never shipped).
