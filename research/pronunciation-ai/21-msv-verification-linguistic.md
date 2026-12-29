# 21 - MSV recording: linguistic and scope verification

Date: 2026-12-23. Stage: SANSKRIT PHONOLOGY AND SCOPE REVIEW (adversarial) of the study "how is a sloka recited" on the privately held M.S. Subbulakshmi Vishnu Sahasranamam recording. Reviews interpretation, not arithmetic. Prototype research; no listener or qualified Sanskritist has checked it. Nothing here is "the correct pronunciation of Sanskrit" and nothing is a pronunciation score.

## Verdict box

| | |
|---|---|
| **Set out to test** | For each of the 80 claims (R-, P-, V-, C-): is the behaviour classical, a regional convention, an artefact of the tune/drone/recording/measure, or unsupported; is it overgeneralised; does it transfer to the app's slokas and to the generated Vagdhenu chant audio. |
| **What I did** | Read reports 15-19, all 80 claims, and the app scansion. Searched the web for sources (all quoted below with URL; where a quote came back only through a search-result summary I say so). Re-ran one measurement (C-18 band limit) and computed matras per akshara for the app slokas (`scope_app_features.py`). Did NOT re-do arithmetic: that is report 20's job. |
| **Concluded** | 17 confirmed, 34 weakened, 0 refuted, 29 unverifiable. "Unverifiable" means (i) pure arithmetic/instrument claims outside my method (no linguistic objection raised) or (ii) "not measurable" limitation statements, which I accept: do not turn them into guidance. **Strong, classical, transferable:** long vowel = 2x short; guru = 2 morae vs laghu 1 (measured 1.8 because consonants do not scale); short vowel + conjunct is guru by position, not lengthened; e/o/ai/au long; avagraha silent; geminates 2x; aspirates distinct; words run together. **Weakened:** the word-final a "evidence" (circular: the aligner and the metre force a nucleus), the visarga lengthening wording (the visarga is inside the measured span), the anusvara 120 ms (grid artefact), the sibilant three-way claim (ś vs ṣ only moderate), R-18 (own numbers contradict "cannot be distinguished"). **All P- claims** describe one composed tune: never impose. |

Provenance labels: **[ran]** I ran it; **[source]** quoted from a URL; **[inferred]** my judgement, unsourced. Categories: a classical prescription, b regional/school convention, c artefact of tune/drone/recording/measure, d unsupported, n numeric only (audit lane).

## 1. Sources (all fetched 2026-12-23)

| key | URL | quoted line |
|---|---|---|
| S1 | https://en.wikipedia.org/wiki/Sanskrit_prosody | "For measurement by mātrā (morae), laghu syllables count as one unit, and guru syllables as two units." / "the last syllable in each pāda may be considered guru." |
| S2 | https://sanskritdocuments.org/learning_tools/ashtadhyayi/vyakhya/1/1.4.11.htm (found by search; sutra "saṃyoge guru"; Kasika examples कुण्डा। शिक्षा। भिक्षा। as reported by the search result) | short vowel before a conjunct is called guru by designation, distinct from dirgha (1.4.12) |
| S3 | https://en.wikipedia.org/wiki/Shiksha | "Short, long, and prolonged vowels are called Hrasva, Dīrgha, and Pluta, with one, two, and three morae." and "The unit of time is a mātra, which is approximately 0.2 seconds." |
| S4 | https://en.wikipedia.org/wiki/Schwa_deletion_in_Indo-Aryan_languages | "The schwa is not deleted in ancient languages such as Sanskrit" |
| S5 | https://en.wikipedia.org/wiki/Visarga | visarga is "the voiceless glottal fricative"; some traditions "pronounce a slight echo of the preceding vowel after the aspiration"; jihvamuliya "before ⟨क⟩ and ⟨ख⟩", upadhmaniya "before ⟨प⟩ and ⟨फ⟩" (optional) |
| S6 | https://www.learnsanskrit.org/sounds/consonants/anusvara | visarga "commonly pronounced as a shorter and softer version of vowel before it"; before ka/kha/pa/pha/s "just like the 'h' in 'house'"; anusvara "saṃjaya is pronounced sañjaya" |
| S7 | https://learnsanskrit.org/guide/sounds/modern-pronunciation | "vijñānam → vigyānam" (northern style), "vigñyānam" (southern style); ṛ listed as "kriṣṇa, kruṣṇa" variants |
| S8 | https://en.wikipedia.org/wiki/Anusvara | anusvara as "the nasal stop with the same place of articulation as the following plosive"; Cardona (2013): "these reflect real dialectal differences." |
| S9 | https://sanskritdocuments.org/learning_tools/ashtadhyayi/vyakhya/8/8.4.46.htm | "अचः पराभ्यां रेफहकाराभ्यां परस्य यरो द्वे वा स्तः" (doubling after r/h is optional, "वा") |
| S10 | https://en.wikipedia.org/wiki/Sanskrit_phonology | "The exact pronunciation of the three sibilants may vary, but they are distinct phonemes."; h given as /ɦ/ |
| S11 | https://iu.pressbooks.pub/hindiscript/?p=316 (secondary, via search summary) | in most Hindi varieties ष is generally pronounced the same as श |
| S12 | https://en.wikipedia.org/wiki/Vedic_chant | "Samhita-patha: continuous recitation of Sanskrit words bound by the phonetic rules of euphonic combination"; "Pada-patha: a recitation marked by a conscious pause after every word" |
| S13 | https://en.wikipedia.org/wiki/Shloka (via search summary, not fetched) | performers "sometimes leave a pause after each pāda, at other times only after the second pāda" |
| S14 | https://en.wikipedia.org/wiki/Avagraha | "a symbol used to indicate prodelision of an अ" |
| S15 | https://learnsanskrit.org/guide/core/compound-vowels/ and the Unicode proposal https://www.unicode.org/L2/L2011/11007-length-mark-candra-below.pdf (via search summary) | "Compound vowels are always long vowels."; Siddhanta Kaumudi: e, o, ai, au have no short form (exception: some Sama Veda schools) |
| S16 | https://en.wikipedia.org/wiki/Breathy_voice and https://www.coli.uni-saarland.de/Phonetics/icphs/ICPhS1987/11_ICPhS_1987_Vol_2/p11.2_145.pdf (via search summary) | "voiced aspirated" series, also called breathy/murmured; term debated |
| S17 | https://en.wikipedia.org/wiki/Vedic_chant | "Vedic chantings use 4 tones" (udatta, anudatta, svarita): pitch accent belongs to Vedic chant |
| S18 | https://list.indology.info/pipermail/indology/2022-August/056602.html (forum, via search summary) | participants disagree whether learned speakers say "namaha" or "namah"; not a clean North/South split |
| S19 | https://sanskrit.uohyd.ac.in/Algorithms_in_Ancient_India/Material/Vedic_chanting/introduction_to_vedic_chanting.pdf (via search summary) | Vedic chant: slight pause "After chanting OM" and "When a word ends in a vowel and is followed by a vowel" |

I could NOT source: that Panini calls short a "samvrta" (8.4.68) (searched; nothing found; the idea is left as [inferred]), South-Indian-specific visarga practice (only forum-level, S18), a ś/ṣ merger source stronger than a learner's grammar (S11), or pada-wise phrasing teaching manuals for children (S13 only).

## 2. Claim table (all 80)

| id | cat | sources | verdict | transfer | reason / corrected wording |
|---|---|---|---|---|---|
| R-01 | n |  | unverifiable | REF | Pure arithmetic (pace); audit lane. No linguistic objection. Unit is orthographic aksharas, so pace is not comparable across metres with different weight mix. **Corrected:** Quote also as matras/s: 5.61 incl., 6.22 excl. pauses (report 16 table 1.3). |
| R-02 | n |  | unverifiable | REF | Pure arithmetic; audit lane. Section differences follow the mix of verse/prose. |
| R-03 | n |  | unverifiable | REF | Pure arithmetic on a single verse (n=1); audit lane. |
| R-04 | n |  | unverifiable | REF | Pure arithmetic; audit lane. Usable as a descriptive range for this singer only. |
| R-05 | n |  | unverifiable | - | Tool-limitation statement (drone defeats an energy VAD); not a linguistic claim; audit lane. |
| R-06 | n |  | unverifiable | - | Pure arithmetic; audit lane. Lack of drift in a read-out chant says nothing about narration. |
| R-07 | a | S1,S3 | confirmed | REQ | Classical rule is laghu 1 : guru 2 morae. A measured 1.8 in a sung chant is expected because consonant time does not scale with the vowel (nucleus ratio is 2.1, R-09). Not a deviation from the rule. **Wording:** Guru is about 1.8x laghu in phonetic-syllable duration in this recording (classical 2:1; shortfall explained by fixed consonant time). |
| R-08 | a | S1,S2 | confirmed | REQ | Heavier syllables take more time; the classical metre gives every guru 2 morae regardless of cause, so the spread 1.6-2.25 is performance, not prescription. Syllabification (first conjunct consonant closes the preceding syllable) matches the tradition. **Wording:** Per-cause ratios describe this recording; metre prescribes 2 for all causes. |
| R-09 | a | S2,S3 | confirmed | REQ | Classical: long vowel = 2 morae (S3); a short vowel before a conjunct stays hrasva and is called guru only by position (Panini 1.4.11, S2). Measured 2.11x and 1.12x fit exactly. **Wording:** A long vowel is about 2x a short one; a short vowel before a conjunct is not lengthened, the conjunct consonants carry the extra time. |
| R-10 | a | S1,S2 | confirmed | REQ | Prosodic weight belongs to the syllable, not to the written akshara; the orthographic unit splits a cluster across two aksharas. Any generator check must use phonetic syllables. **Wording:** Use phonetic syllables, not orthographic aksharas, when checking guru:laghu. |
| R-11 | c | S1 | weakened | - | Effects of 10-19 ms are at or below the 20 ms frame. Pada-final syllable is metrically free (S1), so a small difference is neither expected nor interpretable. **Corrected:** No position effect on duration is resolvable at 20 ms; the pada-final guru is about one frame longer. |
| R-12 | a | S1 | confirmed | - | Odd/even pada differ in which syllables are weighted (5th-7th), not in timing per mora; equal per-mora rate is the expected result. Differences are within frame size. **Wording:** No odd/even difference in per-mora rate is resolvable. |
| R-13 | c | S1 | weakened | - | Span runs to the end of voice including decay into the drone and precedes a pause; pada-final syllable is metrically free so classical prosody does not decide it. Cannot be read as deliberate lengthening. **Corrected:** The line-final syllable lasts a median 0.41 s onset-to-voice-end (1.4-1.6x a body guru); this includes ring-out and is not evidence of deliberate lengthening. |
| R-14 | n |  | unverifiable | EDU | Pure arithmetic; audit lane. The pause length is a performance choice; a teacher may want longer for learners. |
| R-15 | b | S12,S13 | weakened | EDU | Running padas a and b together and pausing at the half-verse is one stotra-chant convention. A general source says performers pause after each pada in some cases and only after the second pada in others (S13). Words run together matches samhita-style (S12). **Corrected:** In this stotra chant the two padas of a half-verse are sung without a pause and the pause comes at the half-verse end; other traditions pause at each pada. |
| R-16 | n |  | unverifiable | - | Largely definitional (breath groups are defined by pauses) and this recording is 3,500 aksharas of one repetitive verse form; audit lane. |
| R-17 | a | S3 | weakened | - | Matra-proportional timing is what the classical model predicts, and the per-mora rate (0.163 s) is near the 0.2 s mora quoted by a general source (S3, "approximately 0.2 seconds"), but matras and akshara count are strongly collinear, and the R2 gap (0.957 vs 0.898) is modest, within one recording. **Corrected:** Duration rises with mora count in this recording (better than with akshara count, margin modest); not a general law. |
| R-18 | c |  | weakened | - | Own numbers contradict "cannot be distinguished": sragdhara 1.97 [1.89-2.04] and mandakranta 1.99 [1.85-2.18] lie above anushtubh 1.81 [1.79-1.84] (non-overlapping with sragdhara), although n is small (2 verses). **Corrected:** Slow long metres lean closer to 2.0 than anushtubh (1.97 and 1.99 vs 1.81) on very few verses; pace similar. |
| R-19 | n |  | weakened | - | Single verse (n=1, 32 aksharas); adds no independent evidence beyond the population figures. Final-syllable figures include ring-out (see R-13). **Corrected:** One verse; anecdotal and consistent with the population values. |
| R-20 | c |  | weakened | - | Cross-validated but within one recording, one singer, one tune; the template includes the pause convention. It shows the matra model works for this singer, not that narration would follow it. **Corrected:** A within-recording template predicts line duration within 5% for 82% of lines (this singer only). |
| R-21 | n |  | unverifiable | - | Limitation accepted: nothing to carry as a finding. Metrical freedom of the final syllable (S1) does not decide it. |
| P-01 | n |  | unverifiable | - | Tracker validation (instrument); audit lane. |
| P-02 | n |  | unverifiable | - | Tracker agreement (instrument); audit lane. |
| P-03 | n |  | unverifiable | - | Physical drone measurement; audit lane. Not a phonological claim. |
| P-04 | n |  | unverifiable | NOT | Numeric description of this tune; audit lane. Melodic only, anchored on an arbitrary 340 Hz reference. |
| P-05 | n |  | unverifiable | - | Numeric stability of the singer; audit lane. |
| P-06 | c | S17 | weakened | NOT | Wording reads as if it described anushtubh; it describes one singer's tune. Classical Sanskrit stotra has no lexical pitch accent (pitch accent belongs to Vedic recitation, S17), so nothing here is a property of the language. **Corrected:** In this singer's tune, odd anushtubh padas follow M H M H M L M H by position (descriptive; this tune only). |
| P-07 | c | S17 | weakened | NOT | As P-06. **Corrected:** In this singer's tune, even anushtubh padas follow L M L M M H M M (descriptive; this tune only). |
| P-08 | c |  | confirmed | NOT | Regularity across sections is what a fixed composed tune does; confirms it is one tune, says nothing about pronunciation. |
| P-09 | c |  | confirmed | NOT | Pick-up adaptation to a laghu-initial pada is a feature of the composed tune. |
| P-10 | c |  | confirmed | NOT | Cadence is part of the tune; no classical-phonetics claim. Do not impose on the generated voice. |
| P-11 | c |  | confirmed | NOT | Same tune at both line ends; difference between half-verse and verse end is in pause only (R-14). |
| P-12 | c |  | weakened | NOT | Effect of 6 cents is about half the median tracker disagreement (12 cents) and includes ring-out. **Corrected:** Not interpretable; below tracker resolution. |
| P-13 | c | S1 | weakened | NOT | Weight is nearly fixed by position at positions 5-7 (report 17), so position absorbs weight; 0.880 is in-sample. Only positions 1-4 can separate them. **Corrected:** In this tune the note is set by position in the pada; weight adds about 2 points of R2 (mostly the odd-pada pick-up). |
| P-14 | c |  | weakened | NOT | 257 aksharas from 23 mixed prose/label lines; prose recitative has a different musical function. **Corrected:** Prose and labels sit higher on average in this recording (weak, n=23 lines). |
| P-15 | c |  | confirmed | NOT | Hedged statement accepted; templates not usable. |
| P-16 | c |  | weakened | NOT | Central-half median F0 cannot see glides into a note; Carnatic gamaka ornament is not excluded, report 17 itself says movement below about 25 cents is unmeasurable. **Corrected:** Level changes are at least 25-100 cents steps at nucleus centre; whether a glide precedes them is not measurable. |
| P-17 | c |  | weakened | NOT | The within-syllable measure failed its validation (tracker agreement on range correlation 0.23); steadiness is claimed only to the tracker noise level. **Corrected:** No movement above about 25-30 cents is detected; ornaments below that are not measurable. |
| P-18 | n |  | unverifiable | - | Limitation accepted. |
| P-19 | n |  | unverifiable | - | Limitation accepted. Moot for the chosen Vagdhenu voice, which has its own melody. |
| P-20 | n |  | confirmed | NOT | Process fact; I confirmed the spec has basedOnRecording true and tl_spec.py line 64 refuses it. The spec encodes a commercial recording's melody and must stay private. |
| V-01 | a | S4 | weakened | REQ | Sanskrit keeps the inherent a (S4), and in a metre the syllable is counted, so the singer must sound it. The recording cannot prove it: a forced aligner gives every written character a nucleus by construction, and deleted-a detectability was never validated. **Corrected:** Word-final a occupies a nucleus of ordinary length in the aligned recording (median 100 ms as medial); consistent with retention but not proof. |
| V-02 | c | S4 | weakened | REQ | Present criterion passes 40.6% of voiceless sibilant spans, so 95.7% is an upper bound with no discriminating power for this question. **Corrected:** A voiced stretch is found at most word-final a, but the criterion cannot discriminate. |
| V-03 | c |  | weakened | - | F1 is harmonic-captured; F2 CI 7 to 179 Hz touches zero; short-vowel reduction is a known effect (inference). Grammarian description of a as close/central could not be sourced here. **Corrected:** Not established: final a may differ in quality; instrument cannot say. |
| V-04 | n |  | unverifiable | - | Limitation accepted (high-F0 singing makes formant tracking coarse). |
| V-05 | a | S3 | confirmed | REQ | Classical hrasva 1 : dirgha 2 morae (S3); 2.0-2.2 across a, i, u. Sung tune also demands it (inference), so the number is the rule, not a finding about the singer. **Wording:** Long vowels are about 2x short ones (2.0-2.2 across a/i/u in this recording; classical 1:2). |
| V-06 | a | S15 | confirmed | REQ | e, o, ai, au have no short counterpart and are always long/heavy (S15). Measured 200-220 ms fits. au n=6 only. **Wording:** e, o, ai, au are long (classical); au only 6 tokens here. |
| V-07 | c |  | weakened | - | F1 captured by harmonics; short vowels shorter windows undershoot (reduction), so a quality contrast is not separable from duration effects. **Corrected:** Long vowels may be more peripheral; not established. |
| V-08 | b | S5,S6,S18 | weakened | EDU | Echo vowel after final visarga is a widely taught practice (S5, S6) but practice varies (S18); here the h-likeness measure failed and the final vowel tail is "same class" 93.3% even for plain finals, so held-vowel vs echo is not distinguishable. **Corrected:** Line-final visarga is followed by a voiced vowel-like stretch (about 0.2 s); echo vowel and a held vowel cannot be told apart. |
| V-09 | a | S5,S6 | weakened | REQ | Wording is wrong: the visarga lies inside the measured nucleus, so the +90-105 ms is the visarga itself, not vowel lengthening. Classical grammar treats it as a separate sound with k/p variants (S5). A short vowel + visarga is also guru. **Corrected:** An inline visarga before k, p or a sibilant adds about 0.1 s of mostly voiceless time inside the syllable span (it is the visarga, not a longer vowel). |
| V-10 | a | S5,S6 | weakened | EDU | Before a sibilant the visarga may be sounded as h or merged into the sibilant (optional in grammar; S6 says h-like before s). The 55 ms voiceless run could be a lengthened sibilant; report 18 says so. **Corrected:** About 50 ms of extra voiceless noise precedes the sibilant; whether it is a visarga or a lengthened sibilant is not determined. |
| V-11 | n | S10 | unverifiable | - | Limitation accepted. Classical analyses the visarga as voiceless and h as voiced (S10 lists h as /ɦ/); the recording's fully voiced h is compatible. |
| V-12 | c |  | unverifiable | - | ASR-only: a dropped decode may reflect the model's training spelling habits; no phonological conclusion. |
| V-13 | a | S8,S6 | weakened | REQ | Classical anusvara is a nasal; the claim of a nasal-like sound is plausible, but the 120 ms is an aligner grid artefact (report 18) and nasal consonant vs nasalised vowel is not distinguishable; detector validated only at AUC 0.72-0.78. **Corrected:** A nasal-like sound follows the vowel at anusvara sites (weak evidence); its duration and type are not measured. |
| V-14 | b | S6,S8 | unverifiable | EDU | Limitation accepted. Grammar and teachers use homorganic assimilation (saṃjaya as sañjaya, S6) while other practices use a uniform nasal (S8, "real dialectal differences"). |
| V-15 | b | S7 | weakened | EDU | F2 1783 Hz is the same as a (1748): classification was forced among a/i/u and F1 is invalid; "ri" vs "ru" vs "ra" cannot be decided. Regional ri/ru/ra variants are described (S7). **Corrected:** Vocalic r has a mid-F2 vowel part close to a; no ri/ru decision possible. |
| V-16 | n |  | unverifiable | - | Limitation accepted. |
| V-17 | c | S1 | weakened | - | The 0.39 s is a line-final span with decay and ring-out (cf. R-13), not a property of m. **Corrected:** Line-final m is followed by a long voiced tail in the recording; includes ring-out. |
| V-18 | n |  | unverifiable | - | Limitation accepted. |
| V-19 | a | S14 | confirmed | REQ | Avagraha marks prodelision of a (S14): no sound, no time. 47 sites, o nucleus +2 ms. **Wording:** No extra time is spent where the avagraha is written (47 sites). |
| V-20 | n |  | unverifiable | - | Limitation accepted. |
| V-21 | b |  | weakened | EDU | None of the 8 sites is reliable; classical teaching has longer pranava recitation in Vedic contexts (not sourced here, inference). **Corrected:** Om is short (o 160 ms, nasal 120 ms) at unreliable sites; not a basis for guidance. |
| C-01 | a | S10,S16 | confirmed | REQ | Aspirated stops are a phonemic series (mahaprana) with breathy voice for gh/dh/bh (S16), so a distinct release is expected and not a singer-specific choice. Validation was partial (h control failed). **Wording:** Voiced aspirates have a breathier release than plain voiced stops (phonemic in Sanskrit, not a tradition quirk). |
| C-02 | a | S10 | weakened | REQ | n=34, AUC 0.73; the cue is not validated for voiceless aspirates; contrast is phonemic so expected. **Corrected:** Voiceless aspirates tend to show more post-burst noise (weak, n=34). |
| C-03 | n |  | unverifiable | - | Limitation accepted; the closure-voicing part is an instrument finding. |
| C-04 | a | S10,S11 | weakened | EDU | Classical: three distinct sibilants (S10) but modern Hindi and Marathi merge ś/ṣ (S11). In the recording s is clearly separate, s-vs-ś/ṣ weaker; S called sh in 22 of 79; labels come from text. **Corrected:** The dental s is clearly separate; palatal ś and retroflex ṣ are only moderately separable (AUC 0.81); not evidence of a full three-way contrast. |
| C-05 | a |  | weakened | - | k+ṣ is the classical analysis of kṣ, but the classifier was forced to pick one of three sibilants, so ṣ-like is expected for any weak post-stop frication. **Corrected:** Frication after k in kṣa is closest to ṣ among three sibilants (68 of 70); not independent evidence. |
| C-06 | n |  | unverifiable | - | Limitation accepted. |
| C-07 | a | S3,S1 | weakened | REQ | A geminate is two consonants, so about 2x a single is the classical expectation; tt fits (1.97). nn at 2.9x with 7 reliable tokens does not fit and may be a measurement effect. **Corrected:** Geminate tt is about 2x the single; nn estimate (2.9x, n=24) is unreliable. |
| C-08 | b | S9 | weakened | EDU | Doubling after r (and h) is optional in Panini (8.4.46, S9: "द्वे वा"), so absence is a legitimate convention; the r interval is poorly defined (IQR 28-168 ms). **Corrected:** No extra lengthening after r was detected (weak); optional in the grammar, so a teaching choice. |
| C-09 | b | S7 | unverifiable | EDU | Limitation accepted. Regional jña forms differ (gya vs jna, S7); the recording cannot settle which. |
| C-10 | n |  | unverifiable | - | Limitation accepted. |
| C-11 | a | S12 | confirmed | REQ | Samhita-style recitation joins words under sandhi (S12); the contrast is pada-patha with a pause after every word. This recording is samhita style. **Wording:** Words inside a pada are sung together without gaps (samhita style). |
| C-12 | c | S5 | weakened | - | Plausible confound (inference): word-final visarga before voiceless stops/sibilants adds about 0.1 s (V-09), which could produce the whole difference; word-initial strengthening is the alternative. **Corrected:** Intervals are longer before word-initial voiceless stops and sibilants; cause not separable from preceding visarga. |
| C-13 | c |  | weakened | - | Report 19 states the difference is dominated by dropped visarga (66 of 68); it is not word-end weakness in general. **Corrected:** The decode differs at word ends mainly because of dropped visargas. |
| C-14 | a |  | weakened | - | Classical v is dentilabial; an energy-dip measure with AUC 0.62-0.77 cannot place it. Result is only that v sits between stops and approximants. **Corrected:** v behaves between y and stops in dip depth; place not measurable. |
| C-15 | c |  | weakened | - | Dip width validated only by splicing; durations in a sung chant, not speech; not "strong". Voiceless > voiced stop AUC 0.67 only. **Corrected:** Dip widths of 58-100 ms in this sung recording; not speech durations and not a target. |
| C-16 | n |  | unverifiable | - | ASR-only and circular (the decoder emits learned spelling). |
| C-17 | c |  | unverifiable | - | ASR-only with n=20; intervocalic voicing of t during continuous voiced singing is a likely confound (inference). |
| C-18 | n |  | confirmed | - | I re-ran a Welch spectrum on the 48 kHz file: -60.1 dB at 4 kHz, -90.7 dB at 8 kHz (scope_c18_bandlimit.py). |

Reading the table: "transfer" REQ = candidate requirement/check for the generated Vagdhenu audio; EDU = educator decision; NOT = melodic-chant specific, do not impose; REF = reference figure only. Verdict "unverifiable" on numeric rows does not mean doubt; those are report 20's. A "confirmed" here covers interpretation and scope only.

## 3. What should become requirements or checks for the generated (Vagdhenu) audio

Basis for each is the classical source plus, where it agrees, the recording. The recording alone never justifies a requirement (one singer, one tune). Thresholds are not given as findings; where I suggest a tolerance it is [inferred] and must be set by the owner.

| # | Requirement / check | Basis | How to check without inventing scores |
|---|---|---|---|
| 1 | Sound every word-final short a as a vowel (no Hindi-style deletion). | S4; metre counts the syllable (so the 32-syllable count of Shuklambaradharam needs it). V-01/V-02 cannot prove it. | Syllable count of the audio vs scansion; listener check; alignment alone is circular. |
| 2 | Long vowel about 2x short; e, o, ai, au long. | S3, S15; V-05 (2.0-2.2), V-06. | Nucleus ratio per vowel pair on the generated clips, comparison with the recording's 2.0-2.2 only as a reference. |
| 3 | Guru about 2 morae, measured on phonetic syllables. A short vowel before a conjunct is not lengthened; the conjunct takes the time. | S1, S2; R-07, R-09, R-10. | Measure per syllable, not per orthographic akshara (R-10 shows 1.4 vs 1.8 depending on the unit). |
| 4 | Sound an inline visarga (before k, p, sibilants), roughly a tenth of a second. | S5, S6; V-09 (reworded). | Listener check; extra voiceless time before the following consonant. |
| 5 | Anusvara as a nasal, not dropped; place assimilation is an EDU choice. | S6, S8; V-13 (weak). | Listener check; the recording gives no usable timing. |
| 6 | Aspirates distinct from plain stops (kh gh th dh ph bh). | S10, S16; C-01, C-02. | ASR/listener contrast check; the breathy-release cue is only partly validated. |
| 7 | Doubled consonants about 2x single. | S1/S3 reasoning (two consonants); C-07 for tt only. | Interval ratio per geminate; do not apply the nn figure. |
| 8 | No pause between words; pause only at line ends (about 0.45 s in the recording). | S12 (samhita style); C-11, R-14, R-15. Educator can choose longer pauses. | Pause detection on the clip (the repo's `vg_measure` finds none on drone recordings, but the Vagdhenu clips have no drone). |
| 9 | Avagraha: no extra syllable. | S14; V-19. | Syllable count vs text with the elided a omitted. |
| 10 | Pace. The owner's 3.6-4.5 aksharas/s excl. pauses sits in the recording's range for half-verses (p10-p90 3.57-4.34, report 16, quoted) but the upper end exceeds it. Timing is mora-proportional (R-17 weakened), so a pace stated in aksharas/s is not comparable across metres: the app slokas range 1.45-1.72 matras per akshara (computed [ran], `scope_app_features.py`, Shivashtakam 1.67, Sarve Bhavantu 1.72, Tvameva Mata 1.45, anushtubh 1.53-1.66). At the recording's 6.22 matras/s excl. pauses that is 3.6-4.3 aksharas/s depending on sloka; 4.5 aksharas/s on Shivashtakam equals about 7.5 matras/s, about 20% faster than the recording's matra rate. [inferred arithmetic] | R-17, R-04 | Report matras/s as well as aksharas/s. Whether children can follow 4.5 is a listener question not answered here. |
| 11 | Three sibilants: s distinct is safe; ś vs ṣ is an EDU decision (see 5). | S10, S11; C-04 weakened. | Listener. |

## 4. Specific to melodic chant: do not impose on plain narration or on the Vagdhenu voice

All P- claims (three-level tune, position templates, step-up cadences, pickup pattern), the spec `measured-msv-anushtubh.json` (and its refusal by `tl_spec.py`), R-13/R-19 line-final span (includes ring-out), V-08 (voiced tail after final visarga), V-17 (long voiced final m), V-21 (om proportions), C-15 (consonant dip widths), 0.163 s per mora, the 0.2-0.5 s pause shape as a single "correct" value, and the drone-related instrument findings. Vagdhenu already has its own melody and no Vedic svaras; the MSV contour is a commercial recording\'s tune and stays private study material. Pitch accent is a Vedic feature (S17); classical stotra has none, so do not add it.

## 5. Educator decisions (traditions disagree or the grammar leaves it optional)

1. Final visarga: bare h ("namah") or echo vowel ("namaha"). Sources conflict (S5, S6, S18); the recording shows a voiced tail but cannot tell echo from held vowel (V-08).
2. Visarga before sibilants: h plus sibilant, or merged sibilant (V-10).
3. Anusvara: homorganic nasal ("sañjaya", S6) or one uniform nasal; dialects differ (S8).
4. Sibilants ś/ṣ: keep distinct (classical, S10) or merge as in Hindi/Marathi (S11). Moderate evidence only (C-04).
5. Vocalic ṛ: ri / ru / ra (S7); the recording cannot decide (V-15).
6. jña: gya / jna (S7); not measurable (C-09).
7. Doubling after r: optional in the grammar (S9); the recording does not double (C-08).
8. Pause at each pada or only at the half-verse (S13; R-15). For the app, lines are already half-verses in 16-syllable slokas and padas in the 8- and 11-syllable ones.
9. Samhita (words run together) versus word-by-word teaching (S12) for beginners.
10. Pace for learners: faster than the owner\'s clips or slower; owner has chosen 3.6-4.5 (see 3.10).
11. Om length, and whether to sing a pause after it (S19).

## 6. Gaps: what the analysts did not cover that a teacher would call basic

- Pada-wise phrasing and breath: only half-verse breath groups were studied; the recording runs two padas together, a stotra convention, and the app has several one-pada lines (S13).
- Pada-final syllable: classically free (counts as guru, S1); the recording\'s line-final span includes ring-out, so there is no clean measure of what a teacher would model.
- Sandhi: only samhita recitation exists in the recording; vowel-hiatus pauses of Vedic chant (S19) and sandhi-versus-pada-patha teaching (S12) are not examined.
- The reference text defines the "visarga", "anusvara", sibilant class and gemination labels; the decode drops 68 of 546 visargas (66 at word end), so some text-labelled visargas may not be sung as such. Claims V-09, C-04, C-12 inherit the text\'s spelling (variants like "devaś ca" vs "devaḥ ca" are unresolved).
- Metre coverage: 5,314 of 6,143 aksharas are anushtubh; the app also has bhujangaprayata (Shivashtakam, 432 aksharas), indravajra and upendravajra, which have only a handful of verses in the recording. Transfer to them is untested.
- No plain (non-melodic) recitation or second reciter exists to separate language from tune; no listener validation anywhere.
- Child-directed speech, vowel-before-vowel, and sloka-final iti/om conventions are absent.

## 7. Alignment evidence: how far to trust it

Report 15 gives 5,116 of 6,143 aksharas (83.3%) reliable and 4,367 (71.1%) duration-reliable; the two aligners differ by a median 20 ms (p90 80 ms, p95 100 ms), on a 20 ms frame grid, with no ground-truth timing, and the reference text is partly the ASR decode ("as recited", AER 10.56%). Aggregate duration contrasts of 100-450 ms over hundreds of syllables (vowel length ratio, guru:laghu, pauses) are credible. Anything near or under 60 ms (a laghu nucleus of about 95 ms, word-final a, the 120 ms anusvara nasal slot, consonant intervals, existence of a nucleus at all) is weak, partly circular, or a grid artefact. [report-based reading; I did not measure alignment accuracy]

## 8. What I ran

- `scope_c18_bandlimit.py`: Welch (4096) on `msv_48k_mono.wav`: -60.1 dB at 4 kHz, -76.2 at 5, -83.8 at 6, -90.7 at 8, -127.3 at 16 kHz. Agrees with C-18 (private audio, numbers only).
- `scope_app_features.py`: matras per akshara for the 11 app slokas from `app_slokas_scansion.json` (weights are the app scansion\'s guess; metre labels there are not authoritative). Its crude feature counts (word-final a, sibilant onsets) are unvalidated and not quoted.
- Helpers `verdict_data.py`, `build_report.py` generate this table and `verdicts.json`. Notes and scripts: `~/SlokaSteps/ml/msv/verify/scope/`. No audio, no timing tables entered the repo.
