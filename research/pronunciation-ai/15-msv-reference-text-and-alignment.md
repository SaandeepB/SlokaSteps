# 15 - MSV recording: reference text, as-recited text and per-akshara alignment

Date: 2026-12-21 (resumed and completed; the first attempt of 2026-12-12 was cut off by an account credit limit, not by a technical failure).
Stage: ALIGNMENT of the study "how is a sloka recited" on the privately held M.S. Subbulakshmi Vishnu Sahasranamam recording.
Status: PROTOTYPE research output. One reciter, one tradition (a Carnatic-trained singer performing a melodic stotra chant, not Vedic svara recitation). No listener or qualified Sanskrit reader has checked any of it.

## Verdict box

| | |
|---|---|
| **Set out to test** | Can the 29.8-minute recording be aligned to a reference text closely enough (per akshara) that downstream stages can measure syllable durations, pauses, pitch and pronunciation, and how much of the alignment can be trusted? |
| **What I did** | Inspected the unfinished first attempt, found it complete up to `fine.json`, and re-ran its steps 03 (as-recited plan) and 05 (fine alignment) to prove they are deterministic and final. Both outputs reproduced byte-for-byte in content (only the timestamp differs). Then I added the missing steps: an acoustic check of the two aligners that uses neither model (06), the combination into the delivered files with a pre-declared reliability rule (07), and the QA (08). |
| **Concluded** | **Usable, with limits.** 6,143 aksharas aligned in 376 breath groups (88.3% of the recording's duration). 5,116 (83.3%) pass the reliability rule; 4,367 (71.1%) are also "duration reliable" (the akshara and its successor both reliable). The two aligners agree on akshara starts with a median absolute difference of 20 ms (p90 80 ms, p95 100 ms) over all aksharas. Good for aggregate syllable-duration statistics (hundreds of syllables, durations of roughly 100-450 ms). **Not** good for claims about single consonants or anything below about 60 ms, and there is no ground-truth timing to prove accuracy (see "What this QA cannot show"). |

Provenance labels used below: **[ran]** = measured by a script this stage; **[read]** = taken from a document or earlier stage's notes; **[inferred]** = my reading.

## 1. Resume: what was found and what was reused

| Item | State found | Check done now |
|---|---|---|
| `reference_addenda.json`, `addenda_raw/` | present; one extra line (the twelve-syllable Vasudeva mantra) fetched from English Wikipedia (CC BY-SA 4.0 per its stated terms, revision 1355556797) | [read] script and file |
| `coarse_susrota.*`, `coarse_mms.*` | present | [read]; not re-run |
| `mms_emissions_lp28.f16.npy` + meta | present, MMS_FA weights already cached; CPU cross-check in the meta: 2,997 frames, 0 frames with a different argmax, max probability difference 5e-05 | [read] |
| `mms_emissions_lp28_shift5*` | A **deliberate robustness check**, not a leftover: `align_05_fine.py` loads it as `Mms("_shift5")` and writes `mmsAltStartS`; `align_02_mms_emissions.py` documents `--offset-s 5 --tag _shift5` as "second grid, for the placement check". I call it **B'** and use it as reliability rule R3. It is a stability check of one model, not a third aligner. | [read] code |
| `mms_roman_profile.json` | the measured Devanagari-to-roman profile (section 4) | [read] |
| `recited_plan.json`, `as_recited.json` | final: re-running `align_03_recited.py` reproduced both files exactly (only `generatedAt` differs) | [ran] |
| `fine.json` | complete (376 breath groups, 6,143 aksharas). The first attempt wrote it one second after its last edit of the script, so I could not tell whether the saved file matched the final code. Re-running `align_05_fine.py` gave identical aksharas. I then extended it to also store per-character MMS onsets (`mmsChars`). | [ran] |
| report, `alignment.json/csv`, `pauses.json`, `decode_differences.json`, QA | **absent** | written now |

Not re-run (inputs trusted from the first attempt, output files inspected): `align_00`, `align_01` (both streams), `align_02` (both grids), `align_04`.

## 2. Reference text, sources and terms [read from the reference stage's notes]

The reference is the *traditional superset* built by the previous stage from fetched pages, never typed from memory. It is a prototype research text, not an official or definitive one.

| Witness | URL | Stated terms (as recorded by the reference stage) |
|---|---|---|
| A (base) | sa.wikisource.org page of the Vishnu Sahasranama stotra, revision 413443 | Creative Commons Attribution-Share Alike 4.0 (site licence from the API). Its own note says it was converted from the Sanskrit Documents ITRANS file, so it is not independent of sanskritdocuments.org, whose current terms restrict automated ingestion. Whether the Wikisource copy was posted with permission could not be established. |
| B | stotranidhi.com/hi/sri-vishnu-sahasranama-stotram-in-sanskrit/ | no licence; copyrighted footer; comparison witness only |
| C | sa.wikisource.org Mahabharata 13-254 | CC BY-SA 4.0; comparison only |
| D | swami-krishnananda.org/vishnu/ | no licence; copyright footer; comparison only |
| Addendum | en.wikipedia.org "Om Namo Bhagavate Vasudevaya" | CC BY-SA 4.0 |

All fetched text stays under `~/SlokaSteps/ml/msv/text` and `align/`; none is in the repo. The MMS_FA weights: torchaudio's own docstring for `torchaudio.pipelines.MMS_FA` [read, this stage] says they are published by the MMS authors under "CC-BY-NC 4.0 License", link `https://github.com/facebookresearch/fairseq/tree/100cd91db19bb27277a06a25eb4154c805b10189/examples/mms#license` (I did not re-fetch that page). Local research only. The Su-srota weights have no licence: local analysis only, never shipped. No code was taken from `prathoshap/sushrota-sanskrit-asr`.

## 3. What is in the recording (the "as recited" text) [ran: `align_03_recited.py`, from `as_recited.json`]

Method (written before the fine alignment): a dynamic-programming alignment of the Su-srota greedy akshara stream to the reference, allowing line jumps at a fixed price (coarse DP: 6,001 decoded aksharas; 5,939 paired with reference aksharas, of which 5,450 exact and 438 near; 16 jumps). The result became a per-breath-group plan, then was repaired and tested with a "support" measure (share of a text's aligned targets that are the top non-blank output of the model on some frame). Support thresholds were calibrated on 189 groups whose text is not in doubt, by forcing a wrong line (the line of the group 7 places later) onto the same frames: Su-srota threshold 0.688 (correct-text minimum 0.75 on the last half; wrong-text maximum 0.545), MMS threshold 0.723 (correct minimum 0.667, wrong maximum 0.696 on the last half; the two ranges overlap in that tail, so the threshold is a midpoint, not a clean separator).

Outcome:
- 378 breath groups; 376 carry text; 373 supported by both models, 3 by one model only (272.9-274.4 s heading, 1346.7-1350.8 s, 1722.3-1723.9 s); none by neither.
- 381 recited line instances, 6,143 recited aksharas (12 from the addendum, 27 with a witness reading instead of the base wording). 203 of the 270 reference units are recited; two are recited three times (`nama-v108`, `uttara-v027`). First occurrences follow reference order.
- 26 manual "patches" (breath groups where the Su-srota decoder was silent or garbled; each formulated by reading the two decodes) were all accepted by the support rule. They are the weakest part of the plan: inside them the decode agrees poorly with the text by construction (section 6).
- OM: 10 sites tested; 8 judged present, 2 absent by the pre-declared rule (the aligner tries several spellings; this is not a statement about how OM is pronounced).
- Two stretches with voice but no text supported by either model are marked **unreferenced**: 3.647-6.147 s (2.5 s, before the first verse; the hypothesis "an opening OM" was tested and not supported) and 402.928-405.507 s (2.58 s; the hypothesis "the formula 'hari om'" was tested and not supported). What is sung there is not determinable here.

Sections present (recited order): invocation verses (`inv-v001`, `inv-v003` to `inv-v006`; `inv-v002` is not recited) and the invocation prose line; the purva-pithika dialogue (speaker labels and verse units `purva-v001` to `purva-v016`); the nyasa prose (`nyasa-p01` to `nyasa-p15`); dhyana (`dhyana-l01`, verses `v001`-`v007`, with the Vasudeva mantra inserted between `v002` and `v003`); the 107 anushtubh name-verses `nama-v001`-`v107`, the refrain `nama-p01`, then `nama-v108` three times; the uttara-pithika verses `uttara-v001`-`v033` with speaker labels and short prose lines, ending with `uttara-v033` ("kayena vacha ... narayanayeti samarpayami"). Not recited: the reference's separate closing and alternate-closing sections (25 verses), the 23 long nyasa prose lines beyond `nyasa-p15`, and most headings and labels (only a few speaker labels are recited).

## 4. The two aligners

**Common frame.** Each breath group (voiced stretch between front-end pauses of 0.30 s or more) is aligned on its own frames, group start minus 0.24 s to group end plus 0.24 s. Both aligners use `torchaudio.functional.forced_align`. Both are CTC models: a target is emitted on one or a few frames near the start of its sound, so a target's first frame is used as the **onset time** of its sound, and a sound lasts until the next onset. No acoustic boundary detection is involved. An akshara therefore starts at the onset of its first *written* sound and ends at the next akshara's start; the last akshara of a group ends where the voice dies away (front-end `extStartS`).

**Aligner A: Su-srota CTC emissions (40 ms frames).** Each group's text is tokenised with the model's own SentencePiece model (the word-initial and word-internal twins of a piece are scored together because the reference's spacing need not equal the model's). A piece can begin inside one akshara and end inside the next (for example a vowel sign plus the next consonant); such pieces are cut at the akshara boundary and the parts aligned as separate targets. The model emitted the merged piece, so these parts are sub-threshold: the akshara is tagged `ctcStartKind = "split"` (997 aksharas, 16.2%) versus `"own"` (5,146). An akshara spread over several pieces starts at its first piece.

**Aligner B: torchaudio MMS_FA (wav2vec2, 20 ms frames, romanised characters).** Dictionary read from the bundle: `- a i e n o u t s r m k l d g h y b p w c v j z f ' q x` (27 symbols plus blank). A deterministic Devanagari-to-roman mapping (`align_roman.py`) starts from a base profile (long vowels doubled, aspirates with h, ...) and each alternative spelling was kept only if the model's own total forced-alignment log-likelihood rose by at least 20 nats and 0.2 nats per affected akshara, tested on 313 reconciled single-line groups (5,334 aksharas). Nine alternatives were adopted (41 trials): retroflex stops doubled (tt, tth, dd, ddh), the retroflex sibilant and palatal sibilant both spelled s, palatal stops spelled c / ch, velar nasal spelled m, vocalic r spelled r, and a visarga *inside* a line dropped (line-final visarga written h; +1,397 nats, the largest gain). OM is tried as `om`, `on`, `o`. Per-character onsets give, inside each akshara, the onset-consonant span [`startS`, `nucleusStartS`) and the vowel-nucleus span [`nucleusStartS`, `nucleusEndS`), where the nucleus ends at the onset of the next written sound. The character-level onsets are stored as `chars`. The mapping is a spelling for an aligner, not a transliteration standard and not a claim about pronunciation.

**Primary aligner = B (MMS).** Rule declared before any downstream statistic: B is primary unless the acoustic check shows it is worse than A. It did not (section 5), so `startS` = B's start.

## 5. Acoustic check of the aligners that uses neither model [ran: `align_06_acoustic_check.py`, 6,143 aksharas, seed 20261221]

Envelope: log-mel spectral flux (64 bands, 150-6000 Hz, 5 ms hop). For each aligner I averaged the envelope at start time + d for d from -200 to +200 ms and compared with the same average at start times shifted by +-0.37 s (control).

| Start-time list | n | Peak offset of the profile | Peak / control | Nearest flux peak within 30 ms (random times: ~55%) |
|---|---|---|---|---|
| A, "own" starts | 5,146 | +45 ms | 1.34 | 62.8% |
| A, "split" starts | 997 | no peak (maximum at the window edge, -200 ms) | 1.23 | 53.1% |
| B (MMS) | 6,143 | +25 ms | 1.53 | 71.7% |
| B' (MMS, grid shifted 5 s) | 6,143 | +25 ms | 1.53 | 71.7% |

Reading [inferred]: B's starts sit closest to flux peaks and with the sharpest profile; A's "split" starts carry no measurable acoustic onset information at all, and A's "own" starts lag B by a measured median of 20 ms. The offsets (+25 ms for B) show that all CTC onset spikes precede the point of maximal spectral rise; because a flux peak is the moment of fastest rise, I cannot say what part of the 25 ms is aligner lead and what part is the definition of the flux peak. A constant lead cancels in durations (a difference of two starts); a lead that depends on the sound does not. By first-consonant class the B profile peak is at +25 ms (nasals, voiced stops), +30 ms (voiceless unaspirated stops), +35 ms (aspirated), +45 ms (sibilants and h), and for semivowels/liquids (1,488 aksharas, 24%) there is **no usable peak** (smooth glides have no flux onset). So class-dependent timing differences of up to about 20 ms are possible, and a comparison of durations across onset classes is confounded at that scale; and for y/r/l/v-initial aksharas the start time is the least supported.

First akshara of each breath group against the front end's voice-resumes level crossing: A (own, n=355) median -8 ms, mean absolute 32.9 ms; B (n=376) median +22 ms, mean absolute 30.6 ms. Neither is better on this landmark.

Internal validity of the onset/nucleus split [ran: `align_08_qa.py`]: median onset span (start to vowel onset) by number of onset consonants, on duration-reliable non-final aksharas: 0 consonants 0 ms (n=67), 1 consonant 60 ms (n=3,040), 2 consonants 160 ms (n=876), 3 or more 220 ms (n=48). It rises with the number of consonants as it should; this shows consistency, not accuracy. Note 60 ms for one consonant is only three MMS frames.

## 6. Reliability rule (fixed before any statistic on the chant was computed)

`reliable` is a TIMING flag. It does not say the pronunciation is right. An akshara is reliable iff all of:

| Rule | Condition | Aksharas failing | Failing only this rule |
|---|---|---|---|
| R1 | breath group text supported by both models | 24 | 13 |
| R2 | \|A start - B start\| <= 60 ms | 825 | 773 |
| R3 | \|B start - B' start\| <= 40 ms | 63 | 33 |
| R4 | primary duration >= 40 ms | 8 | 0 |
| R5 | Su-srota decode matches the akshara exactly or nearly (substitution: 20 fail; missing from the decode: 158 fail) | 178 | 151 |

The 60 and 40 ms tolerances were chosen after seeing only the aggregate A-B disagreement printed by `align_05_fine.py` (p90 80 ms, p95 100 ms) and before any per-akshara flag or chant statistic was computed. They are 1.5 Su-srota frames and 3 MMS frames. `durationReliable` additionally requires the next akshara in the group to be reliable (a duration is a difference of two starts); the last akshara of a group needs only itself, but its end is the front end's voice end, not an aligned start.

## 7. QA numbers [ran: `align_08_qa.py` -> `qa.json`; all counts over the 6,143 aligned aksharas]

### 7.1 Decode versus reference

The reference text was chosen *using* the decode, so this is the agreement of the decode with the chosen text, not an independent word error rate. Per breath group the decoded aksharas were aligned to the reference aksharas (spelling-neutral keys: class-nasal + homorganic stop equals anusvara, final m equals anusvara). Strict error = (near + substituted + missing + inserted) / reference aksharas; lenient treats "near" (aspirate / retroflex / sibilant class or vowel-length differences) as a match.

| Subset | n | exact | near | substituted | missing | inserted | strict % | lenient % |
|---|---|---|---|---|---|---|---|---|
| **All** | 6,143 | 5,510 | 455 | 20 | 158 | 16 | **10.56** | 3.16 |
| without patched groups | 5,764 | 5,292 | 417 | 18 | 37 | 15 | 8.45 | 1.21 |
| patched groups only | 379 | 218 | 38 | 2 | 121 | 1 | 42.74 | 32.72 |

Per part (strict / lenient %): invocation 4.09 / 1.75 (n=171); purva-pithika 8.05 / 2.43 (534); nyasa 10.64 / 2.13 (188); dhyana 11.03 / 2.11 (426); addendum 41.67 / 25.00 (12); name-verses ("nama") 10.13 / 2.23 (3,535); uttara-pithika 13.23 / 6.50 (1,277). By position in the recording (0-300 s, 300-900, 900-1500, 1500-1786 s): strict 8.73, 8.71, 11.14, 15.26; lenient 2.23, 1.20, 3.07, 8.63. The decode degrades in the last five minutes, consistent with the front end's own finding. Per-section figures are in `qa.json`.

### 7.2 Reliable share

Overall **5,116 / 6,143 = 83.28%**. Per part: invocation 84.8%, purva-pithika 83.9%, nyasa 85.6%, dhyana 88.0%, addendum 66.7% (n=12), name-verses 84.4%, uttara-pithika 77.8%. Sections with a poor share (small n): `s35-uttara-prose` 1 of 14, `s44-uttara-label` 0 of 6, `s18-dhyana-label` 0 of 2, `s23-nama-verse` (the three repetitions of `nama-v108`) 55 of 96 (57.3%). By start kind: "own" 4,383 / 5,146 (85.2%), "split" 733 / 997 (73.5%). Only 26 of 376 breath groups have every akshara reliable, so statistics that need whole lines will lose most lines; per-akshara statistics lose 17%. `durationReliable`: 4,367 / 6,143 = 71.09%. Reliable aksharas cover 1,279.8 s, 81.2% of the aligned akshara seconds.

### 7.3 Disagreement of the aligners (signed A minus B, absolute in ms)

| Quantity | n | median signed | median abs | p90 abs | p95 abs | p99 abs | within 20 ms | within 60 ms |
|---|---|---|---|---|---|---|---|---|
| start, all | 6,143 | -20 | 20 | 80 | 100 | 140 | 58.3% | 86.6% |
| start, A "own" | 5,146 | -20 | 20 | 80 | 100 | 140 | 62.1% | 88.5% |
| start, A "split" | 997 | -40 | 40 | 100 | 100 | 140 | 38.7% | 76.5% |
| end (non-last aksharas) | 5,767 | -20 | 20 | 80 | 100 | 140 | 58.7% | 86.4% |
| B' minus B start | 6,143 | 0 | 0 | 0 | 20 | 60 | 98.6% | 99.3% |
| start, reliable only (60 ms cap by construction) | 5,116 | -20 | 20 | 60 | 60 | 60 | 67.7% | 100% |

The values are multiples of 20 ms because both time grids are coarse (A 40 ms, B 20 ms). A starts a median 20 ms earlier than B. The B-B' agreement shows that B is stable under a change of window grid; it says nothing about accuracy, because both use the same model.

### 7.4 Duration sanity of the primary timings

Akshara durations (ms) percentiles 1/5/25/50/75/95/99: all 100 / 140 / 160 / 240 / 300 / 440 / 739; excluding the last akshara of each group 100 / 140 / 160 / 240 / 300 / 420 / 460. 0.1% are under 40 ms. Last aksharas of groups are longer because their end is the voice end including any final ring-out (99th percentile 739 ms): treat them separately. `nucleusOk` (monotone start <= vowel onset <= nucleus end <= end) is true for 99.8%. Mean rate inside breath groups of 12 or more aksharas: 3.94 aksharas/s. Median MMS posterior of an akshara's weakest character is 0.69 (10th percentile 0.05): the MMS emissions are low-confidence on a tenth of aksharas, which I infer (not tested) is the main reason for R2/R3 failures; median Su-srota posterior 0.95.

### 7.5 Twenty random spot checks (seed 20261221; window +-0.8 s around a random time; `qa.json` has the full text of each)

Expected = aksharas whose primary start falls in the window; "Su" = share of those expected aksharas whose text also appears in the Su-srota decode of the same window; "MMS" = similarity ratio between MMS's greedy character decode of the window and the expected roman text; "rel" = share of the window's aksharas flagged reliable.

| time s | line | Su | MMS | rel | note |
|---|---|---|---|---|---|
| 93.42 | purva-v004.1 | 1.00 | 1.00 | 0.75 | |
| 122.12 | purva-v007.1 | 1.00 | 1.00 | 0.67 | |
| 148.56 | purva-v010.1 | 1.00 | 0.87 | 1.00 | |
| 312.89 | dhyana-v002.2 | 1.00 | 0.97 | 1.00 | |
| 364.53 | dhyana-v005.2 | 1.00 | 0.88 | 1.00 | |
| 374.53 | dhyana-v006.2 | 0.67 | 0.91 | 0.83 | window edge |
| 616.30 | nama-v024.1 | 1.00 | 0.93 | 0.67 | |
| 858.48 | nama-v050.2 | 0.67 | 0.00 | 0.83 | Su-srota decodes other letters; MMS greedy empty |
| 1066.00 | nama-v073.2 | 0.57 | 0.59 | 1.00 | both decoders weak |
| 1191.69 | nama-v087.2 | 1.00 | 0.92 | 0.86 | |
| 1315.67 | nama-v102.1 | 1.00 | 0.84 | 0.67 | |
| 1322.46 | nama-v102.2 | 0.71 | 0.77 | 0.71 | |
| 1349.92 | nama-v105.2 | 0.80 | 0.96 | 0.00 | one-model-supported group |
| 1365.56 | nama-v107.2 | 1.00 | 0.97 | 1.00 | |
| 1434.99 | uttara-v004.1 | 0.83 | 0.82 | 0.50 | |
| 1486.21 | uttara-v009.2 | 1.00 | 0.38 | 0.71 | MMS greedy nearly empty |
| 1543.84 | uttara-v016.1 | 1.00 | 0.80 | 0.80 | |
| 1551.98 | uttara-v016.2 | 1.00 | 0.71 | 0.67 | |
| 1598.75 | uttara-v021.2 | 0.67 | 0.64 | 0.83 | |
| 1610.39 | uttara-v022.2 | 0.00 | 0.80 | 0.00 | patched group; Su-srota decode empty |

Means: Su 0.846, MMS 0.788. What this shows: in most windows the expected text is what both models decode there. What it does not show: that a boundary is within 20 ms. It does show that the decode is weakest in the last third of the recording and in a few mid-recording windows, matching the reliability map.

### 7.6 Time that could not be aligned, or not reliably

- Not aligned at all: 3.647-6.147 s and 402.928-405.507 s (unreferenced, voice present); 0-3.6 s and the file's silent head; breath groups total 1,576.2 s, i.e. 88.3% of the 1,785.84 s recording lies inside an aligned group (the rest is pauses and the two unreferenced stretches).
- Supported by one model only: 272.938-274.368 s, 1346.738-1350.757 s, 1722.288-1723.947 s.
- 797 runs of unreliable aksharas; 15 runs of four or more (122 aksharas, 31.9 s): `purva-v009.1` 140.1-141.4 s; `nama-v065.1` 989.5-991.0; `nama-v105.2` 1346.7-1350.7; `nama-v107.2` 1367.1-1368.9; `nama-p01.1` 1371.0-1372.3; `nama-v108.1` at 1375.8, 1385.9 and 1395.2 (the three repetitions); `uttara-v022.2` 1609.1-1611.2; `uttara-v024.2` 1637.0-1638.3; `uttara-v025.2` 1651.1-1653.4; `uttara-p03.1` 1653.6-1656.2; `uttara-p04.1` 1699.3-1701.0; `uttara-v028.2` 1713.2-1716.5; `uttara-l09.1` 1722.3-1723.9. All but one lie after 989 s; most coincide with the front end's decode-failure suspects.

## 8. Pauses

`pauses.json` joins the front end's 400 pauses and 714 micro-dips to the alignment. Major pauses (>= 0.30 s) delimit breath groups: 378, of which 168 follow a half-verse end, 151 a verse end, 35 a section end, 14 a prose/label unit end, 8 a pada end (all eight are inside the long-metre dhyana verses `dhyana-v001`, `v002`, `v003` and `v007`, where a breath group is one 19-21 syllable pada, not a line), 2 the file start. Front-end duration medians (s): half-verse end 0.440, verse end 0.450, section end 0.490, unit end 0.350, pada end 0.440. The aligned gap (first akshara start minus the previous group's voice end; both are level crossings) has medians 0.502, 0.513, 0.552, 0.438 and 0.498 s respectively. Inside lines: 21 short pauses (0.12-0.30 s: 11 inside a pada, 2 at pada ends, 3 at half-verse ends, 4 at verse ends, 1 at a unit end) and 714 micro-dips (< 0.12 s, probably consonant closures [inferred by the front end]). So in this recording padas a and b of a line are run together with at most a short pause; breath-length pauses fall at line ends. Only 8 of 378 major pauses sit at a pada end because a breath group is nearly always one 16-syllable line (two anushtubh padas), the exception being those long-metre dhyana verses. Precision of every pause boundary is about +-0.03 s (front end).

## 9. Decode differences (`decode_differences.json`: hints only, not evidence of pronunciation)

The ASR emits learned orthography and can output the standard spelling regardless of the sound; its decode changed for 4.2% of aksharas when the front end shifted the window grid by 1 s. The most frequent component differences between decode and reference (count of reference opportunities in brackets; total 6,143 aksharas: 5,510 exact, 455 near, 20 substituted, 158 missing):

| Reference -> decode | count | share of that reference value |
|---|---|---|
| visarga dropped | 68 (of 546) | 12.5% (66 of the 68 at word end) |
| t -> d (onset) | 23 (745) | 3.1% |
| long aa -> short a | 17 (962) | 1.8% |
| nothing -> anusvara / nothing -> visarga added | 15 and 15 (5,138 each) | 0.3% each |
| n -> r | 12 (530) | 2.3% |
| i -> a | 11 (612) | 1.8% |
| anusvara dropped | 10 (425) | 2.4% |
| l -> r | 7 (91) | 7.7% |
| au -> o | 3 (15) | 20% (tiny n) |

Of the 158 missing aksharas, 142 are inside a pada, 11 at a section end (the last syllable before a longer pause), and 121 lie in the 26 patched groups where the decoder was silent. Where a difference is rare the example list in the file is not a sample of anything; use the counts and the rate, not the examples. Two features of the evidence: the visarga result may reflect the decoder's habit (word-final visarga is acoustically weak and the decoder's training text may omit it); the alignment itself does not tell which.

## 10. Where the app's own slokas occur

Only `shuklambaradharam` occurs (whole-line identical to `inv-v001`, as the reference stage found; all other app lines have a best akshara-sequence similarity of 0.54 or less against any recited line, `qa.json` `appSlokaMatches`):

| App line | Recited line | start - end (s) | exact decode share | reliable share |
|---|---|---|---|---|
| shuklambaradharam line 1 | inv-v001.1 | 6.94 - 11.08 | 1.00 | 1.00 |
| shuklambaradharam line 2 | inv-v001.2 | 11.56 - 15.65 | 1.00 | 0.75 |

The verse is the first thing recited after 6.9 s of drone and the unreferenced voiced stretch 3.65-6.15 s.

## 11. What this QA cannot show

1. **No ground truth.** I have no hand-labelled boundaries and cannot hear the audio. A-B agreement (median 20 ms), the acoustic profile and the spot checks measure consistency and plausibility, not error against a true boundary. Two CTC models trained on speech can share a bias on sung vowels.
2. CTC spikes mark presence, not extent. "Start" is the onset spike of the first written sound; "end" is the next onset. For a long held vowel the duration therefore includes the next consonant's closure, and a consonant that is written in the next akshara but acoustically closes the previous syllable (for example the k of `शुक्ला`) is attributed to the next akshara. Analysts who want phonetic syllables should regroup with the `onset`, `coda`, `followCons` and `chars` fields, or use `vowelIoiS`, which does not depend on the assignment.
3. Resolution: 20 ms (MMS frame), 40 ms (Su-srota). Differences below 40 ms between single aksharas are not resolvable.
4. The nucleus span rests on one MMS character spike for the vowel; it is internally consistent (section 5) but not validated against an independent vowel-onset measure.
5. Semivowel and liquid initial aksharas (24%) have no acoustic onset support in the flux check.
6. The plan was built from the decode; the reference text for 26 patched groups was chosen by reading the decodes, with the support rule as a test. A phrase that is recited but resembles another reference line could be mis-assigned; the unreferenced list is not a proof that no text was sung there.
7. The reference has 24 verses and 23 nyasa lines found in only one web witness; no qualified reader has checked any text. The recording is a commercial release held for private local study: audio, excerpts, pitch images and full timing tables stay under `~/SlokaSteps/ml/msv`; this report contains aggregate numbers and short text only.
8. This is one singer, one tradition, one performance, sung over a drone. Nothing here is "the correct pronunciation of Sanskrit".

## 12. Files and commands

Outputs under `/Users/bodas/SlokaSteps/ml/msv/align/` (not in the repo): `alignment.json`, `alignment.csv`, `as_recited.json`, `pauses.json`, `decode_differences.json`, `qa.json`, `qa_acoustic.json`, `fine.json`, `recited_plan.json`, logs in `logs/`.

Scripts (this folder's `scripts/msv/`): `align_00_addenda.py`, `align_01_coarse.py`, `align_02_mms_emissions.py`, `align_03_recited.py`, `align_04_mms_mapping.py`, `align_05_fine.py`, `align_06_acoustic_check.py`, `align_07_combine.py`, `align_08_qa.py` (+ `align_common.py`, `align_plan.py`, `align_roman.py`). To reproduce from the saved emissions:

```
source /Users/bodas/SlokaSteps/ml/env.sh
cd research/pronunciation-ai/scripts/msv
python -I align_03_recited.py && python -I align_05_fine.py
python -I align_06_acoustic_check.py && python -I align_07_combine.py && python -I align_08_qa.py
```

Each runs in under ten seconds from the saved emissions. Regenerating the MMS emissions needs `align_02_mms_emissions.py` (about 26 s on the M5 Pro's GPU per grid, [read from the log]) and the cached MMS_FA weights.
