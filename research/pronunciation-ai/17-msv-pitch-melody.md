# 17 - MSV recording: pitch and melody

Date: 2026-12-21. Stage: PITCH AND MELODY of the study "how is a sloka recited" on the privately held M.S. Subbulakshmi Vishnu Sahasranamam recording (claim prefix P-).
Status: PROTOTYPE research output. One reciter, one performance, one tradition: a Carnatic-trained singer performing a melodic stotra tune over a drone. This is not Vedic svara recitation and nothing here is "the correct pronunciation" or "the correct tune". No listener or qualified musician has checked any of it.

## Verdict box

| | |
|---|---|
| **Set out to test** | What does the voice F0 do over the 29.8-minute recording: which pitch levels, whether there is a recurring per-position contour in anushtubh padas, what happens at pada, half-verse and verse ends, whether pitch follows syllable weight, how long metres and prose differ, whether syllables are steady or ornamented, and what could transfer to plain narration. |
| **What I did** | Ran two independent F0 trackers (Praat autocorrelation, librosa pYIN) over the whole file, measured drone capture on the 378 pauses, kept only frames where both trackers agree, took the median F0 over the central half of each aligned vowel nucleus (4,445 to 5,365 aksharas depending on the question), and analysed 662 eight-syllable anushtubh padas by position against leave-one-out templates and shuffled baselines. Every number below was printed by a script in `scripts/msv/pitch_*.py`. |
| **Concluded** | **The melody is a three-level step tune and it is very regular.** 18% / 51% / 29% of aksharas sit on three levels at about -197, -3 and +78 cents re 340 Hz. In anushtubh each position has one modal level; odd padas (1st, 3rd) are `M H M H M L M H` and even padas (2nd, 4th) are `L M L M M H M M`, and 98.2% of aksharas sit on their position's level. The contour is stable over 30 minutes and across all five anushtubh sections. Pitch does not follow syllable weight once position is known (weight alone explains 0.07% of variance). Cadence: odd padas end one step up (+83 cents), even padas end on the main level; half-verse and verse ends do not differ in pitch. Notes are steps; no glide into a note was measurable and the 95th percentile of within-syllable range on steady notes is 31 cents. **Not measurable here:** which drone pitch is the tonic, the names of the notes, ornament (gamaka) structure below about 25 cents, and whether any of it suits plain narration. One abstract template spec was written (anushtubh only); see section 9, including that `tl_spec.py` currently refuses it on one principled check. |

Provenance labels: **[ran]** = printed by a script, **[read]** = quoted from a document or earlier stage, **[inferred]** = my reading.

## 1. Method and checks that the measurement works

**Inputs [read].** `align/alignment.json` (report 15; the schema is in `ml/msv/notes/align_schema.md`): per-akshara `nucleusStartS` / `nucleusEndS`, `reliable`, position and weight fields. Audio decoded at 16 kHz (trackers) and 48 kHz (drone check). Nothing audio-derived is stored in the repo.

**Trackers [ran: `pitch_01_track.py`].** Praat `to_pitch_ac` (parselmouth), 10 ms step, floor 150 Hz, ceiling 700 Hz, very-accurate mode; librosa `pyin`, same hop and range, frame 2048. 178,581 frames each (pYIN 178,585).

**Drone capture [ran: `pitch_02_validate.py`].** Voice frames = frames inside aligned breath groups (158,217 frames); drone-only frames = 378 major pauses minus 50 ms margins (14,009 frames).

| Tracker | voiced share, voice frames | voiced share, drone-only frames | what it reports in drone-only frames |
|---|---|---|---|
| Praat | 90.5% | **0.04%** (6 frames) | median 170.5 Hz (the 170 Hz drone line) |
| pYIN | 96.7% | **51.9%** | median 226.0 Hz, 5th-95th percentile 169.3-338.7 Hz (it locks on to the drone) |

So the drone captures pYIN, not Praat at these settings. Agreement inside voice groups, both trackers voiced (139,846 frames): 85.6% within 50 cents, 71.9% within 25 cents, 0.5% an octave apart, median absolute difference 12.1 cents, p90 72.4 cents. **Clean track** = both voiced, within 50 cents, inside a breath group, value = mean of the two: 119,754 frames = 75.7% of voice-group frames and 87.0% of frames inside aligned vowel nuclei. [inferred] Because pYIN follows the drone when the voice is absent and Praat does not, a frame where both agree is very unlikely to be drone.

**Independent drone re-measurement [ran].** Averaged spectrum of 140.2 s of pause audio (48 kHz, 0.37 Hz bins, parabolic peak): lines at **113.29 Hz** and **169.91 Hz**, ratio 1.4998 (a fifth). This reproduces the front end's 113.35 and 170.01 Hz within 1 cent and 1 cent. The chant sits at about 340 Hz = 2 x 170.0, so cents below are relative to **340.0 Hz** (called the reference level R); that is an anchor of convenience, not a claim about the tonic (section 8).

**Known-contrast validation [ran: `pitch_05`].** Can the per-akshara measure separate an easy contrast in this recording? Absolute step between consecutive aksharas inside a pada: **100.6 cents median where the template changes level (n = 3,080) vs 11.5 cents where it does not (n = 521, p90 28.2)**. Yes. The within-syllable movement measure is weaker (section 7).

## 2. Pitch set [ran: `pitch_03_akshara.py`]

Per-akshara pitch = median clean F0 over the central half (25%-75%) of the aligned vowel nucleus, needs at least 3 clean frames: 5,365 of 6,143 aksharas (87.3%); 4,480 of them are `reliable`.

| Level | centre (median, cents re R) | approx. Hz (arithmetic from 340 Hz) | share of aksharas (within +-40 cents), all n = 5,365 | reliable-only n = 4,480 |
|---|---|---|---|---|
| low | -196.6 | 303.5 | 18.0% | 18.9% |
| main | -3.4 | 339.3 | 50.8% | 50.7% |
| high | +78.1 | 355.7 | 28.8% | 28.1% |

Frame-level histogram over 76,154 clean nucleus frames gives the same three peaks (-198.7, -3.2, +76.1). The front end's earlier parselmouth look found 302.6 / 339.3 / 353.9 Hz [read: `notes/02-frontend.md` section 7]; this agrees. Intervals: low to main 193 cents, main to high 82 cents, low to high 275 cents. Percentiles of akshara pitch (5/25/50/75/95): -208.7, -23.1, -0.2, +59.1, +91.3; 1st-99th percentile -243 to +103 cents, so the whole chant spans roughly 346 cents (about 3.5 semitones). A small number of aksharas lie between levels (the three +-40 windows cover about 97.7%).

**Drift.** 5-minute medians of the main level: -5.0, -3.5, -4.5, -0.9, -2.6, -4.0 cents. Linear drift of the main cluster over the 30 minutes: **+0.16 cents (bootstrap 95% CI -1.7 to +2.1)**. Low and high clusters are likewise flat (low median -191 to -200, high +74 to +80 across blocks). The front end measured the drone itself drifting -4.9 and -6.7 cents over the recording [read]. The singer's overall level does not drift measurably relative to the 340 Hz reference.

## 3. Per-position contour in anushtubh padas [ran: `pitch_04_template.py`]

Data: 662 padas of exactly 8 aksharas (pada numbers 1:165, 2:165, 3:164, 4:166, plus 2 odd-numbered stragglers), pitch known for 4,611 of 5,296 aksharas. Only 231 padas have all eight positions measured (odd 116, even 115), so all consistency statistics allow missing positions (at least 6 of 8). Pitch is missing most often at position 1 of odd padas (68% measured) and position 2 of even padas (76%); [inferred] pada-initial onsets after a pause and unvoiced onsets.

**Per-position medians (cents re R; n; bootstrap 95% CI of the median; IQR) and the share of aksharas on each level.**

| Pos | Odd padas (a, c): n, median [CI], IQR | levels L/M/H | Even padas (b, d): n, median [CI], IQR | levels L/M/H |
|---|---|---|---|---|
| 1 | 225, -7 [-9, -4], -28..+7 | 15 / 83 / 2% | 283, -197 [-199, -194], -211..-185 | 99.6 / 0.4 / 0% |
| 2 | 281, +77 [75, 80], 65..86 | 0 / 4 / 96% | 253, -1 [-4, 1], -10..+8 | 0 / 99.6 / 0.4% |
| 3 | 318, -2 [-5, 0], -12..+5 | 0 / 100 / 0% | 303, -195 [-196, -193], -202..-183 | 100 / 0 / 0% |
| 4 | 288, +79 [76, 80], 67..87 | 0 / 4.5 / 95.5% | 295, -3 [-5, -1], -11..+5 | 0.3 / 99.3 / 0.3% |
| 5 | 277, -3 [-5, -1], -15..+7 | 0 / 99.6 / 0.4% | 302, -2 [-5, 0], -12..+6 | 0 / 100 / 0% |
| 6 | 304, -198 [-202, -195], -208..-186 | 100 / 0 / 0% | 302, +76 [73, 77], 65..84 | 0 / 2.6 / 97.4% |
| 7 | 312, -2 [-4, 0], -10..+4 | 0 / 100 / 0% | 291, -7 [-9, -5], -16..+1 | 0 / 98.6 / 1.4% |
| 8 | 295, +83 [82, 85], 74..93 | 0 / 0.7 / 99.3% | 282, -8 [-9, -7], -17..-2 | 0.4 / 99.6 / 0% |

Modal level strings: **odd `M H M H M L M H`, even `L M L M M H M M`**, identical for pada 1 and pada 3, and for pada 2 and pada 4. [inferred] The main level reads about 5 cents below R at positions 7 and 8 of even padas (-7 to -8 against about -2); a small, consistent effect near tracker resolution.

**Consistency** (rule fixed before looking: per pada, Pearson r of its measured positions against the leave-one-pada-out per-position median template of the same parity; "consistent" = r > 0.8).

| | odd padas | even padas |
|---|---|---|
| padas tested | 300 | 306 |
| share with r > 0.8 | **89.7%** | **99.3%** |
| median r | 0.989 | 0.993 |
| level-class accuracy (aksharas on their position's modal level) | 96.9% | 99.3% |
| baseline: positions shuffled within each pada (40 shuffles), share r > 0.8 | 6.8% (max 10.3%) | 6.1% (max 9.8%) |
| baseline: opposite-parity template (wrong tune), share r > 0.8 | 0% | 0% |
| baseline: shuffled level-class accuracy / "everything on the main level" | 40.5% / 55.2% | 47.3% / 55.2% |
| sensitivity: only padas with all 8 aksharas `reliable` (n = 61 / 111): share r > 0.8; class accuracy | 85.2%; 97.3% | 100%; 99.5% |

Overall 98.2% of the 4,611 aksharas are on their position's modal level (84 departures). Full padas (all 8 measured) match the exact modal string 80.2% (odd, n = 116) and 93.9% (even, n = 115) of the time. Sensitivity to the F0 source [ran: `pitch_09_sensitivity.py`]: with Praat alone (no agreement gate, coverage 98.3%) the match with the modal pattern is 92.9% (n = 5,206), because tracker errors then count; with the clean two-tracker track it is 98.2% (n = 4,611). (The modal strings were fixed on the clean track, so this is a check on tracker noise, not an independent test.)

**Stability.** Class accuracy by section: invocation 98.6% (n = 144 aksharas), purva-pithika 97.0% (468), dhyana anushtubh 100% (87), name-verses 98.3% (3,013), uttara-pithika 98.2% (899). By 5-minute block: 97.4, 98.5, 98.9, 98.0, 98.0, 98.2%. The tune does not change across the recording.

**Line 2 vs line 1.** Position-by-position median difference (later minus earlier pada of the same parity) is within a few cents everywhere; pitch at pada end: pada 3 minus pada 1 -1.8 cents [-4.4, 2.2], pada 4 minus pada 2 -1.5 cents [-5.9, 1.1]. Every position's difference lies between -4.5 and +4.0 cents (largest in magnitude: odd position 6, -4.5 [-9.7, 2.0]).

**The one systematic departure: laghu-initial odd padas.** Position 1 of odd padas: guru-initial padas are on the main level in 150 of 154 measured cases; laghu-initial padas split **32 low, 35 main, 3 high** (n = 70). The even-pada position 1 is low in 280 of 281 measured regardless of weight. [inferred] Laghu-initial odd padas often take a lower pick-up note; what decides between the two cases is not determined here.

## 4. Cadences [ran: `pitch_05_weight_cadence.py`, `pitch_06_other.py`]

Pada-final akshara (position 8), by pada number (n with pitch; median level; median step from position 7):

| Pada | n | final level (cents re R) | step from position 7 | late third minus early third inside the final nucleus (n) |
|---|---|---|---|---|
| 1 (a, pada end) | 146 | +84.1 | +83.1 (n=140) | -6.7 (81) |
| 2 (b, half-verse end) | 139 | -7.2 | -2.8 (126) | -8.8 (110) |
| 3 (c, pada end) | 148 | +82.3 | +85.9 (139) | -4.5 (87) |
| 4 (d, verse end) | 142 | -8.7 | -3.4 (128) | -5.5 (117) |

- **Pada ends (a, c): a step UP of about 83 cents to the high level, then held.** **Half-verse and verse ends (b, d): hold on the main level** (steps -2.8 and -3.4 cents). So within the tune, the two kinds of cadence differ by direction (odd ends up, even ends level), not between half-verse and verse ends.
- **Half-verse end vs verse end do not differ in pitch** (pada 4 vs 2, section 3). The difference between them, if any, is in timing and pause (rhythm stage), not measurable here as pitch.
- **A small downward drift inside the final syllable**: late-minus-early within the final nucleus is -6.4 cents median (n = 397) against -0.4 cents for non-final nuclei (n = 2,868); difference -6.0 cents, bootstrap 95% CI [-8.1, -4.1]. This is statistically clear but about half the median tracker disagreement (12 cents), so it is a weak finding. For group-final syllables (padas 2 and 4) the nucleus end is the end of the voice including ring-out [read: schema], so this describes the ring-out too. There is no fall to a lower note: the final level is the same note as the penultimate one.

## 5. Does pitch follow syllable weight? [ran: `pitch_05`]

- Weight alone, ignoring position: median guru -0.4, laghu -4.1 cents; R-squared 0.0007 (n = 3,055 guru, 1,556 laghu).
- Position x parity alone explains **88.0%** of the variance of per-akshara pitch (in-sample, n = 4,611); adding weight raises it to 89.9%. Most of the 1.9-point gain comes from the odd-pada position-1 pick-up above.
- Positions where both weights occur in quantity (1-4, anceps position 8 in odd padas): guru minus laghu median differences are small, e.g. odd position 4 +9.8 [3.8, 18.9], even position 4 +4.1 [1.1, 8.6], and other positions' CIs include 0. Departures from the modal level: guru 0.9% (n = 3,055) vs laghu 3.7% (n = 1,556); the excess is the odd-pada position 1.
- Caveat [inferred]: in anushtubh weight is nearly fixed by position at positions 5-7 (pathya or even), so weight and position cannot be separated there; the free positions 1-4 are where weight could matter, and it does not move the note.
- Vowel length is a near duplicate of weight here; it was not analysed separately.

**Finding:** pitch is positional in this tune. The same note is sung on a short or long vowel when it falls at the same place in the pada.

## 6. Long-metre dhyana verses and prose [ran: `pitch_06_other.py`]

| Group | n aksharas with pitch | low / main / high | median (cents re R) | consecutive aksharas changing level |
|---|---|---|---|---|
| anushtubh verses | 4,627 | 20 / 55 / 25% | -2.3 | 83.7% (n = 3,614 pairs) |
| other metres (sragdhara, mandakranta, shalini, vamshastha, upajati, unidentified jagati) | 416 | 18 / 36 / 46% | +23.8 | not computed |
| prose (nyasa, uttara prose, labels), 23 lines | 257 | 16 / 22 / **62%** | +62.8 | **45.5%** (n = 209 pairs) |

By part: nyasa prose 19 / 25 / 56%; dhyana 15 / 41 / 44%; name-verses 20 / 55 / 25%.

- **Prose** is chanted more on the high level than the verses, and changes level less often between aksharas (45% vs 84%). The span (5th-95th percentile -209 to +94) is the same as in verse, so the same three levels are used. [measured-weak: 257 aksharas, 23 lines, tracker coverage in prose not separately checked.]
- **Long metres** reuse the same three levels (the same cluster centres). Pairwise correlation of padas of the same metre and parity (r over positions measured, tested against 2,000 shuffles of positions): sragdhara (8 padas of 21) r 0.45-1.00, 11 of 12 pairs p < 0.05; mandakranta (4 padas of 17) 0.96 / 0.93; shalini (4 of 11) odd 0.95, even -0.29; vamshastha (4 of 12) odd 0.82 (p = 0.08), even 0.00; jagati-unidentified (4 of 12) odd 0.88, even -0.13; upajati (8 of 11) 12 pairs all r 0.64-0.99, all p < 0.05. Pooled 11-syllable padas (shalini + upajati, 12 padas, 30 same-parity pairs): median r 0.82, 57% above 0.8. **Verdict: the long metres have repeated per-position shapes within a verse and between verses of the same metre, but with 2 to 8 padas per metre this is measured-weak, and the even-numbered padas of some metres do not repeat.** Pitch-level strings per pada are in `ml/msv/analysis/pitch/other.json` (private).
- **Odd vs even in long metres runs opposite to anushtubh in the first positions**: odd padas of 11-syllable metres start `L L` (or `L L L`) while anushtubh odd padas start on the main level [inferred, from level strings; not tested statistically].

## 7. Within-syllable movement [ran: `pitch_05`, `pitch_07_plots_checks.py`]

Nuclei with at least 8 clean frames (n = 4,445, median duration 140 ms).

- **Range** (p90 minus p10 of clean F0 inside the nucleus): median 19.3 cents; p90 37.7; **4.7% of nuclei have range >= 50 cents, 1.2% >= 100**. Steady notes (next akshara on the same level, n = 443): median 14.7, p75 20.5, p90 26.8, p95 31.1 cents.
- **Tracker agreement on movement is poor**: slope correlation Praat vs pYIN 0.43, range correlation 0.23, median absolute range difference 24.1 cents (n = 4,445). That is as large as the range itself. The within-syllable measure fails my "separates an easy contrast" test (nuclei before a level change have median range 19.9 vs 14.7 before a same-level akshara; the contrast is small compared with tracker noise). **So steadiness is established only to about +-25 cents; slow or fast ornaments below that, including small gamaka-like movement, are not measurable here.**
- The 207 nuclei with range >= 50 cents are real enough to survive checking: 180 (87%) are confirmed by both trackers (each >= 40 cents). They cluster at positions 1, 2, 5 and 6 of the pada (31, 43, 21 and 19 of 157 anushtubh cases; positions 7 only 2), which are the positions next to the template's large steps (odd 5 to 6 is -200 cents, 6 to 7 +200; position 1 to 2 is the pick-up step). [inferred] These are note changes that fall inside the nucleus window (timing offset of the aligner, or a quick slide); the data cannot separate the two.
- **No glide into a note is visible at nucleus level.** For aksharas whose previous akshara is on a different level (n = 3,053) the first third of the nucleus is displaced toward the previous note by a median -0.2 cents (IQR -10 to +10), the central half by -0.6. So by the start of the nucleus the new note is already reached. A glide, if there is one, happens before the nucleus (in the consonant onset or the previous syllable's end) or is shorter than the analysis can resolve (10 ms frames, 20-40 ms aligner resolution).
- Steady notes are slightly flat-to-falling inside the syllable: median offset from the note level early -0.7, middle -1.8, late -4.6 cents (n = 470).

## 8. What this does and does not say

**Not measurable here**
- **Which drone pitch is the tonic (Sa)**, and therefore the note names of the three levels. Two readings fit every number: Sa = 113.35 / 226.7 Hz with the chant on Pa (the reciting level is 3/2 above 226.7), or Sa = 170 / 340 Hz with the chant on Sa and neighbours a whole tone below and about 80 cents above. A musician listening settles it quickly [read: report 02 section 7]; I cannot.
- Whether the three-level tune is a recognised or standard stotra tune, whether the levels follow a named scale, and whether the 82-cent upper step is a deliberate interval. I have no reference recordings.
- Ornaments (gamaka, vibrato) below about 25 cents range, section 7.
- The pitch of voiced consonants and of syllables the front end could not align; pitch inside the 12.7% of aksharas without 3 clean frames; the recording before 6.9 s and the two unreferenced voiced stretches.
- Any perceptual claim ("sounds high", "sounds sung").

**Artefact risks** [inferred]: (1) the aligner assigns each akshara a time span from CTC onset spikes (20-40 ms grid), so nucleus windows at fast note changes can include the previous note; I used the central half to reduce this; (2) the drone, handled by the two-tracker gate and the pause test; (3) MP3 coding, not tested separately; (4) the singer is singing a composed tune, so all contour is shaped by the music, not the language; (5) the template was derived on the same recording it is tested on (the leave-one-pada-out design removes self-fit but not recording-specific bias).

**What could transfer to plain narration of the app's slokas** [inferred; nothing here tests transfer]:
- A narrow pitch range: this chant spans about 3.5 semitones in total and 90% of aksharas lie within -209 to +91 cents.
- Position-fixed rather than weight-driven pitch, if a tune layer is ever applied: pitch is a function of position in the pada.
- Cadence: odd padas end one step up, even padas end level on the main note; half-verse and verse ends are the same in pitch.
- What cannot be inferred: whether children benefit from any of this; whether the same contour suits metres other than anushtubh; the timing relationship (rhythm stage).

**Repo audio architecture [read: `docs/AUDIO_ARCHITECTURE.md`].** "Bulbul v3 supports pace but not pitch; the adapter rejects a non-zero pitch instead of silently ignoring it." The app's current text-to-speech adapter therefore has a pace control and no pitch control. A melody cannot be asked of Sarvam through the adapter; it could only be imposed by post-processing such as the project's separate tune-layer engine (`scripts/tune/tl_engine.py`). Whether any such post-processing should ever ship is a product decision, not a result of this report.

## 9. Tune-layer spec

The anushtubh contour is consistent enough to write an abstract note template (section 3). Written:

`research/pronunciation-ai/scripts/tune/specs/measured-msv-anushtubh.json` (script `scripts/msv/pitch_08_write_spec.py`), template keys `anushtubh:8:odd` and `anushtubh:8:even`, cents re R rounded to 5:

- odd: `-5, +75, 0, +80, -5, -200, 0, +85`
- even: `-195, 0, -195, -5, 0, +75, -5, -10`

It contains no audio, no F0 trace, no timing table. Its `status` reads "PROTOTYPE. Describes one recording ... needs review by a qualified person ... Private study only: not for shipping." The timing block is copied from the project's placeholder spec, not measured. `tl_spec.targets()` ran on the app's `guru-brahma` text with the spec (in-memory copy) and produced the first pada `-5, 75, 0, 80, -5, -200, 0, 85`, `noteFrom: template:anushtubh:8:odd`.

**Validation result [ran: `pitch_08_write_spec.py`] and a conflict you must decide.** `tl_spec.load_spec()` refuses the file: `provenance.basedOnRecording must be false (no tune may be taken from a human recording in this stage)`. The spec honestly says `basedOnRecording: true`, so I did not set it false and did not edit `tl_spec.py`. With only that flag flipped in an in-memory copy, `validate()` passes and `targets()` runs. The decision for the project: either relax that check for specs that declare a recording-derived origin, or keep this spec as a read-only reference outside the loader. Licence/rights note: the spec is an abstract melodic contour derived from a commercial recording for private study; it should not ship, and whether a traditional-melody-derived template needs separate clearance is not something this stage can judge.

**No trishtubh/upajati template was written.** Upajati has only 12 padas from 2 verses (`uttara-v032`, `v033`); a per-position median over the few padas of each parity put several positions between levels (values such as -110 and +45 cents), which means the padas disagree at those positions. The pairwise correlations are encouraging (section 6) but too thin to publish as a template.

## 10. Claims

IDs P-01 to P-20 are listed with method, n, value, evidence level and scope in the structured output of this stage; the table below is the short form.

| ID | Claim | Evidence |
|---|---|---|
| P-01 | Praat at floor 150 Hz is not captured by the drone (0.04% voiced in 14,009 pause frames); pYIN is (51.9%). | measured-strong |
| P-02 | The two trackers agree within 50 cents on 85.6% of 139,846 voiced frames; the clean track covers 87.0% of nucleus frames. | measured-strong |
| P-03 | Independent drone lines 113.29 and 169.91 Hz, ratio 1.4998. | measured-strong |
| P-04 | The voice uses three levels at -197, -3, +78 cents re 340 Hz (18 / 51 / 29%, n = 5,365). | measured-strong |
| P-05 | Range -243 to +103 cents (1st-99th percentile); the main level does not drift (+0.16 cents / 30 min, CI -1.7 to 2.1). | measured-strong |
| P-06 | Odd anushtubh padas follow `M H M H M L M H`; 89.7% of 300 padas have r > 0.8 with the template against 6.8% shuffled. | measured-strong |
| P-07 | Even anushtubh padas follow `L M L M M H M M`; 99.3% of 306 padas have r > 0.8 against 6.1% shuffled. | measured-strong |
| P-08 | The pattern is stable across all five anushtubh sections and the six 5-minute blocks (97.0-100%). | measured-strong |
| P-09 | Laghu-initial odd padas start low in 32 of 70 cases; guru-initial odd padas start on the main level in 150 of 154. | measured-strong |
| P-10 | Odd pada ends step up 83 cents and hold; even pada ends hold on the main level. | measured-strong |
| P-11 | Half-verse end and verse end do not differ in pitch (-1.5 cents, CI -5.9 to 1.1). | measured-strong |
| P-12 | A small fall of about 6 cents inside the final syllable (CI -8.1 to -4.1, n = 397 vs 2,868). | measured-weak |
| P-13 | Pitch is positional, not weight-driven (weight alone R-squared 0.0007; position explains 88.0%). | measured-strong |
| P-14 | Prose sits mostly on the high level (62%) and changes level less often than verse (45% vs 84%). | measured-weak |
| P-15 | Long metres repeat per-position shapes within metre, weakly (2 to 8 padas each; upajati 12 of 12 pairs r >= 0.64). | measured-weak |
| P-16 | Notes are steps (100 vs 11.5 cents between aksharas); no glide into a note visible at nucleus level. | measured-strong |
| P-17 | Steady notes stay within about 31 cents (95th percentile of range); 4.7% of nuclei show >= 50 cents range, 87% of those confirmed by both trackers. | measured-weak |
| P-18 | Ornaments below about 25 cents and the tonic identity are not measurable here. | not-measurable |
| P-19 | Transfer to narration, and children's benefit, are not measurable here; the Sarvam adapter has no pitch control. | not-measurable |
| P-20 | An abstract anushtubh template spec was written; the loader refuses it on one provenance check. | n/a (process) |

## 11. Files and commands

Private data (not in the repo), `~/SlokaSteps/ml/msv/analysis/pitch/`: `f0_praat.npz`, `f0_pyin.npz`, `voice_f0.npz`, `akshara_pitch.json`, `pitch_set.json`, `template.json`, `weight_cadence.json`, `other.json`, `validate.json`; plot `~/SlokaSteps/ml/msv/plots/pitch_set_and_template.png`.

Scripts (`research/pronunciation-ai/scripts/msv/`), run in order after `source ~/SlokaSteps/ml/env.sh`:

```
python -I pitch_01_track.py            # both trackers, about 2 minutes
python -I pitch_02_validate.py         # drone capture, agreement, clean track, drone lines
python -I pitch_03_akshara.py          # per-akshara pitch, pitch set, drift
python -I pitch_04_template.py         # anushtubh per-position template, consistency, baselines
python -I pitch_05_weight_cadence.py   # weight, cadence, movement
python -I pitch_06_other.py            # long metres, prose, glide-in, final fall
python -I pitch_07_plots_checks.py     # private plot, large-movement check
python -I pitch_08_write_spec.py       # writes and validates the tune spec
python -I pitch_09_sensitivity.py      # Praat-only sensitivity
```

Randomness uses seed 20261221. Rights: audio, F0 arrays, plots and per-akshara pitch stay under `~/SlokaSteps/ml/msv`; this report holds only aggregate statistics. The MMS_FA weights used by the alignment stage are CC-BY-NC 4.0 and the Su-srota weights are unlicensed: local research only [read: report 15]. This is one tune by one reciter and must not be presented as the right way to recite.
