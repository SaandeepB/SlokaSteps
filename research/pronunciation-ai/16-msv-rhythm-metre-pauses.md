# 16 - MSV recording: rhythm, metre and pauses

Date: 2026-12-21
Stage: RHYTHM, METRE AND PAUSES of the study "how is a sloka recited" on the privately held M.S. Subbulakshmi Vishnu Sahasranamam recording (claim prefix R-).
Status: PROTOTYPE research output. One reciter, one tradition: a Carnatic-trained singer performing a melodic stotra chant, not Vedic svara recitation. Nothing here is "the correct way to recite Sanskrit". No listener or qualified reader has checked any of it. Nothing here is a pronunciation score.

## Verdict box

| | |
|---|---|
| **Set out to test** | (a) The owner's side question: how fast is this recording, in the same units as `scripts/tune/vg_measure.py`, so generated clips can be compared with it. (b) The eight brief questions: tempo and drift; laghu/guru durations and their ratio by cause; position effects; pauses; timing regime (aksharas vs matras vs near-constant); long metres and prose; the verse the app shares with the recording; a small timing template. |
| **What I did** | Read `vg_measure.py` to copy its rate definition. Loaded the alignment stage's per-akshara timings and pauses (6,143 aksharas, 376 breath groups, 378 major pauses; read-only, under `~/SlokaSteps/ml/msv`). Ran seven scripts (`scripts/msv/rhythm_01..07`), all with cluster bootstrap over breath groups, headline on `durationReliable` / `reliable` aksharas, and the same statistic on all aksharas as a sensitivity check. Re-checked the laghu/guru contrast with the second aligner and a grid-shifted run. |
| **Pace (owner's question)** | Overall: **3.46 aksharas/s including pauses, 3.83 excluding pauses** (6,143 aksharas over 1,776 s, 376 major pauses = 173.5 s). By section 3.2-3.5 incl. and 3.5-3.9 excl.; the 107-verse name section is fastest (3.55 / 3.93). **Shuklambaradharam (6.94-15.65 s): 3.68 incl., 3.88 excl.** Per 16-akshara line the recording runs 3.57-4.34 aksharas/s excl. pauses (10th-90th percentile, median 3.97, n = 310 lines, slowest line 3.03, fastest 4.80). |
| **Concluded** | (1) Against the owner's measured clips: the Vagdhenu chant voice (3.4-4.1) sits inside this recording's line range; Sarvam slowed (3.3) is at about its 3rd percentile; the tune-layer chant (2.5-2.9) is below the slowest of 310 lines (3.03); plain Sarvam speech (5.7) is above the fastest (4.80). These are the owner's numbers, not re-measured here. (2) Weight: guru syllables are consistently longer than laghu (AUC 0.99) but the ratio is **1.81 (95% CI 1.79-1.84), not 2.0** (laghu 158 ms, guru 286 ms; n = 1,503 / 1,806). Long vowel 1.77, short vowel + conjunct 1.74, anusvara 1.74, visarga 1.61; long vowel + conjunct about 2.25. (3) Timing is **matra-proportional, not beat-like**: pada duration rises 0.163 s per matra (CI 0.152-0.173, r = 0.86, n = 433 padas); across breath groups of 6-48 aksharas matras explain R2 0.96 versus 0.90 for akshara count. (4) Pauses are near-constant and structural: 0.44 s median after a half-verse, 0.45 s after a verse (statistically separable, 17 ms apart, below the +-30 ms measurement precision); essentially none at pada ends (340 of 350) or between words (3 of 871). One 16-syllable half-verse per breath group in 363 of 376 groups. (5) A syllable-class template predicts the duration of a 16-syllable line within 5% for 82% of lines under cross-validation (constant: 49%). Everything is descriptive of this one recording. |

Provenance labels used throughout: **[ran]** = measured by a script this stage (script named, n given); **[read]** = read in code or earlier reports; **[inferred]** = my reading, not tested.

## 0. Scope, units and what the numbers can and cannot carry

- Unit: the alignment stage's **orthographic akshara** (a consonant written with a virama sits in the following record). For Shuklambaradharam this is 32 aksharas and the akshara texts are identical to the app's scansion list (`app_slokas_scansion.json`, compared directly [ran]); equality for other slokas was not checked.
- Time base: 20 ms (MMS_FA frame) for all akshara starts, 40 ms for the second aligner. Every duration here is a multiple of 20 ms, so spreads below about 20-40 ms are not resolvable. Starts are CTC onset spikes, not acoustic boundaries (report 15, section 11).
- Three duration measures (defined in `rhythm_common.py`):
  - **psyl** (phonetic syllable, the headline): the vowel with its own onset, mark and coda, plus the first consonant of the next akshara's onset cluster. Derived by me: for an akshara whose written onset is a cluster (and which does not open a breath group), the syllable starts at the MMS onset of the **second** onset consonant; the consonant before it closes the previous syllable. I took consonant-to-letter lengths from the alignment stage's adopted roman profile; the letter counts matched the aligned onset characters for all 6,143 records [ran]. This matches metrical weight (a short vowel before a conjunct makes a guru syllable whose closing consonant belongs to it).
  - **vv**: vowel onset to next vowel onset (the alignment's `vowelIoiS`); independent of how clusters are split. Sensitivity measure.
  - **orth**: orthographic akshara duration (`durationS`). Sensitivity measure.
  - **nuc**: the vowel nucleus alone (`nucleusStartS` to `nucleusEndS`).
- The last akshara of every breath group runs to the voice end, ring-out included. It is **kept apart** from all syllable statistics.
- "Reliable" is the alignment stage's timing flag (83.3% of aksharas; `durationReliable` 71.1%). Headline syllable statistics use `durationReliable`; the all-akshara version is shown as the sensitivity check.
- This is melodic chant over a drone, coded as MP3. Durations are shaped by the tune as well as by the language; I cannot separate the two (see "Caveats").

## 1. The owner's question: pace in the units of `vg_measure.py`

### 1.1 What `vg_measure.py` computes [read, lines 444-448 and 127-149]

- `n_aksharas` = the app scansion's akshara count of the sloka (flattened over lines, danda lines and padas).
- `aksharas_per_s_overall` = n / clip duration (the whole clip, any lead and trail silence included).
- `aksharas_per_s_excluding_pauses` = n / (clip duration - sum of inner silent runs >= 0.25 s - lead silence - trail silence). A silent run is a stretch where 10 ms-hop frame RMS is more than 35 dB under the clip's 95th percentile.

### 1.2 How I matched it [ran: `rhythm_01_tempo.py`]

- Same numerator: orthographic aksharas (6,143 for the whole recording; 32 for the verse).
- "Including pauses" = n / (first akshara `startS` to last akshara `voiceEndS`) for a stretch. The recording's pause-free head and tail (0-6.94 s, before the first akshara) are not in the span; a generated clip's lead/trail silence would lower the vg "overall" figure a little relative to these.
- "Excluding pauses" = the same span minus the **alignment's `majorPauses`** (>= 0.30 s) lying inside it, as the brief asked.
- Threshold difference: vg uses 0.25 s; the alignment's major pauses start at 0.30 s. Subtracting also the 21 short pauses of 0.25-0.30 s changes the overall figure from 3.833 to 3.835 (the 0.25 s variant is in the JSON as `ak_per_s_excl_pauses_vg025`).
- Cross-check: n / sum of breath-group voiced spans gives 3.897 overall and 3.891 for the verse; it differs slightly from the majorPauses version because major pauses are level-based (+-0.03 s) and the inter-group gap is measured between level crossings.
- **vg_measure's own detector cannot be applied to this recording.** I ran its `find_pauses()` on the 6.94-15.65 s excerpt (read-only; audio never written): threshold -45.5 dB, **0 pauses found**, because the drone keeps the level above the threshold even in the 0.46 s gap. Its formula therefore returns 3.67 for both "overall" and "excluding pauses". The pause list from the alignment is what makes the excluded figure meaningful. [ran]

### 1.3 Results (aksharas per second; matras per second in the last two columns)

All numbers: 6,143 aksharas, 376 major pauses inside the span. [ran: `rhythm_01_tempo.py`; JSON `tempo.json`]

| Stretch | n aksharas | span s | major pauses s | **incl. pauses** | **excl. pauses** | matras/s incl. | matras/s excl. |
|---|---|---|---|---|---|---|---|
| **Whole recording (aligned text)** | 6,143 | 1,776.2 | 173.5 | **3.459** | **3.833** | 5.61 | 6.22 |
| invocation (incl. Shukla) | 171 | 49.4 | 4.5 | 3.463 | 3.813 | 5.47 | 6.02 |
| purva-pithika (dialogue verses) | 534 | 156.0 | 13.3 | 3.422 | 3.741 | 5.48 | 5.99 |
| nyasa (prose) | 188 | 58.1 | 4.5 | 3.237 | 3.511 | 5.30 | 5.75 |
| dhyana (long-metre verses; two runs) | 426 | 122.6 | 9.5 | 3.475 | 3.768 | 5.56 | 6.02 |
| name verses (107 anushtubh verses + refrain + 3x v108) | 3,535 | 996.5 | 96.5 | 3.547 | **3.927** | 5.83 | 6.46 |
| uttara-pithika (closing verses, prose lines) | 1,277 | 379.7 | 38.0 | 3.363 | 3.737 | 5.33 | 5.92 |
| (addendum mantra, 12 aksharas) | 12 | 3.4 | 0 | 3.512 | 3.512 | 5.27 | 5.27 |

Sensitivity: removing the 2.58 s unreferenced voiced stretch that lies inside the span (402.9-405.5 s) gives 3.464 / 3.839. By kind: verse 3.495 / 3.844; prose 3.474 / 3.670; speaker labels (70 aksharas, no internal pause) 2.72. By metre (contiguous runs; n of aksharas): anushtubh 3.49 / 3.85 (5,314); sragdhara 3.63 / 3.91 (168); mandakranta 3.58 / 3.85 (68); upajati 3.31 / 3.55 (88); shalini 3.23 / 3.35 (44); vamshastha 4.37 (48, no pause); the "prose" metre bucket (295 prose + 70 label aksharas) 3.13 / 3.43. Metres other than anushtubh have few verses, so these are indicative only.

### 1.4 The Shuklambaradharam verse (6.94-15.65 s) [ran]

| | aksharas | span s | pause s | incl. | excl. |
|---|---|---|---|---|---|
| whole verse (inv-v001) | 32 | 8.707 | 0.46 (one major pause) | **3.675** | **3.88** |
| line 1 (6.94-11.08 s) | 16 | 4.137 | 0 | 3.868 | 3.868 |
| line 2 (11.56-15.65 s) | 16 | 4.087 | 0 | 3.915 | 3.915 |

Matras: 50 over the verse, so 5.74 / 6.06 matras/s. The line 1 -> line 2 gap is 0.46 s (level-based; the aligned gap is 0.483 s). Variant that leaves out the dying-away of the last syllable (first to last onset, pause removed): 4.03 aksharas/s. Line 1 is 100% reliable aksharas; line 2 has four unreliable aksharas (report 15). It is one verse, so no confidence interval exists; its two lines sit at the 36th and 44th percentile of the 310 anushtubh lines in this recording (median line tempo 3.97), i.e. typical.

### 1.5 Distribution per 16-akshara line, and a pace range a generator could target

Population: the 310 anushtubh breath groups of exactly 16 aksharas (one half-verse each). "Excl. pauses" = 16 / (first onset to voice end). "Incl." adds the aligned gap to the next group. [ran]

| | p5 | p10 | p25 | **p50** | p75 | p90 | p95 | min / max |
|---|---|---|---|---|---|---|---|---|
| excl. pauses (aksharas/s) | 3.42 | **3.57** | 3.78 | **3.97** | 4.16 | **4.34** | 4.44 | 3.03 / 4.80 |
| incl. following pause | 3.09 | **3.20** | 3.35 | **3.52** | 3.69 | **3.81** | 3.88 | n/a |

**Pace range, describing this one recording only (not a recommendation):** this singer's lines mostly fall between **about 3.6 and 4.3 aksharas/s excluding pauses (about 3.2 to 3.8 including the pause that follows each half-verse)**, centred on about 4.0 excluding pauses (3.5 including them). Only 10 of 310 lines are under 3.3 and none under 3.0. Using a headline-only subset (260 lines whose group is supported by both models, not patched, first akshara reliable) the mean is 3.951 (CI 3.913-3.988), versus 3.955 on all 310.

### 1.6 Placing the owner's clip measurements next to this

The owner's numbers are quoted as supplied (aksharas per second excluding pauses by `vg_measure.py`); I did not re-measure any generated clip. This recording is one 30-minute chant by one singer, so it is a reference point, not a target.

| Owner's clip type | Owner's figure | Against this recording's 310 lines (excl. pauses) |
|---|---|---|
| Sarvam plain speech | 5.7 | above the fastest line (4.80) |
| Vagdhenu chant voice | 3.4-4.1 | inside the range (p5 3.42 to about p75 4.16) |
| Sarvam slowed | 3.3 | about the 3rd percentile (10 of 310 lines are slower) |
| Tune-layer chant | 2.5-2.9 | below the slowest line (3.03) |

[inferred] "A bit slow" fits the tune-layer clips (4-17% below this recording's slowest line, 27-37% below its median line) and, mildly, Sarvam slowed; it does not fit the Vagdhenu range. Whether a child-friendly app should chant at this recording's pace, or slower for learners, is a product decision this data cannot make.

## 2. Q1 Tempo, drift, matras per second [ran: `rhythm_01_tempo.py`]

- Per breath group (297 groups of at least 12 aksharas, headline subset): mean 3.93 aksharas/s (CI 3.90-3.97), sd 0.31, p10-p90 3.52-4.31; matras/s mean 6.38 (p10-p90 5.86-6.87). All 359 groups: 3.94. By section (headline, mean and CI): invocation 3.86 (9 groups), purva-pithika 3.80 (25), nyasa 3.71 (8), dhyana 3.83 (19), name verses 4.02 [3.98, 4.06] (174), uttara 3.80 [3.72, 3.89] (62).
- Mean matras per akshara = 1.62 overall (9,965 matras / 6,143 aksharas).
- **Drift.** Over the 168 headline name-verse lines (406-1,403 s) the slope is +0.0077 aksharas/s per minute (bootstrap CI -0.0006 to +0.0167, r = 0.13): no evidence of drift. Time-bin means: 3.98, 4.03, 4.03, 3.99, 4.15 (406-1,403 s). Pooled 5-minute windows over all groups: 3.76 (0-300 s, invocation/dialogue/nyasa/dhyana), 3.88, 3.98, 3.98, 3.98, 3.80 (1,500-1,800 s, uttara). The differences between windows follow the section mix; the only within-section test (name verses) shows no significant trend. Over the 30 minutes the pooled window means stay within about 6% of each other (3.76-3.98), following the section mix.
- The slowest voiced material is the speaker labels and prose (nyasa) and long-metre pada groups run by pada; the name verses are the fastest, possibly because they are the most repetitive [inferred].

## 3. Q2 Laghu vs guru [ran: `rhythm_02_weight.py`, `rhythm_07_crosscheck.py`]

Population: anushtubh aksharas that are not pada-final and not last in their breath group, `durationReliable`. Ratios are mean(category) / mean(laghu), bootstrap CI over 3,309 aksharas in breath groups (n laghu 1,503, guru 1,806). Weight is the alignment's metrical `weight`.

### 3.1 Validation of the measure on an easy known contrast

Is the duration measure able to separate laghu from guru in this recording? Yes: the probability that a random guru is longer than a random laghu is **0.991** (psyl); only 0.4% of gurus are shorter than the median laghu. Laghu psyl p5/p50/p95 = 120/160/200 ms; guru 220/280/380 ms. The contrast also holds for the second aligner (below).

### 3.2 Ratios by cause (psyl, durationReliable, anushtubh)

| Category | n | mean ms | median ms | sd ms | ratio to laghu (95% CI) |
|---|---|---|---|---|---|
| laghu (short open) | 1,503 | 157.8 | 160 | 24.8 | 1.00 |
| guru: long vowel | 852 | 279.7 | 280 | 29.0 | 1.77 (1.75-1.79) |
| guru: short vowel + conjunct follows | 522 | 275.2 | 280 | 57.0 | 1.74 (1.71-1.78) |
| guru: short vowel + anusvara | 80 | 274.8 | 260 | 27.7 | 1.74 (1.70-1.79) |
| guru: short vowel + visarga | 105 | 254.7 | 260 | 29.9 | 1.61 (1.57-1.66) |
| guru: long vowel + conjunct | 150 | 355.1 | 340 | 58.2 | 2.25 (2.18-2.31) |
| guru: visarga + conjunct | 47 | 313.2 | 300 | 53.5 | 1.99 (1.88-2.09) |
| guru: long vowel + anusvara | 21 | 367.6 | 360 | 58.1 | 2.33 (2.17-2.49) |
| guru: anusvara + conjunct | 15 | 328.0 | 320 | 35.6 | 2.08 (1.97-2.21) |
| (three further combinations, n = 3-7 each) | | | | | 2.2-3.1, too few |
| **all guru pooled** | 1,806 | 286.2 | 280 | 50.9 | **1.81 (1.79-1.84)** |

Short vowel + final consonant (the `final-consonant` cause) is almost entirely pada-final and is excluded from the body population. A "short vowel + conjunct" guru has no vowel lengthening (see 3.4); its extra time is consonant time.

### 3.3 Sensitivity: the ratio does not depend on the measure, the subset, or the aligner

| Check | laghu ms | guru ms | ratio (95% CI) | n laghu / guru |
|---|---|---|---|---|
| psyl, durationReliable, anushtubh (headline) | 157.8 | 286.2 | 1.814 (1.790-1.837) | 1,503 / 1,806 |
| psyl, all body aksharas, anushtubh | 159.2 | 291.3 | 1.830 (1.800-1.857) | 1,885 / 2,765 |
| psyl, durationReliable, all metres + prose | 158.3 | 287.2 | 1.814 (1.789-1.839) | 1,759 / 2,075 |
| vv (vowel onset to vowel onset), durationReliable | 163.5 | 285.7 | 1.748 (1.726-1.770) | 1,501 / 1,806 |
| orth (orthographic akshara), durationReliable | 183.1 | 260.5 | 1.423 (1.389-1.454) | 1,503 / 1,806 |
| orth, second aligner (Su-srota CTC, own starts only) | 192.8 | 259.9 | 1.349 (1.318-1.380) | 1,364 / 1,942 |
| orth, primary aligner on the same all-body population | 191.3 | 265.2 | 1.386 (1.351-1.415) | 1,885 / 2,765 |
| orth, MMS on a window grid shifted by 5 s | 190.2 | 264.9 | 1.393 (1.362-1.419) | 1,885 / 2,765 |
| **position-matched** (anushtubh positions 0-3, where both weights occur), psyl | | | 1.817 (1.789-1.846) | per-position 1.78, 1.86, 1.77, 1.86 |

Two things follow. (i) The ratio is robust to the aligner (the two aligners differ by 0.04 in the orthographic ratio, 1.35 vs 1.39) and to position (the matched-position ratio equals the pooled one). (ii) **The measure matters more than the data**: the orthographic akshara duration shows only 1.4, because a laghu akshara in front of a conjunct is credited with the next syllable's first consonant and a guru's closing consonant is credited to the next akshara. A teacher or a generator that reads durations off orthographic aksharas will understate the guru:laghu contrast by about 0.4.

### 3.4 What lengthens a guru syllable: the vowel or the consonants? [ran, nuc measure]

Vowel nucleus only (reliable, anushtubh): laghu 94.8 ms; long vowel 199.8 ms (**2.11x laghu**); visarga 187.0 ms (1.97x, the visarga sits inside the nucleus span); long vowel + conjunct 186.7 ms (1.97x); **short vowel + conjunct 106.1 ms (1.12x)**; short vowel + anusvara 89.2 ms (0.94x, the nasal is a separate aligned sound). So in a "short vowel + conjunct" guru the vowel is not held longer; the syllable is longer because the following consonant(s) take time (275 ms against 158 ms in psyl). A long vowel is roughly twice a short vowel in this recording. [inferred caution: the nucleus is one CTC onset spike to the next, 20 ms grid; a laghu vowel is about 5 frames.]

### 3.5 Per metre, per section

Pooled guru/laghu psyl ratio (reliable): anushtubh 1.81 (n 1,503 / 1,806); sragdhara 1.97 (1.89-2.04; n 64 / 56); mandakranta 1.99 (1.85-2.18; 26 / 25); upajati 1.87 (1.68-2.12; 26 / 29); jagati-unidentified 1.84 (13 / 8); prose 1.72 (1.52-1.90; 98 / 109); vamshastha 1.62 and shalini 1.63 (tiny n, the interval is not meaningful). By section, anushtubh only: invocation 1.77 (n 52 / 51), purva-pithika 1.79, dhyana 1.71 (25 / 40), name verses 1.82 (1,003 / 1,248), uttara 1.84. The slow, long metres lean closer to 2.0 (sragdhara, mandakranta) but the n is small and the intervals overlap with anushtubh's upper end; prose looks slightly lower; do not read more than that.

## 4. Q3 Position effects and Q8 template ingredients [ran: `rhythm_03_position.py`]

Regular anushtubh padas only (pathya = odd, even; the 394 aksharas of vipula variants are left out). Both padas (positions 0-7) of the half-verse line.

- **Position barely matters once weight is known.** Residual of psyl after subtracting each weight-category mean (positions 0-6, reliable): between -12.3 and +10.2 ms for every (pada, position), most within +-6 ms with CIs including 0; the largest are odd-pada position 6 (+10 ms, CI 2.8-18.5) and even-pada position 5 (-12 ms, CI -19.5 to -2.2). These are at or below the 20 ms frame, so I treat them as noise-level.
- **Timing by position and weight** (selected cells, mean ms, n): odd pada laghu positions 0-4: 156 (101), 164 (92), 162 (43), 152 (66), 159 (213); odd pada guru positions 0-3, 5, 6: 282, 296, 292, 279, 285, 299; even pada laghu positions 0-1, 3, 4, 6: 157, 157, 152, 158, 158; even pada guru positions 0-3, 5: 277, 300, 281, 288, 279. The pada pattern (position 4 laghu, 5 guru, 6 guru in odd and laghu in even padas) is the metre's, not the singer's.
- **Odd versus even pada** at the same position and weight (9 comparable cells, n >= 30 each): differences -9.4 to +10.8 ms; the CIs of 7 of 9 span zero; the two that exclude zero are both small odd-longer differences (+6.2 ms at position 1 laghu, +10.8 ms at position 2 guru) and a third cell goes the other way (-9.4 ms, position 3 guru, CI -18.8 to +0.3). No consistent odd/even difference beyond about 10 ms. Whole-pada interval positions 0-6: odd 1.73 s (11.7 matras), even 1.55 s (10.6 matras) = 0.148 and 0.147 s per matra (reliable all-7; n 53 and 117).
- **Pada end inside the line** (no pause): pada-final guru 309.8 ms (CI 299.6-320.1, n = 149) versus body guru 290.9 ms (n = 2,558): **about +19 ms (+6.5%)**, small but outside the CIs. Pada-final laghu 171 ms versus body laghu 159 ms (n = 25, CI overlaps). Pada-final syllables are not "pause-bearing": 340 of 350 pada ends have no silence of 0.12 s or more.
- **Line end (half-verse end and verse end).** The last akshara of a breath group runs to the voice end, so only its **start-to-voice-end span** exists: mean 458 ms for guru (CI 443-476; n = 292; median 407, p10-p90 357-628), 437 ms for laghu (n = 10); nucleus onset to voice end 386 ms (n = 299). 95% of these final syllables are guru. Half-verse end 447 ms (n = 154) versus verse end 462 ms (n = 142): no difference worth reading. [inferred] The final syllable is about 1.4-1.6x a body guru, but this includes the decay of the voice down to the drone floor (+-30 ms) and cannot be split into lengthening and ring-out from timing alone (see not-measurable). The 9 line ends inside 32-akshara breath groups (931 ms) each contain a short pause of 0.12-0.30 s inside the interval and are not a syllable duration.

## 5. Q4 Pauses and breath groups [ran: `rhythm_04_pauses.py`]

Terms from the alignment stage: breath group = voiced stretch between pauses of at least 0.30 s; `shortPauses` 0.12-0.30 s inside groups; `microDips` < 0.12 s (probably consonant closures; inferred by the front end). "Breath" is only a duration class: no inhalation is detected anywhere. Pause boundaries are +-0.03 s; durations here are the level-based `durationS`; the aligned gap (next first onset minus voice end) runs about 0.06 s longer.

### 5.1 What follows each structural boundary

| Boundary after the akshara | n | major pause (>= 0.30 s) | short pause (0.12-0.30 s) | none |
|---|---|---|---|---|
| pada end (inside a line) | 350 | 8 | 2 | **340** |
| half-verse end (line end) | 173 | **168** | 3 | 2 |
| verse end | 156 | **151** | 3 | 2 |
| section end | 36 | 34 | 0 | 2 |
| unit end (prose / label) | 15 | 14 | 1 | 0 |
| word boundary inside a pada | 871 | 0 | 3 | 868 |

The 8 pada-end major pauses are all in four long-metre dhyana verses where one breath group is one 19-21-syllable pada. **Padas a and b of a line are run together: no silence of 0.12 s or more at 340 of 350 pada ends.** Short pauses (0.12-0.30 s) total 21 in the whole recording (3.4 per 1,000 aksharas): 11 inside a pada, 2 at pada ends, 7 at half-verse or verse ends, 1 at a unit end; 13 of the 21 precede a word boundary. Micro-dips: 714 (not analysed further).

### 5.2 Pause lengths (median, p10-p90, n)

| Boundary | median s (95% CI) | p10-p90 s | n |
|---|---|---|---|
| half-verse end | 0.44 (0.43-0.45) | 0.39-0.50 | 168 |
| verse end | 0.45 (0.45-0.46) | 0.40-0.52 | 151 |
| section end | 0.49 (0.45-0.52) | 0.38-1.16 | 35 |
| unit end (nyasa prose, labels) | 0.35 (0.32-0.38) | 0.31-0.39 | 14 |
| long-metre pada end | 0.44 | 0.40-0.45 | 8 |
| all 376 major pauses (excl. file start) | 0.45 (0.44-0.45) | 0.38-0.52 | 376 |

- Verse end vs half-verse end (name verses): medians 0.455 vs 0.43 s; paired over 102 verses the verse-end pause is longer by 0.017 s (CI 0.007-0.026; longer in 58% of pairs). Statistically separable, but smaller than the +-0.03 s precision of a pause edge: **in practice the same pause (about 0.45 s) after each line.**
- By section (median of all major pauses): invocation 0.45 (n 11), purva-pithika 0.42 (32), nyasa 0.35 (14), dhyana 0.47 (23), name verses 0.45 (216), uttara 0.45 (79). Pauses are a **near-constant 0.4-0.5 s**; only prose unit ends are shorter (0.31-0.39 s), and section ends can run long (p90 1.16 s, max 2.61 s).
- Pause length is not related to time in the recording (r = 0.09, n = 213) nor to the length of the line just sung (r = 0.07).
- Share of the stretch spent in major pauses: invocation 9.2%, purva-pithika 8.5%, nyasa 7.8%, dhyana 8.3%, name verses 9.7%, uttara 10.0%.

### 5.3 How many half-verses per breath

363 of 376 breath groups hold one line (one 16-akshara half-verse = two padas); **13 hold two** (3 purva-pithika, 1 nyasa, 1 dhyana, 5 name verses, 3 uttara), run together with at most a short pause (7 short pauses sit at half-verse or verse ends across the whole recording; I did not tie them to these 13 groups). In the name verses 210 of 215 groups are one half-verse. Voiced duration of a group (median, p10-p90): name verses 3.99 s (3.67-4.36), invocation 4.09, purva-pithika 4.18, uttara 4.13 (3.16-5.70), nyasa prose 3.14 (2.68-5.51), dhyana long metres 5.08 (4.10-6.31, up to 10.98 s for a 48-akshara group). Longest voiced stretch between pauses in the whole recording: 10.98 s. A singer's breath capacity is not measured here.

## 6. Q5 Timing regime: aksharas, matras, or near-constant? [ran: `rhythm_05_regime.py`]

**A. Within regular anushtubh padas (8 aksharas, so the akshara count is fixed).** D7 = start of the 8th syllable minus start of the 1st (psyl starts; 7 syllables, no final lengthening, no ring-out). n = 433 padas (both end aksharas start-reliable; 615 on all aksharas). Matras in positions 0-6 range 9-13.

| Model (5-fold CV grouped by breath group) | CV RMSE s (433 padas) | CV RMSE s (all 615) |
|---|---|---|
| constant (beat-like) | 0.185 | 0.197 |
| a + b x matras | 0.095 | 0.120 |
| matras through the origin | 0.096 | not run |
| laghu / simple guru / combined guru costs | **0.079** | 0.107 |

- Matra model: slope **0.163 s per matra** (bootstrap CI 0.152-0.173; trimmed 0.160), intercept -0.16 s, r = 0.86 (R2 0.74). A beat-like regime would give slope 0; a per-akshara regime would give slope 0 because the akshara count is fixed here. Neither is supported.
- Tempo-free within-line version (pada 0 minus pada 1 of the same line against their matra difference, 118 lines): slope 0.161 s per matra (CI 0.140-0.181), r = 0.79.
- Note the slope (0.163 s) exceeds the syllable-level guru-minus-laghu difference (0.128 s): in guru-rich padas the **laghu syllables are longer too** (mean laghu psyl 150, 156, 159, 165, 176 ms in padas with 9, 10, 11, 12, 13 matras; guru 282, 285, 283, 296, 296 ms). The extra time is therefore partly a pada-level stretch, not only the weight of each syllable [inferred: could be the tune, or the extra consonant material of heavy padas].

**B. Breath groups of every size (6-48 aksharas, all sections).** D = last akshara start minus first akshara start; groups supported by both models, not patched.

| Model | R2 | CV RMSE s (288 groups, reliable ends) | CV RMSE s (all 346) |
|---|---|---|---|
| constant | 0.00 | 0.989 | 1.010 |
| a + b x (n aksharas - 1) | 0.898 | 0.321 | 0.323 |
| a + b x matras | **0.957** | **0.207** | **0.218** |
| both | 0.957 | 0.211 | 0.220 |

- Slope 0.167 s per matra (intercept -0.42 s); adding the akshara count to the matra model contributes nothing (coefficient -0.001 s per akshara). Coefficient of variation of seconds per akshara 0.080 vs seconds per matra 0.052.
- **Even with the akshara count held at 16** (255 reliable anushtubh half-verses, 296 on all), line duration rises with matras (20-27): slope 0.156 s per matra (CI 0.140-0.174), r = 0.77. The pada result is therefore not an artefact of mixing sizes.
- Verdict: **matra-proportional, about 0.15-0.17 s per matra in this recording; not beat-like and not akshara-count-driven.** [inferred caution] Heavier syllables also contain more sounds (long vowels, closing consonants), so a pure phonetic-duration account and a metrical-clock account cannot be told apart from timing alone.

## 7. Q6 Long metres and prose [ran: sections 1, 3 and 5 scripts; very small n]

- Pace excluding pauses (stretch): sragdhara 3.91 (168 aksharas), mandakranta 3.85 (68), upajati 3.55 (88), shalini 3.35 (44), prose and labels 3.43 (365), nyasa prose 3.51; the anushtubh body 3.85 (5,314). Group-level means (all groups): sragdhara 3.94 (8 groups), upajati 3.56 (4), mandakranta 3.90 (4), prose groups 3.80 (20; median 3.75).
- Pauses: a long-metre breath group is usually one pada of 19-21 syllables; pauses between them are 0.44 s (n = 8), after the whole verse 0.53 s (n = 5), after a half-verse 0.48 s (n = 6) (small n). Prose unit ends: 0.35 s (n = 13).
- Weight ratios: see 3.5 (long metres 1.9-2.0, prose 1.7, every n small).
- Regime: with only 10-19 long-metre groups (17-48 aksharas) and 14-20 prose groups (6-29 aksharas) the same pattern appears (matras R2 0.95-0.99 against 0.92-0.98 for akshara count) but the samples are far too small to separate the two, so I report no separate claim.

## 8. Q7 Shuklambaradharam, the one verse the app shares [ran: `rhythm_06_shukla_template.py`, `rhythm_01_tempo.py`]

Both lines match the app's text exactly (report 15, section 10). Single instance, no CI. Per-akshara table stays under `~/SlokaSteps/ml/msv/analysis/rhythm/shukla_table.json`.

| | line 1 (6.94-11.08 s) | line 2 (11.56-15.65 s) | recording's body: laghu / guru |
|---|---|---|---|
| tempo excl. pauses (aksharas/s) | 3.87 | 3.92 | median line 3.97 |
| laghu mean psyl (n = 7 body each) | 166 ms | 160 ms | 158 ms |
| guru mean psyl (n = 7 body each) | 303 ms | 294 ms | 286 ms |
| pada-end syllable (mid-line, guru) | 260 ms | 360 ms | mean 310 ms, p10-p90 240-420 |
| last syllable, start to voice end | 597 ms (87th percentile of lines) | 547 ms (81st) | median 407 ms, p10-p90 357-628 |
| pause after the line | 0.46 s (66th percentile of 168 half-verse pauses) | - | median 0.44 s |

Pada intervals (pos 0-6, matras): 1.80 s (11), 1.56 s (10), 1.48 s (10), 1.62 s (11), i.e. 0.147-0.164 s per matra, in line with the recording's matra slope. [ran] Tempo and weight timing are typical for this recording, slightly (1-6%) slower on the laghu and guru means; the final syllables of both lines are longer than the recording's typical line end (87th and 81st percentile). It is the opening verse of a long recitation, so it may not represent how the singer treats the same verse elsewhere (it occurs nowhere else here).

## 9. Q8 A descriptive timing template for an anushtubh half-verse

**Descriptive of this one recording (one singer, one tradition). Not a rule, not a target, not a score.** All numbers are medians (p10-p90 of single syllables or lines) from `anushtubh` aksharas with `durationReliable` unless stated. Everything is quantised to 20 ms.

| Element | This recording | Spread (p10-p90) | n |
|---|---|---|---|
| laghu syllable | 160 ms (mean 158) | 140-180 ms | 1,503 |
| guru syllable with one cause (long vowel; short vowel + conjunct / anusvara / visarga) | 280 ms (mean 275-280; visarga 255) = about 1.8 x laghu | 240-320 ms | 1,559 |
| guru syllable with two causes (long vowel + conjunct, etc.) | 340 ms (mean 355) = about 2.2 x laghu | 280-440 ms | 247 |
| pada-final syllable inside a line (guru) | 300 ms (mean 310), about +19 ms on a body guru | 240-420 ms | 162 |
| between pada a and pada b | no pause (340 of 350 pada ends have no silence >= 0.12 s) | | 350 |
| last syllable of the line, start to voice end (ring-out included) | 407 ms (mean 458) | 357-628 ms | 293 |
| pause after a half-verse or verse | 0.44-0.45 s | 0.38-0.52 s | 319 |
| line duration, syllable 1 to start of syllable 16 | 3.58 s | 3.28-3.96 s | 255 |
| tempo of a line | 3.97 aksharas/s excl. pauses (3.52 incl. the pause) | 3.57-4.34 (3.20-3.81) | 310 |
| matra rate | 6.5 matras/s excl. pauses | 5.9-6.9 | 310 |
| between words inside a pada | no pause (868 of 871) | | 871 |

How well do these classes describe the recording's own lines? Cross-validation (5 folds, grouped by breath group; 255 half-verses of 16 syllables with reliable ends; the model fits one cost each for laghu, single-cause guru, double-cause guru and pada-final syllables, then predicts the 15-syllable line interval):

| Predictor | median absolute % error | p90 % error | within 5% | within 10% |
|---|---|---|---|---|
| syllable-class template | **2.4** | 6.1 | **82%** | 98% |
| matras x constant | 3.2 | 7.3 | 69% | 97% |
| constant (mean line) | 5.2 | 11.6 | 49% | 84% |

The fitted per-class costs for the pada-final terms are poorly identified (they are nearly collinear with the other columns); I do not quote them. The single-syllable figures in the table come directly from the aksharas, not from that fit.

Reading for teaching or generation [inferred]: if a generator is to resemble this reciter's rhythm it should (a) keep guru about 1.8 times laghu (not 2.0), with extra length when two causes combine; (b) not insert pauses between padas or words; (c) use one pause of about 0.45 s after each line; (d) give the last syllable of each line a longer tail than a body syllable; (e) hold the pace within about 3.6-4.3 aksharas/s excluding pauses. Whether any of this is wanted for children is a product question.

## 10. Reproduce

```
source ~/SlokaSteps/ml/env.sh
cd /Users/bodas/conductor/workspaces/slokasteps/cambridge/research/pronunciation-ai/scripts/msv
python rhythm_01_tempo.py        # pace, section/metre tables, drift, Shukla, vg_measure.find_pauses on the excerpt (<10 s)
python rhythm_02_weight.py       # laghu/guru by cause and measure (about 2 minutes: bootstraps)
python rhythm_03_position.py     # position table, pada-end, line-end, odd vs even
python rhythm_04_pauses.py       # pauses and breath groups
python rhythm_05_regime.py       # akshara vs matra vs constant, cross-validated
python rhythm_06_shukla_template.py   # Shukla verse and template validation
python rhythm_07_crosscheck.py   # laghu/guru under the second aligner and the shifted grid
```

All write to `~/SlokaSteps/ml/msv/analysis/rhythm/*.json` (aggregates plus the private Shukla per-akshara table; nothing audio). Seed 20261221. `rhythm_common.py` holds the loaders, the psyl derivation and the bootstrap.

## 11. Caveats and what could be an artefact

- **Singing, not speech.** Durations are shaped by the tune. The matra-proportionality and the tight duration clusters (laghu sd 25 ms) may reflect a metronomic melodic setting as much as the language; this recording cannot separate the two. Spoken or Vedic recitation of the same text could behave differently.
- **Aligner.** The reference text, not what was sung, is aligned; 10.6% strict akshara error and 26 manually patched groups (report 15). The headline uses reliable aksharas, and all-akshara numbers are shown beside them; they agree. The acoustic check in report 15 shows CTC starts lead the spectral-flux peak by about 25 ms and are least supported for semivowel/liquid initial aksharas (24%); this biases individual starts, not (to first order) differences of starts. Two aligners agree on the laghu/guru contrast; they share no acoustic ground truth.
- **psyl derivation.** The cluster split relies on the MMS onset time of the second onset character, which neither aligner pair validated individually (only akshara starts were checked). The vv and orth measures are the sensitivity checks and give the same ordering; the ratios differ (1.75-1.81 vs 1.4) for the reason in 3.3.
- **Drone and MP3.** The drone keeps the level above silence-detection thresholds; pauses come from the front end's level-vs-drone-floor detector (+-0.03 s), not from `vg_measure`'s detector. MP3 coding does not move onsets by more than a frame here but was not tested separately.
- **Pause floor.** Major pauses are 0.30 s and above by definition and short pauses 0.12 s and above, so the distribution below 0.12 s is not described; micro-dips are not analysed.
- **Clip comparison.** The owner's figures come from `vg_measure.py`'s level-based detector on short clips; mine from alignment times on a long chant. The excluded-pause definition is as close as possible; residual differences of a few percent (threshold 0.25 vs 0.30 s, lead/trail) are possible and not tested beyond the 0.25 s variant.
- **One reciter, one tradition, 29.8 minutes.** Nothing generalises beyond "this singer's recitation of this text" without further evidence. The MMS_FA weights used by the alignment stage are CC-BY-NC 4.0 (local research only; stated in torchaudio's docstring per report 15); the Su-srota weights have no licence (local analysis only). No code was taken from `prathoshap/sushrota-sanskrit-asr`; no audio, spectrogram or per-syllable table is in the repo.

## 12. Not measurable here

- Whether any pause is a **breath**, or a phrasing choice: no inhalation noise is detected; "breath" is only a duration class.
- **Final lengthening versus ring-out**: the voice-end of a group includes the dying-away; separating them needs an amplitude-envelope model of the decay, which I did not build.
- **Consonant durations** on their own (closure, burst): below the 20-40 ms resolution and not validated.
- Whether this tempo or weight ratio is **"correct"**, preferred, or suitable for children: needs a qualified listener and a child-learning study.
- Whether the laghu/guru contrast would appear in **spoken** recitation, or after the melody is removed.
- Hearing any of it: no audio was listened to.
