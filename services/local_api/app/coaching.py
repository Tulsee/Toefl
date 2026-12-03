"""Evidence-based open-response coaching without automatic marks."""

from __future__ import annotations

import os
import re
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path
from threading import Lock

from fastapi import HTTPException

from . import config

_TRANSCRIPTION_LOCK = Lock()
WORDS = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)?")


STOP = set("""a an and are as at be been but by can could did do does for from had has have he her his how i if in
into is it its me my no not of on or our out she so than that the their them then there these they this to too up us
was we were what when where which who why will with would you your about after also because before should some such
just very more most other only over said than any each many much make made like well""".split())
GREETING = re.compile(r"(?:dear|hi|hello|hey|good (?:morning|afternoon|evening)|to whom)\b", re.I)
SIGN_OFF = re.compile(r"(?:sincerely|best(?: regards| wishes)?|kind regards|regards|warm regards|thank you|thanks|"
                      r"many thanks|yours|respectfully|all the best|cheers)\b", re.I)
TITLED = re.compile(r"\b(?:dr|prof|professor|mr|mrs|ms|dean|director|manager|coordinator|officer|advisor)\b", re.I)
INFORMAL = re.compile(r"\b(?:hey|gonna|wanna|gotta|yeah|yep|nope|thx|pls|plz|u|ur|lol|ok so|kinda)\b|!{2,}", re.I)
POSITION = re.compile(r"\b(?:i (?:strongly |partly |mostly )?(?:think|believe|feel|agree|disagree|support|oppose|"
                      r"would argue|doubt)|in my (?:view|opinion)|from my perspective|i'?m (?:not )?(?:convinced|sure)|"
                      r"i'd (?:say|argue)|my view is|i am (?:for|against))\b", re.I)
REASON = re.compile(r"\b(?:because|since|as a result|this means|the reason|so that|which means|due to|that's why|"
                    r"therefore|if\b[^.?!]*\b(?:will|would|can|could))\b", re.I)
EXAMPLE = re.compile(r"\b(?:for example|for instance|such as|e\.g|in my (?:city|town|country|school|experience|family|"
                     r"class|neighborhood|neighbourhood|hometown|university)|experience|as happened|happened in|"
                     r"imagine|when i|last (?:year|semester|month|week)|my (?:friend|cousin|brother|sister|parents?))\b|"
                     r"\b\d", re.I)
LINKERS = re.compile(r"\b(?:however|in addition|moreover|furthermore|at the same time|on the other hand|therefore|"
                     r"for this reason|in other words|that said|as a result|in contrast|even so|nevertheless|"
                     r"similarly|instead|in short|overall)\b", re.I)
# Cues that a requirement's action was carried out, keyed by the requirement's first word.
ACTION_CUES = {
    "ask": r"\?|\b(?:could you|would you|can you|please let me know|i would like to know|i'd like to know|i wonder)",
    "request": r"\?|\b(?:could you|would you|please|i would like|i'd like|i am writing to ask|request)",
    "apologize": r"\b(?:sorry|apologi[sz]e|apologies|my mistake|my fault)",
    "apologise": r"\b(?:sorry|apologi[sz]e|apologies|my mistake|my fault)",
    "thank": r"\b(?:thank|grateful|appreciate)",
    "suggest": r"\b(?:suggest|how about|could|we can|i can|would be happy|offer|perhaps|maybe|propose)",
    "offer": r"\b(?:i can|i could|i would be happy|i'd be happy|i am happy|i'm happy|let me|offer)",
    "invite": r"\b(?:invite|would you like|join us|you are welcome)",
    "recommend": r"\b(?:recommend|suggest|should|would be best)",
}


# "Ms. Ortiz" never ends a sentence; "9 a.m. section" does not, but "5 p.m. We ..." does.
TITLE_END = re.compile(r"(?:\b(?:mr|mrs|ms|dr|prof|st)|(?<![A-Za-z.])[A-Za-z])\.$", re.I)
SOFT_END = re.compile(r"\b(?:a\.m|p\.m|etc|e\.g|i\.e|no|vs)\.$", re.I)


def _sentences(text: str) -> list[tuple[int, int]]:
    """Spans of sentences or lines, so quotes are exact excerpts of the learner's own text."""
    spans = []

    def add(start: int, end: int) -> None:
        while start < end and text[start].isspace():
            start += 1
        while end > start and text[end - 1].isspace():
            end -= 1
        if WORDS.search(text[start:end]):
            spans.append((start, end))

    start = 0
    for match in re.finditer(r"[.!?]+(?=\s|$)|\n", text):
        if match[0] != "\n":
            head, following = text[start:match.end()], text[match.end():].lstrip(" \t")
            if SOFT_END.search(head):
                if not following[:1].isupper():
                    continue
            elif TITLE_END.search(head):
                continue
        add(start, match.end())
        start = match.end()
    add(start, len(text))
    return spans


def _stems(words: list[str]) -> set[str]:
    return {w.casefold()[:5] for w in words if len(w) > 3 and w.casefold() not in STOP}


def _quote(text: str, span: tuple[int, int], limit: int = 160) -> str:
    start, end = span
    if end - start <= limit:
        return text[start:end]
    cut = text.rfind(" ", start, start + limit)
    return text[start:cut if cut > start else start + limit]


def _first(pattern: re.Pattern | str, text: str, spans: list[tuple[int, int]]) -> str:
    compiled = re.compile(pattern, re.I) if isinstance(pattern, str) else pattern
    for span in spans:
        if compiled.search(text[span[0]:span[1]]):
            return _quote(text, span)
    return ""


def _check(label: str, quote: str, found_tip: str, missing_tip: str) -> dict:
    return {"label": label, "found": bool(quote), "quote": quote, "tip": found_tip if quote else missing_tip}


def _requirement(requirement: str, scenario: set[str], text: str, spans: list[tuple[int, int]],
                 used: set[int]) -> dict:
    """Find the sentence that most plausibly carries out one email requirement. A pointer, not a judgement."""
    verb = (WORDS.findall(requirement) or [""])[0].casefold()
    cue = ACTION_CUES.get(verb)
    wanted = _stems(WORDS.findall(requirement)) - {verb[:5]}
    # "Explain what happened" names no content of its own: the situation's words stand in for it.
    background = scenario if len(wanted) < 2 else set()
    best, best_score = None, 0.0
    for index, (start, end) in enumerate(spans):
        sentence = text[start:end]
        stems = _stems(WORDS.findall(sentence))
        overlap = len(wanted & stems) + 0.5 * min(len(background & stems), 4)
        score = overlap + (2 if cue and re.search(cue, sentence, re.I) else 0) - (0.5 if index in used else 0)
        if score > best_score:
            best, best_score = index, score
    if best is None or best_score < 1:
        return _check(requirement, "", "", "No sentence clearly does this yet. Give it its own sentence or two "
                                            "with a specific detail.")
    used.add(best)
    return _check(requirement, _quote(text, spans[best]),
                  "Possible match. Check that this sentence fully covers the point and adds a specific detail.", "")


def _email_checks(stimulus: dict, text: str, spans: list[tuple[int, int]]) -> list[dict]:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    recipient = str(stimulus.get("recipient", ""))
    name = recipient.split(",")[0].strip()
    checks = []
    used: set[int] = set()
    scenario = _stems(WORDS.findall(str(stimulus.get("scenario", ""))))
    body = [span for span in spans
            if not GREETING.match(text[span[0]:span[1]]) and not SIGN_OFF.match(text[span[0]:span[1]])]
    for requirement in stimulus.get("requirements", []):
        checks.append(_requirement(requirement, scenario, text, body, used))
    greeting = lines[0] if lines and GREETING.match(lines[0]) else ""
    formal_reader = bool(TITLED.search(recipient))
    if greeting and formal_reader and re.match(r"(?:hi|hey|hello)\b", greeting, re.I):
        greeting_tip = f"This greeting is casual for {name or 'this reader'}. 'Dear {name or '...'},' is safer."
    else:
        greeting_tip = "Check that the greeting uses the reader's title and name."
    checks.append(_check("Greeting", greeting, greeting_tip,
                         f"Start with a greeting such as 'Dear {name},'." if name else "Start with a greeting."))
    closing = next((line for line in reversed(lines[-4:]) if SIGN_OFF.match(line)), "")
    checks.append(_check("Closing", closing, "Follow the closing with your name on the next line.",
                         "End with a closing such as 'Best regards,' and your name."))
    return checks


def _discussion_checks(stimulus: dict, text: str, spans: list[tuple[int, int]]) -> list[dict]:
    opening = spans[:2]
    checks = [_check("Your position", _first(POSITION, text, opening) or _first(r"\bshould\b", text, opening),
                     "Your view is stated early. Keep the rest of the post consistent with it.",
                     "State your view in the first sentence, for example 'I think ... because ...'.")]
    for post in stimulus.get("posts", []):
        author = str(post.get("name", "")).strip()
        if author:
            checks.append(_check(f"Responds to {author}", _first(rf"\b{re.escape(author)}\b", text, spans),
                                 f"You engage with {author}. Make sure you add something new, not just agree.",
                                 f"Mention {author}'s point by name and agree, disagree or build on it."))
    checks.append(_check("A reason", _first(REASON, text, spans),
                         "Check that the reason answers the professor's question directly.",
                         "Add a reason with 'because' or 'this means'."))
    checks.append(_check("A specific example", _first(EXAMPLE, text, spans),
                         "A concrete example makes the reason convincing.",
                         "Add one specific example: a place, a study or something you experienced."))
    checks.append(_check("Linking words", _first(LINKERS, text, spans),
                         "Linking words show how your ideas connect.",
                         "Connect ideas with phrases such as 'however', 'at the same time' or 'for this reason'."))
    return checks


def _copied_from_prompt(stimulus: dict, text: str) -> str:
    """The first run of twelve or more words copied from the prompt or posts."""
    sources = [str(stimulus.get("scenario", ""))]
    professor = stimulus.get("professor") or {}
    sources.append(str(professor.get("text", "")))
    sources += [str(post.get("text", "")) for post in stimulus.get("posts", [])]
    prompt = [w.casefold() for w in WORDS.findall(" ".join(sources))]
    size = 12
    grams = {tuple(prompt[i:i + size]) for i in range(len(prompt) - size + 1)}
    words = list(WORDS.finditer(text))
    for i in range(len(words) - size + 1):
        if tuple(w[0].casefold() for w in words[i:i + size]) in grams:
            return text[words[i].start():words[i + size - 1].end()]
    return ""


def writing(group: dict, text: str, task: str) -> dict:
    """Quote-backed revision prompts for an email or discussion post. It never assigns a mark."""
    matches = list(WORDS.finditer(text))
    paragraphs = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    spans = _sentences(text)
    notes: list[dict] = []
    if task == "email":
        checklist = list(group.get("requirements", []))
        checks = _email_checks(group, text, spans)
        short = 80
    else:
        checklist = ["State your contribution to the discussion.", "Support it with a specific reason or example.",
                     "Explain how your point responds to the question or an earlier post."]
        checks = _discussion_checks(group, text, spans)
        short = 100
        if len(paragraphs) == 1 and len(matches) > 150:
            notes.append({"quote": "", "tip": "This is one long block. A short paragraph break can make the "
                                              "reply to a classmate easier to follow."})
    if len(matches) < short:
        notes.append({"quote": "", "tip": f"At {len(matches)} words this is short. Strong responses usually "
                                          f"develop each point with a reason and a specific detail."})
    copied = _copied_from_prompt(group, text)
    if copied:
        notes.append({"quote": copied, "tip": "This repeats the prompt word for word. Restate it in your own "
                                              "words, or cut it and use the space for your own ideas."})
    informal = INFORMAL.search(text)
    if informal and task == "email":
        notes.append({"quote": informal[0], "tip": "This is very informal for an email to staff or faculty."})
    for first, second in zip(matches, matches[1:]):
        if first[0].casefold() == second[0].casefold() and text[first.end():second.start()].isspace():
            notes.append({"quote": text[first.start():second.end()],
                          "tip": "Check whether the adjacent repetition was intentional."})
            break
    lower_i = re.search(r"(?<![A-Za-z'’.])i(?=['’][a-z]|[\s,;:!?]|$)", text)
    if lower_i:
        span = next((s for s in spans if s[0] <= lower_i.start() < s[1]), (lower_i.start(), lower_i.end()))
        notes.append({"quote": _quote(text, span), "tip": "Write the pronoun 'I' as a capital letter."})
    for span in spans:
        if len(WORDS.findall(text[span[0]:span[1]])) > 40:
            notes.append({"quote": _quote(text, span, 90), "tip": "This sentence runs past 40 words. Splitting "
                                                                  "it in two may make it clearer."})
            break
    return {"kind": "writing", "word_count": len(matches), "paragraph_count": len(paragraphs),
            "sentence_count": len(spans), "checklist": checklist, "checks": checks, "notes": notes}


_UNITS = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
          "sixteen seventeen eighteen nineteen").split()
_TENS = {word: 10 * (i + 2) for i, word in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}


def _spoken_tokens(text: str) -> list[str]:
    """Words and numbers for comparison. The transcript writes '15' where the script says 'fifteen'."""
    tokens = re.findall(r"[a-z]+(?:['’][a-z]+)?|\d+", text.casefold().replace("’", "'"))
    out: list[str] = []
    i = 0
    while i < len(tokens):
        token = tokens[i]
        if token in _TENS:
            value = _TENS[token]
            if i + 1 < len(tokens) and tokens[i + 1] in _UNITS[1:10]:
                value += _UNITS.index(tokens[i + 1])
                i += 1
            out.append(str(value))
        elif token in _UNITS:
            out.append(str(_UNITS.index(token)))
        else:
            out.append(token)
        i += 1
    return out


def _decode(path: Path):
    """Read any recording PyAV can open into 16 kHz mono float32 samples.

    Decoding happens here rather than in faster-whisper: its own decoder passes an argument that
    PyAV 15 and later reject, which made every transcription fail.
    """
    import av
    import numpy as np

    resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
    chunks = []
    with av.open(str(path)) as container:
        stream = container.streams.audio[0]
        for frame in container.decode(stream):
            chunks.extend(out.to_ndarray().reshape(-1) for out in resampler.resample(frame))
        chunks.extend(out.to_ndarray().reshape(-1) for out in resampler.resample(None))
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32) / 32768.0


@lru_cache(maxsize=1)
def _speech_engine(model_dir: str):
    from faster_whisper import WhisperModel

    return WhisperModel(model_dir, device="cpu", compute_type="int8", local_files_only=True)


def speech(recording_path: str, reference: str | None) -> dict:
    model = os.environ.get("BANDWISE_WHISPER_MODEL_DIR")
    path = (config.DATA_DIR / recording_path).resolve()
    if config.recordings_dir().resolve() not in path.parents or not path.is_file():
        raise HTTPException(404, "The recording file could not be opened.")
    if not model or not Path(model).is_dir():
        raise HTTPException(503, "Set BANDWISE_WHISPER_MODEL_DIR to an installed local Faster Whisper model.")
    try:
        audio = _decode(path)
    except ImportError as exc:
        raise HTTPException(503, "Local transcription is unavailable. Install the asr extra.") from exc
    except Exception as exc:  # PyAV raises its own error types for damaged or empty files
        raise HTTPException(422, "This recording could not be read. Listen to it and record it again.") from exc
    if not _TRANSCRIPTION_LOCK.acquire(blocking=False):
        raise HTTPException(409, "A recording is already being transcribed. Try again when it finishes.")
    try:
        engine = _speech_engine(str(Path(model).resolve()))
        results, _ = engine.transcribe(audio, language="en", vad_filter=True,
                                       condition_on_previous_text=False, beam_size=3)
        segments = [{"start": round(segment.start, 2), "end": round(segment.end, 2),
                     "text": segment.text.strip(),
                     "uncertain": segment.avg_logprob < -1 or segment.no_speech_prob > 0.35}
                    for segment in results if segment.text.strip()]
    except (ImportError, OSError, TypeError, ValueError, RuntimeError) as exc:
        raise HTTPException(503, "Local transcription is unavailable. Check the model and audio dependencies.") from exc
    finally:
        _TRANSCRIPTION_LOCK.release()
    differences = []
    reliable = segments and not any(segment["uncertain"] for segment in segments)
    if reference and reliable:
        actual = _spoken_tokens(" ".join(segment["text"] for segment in segments))
        expected = _spoken_tokens(reference)
        matcher = SequenceMatcher(None, expected, actual, autojunk=False)
        differences = [{"expected": " ".join(expected[a:b]), "heard": " ".join(actual[c:d])}
                       for tag, a, b, c, d in matcher.get_opcodes() if tag != "equal"]
    return {"kind": "speech", "segments": segments, "differences": differences}
