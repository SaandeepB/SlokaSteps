# 18 - MSV recording: vowels, nasals, visarga and word endings

Date: 2026-12-23. Stage V of the study "how is a sloka recited" on the privately held M.S. Subbulakshmi Vishnu Sahasranamam recording. One reciter, one tradition (Carnatic-trained singer, melodic stotra chant over a drone, not Vedic svara recitation). Prototype research; nobody has listened to or checked any of this. Nothing here is "the correct pronunciation of Sanskrit".

## Verdict box

| | |
|---|---|
| **Set out to test** | Nine phenomena: inherent a, vowel length and quality, visarga, anusvara, vocalic r, ai/au, final virama consonants, avagraha, om. |
| **What I did** | Built frame tracks on the 48 kHz file (Praat pitch and Burg formants, STFT bands) and ran per-akshara measures on the alignment of report 15. Each measure was checked first on a known contrast in this recording. Headlines use `durationReliable` aksharas, with an all-akshara repeat. Bootstrap resamples recited lines. |
| **Concluded** | **Measurable:** long vowels are about 2.1x short ones (matches R-09 in report 16); e/o/ai/au behave as long vowels; word-final a is as long as medial a and is voiced; an inline visarga adds about 90-105 ms of mostly voiceless time before k, p and sibilants; avagraha adds no extra syllable of time. **Weak or conditional:** formant quality (F1 is captured by the voice harmonics), the echo after a line-final visarga, the nasal-likeness of anusvara. **Not measurable here:** breathiness of visarga or h, place of anusvara, rhoticity of vocalic r (F3), release of final t, whether ai/au glide, om proportions beyond coarse durations. Every number below was printed by a script in `scripts/msv/vowel_*.py`. |

Labels: **[ran]** measured by my scripts; **[read]** from earlier reports; **[inferred]** my reading.

## 1. Method and validation

Frame tracks (`vowel_01_frames.py`): 10 ms grid; Praat pitch with floor 200 Hz and ceiling 600 Hz, used as a voicing flag; Praat Burg formants (ceiling 5500 Hz); STFT band levels (1024-point window). The voice sits near 340 Hz [read: report 02-frontend notes], the same pitch as a drone harmonic.

Validation [ran]:
- **Voicing flag:** 0.00% voiced frames in 14,009 frames of the 378 drone-only major pauses. Voiced frames are therefore voice, not drone.
- **"Vowel present" criterion** (at least 3 voiced frames, at least 80% voiced, level at least 15 dB above the pause floor): passes 99.6% of long-vowel nuclei (n=1,466). It also passes **40.6% of interior sibilant spans (n=64)**, and 43.3% of untrimmed spans (n=476). It therefore cannot reliably reject a short voiceless span at 20 ms alignment resolution. I first tried a looser criterion; it failed worse, 43.3% on sibilants, and I tightened it once. "Present" shares below are upper bounds.
- **Formants:** a/i/u classifier on F1+F2 (grouped 5-fold LDA, n=1,268): accuracy 0.885 against a 0.756 majority baseline. F2 alone gives 0.854. i is separated by F2 (2306 Hz against 1747 for a and 1623 for u), but 80 of 139 u tokens are called a. **F1 is harmonic-captured:** 39% of F1 values lie within 40 Hz of an integer multiple of the voice F0 (340 Hz), against about 23.5% by chance. F1 below roughly 700 Hz is not trustworthy. A spectral-shape classifier (11 bands, level removed) does better: 0.943 against a 0.782 baseline (n=999).
- **Nasal-likeness (spectral shape, grouped CV):** nasal consonant (m, n) against vowel AUC 0.78, against voiced stops 0.75, against semivowels 0.72. A simpler low-frequency murmur measure gives AUC 0.71 against vowels. Moderate, not strong.
- **Breathiness (5-8 kHz minus 0.6-3 kHz, onset against own vowel):** it separates sibilants from voiced non-fricatives (AUC 0.94) but **not h from voiced non-fricatives (AUC 0.49)**. The consonant h in this recording is fully pitch-voiced in its median span (voiced share 1.00, n=65). **Breathiness is not measurable by this measure.**
- **Durations** sit on the 20 ms MMS grid [read: report 15], so medians are multiples of 20 ms. I also give means. A nucleus runs from the vowel onset spike to the next written sound, so before a consonant it includes that consonant's lead-in. For anusvara aksharas it ends at the nasal's own spike, and for an inline visarga the visarga lies inside it.

## 2. Findings

### 2.1 Inherent short a (word-final and medial)

Count: 2,934 a-vowel aksharas, of which 1,168 are medial short-open and 46 word-final short-open and reliable (not group- or pada-final). [ran: `vowel_02_vowels.py`, `vowel_05_sensitivity.py`]
- **Aligned nucleus:** median 100 ms for word-final a (n=56, IQR 100-120) and 100 ms for medial a (n=1,537, IQR 80-100). 100% of final and 99.2% of medial a are at least 40 ms. Short-open final minus medial median difference is 0 ms. Means: 133.5 against 100.8 ms, difference +33 ms [6, 84], so **word-final a is not shorter**. The mean is lifted by pauses that the aligner folds into the next onset interval [inferred].
- **Voicing:** pitch-voiced share is 1.00 median, with at least 90% voiced in 95.7% of final and 99.1% of medial a. "Present" by the criterion above is 44 of 46 final (95.7%) and about 99% medial. Including a before conjuncts: 50 of 56 (89.3%) final, against 98.2% medial.
- **Quality:** final a has lower F1 (739 against 812 Hz; difference -72 [-95, -47]) and higher F2 (1834 against 1744 Hz; +90 [7, 179]). The spectral-shape model trained on medial a/i/u labels 32 of 39 final a as a and 7 as i (medial a recall is about 97%). So final a is somewhat fronted or centralised. This is weak evidence given the F1 problem. Final i is called i 12 of 12.
- **Limits:** the forced aligner must give every written character at least one frame, so a nucleus exists by construction, and a voiced neighbouring consonant could mask a deleted vowel. What the data support: there is a voiced stretch of normal vowel length at word-final a. Hindi-style deletion would remove it, so it is not what this recitation does. Whether a deleted a would be detectable with this method is not shown, because the voiceless-span validation failed.

### 2.2 Vowel length and quality

Open syllables, reliable, not group- or pada-final. [ran]
- **Nucleus mean ratio long/short:** aa/a 2.11 [2.07, 2.16] (means 97 against 205 ms; n=1,214 short, 391 long); ii/i 2.16 [2.08, 2.24] (90 against 194 ms; n=269 and 113); uu/u 2.04 [1.96, 2.14] (89 against 181 ms; n=216 and 60). Pooled median ratio 2.00 (n=1,699 and 564). Medians are 100 against 200, 80 against 200 and 80 against 180 ms. All-aksharas repeat: aa/a 2.13, ii/i 2.18, uu/u 2.04. The intervals are narrow; syllables within a verse are not independent and the grid is coarse, so treat them as indicative. This agrees with R-09 (2.11x) in report 16.
- **Vowel-onset-to-next-vowel-onset ratio** is 1.62-1.75 because the following consonant does not scale. It is independent of how clusters are split.
- **Stable by next consonant** (stop, nasal, sibilant or h, semivowel): a 100 ms against aa 200 ms in every stratum.
- e 200 ms (IQR 180-220, n=121), o 200 (180-220, n=271), ai 200 (200-220, n=21), au 220 (220-235, n=6), aa 200 (200-220, n=391). e, o, ai and au behave as long vowels. Au has n=6.
- **Pada-final control:** a 100 ms (n=18), aa 220 ms (n=13). No pada-final lengthening resolved at this n; rhythm is stage R's.
- **Quality, F1/F2 medians:** aa against a F1 +244 Hz [223, 267], F2 -41 [-57, -29]; ii against i F2 +277 [203, 332]; uu against u F2 -184 [-257, -102]; F1 differences for ii and uu are not significant. A spectral-shape classifier separates a from aa at 0.849 accuracy (balanced n=391 each, chance 0.5). The long vowels are more peripheral, but the a/aa F1 gap may be partly harmonic capture, and the short-vowel windows include more consonant transition. Weak.
- A singing artefact is likely: durations follow the melody and metre, so long = 2x short is what the tune requires as well as what the language does [inferred].

### 2.3 Visarga

**Counts [ran]:** 546 visarga aksharas. 224 are group-final (before a breath pause); 223 have a usable mark spike. Inline visarga: before s/sh: 199; before p/ph: 80; before k/kh: 38; other: 6 (semivowel 3, nasal 1, dental stop 1, plus one). The "inside sandhi" context has too few tokens to measure.

**Group-final (before a pause), n=223 (212 reliable)**
- The aligner places the visarga spike a median 120 ms after the vowel onset (this is almost a template, so "echo" timing is not independent of the aligner). From that spike to the end of the voice the median is **207 ms [188-227]**, **pitch-voiced share 1.00**, level change against the vowel -0.65 dB. A final open vowel measured from the same offset runs 317 ms. So a vowel + visarga syllable is shorter than a plain final vowel, not longer.
- **No unvoiced (h-like) stretch is resolved** at 10 ms steps. The final part is classified as the same vowel class (A/I/U by spectral shape) as the vowel before it in **98.6% (n=222)**; the plain final-vowel tail gives 93.3% (n=30). The spectral change vowel-to-tail is slightly larger with visarga (distance 9.3 against 7.5; AUC 0.67). So the evidence is a voiced, vowel-like continuation: an echo vowel or just a held vowel. They cannot be told apart because the h-measure failed validation. Weak.
- ASR hint: the Su-śrotā decode keeps the visarga in 218 of 223 of these.

**Inline visarga (visarga lies inside the nucleus span)** [ran: `vowel_03`, sensitivity in `vowel_05`]
Nucleus length of the preceding short a/i/u against the same vowel without visarga before the same kind of consonant (reliable; difference of means):

| Next onset | visarga n | control n | difference (ms) | all aksharas |
|---|---|---|---|---|
| k/kh | 11 (03) / 18 (05) | 51 / 67 | +96 [79, 112] / +100 [85, 116] | +86 [52, 108] |
| p/ph | 29 / 31 | 45 / 53 | +104 [89, 116] / +105 [91, 116] | +100 [84, 114] |
| sibilant | 76 / 96 | 78 / 101 | +92 [88, 98] / +91 [87, 96] | +85 [79, 90] |

(The two filters differ only in whether the next akshara must also be duration-reliable.) In all three contexts the last 40% of the nucleus is mostly unvoiced (voiced share 0.2-0.3 against 1.0) and falls 17-19 dB from head to tail (controls 9-13 dB). Before sibilants the tail is high-frequency noise: head-to-tail breathiness delta +30.8 dB against +14.1 (+16.6 [14.5, 18.8]), the voiceless stretch is 55 ms median [IQR 25-75] against 5 ms for controls (n=141 and 102), and the sibilant's own aligned span is not longer (80.8 against 78.2 ms; +2.6 [-2.5, 8.5]). The stretch looks spectrally closer to its own sibilant than to another token of that letter in 68% of cases (n=74; chance 50%). Before k and p the noise rise is small (+3.9 [0.1, 8.1] and +1.4 [-0.9, 3.8]). A lengthened sibilant and a separate h-like segment cannot be told apart here. Sum: the visarga is realised as roughly 0.1 s of extra non-voiced time, not dropped.

**Decode hint** [ran, hint only]: among 224 reliable inline visarga before k/p/sibilants, the decode lacks the visarga in 49. Those cases have a shorter nucleus (median 160 against 180 ms) and, within the sibilant stratum, almost no voiceless stretch (5 against 55 ms; n=19 and 122; AUC 0.17). So the decoder's drops go with acoustically weaker visarga, which is not arbitrary. It still cannot be called proof.

### 2.4 Anusvara

Counts: 211 anusvara. By next onset: semivowel 43, sibilant 52, dental stop 18, labial (p/ph + b/bh) 37, velar (k/kh/g) 22, palatal 14, nasal 17, h 4, group-final 4. [ran: `vowel_03`]
- In the alignment the anusvara has its own m spike; the vowel part before it has median 80 ms (short vowels, n=148). The nasal part (m spike to next akshara start) is 120 ms median [IQR about 105-140] in every context. It is nearly constant, so it reflects the aligner's grid more than any measured contrast. The pitch-voiced share is 1.00. Group-final: 317 ms (n=3 reliable).
- **Nasal-likeness** (spectral-shape probability, validated above at AUC 0.72-0.78): anusvara nasal parts score a median 0.49 (before stops), 0.39 (sibilants), 0.35 (semivowels), 0.31 (nasals). Held-out nasal consonants score 0.18 and vowels 0.07. Against a matched control (the last 120 ms of open long vowels before the same kind of onset), AUC is 0.96 (stops), 0.96 (sibilants), 0.94 (semivowels), 0.91 (nasals). So a nasal-like sound follows the vowel in all contexts including before sibilants and semivowels. Since the validation AUCs are only 0.72-0.78 and the model never saw a nasalised vowel, this is weak evidence for "a nasal murmur or nasalised vowel is present", and **cannot say nasal consonant against nasalised vowel**.
- **Place** (m against n model, grouped CV 0.792, n=144 each): the model's labial probability before velar 0.83 (n=19), palatal 0.32 (n=11), dental 0.76 (n=14), labial 0.86 (n=32). Labial against other stops AUC 0.63. **Place assimilation is not measurable here.**
- Word-final m before a pause: see 2.7.
- The decode drops the anusvara in 10 of 425 (2.4%) [read: report 15], too few to examine.

### 2.5 Vocalic r (121 aksharas; 79 reliable with a nucleus of at least 80 ms, not group-final)

First third F1/F2/F3 636/1783/2989 Hz; last third 560/1821/2994. Reference a: 853/1748/2896; i: 689/2353/3058; u: 693/1617/3030. Per-token a/i/u classification: a 70, u 6, i 3. So the vocalic part sits mid-F2, nearer a and u than i. **Rhoticity is not measurable:** F3 of the consonant r is only 47 Hz below the following vowel's (2891 against 2938 Hz; lower in 66% of 204 pairs), so F3 lowering is not detectable in this recording. F1 below 700 Hz is harmonic-captured. Conclusion: no evidence for an i-like or u-like quality; beyond that, undetermined. [ran: `vowel_02`]

### 2.6 ai and au

Last third minus first third, F2: ai +52 Hz median (n=29), au +69 (n=9); steady vowels: a +14, aa +23, e -102, o +54. ai against a: AUC 0.56 (p=0.28); against aa 0.53; against e 0.71; au against a 0.61 (p=0.27); au against o 0.50. ai starts at F2 2193 and ends at 2277 Hz. Steady vowels drift about as much (median absolute change 70-175 Hz). **A glide is not detected; the measure cannot separate ai or au from steady vowels at this n, so glide against steady is not measurable.** Their duration equals long vowels (see 2.2). ASR hint: au is decoded as o 3 of 15 times [read].

### 2.7 Word-final consonants before a pause (virama t, m)

Group-final: m 47 (40 reliable), t 20 usable of 21, n 3, k 1. [ran: `vowel_03`, `vowel_04`]
- **m:** from the m spike to the voice end 0.39 s median [0.36-0.44]; fully pitch-voiced; level 4.6 dB below the vowel; low-frequency weighting rises by 6.2 dB (AUC 0.84 against plain final vowels). So a long voiced murmur-like closure is present; weak, given the validation.
- **t:** 0.19 s after the spike [0.19-0.21], also fully pitch-voiced in the 50 ms before and after the spike and afterwards; level 5.1 and 8.6 dB below the vowel in the 30 ms before and 50 ms after the spike, then -2.9 dB. Burst measure: median maximum 5-8 kHz rise 4.8 dB per 10 ms against 3.2 for plain finals (AUC 0.74), against 6.1 at real word-initial stops (validation AUC 0.82 against plain finals). The voicing continues, so a voiceless closure is not resolved; the tail may be reverberation or ring-out [inferred]. **Whether final t is released is not measurable.**

### 2.8 Avagraha and vowel sandhi

47 avagraha sites matched by character offset (42 after o, 5 after aa). [ran: `vowel_04`]
- Long o before avagraha (open, reliable, not pada-final, n=19): 202 ms mean against 200 ms for other open long o (n=271); difference +2 [-8, 13]. Vowel onset to next vowel onset 268 against 273 ms (-4 [-15, 8]). An elided short a would add about 100 ms plus its onset. **No extra syllable of time is present: the elided a is absent in duration terms.** This does not show how the o is spoken, and it uses the same text that already omits the a.
- **Vowel sandhi (coalesced long vowel as one vowel):** not measurable. The reference text already contains the sandhi result and does not mark which long vowels arose by coalescence.

### 2.9 Om and "harih om"

Eight om sites (the reference stage tested 10 and judged 8 present). None is flagged reliable. [ran: `vowel_04`]
- The o part is a median 160 ms (range 100-260); the closing nasal part is a median 120 ms (range 100-160; n=6 sites, two have no n spike). Both are fully voiced. An ordinary open long o is 200 ms [180-220]. The aligner spells it o-n; this is a mapping choice. Low-frequency weighting rises from the o to the n part at six sites.
- "Harih om": **no recited line contains "हरिः ॐ"**; the 2.5 s unreferenced stretch at 402.9-405.5 s was tested earlier and not supported [read: report 15]. So no measurement of it is possible.

### 2.10 Decode differences used as hints

Visarga drops (68 of 546) go with acoustically weaker visarga inline (2.3); at line end the decode retains it 218 of 223. Anusvara drops, au to o and a/aa differences were not examined further (rates of 1.8-2.4%).

## 3. Summary table

| Phenomenon | What this recitation does | Evidence | Scope |
|---|---|---|---|
| Word-final inherent a | Kept as a voiced vowel of normal length (median 100 ms, same as medial; slightly fronted) | measured-weak | Tradition-specific: sung stotra; spoken Sanskrit not tested |
| Long against short vowel | About 2.1x (CI 1.96-2.24) in nucleus duration, across a/i/u; e, o, ai, au as long as aa | measured-strong | This recording (tune and metre also shape durations) |
| Quality a against aa and i/u | aa more open (F1 +244 Hz); ii and uu more peripheral | measured-weak | This recording only (F1 tracker limits) |
| Line-final visarga | Voiced, vowel-like continuation, about 0.2 s, shorter than a plain final vowel | measured-weak | This recording only |
| Inline visarga before k, p, s | About 90-105 ms of extra, mostly voiceless time; before s it is noisy | measured-strong (duration), weak (nature) | Likely-general for a perceptible visarga; this recording for the duration |
| Anusvara | A nasal-like sound of about 120 ms follows the vowel in every context; place not resolved | measured-weak; place not measurable | Tradition-specific; duration partly a grid artefact |
| Vocalic r | Mid-F2 quality, nearer a and u; rhoticity undetectable | measured-weak; F3 not measurable | This recording only |
| ai, au | Long duration; glide not detected | not-measurable (glide) | Unknown |
| Final m, t before a pause | m: long voiced murmur; t: release not resolved | weak (m); not-measurable (t) | This recording only |
| Avagraha | No extra syllable time after o | measured-strong (absence of extra duration) | Likely-general |
| Om | o about 160 ms, nasal about 120 ms; none reliable | measured-weak | This recording only |
| h and visarga breathiness | Not measurable | not-measurable | Unknown |

## 4. What matters for narration and what cannot be said

For narration of the app's slokas [inferred]: keep word-final a as a voiced vowel, make long vowels about twice as long as short, and keep an inline visarga audibly present (about 0.1 s before k, p and s). A final visarga may follow with a short vowel-like tail. Sung durations are partly the tune; none of this is a rule of Sanskrit. A listener-checked comparison with the Sarvam output would settle quality questions that formants cannot.

## 5. Limits

1. No ground-truth timing; 20 ms grid; aligner starts are onset spikes (report 15, section 11).
2. The "present" criterion passes 40.6% of voiceless sibilant spans, so present shares are upper bounds.
3. F1 is harmonic-captured at F0 around 340 Hz. Vowel quality comes only from F2 and spectral shape.
4. The nucleus includes the next consonant's lead-in, except for anusvara aksharas.
5. Cluster-bootstrap intervals resample recited lines; verses recur and syllables are not independent.
6. Several comparisons were made; unadjusted intervals and p-values should be read as descriptive.
7. MP3 coding, the drone and reverberation could affect high-frequency and tail measures.
8. Audio, spectra and per-akshara tables stay under `~/SlokaSteps/ml/msv/analysis/vowels/`. MMS_FA weights are CC-BY-NC 4.0 and the Su-śrotā weights have no licence; local research only.

## 6. Reproduce

```
source /Users/bodas/SlokaSteps/ml/env.sh
cd research/pronunciation-ai/scripts/msv
python -I vowel_01_frames.py
python vowel_02_vowels.py; python vowel_03_visarga_anusvara.py; python vowel_04_om_avagraha_finals.py; python vowel_05_sensitivity.py
```
(Scripts 02-05 import `vowel_common.py`, so run without `-I`.) Logs: `~/SlokaSteps/ml/msv/analysis/vowels/log_0{2,3,4,5}.txt`; results JSON `res_02..05.json` in the same folder.
