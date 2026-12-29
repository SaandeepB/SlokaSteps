# CONTENT_REVIEW.md — Sloka Steps content register

All curriculum content in this prototype — Sanskrit text, Roman
transliteration, meanings, and cultural notes — is **prototype content
supplied with the product specification**. It is not official, certified,
definitive, or the only correct interpretation, and the app never presents
it as such.

**Final production content must be reviewed by qualified Sanskrit scholars
and native regional-language reviewers before any public release.**

## Review status by sloka

Legend: ⏳ prototype (needs qualified review) · — not present in V1

| # | Sloka | Sanskrit text | Transliteration | English meaning | Hindi meaning | te/kn/ta/mr meaning | Regional scripts | Audio |
|---|-------|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| 1 | Saraswati Namastubhyam | ⏳ | ⏳ | ⏳ | ⏳ | — (falls back to English) | — (fallback notice) | Human recording, Acharya Kota Mahesh (PDM), owner-approved 2026-12-29 |
| 2 | Vakratunda Mahakaya | ⏳ | ⏳ | ⏳ | ⏳ | — | — | Human recording, dharmaclass.blogspot.com (public domain), owner-approved 2026-12-29 |
| 3 | Guru Brahma | ⏳ | ⏳ | ⏳ | ⏳ | — | — | Human recordings, Acharya Kota Mahesh (PDM) and Swami Atmananda (CC0), with "Another voice"; owner-approved 2026-12-29 |
| 4 | Tvameva Mata Cha Pita Tvameva | ⏳ | ⏳ | ⏳ | ⏳ | — | — | Human recording, Swami Atmananda (CC0), owner-approved 2026-12-29 |
| 5 | Karagre Vasate Lakshmi | ⏳ | ⏳ | ⏳ | ⏳ | — | — | Vāgdhenu chant (generated, owner-approved 2026-12-23) |
| 6 | Shubham Karoti Kalyanam | ⏳ | ⏳ | ⏳ | ⏳ | — | — | Human recording, Acharya Kota Mahesh (PDM), owner-approved 2026-12-29; reciter sings "धनसम्पदः" |
| 7 | Lokah Samastah | ⏳ | ⏳ | ⏳ | ⏳ | — | — | Human recording, Acharya Kota Mahesh (PDM), owner-approved 2026-12-29 |
| 8 | Shuklam Baradharam | ⏳ | ⏳ | ⏳ | ⏳ | — | — | Human recording, Acharya Kota Mahesh (PDM), owner-approved 2026-12-29 |
| 9 | Shivashtakam | ⏳ | ⏳ | ⏳ | ⏳ | — | — | Vāgdhenu chant (generated, owner instruction 2026-12-24) |
| 10 | Asato Ma Sadgamaya (coming soon) | ⏳ | ⏳ | ⏳ | — | — | — | Human recording, Acharya Kota Mahesh (PDM), owner-approved 2026-12-29 |
| 11 | Sarve Bhavantu Sukhinah (coming soon) | ⏳ | ⏳ | ⏳ | — | — | — | Human recording, Acharya Kota Mahesh (PDM), owner-approved 2026-12-29; closing ॐ शान्तिः line reused from his Asato Ma |

## Generated chant audio — owner decision, 2026-12-23

The project owner listened to the Vāgdhenu chant voice renders and approved
them for launch for 8 slokas: Saraswati Namastubhyam, Vakratunda Mahakaya,
Guru Brahma, Tvameva Mata, Karagre Vasate, Shubham Karoti, Shuklam Baradharam
and Lokah Samastah. This replaces the earlier rule that approved canonical
chant must be a human recording, for this one voice only; any approved human
recording still outranks it.

- Voice: Vāgdhenu (Apache-2.0, Prof. Prathosh, IISc), credited on the Privacy
  page and in `public/audio/slokas/generated/vagdhenu/CREDITS.md`. Generated,
  not recorded by a teacher; the player says so.
- Pace: the owner chose the brisk setting (`--sps-scale 0.72`, about 4.3-4.5
  syllables a second; Tvameva Mata about 5.3). "Play Slowly" uses the 0.85
  setting (about 3.6-4.5). Exception: Lokah Samastah was unclear at 0.72, so
  its normal clip is 0.85 and its slow clip 1.0.
- Clips: one full-sloka clip and one clip per line, each with a slow version
  (25 segments, 2.2 MB, AAC).
- Automatic check only (a Sanskrit speech recogniser comparing each clip with
  the app text; not a pronunciation score): 0-6% of syllables differed on 23
  of 25 normal-pace segments, 9% on Tvameva Mata lines 2 and 4 (त्व heard as
  त/स्व), 12% on Shuklam Baradharam line 1 (क्ला/म्ब). Listen to those three
  lines when a teacher reviews the audio.
- No qualified Sanskrit teacher has reviewed these clips yet.

### 2026-12-24 — every sloka on Vāgdhenu, browser voice off

The owner asked that the app use the Vāgdhenu voice everywhere and avoid any
computer (browser SpeechSynthesis) voice. On that instruction:

- Shivashtakam, Asato Ma and Sarve Bhavantu were added (46 segments in total
  for 11 slokas, 6.6 MB). The owner has not yet listened to these three
  individually.
- Shivashtakam: rendered verse by verse at the brisk 0.72 setting (one long
  render lost clarity, 43% of syllables differing), best of three seeds per
  verse; the full clip joins the nine verses with a 0.55 s gap. Recogniser
  differences 0-8% on 7 verses, 12% on verse 9, 15% on verse 6. Slow version
  at 0.85.
- Asato Ma and Sarve Bhavantu: 8-syllable lines rush at 0.72 (first word
  lost), so normal pace is 0.85-1.0 and "Play Slowly" 1.0-1.3. Lines 0%
  except the shared "ॐ शान्तिः शान्तिः शान्तिः" line, where the recogniser never
  writes ॐ. The voice is given the Om and the clip is about 0.2 s longer than
  without it, so it is probably chanted but short; listen to confirm. Asato
  Ma's metre is unknown in the app; it was rendered with the anuṣṭubh
  reference (prose reference was less clear).
- `FEATURE_FLAGS.browserSpeechFallbackEnabled` is now false: anything without
  an approved clip shows "Chant audio for this part is coming soon" instead of
  a browser voice.

## Human recordings — owner decision, 2026-12-29

The owner listened to freely licensed recordings by real reciters and asked to use "whichever can be
commercialised". Only sources whose terms allow cutting and commercial use were taken: a Public Domain
Mark, CC0, or a public-domain dedication. The Meena Tapaswi (CC BY-NC) and Usharani Sanka
(CC BY-NC-ND) recordings were left out.

- **Sources:** listed in `public/audio/slokas/human/CREDITS.md` and on the Privacy page.
  - Acharya Kota Mahesh: "Slokas for children", archive.org.
  - Swami Atmananda: Guru Stotram, Wikimedia Commons.
  - dharmaclass: Vakratunda, archive.org.
- **How the clips were made:** each one is an excerpt that is trimmed, faded and level-matched only
  (`research/pronunciation-ai/scripts/tune/hr_segment.py`).
  - The local speech recogniser was used only to find where each line sits.
  - Every clip was then transcribed on its own and compared with the app text (`hr_verify.py`).
  - Line clips came out at 0–38% akshara error. The high values are mostly recogniser misses in
    music-backed tracks, for example "सद्गमय" and "ॐ"; spot-check by ear.
- **App behaviour:**
  - Human recordings outrank Vāgdhenu.
  - The Listen controls name the reciter.
  - Guru Brahma offers "Another voice".
  - Slow mode plays human clips at 0.8× because there is no separate slow recording.
- **Not covered:**
  - Karagre Vasate stays on Vāgdhenu. Kota Mahesh sings "करमूले स्थिता गौरी" where the app has
    "करमूले तु गोविन्दः", so only his line 1 matched, and the app does not mix voices within one
    lesson.
  - Shivashtakam stays on Vāgdhenu because no freely licensed recording was found.
- **Variants kept as performed:**
  - Kota Mahesh: "धनसम्पदः" in Shubham Karoti.
  - Swami Atmananda: possibly "परब्रह्म" in Guru Brahma.
- **Reused line:** Sarve Bhavantu's closing line is Kota Mahesh's "ॐ शान्तिः" from Asato Ma, which
  has the same text, because his track moves straight on.
- **Teaching voices:** these are real reciters' recordings. They are not a review of the text, and
  the sloka text remains prototype content.

## Notes, normalizations, and known variations

- **No supplied Sanskrit text was altered.** The Devanagari and Roman
  transliterations were used exactly as provided in the specification.
- The supplied transliteration is a **child-friendly informal scheme**, not
  IAST. Reviewers may prefer IAST or ISO 15919 with diacritics; the data
  model stores one transliteration string per line, so replacing the scheme
  is a content-only change.
- **Known textual variations reviewers should weigh:**
  - *Guru Brahma*: some traditions write "गुरुर्देवो" as "गुरुर्देवो महेश्वरः"
    with variant sandhi renderings; "साक्षात् परब्रह्म" also appears alongside
    "परं ब्रह्म".
  - *Karagre Vasate*: a common variant reads "करमूले तु गोविन्दः" as
    "करमूले स्थितो ब्रह्मा", and the closing line sometimes appears as
    "प्रभाते करदर्शनम्" vs. "प्रभाते करदर्शनम् ॥" with the danda placement
    differing by source.
  - *Shubham Karoti*: "दीपज्योतिर्नमोऽस्तु ते" also circulates as
    "दीपज्योतिर्नमोऽस्तुते" (joined form — the form supplied was kept).
  - *Asato Ma*: "मृत्योर्मा अमृतं गमय" is often printed with sandhi as
    "मृत्योर्माऽमृतं गमय".
  - *Shuklam Baradharam* (added 2026-09-18): sourced from two agreeing
    published renderings (greenmesg.org, templepurohit.com). Often chanted
    with a leading "ॐ", omitted here to match the other lessons. Read as
    praising Vishnu in Vaishnava tradition and Ganesha in many households; the
    meaning text names both without ruling. Full source list and variant notes
    live in the sloka's `editorial` metadata.
  - *Shivashtakam* ("Prabhum Prananatham", added 2026-09-18): a nine-verse
    stotra. Base edition is drikpanchang.com's rendering (mid-word typesetting
    spaces joined), cross-checked against shrinathdham.com; sanskritdocuments.org
    was consulted but not copied (its edition carries reuse restrictions). Real
    inter-edition variants — गणेशादिपालम्/गणेशाधिपालम्, महामोहमारं/महामोहहारं,
    वटाधो/तटाधो, बलीवर्धमानं/बलीवर्दयानं, and the southern sandhi doublings of the
    phala verse — are enumerated in the sloka's `editorial.variationNotes`. None
    were corrected unilaterally; a qualified reviewer should choose the edition.
  These are recorded for reviewers; none were "corrected" unilaterally.

## On-device Chant Coach and content (added 2026-09-18)

The on-device chant check compares a recording against the sloka's **Devanagari
reference text**, which is the same prototype content flagged above. Two
consequences for reviewers:

- The check is only as correct as the reference text. A text a reviewer later
  revises changes what the coach treats as "matched"; the analyzer holds no
  independent authority over pronunciation.
- The evaluation text-normaliser drops the danda, avagraha, om, and Vedic
  accent marks and folds word-final म् to anusvāra before comparison
  (`services/chantAnalysis/devanagariText.ts`). This is for robustness of the
  akṣara comparison only and never alters the displayed content.
- **Line meanings are simplified paraphrases for ages 4–10**, written with
  respectful, non-exclusionary framing ("This sloka expresses…", "Many
  families chant…"). They are not literal word-by-word translations.
- **Hindi meanings** are prototype drafts (`reviewStatus:
  "prototype-draft"`) written for this prototype; they need native review.
- **UI translations** for Hindi, Telugu, Kannada, Tamil, and Marathi are
  prototype drafts; untranslated keys fall back to English (a notice in the
  Parent Area says so).
- **Audio**: no recorded audio ships. The browser speech-synthesis voice
  (hi-IN) is a labeled prototype fallback and must not be treated as a
  pronunciation reference. Professionally recorded, reviewed audio is a
  roadmap item.
- **Imagery**: only neutral cultural motifs are used (lotus, lamp, book,
  bell, sun, decorative geometry). No deity artwork was attempted, per the
  content guardrail.

## Version 2 foundation additions — 2026-07-21

- Added **Lokah Samastah Sukhino Bhavantu** as lesson 7. Its Devanagari,
  informal transliteration, meaning, tradition/source notes, and Hindi draft
  are marked `editorial-review`; they are not approved or authoritative.
- Preserved all eight Version 1 slokas. Asato Ma and Sarve Bhavantu remain
  distinct coming-soon prayers; neither was renamed or replaced.
- Added the development sample chapters **Ayodhya and King Dasharatha** and
  **The Kuru Family**, each marked `editorial-review`. They require source,
  cultural, translation, and child-safety review before production approval.
- Story fields structurally contain all six locale keys, but non-English
  story values are visibly labelled English editorial fallbacks, not reviewed
  translations.
- No audio asset is approved in the initial V2 manifest. Browser speech is a
  labelled fallback only and must not be used as a canonical pronunciation
  reference.
