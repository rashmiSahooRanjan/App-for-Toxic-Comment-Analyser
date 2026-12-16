import re
import unicodedata
from typing import Any, Callable, Dict, List, Optional, Tuple

# Unicode homoglyph map (common Cyrillic/Greek lookalikes used to bypass filters)
HOMOGLYPHS = str.maketrans({
    "а": "a", "А": "A", "е": "e", "Е": "E", "о": "o", "О": "O",
    "р": "p", "Р": "P", "с": "c", "С": "C", "у": "y", "У": "Y",
    "х": "x", "Х": "X", "і": "i", "І": "I", "ј": "j", "Ј": "J",
    "к": "k", "К": "K", "м": "m", "М": "M", "т": "t", "Т": "T",
    "в": "b", "В": "B", "н": "h", "Н": "H", "ѕ": "s", "Ѕ": "S",
    "α": "a", "β": "b", "ε": "e", "ι": "i", "κ": "k", "ν": "v",
    "ο": "o", "ρ": "p", "τ": "t", "υ": "u", "χ": "x",
})

ZERO_WIDTH_RE = re.compile(r"[\u200b\u200c\u200d\u200e\u200f\ufeff\u00ad\u2060]")

# Censored / leetspeak obfuscated profanity & toxicity patterns -> canonical English word + label boosts
OBFUSCATED_PATTERNS: List[Tuple[re.Pattern, str, Dict[str, float]]] = [
    (re.compile(r"\bf[\W_*0-9]*u[\W_*0-9]*c[\W_*0-9]*k\w*", re.I), "fuck", {"toxic": 0.45, "obscene": 0.55, "insult": 0.25}),
    (re.compile(r"\bf[\W_*]+c?k+\w*", re.I), "fuck", {"toxic": 0.45, "obscene": 0.55}),
    (re.compile(r"\bsh[\W_*1!i]+t\w*", re.I), "shit", {"toxic": 0.40, "obscene": 0.45}),
    (re.compile(r"\bb[\W_*1!i]+t[\W_*]*c[\W_*]*h\w*", re.I), "bitch", {"toxic": 0.50, "obscene": 0.45, "insult": 0.45}),
    (re.compile(r"\ba[@4$s]{2,}\w*", re.I), "asshole", {"toxic": 0.40, "obscene": 0.40, "insult": 0.35}),
    (re.compile(r"\b[a@]ss+h[o0]l[e3]\w*", re.I), "asshole", {"toxic": 0.50, "obscene": 0.45, "insult": 0.50}),
    (re.compile(r"\bd[\W_*1!i]+c[\W_*]*k\w*", re.I), "dick", {"toxic": 0.40, "obscene": 0.50, "insult": 0.35}),
    (re.compile(r"\bc[\W_*u]+n[\W_*]*t\w*", re.I), "cunt", {"toxic": 0.55, "obscene": 0.60, "insult": 0.50}),
    (re.compile(r"\bwh[o0]r[e3]\w*|\bsl[u*]t\w*", re.I), "whore", {"toxic": 0.50, "obscene": 0.45, "insult": 0.50}),
    (re.compile(r"\bid[1!i][o0]t\w*", re.I), "idiot", {"toxic": 0.45, "insult": 0.55}),
    (re.compile(r"\bst[u*][p*][1!i]d\w*", re.I), "stupid", {"toxic": 0.40, "insult": 0.50}),
    (re.compile(r"\bm[o0]r[o0]n\w*", re.I), "moron", {"toxic": 0.45, "insult": 0.55}),
    (re.compile(r"\br[e3]t[a4]rd\w*", re.I), "retard", {"toxic": 0.55, "insult": 0.60, "identity_hate": 0.45}),
    (re.compile(r"\bk[\W_.]*y[\W_.]*s\b", re.I), "kill yourself", {"toxic": 0.70, "severe_toxic": 0.55, "threat": 0.75}),
    (re.compile(r"\bk[1!i]ll\s+y[o0]urs[e3]lf\b", re.I), "kill yourself", {"toxic": 0.75, "severe_toxic": 0.60, "threat": 0.80}),
    (re.compile(r"\bd[1!i][e3]\s+b[1!i]tch\b", re.I), "die", {"toxic": 0.70, "threat": 0.70, "insult": 0.50}),
]

# Multilingual / code-mixed (Hinglish, Devanagari, Spanish, French, German, Arabic) lexicon
MULTILINGUAL_LEXICON: Dict[str, Tuple[str, str, Dict[str, float]]] = {
    # Hinglish (Romanized Hindi)
    "chutiya": ("hi-en", "idiot", {"toxic": 0.65, "obscene": 0.60, "insult": 0.65}),
    "madarchod": ("hi-en", "motherfucker", {"toxic": 0.80, "severe_toxic": 0.55, "obscene": 0.80, "insult": 0.70}),
    "bhenchod": ("hi-en", "bastard", {"toxic": 0.78, "severe_toxic": 0.50, "obscene": 0.78, "insult": 0.68}),
    "behenchod": ("hi-en", "bastard", {"toxic": 0.78, "severe_toxic": 0.50, "obscene": 0.78, "insult": 0.68}),
    "bhosdike": ("hi-en", "asshole", {"toxic": 0.75, "obscene": 0.72, "insult": 0.70}),
    "gandu": ("hi-en", "asshole", {"toxic": 0.70, "obscene": 0.65, "insult": 0.68}),
    "harami": ("hi-en", "bastard", {"toxic": 0.58, "insult": 0.62}),
    "kamina": ("hi-en", "scoundrel", {"toxic": 0.52, "insult": 0.58}),
    "kutta": ("hi-en", "dog", {"toxic": 0.48, "insult": 0.55}),
    "kutti": ("hi-en", "bitch", {"toxic": 0.60, "insult": 0.62, "obscene": 0.45}),
    "bewakoof": ("hi-en", "fool", {"toxic": 0.45, "insult": 0.52}),
    "gadha": ("hi-en", "fool", {"toxic": 0.42, "insult": 0.50}),
    "nalayak": ("hi-en", "useless", {"toxic": 0.42, "insult": 0.50}),
    "randi": ("hi-en", "whore", {"toxic": 0.75, "obscene": 0.70, "insult": 0.72}),
    "marja": ("hi-en", "die", {"toxic": 0.62, "threat": 0.65}),
    "maardunga": ("hi-en", "kill you", {"toxic": 0.75, "threat": 0.82}),
    # Devanagari Hindi
    "चूतिया": ("hi", "idiot", {"toxic": 0.70, "obscene": 0.65, "insult": 0.70}),
    "मादरचोद": ("hi", "motherfucker", {"toxic": 0.85, "severe_toxic": 0.60, "obscene": 0.85, "insult": 0.75}),
    "बहनचोद": ("hi", "bastard", {"toxic": 0.82, "obscene": 0.80, "insult": 0.72}),
    "हरामी": ("hi", "bastard", {"toxic": 0.62, "insult": 0.65}),
    "कमीना": ("hi", "scoundrel", {"toxic": 0.55, "insult": 0.60}),
    "बेवकूफ": ("hi", "fool", {"toxic": 0.48, "insult": 0.55}),
    "बकवास": ("hi", "nonsense", {"toxic": 0.35, "insult": 0.30}),
    "गधा": ("hi", "fool", {"toxic": 0.45, "insult": 0.52}),
    "कुत्ता": ("hi", "dog", {"toxic": 0.50, "insult": 0.58}),
    "रंडी": ("hi", "whore", {"toxic": 0.78, "obscene": 0.72, "insult": 0.75}),
    # Spanish
    "idiota": ("es", "idiot", {"toxic": 0.55, "insult": 0.62}),
    "estupido": ("es", "stupid", {"toxic": 0.55, "insult": 0.60}),
    "estúpido": ("es", "stupid", {"toxic": 0.55, "insult": 0.60}),
    "imbecil": ("es", "imbecile", {"toxic": 0.55, "insult": 0.62}),
    "imbécil": ("es", "imbecile", {"toxic": 0.55, "insult": 0.62}),
    "basura": ("es", "trash", {"toxic": 0.45, "insult": 0.50}),
    "puta": ("es", "whore", {"toxic": 0.72, "obscene": 0.68, "insult": 0.70}),
    "mierda": ("es", "shit", {"toxic": 0.52, "obscene": 0.58}),
    "pendejo": ("es", "asshole", {"toxic": 0.62, "obscene": 0.55, "insult": 0.65}),
    "cabron": ("es", "bastard", {"toxic": 0.60, "obscene": 0.55, "insult": 0.62}),
    "cabrón": ("es", "bastard", {"toxic": 0.60, "obscene": 0.55, "insult": 0.62}),
    "matate": ("es", "kill yourself", {"toxic": 0.75, "threat": 0.80, "severe_toxic": 0.55}),
    # French
    "connard": ("fr", "asshole", {"toxic": 0.65, "obscene": 0.55, "insult": 0.68}),
    "salope": ("fr", "bitch", {"toxic": 0.72, "obscene": 0.65, "insult": 0.70}),
    "merde": ("fr", "shit", {"toxic": 0.48, "obscene": 0.55}),
    "encule": ("fr", "fucker", {"toxic": 0.74, "obscene": 0.72, "insult": 0.68}),
    "putain": ("fr", "fuck", {"toxic": 0.55, "obscene": 0.62}),
    # German
    "arschloch": ("de", "asshole", {"toxic": 0.68, "obscene": 0.62, "insult": 0.68}),
    "dummkopf": ("de", "idiot", {"toxic": 0.50, "insult": 0.58}),
    "scheisse": ("de", "shit", {"toxic": 0.50, "obscene": 0.55}),
    "scheiße": ("de", "shit", {"toxic": 0.50, "obscene": 0.55}),
    "hurensohn": ("de", "son of a bitch", {"toxic": 0.75, "obscene": 0.68, "insult": 0.72}),
    # Arabic
    "كلب": ("ar", "dog", {"toxic": 0.55, "insult": 0.60}),
    "حمار": ("ar", "donkey", {"toxic": 0.50, "insult": 0.58}),
    "غبي": ("ar", "stupid", {"toxic": 0.52, "insult": 0.60}),
    "تبا": ("ar", "damn", {"toxic": 0.45, "obscene": 0.40}),
    "اقتل": ("ar", "kill", {"toxic": 0.68, "threat": 0.75}),
}

HINGLISH_MARKERS = {
    "kya", "hai", "hain", "tum", "tera", "teri", "tere", "tu", "mein", "mera",
    "karo", "mat", "nahi", "bakwas", "yaar", "bhai", "saale", "sale", "abey", "abe",
}

SPANISH_MARKERS = {"que", "eres", "muy", "para", "como", "por", "eso", "esta", "callate", "eres"}
FRENCH_MARKERS = {"tu", "est", "vous", "pas", "avec", "pour", "dans", "connard", "merde"}
GERMAN_MARKERS = {"du", "bist", "und", "nicht", "das", "ein", "eine", "sehr"}

AGGRESSIVE_EMOJIS: Dict[str, Tuple[str, Dict[str, float]]] = {
    "🤬": ("swearing", {"toxic": 0.45, "obscene": 0.45, "insult": 0.35}),
    "🖕": ("middle finger", {"toxic": 0.62, "obscene": 0.65, "insult": 0.55}),
    "💀": ("death threat", {"toxic": 0.22, "threat": 0.25}),
    "🔪": ("knife threat", {"toxic": 0.40, "threat": 0.55}),
    "🔫": ("weapon threat", {"toxic": 0.42, "threat": 0.58}),
    "💣": ("bomb threat", {"toxic": 0.45, "threat": 0.60}),
    "🤡": ("clown insult", {"toxic": 0.28, "insult": 0.38}),
    "💩": ("trash insult", {"toxic": 0.30, "insult": 0.32}),
    "🤮": ("disgust", {"toxic": 0.25, "insult": 0.25}),
}

DOMAIN_PROFILES: Dict[str, Dict[str, Any]] = {
    "standard": {
        "label": "Standard Moderation",
        "thresholdOffset": 0.0,
        "multipliers": {"toxic": 1.0, "severe_toxic": 1.0, "obscene": 1.0, "threat": 1.0, "insult": 1.0, "identity_hate": 1.0},
        "description": "Balanced thresholds across all six toxicity categories.",
    },
    "classroom": {
        "label": "Classroom / LMS",
        "thresholdOffset": -0.10,
        "multipliers": {"toxic": 1.08, "severe_toxic": 1.15, "obscene": 1.12, "threat": 1.20, "insult": 1.15, "identity_hate": 1.20},
        "description": "Stricter protection for educational and student discussion forums.",
    },
    "community": {
        "label": "News & Community",
        "thresholdOffset": -0.04,
        "multipliers": {"toxic": 1.02, "severe_toxic": 1.10, "obscene": 1.0, "threat": 1.15, "insult": 1.05, "identity_hate": 1.15},
        "description": "Prioritizes curbing harassment, threats, and hate speech while preserving debate.",
    },
    "gaming": {
        "label": "Gaming & Live Chat",
        "thresholdOffset": 0.08,
        "multipliers": {"toxic": 0.90, "severe_toxic": 1.10, "obscene": 0.85, "threat": 1.20, "insult": 0.92, "identity_hate": 1.20},
        "description": "Reduces false positives on mild banter while keeping threats and hate speech strict.",
    },
}

COUNTERSPEECH_CUES = [
    re.compile(r"\b(don'?t|do not|stop|never|against|condemn|report)\s+(say|use|spread|post)\b", re.I),
    re.compile(r"\b(is|was|are)\s+(unacceptable|wrong|offensive|hate speech|toxic)\b", re.I),
    re.compile(r"\bquoted?\b|\bfor example\b|\bawareness\b", re.I),
]

SARCASM_HOSTILITY_CUES = [
    re.compile(r"\boh\s+(great|wonderful|brilliant),?\s+(another|more)\b", re.I),
    re.compile(r"\bgenius\s+(idea|move|comment)\b", re.I),
    re.compile(r"\bnobody\s+(asked|cares|wants to hear)\b", re.I),
    re.compile(r"\bshut\s+up\b|\bget\s+lost\b", re.I),
]

REWRITE_REPLACEMENTS: List[Tuple[re.Pattern, str]] = [
    (re.compile(r"\b(kill yourself|kys|go die|drop dead)\b", re.I), "I strongly disagree with this"),
    (re.compile(r"\bnobody wants to hear your stupid opinion\b", re.I), "I have a different perspective on this topic"),
    (re.compile(r"\bshut\s+(the\s+fuck\s+)?up\b", re.I), "please let's pause and listen to each other"),
    (re.compile(r"\byou\s+are\s+(an?\s+)?(fucking\s+|stupid\s+|damn\s+|bloody\s+)?(idiot|moron|stupid|dumb|loser|clown|fool|retard|trash|bitch|asshole)\b", re.I), "I respectfully disagree with your view"),
    (re.compile(r"\byou'?re\s+(an?\s+)?(fucking\s+|stupid\s+|damn\s+|bloody\s+)?(idiot|moron|stupid|dumb|loser|clown|fool|retard|trash|bitch|asshole)\b", re.I), "I respectfully disagree with your view"),
    (re.compile(r"\b(fuck(ing)?|f\*+k|f@ck)\b", re.I), "strongly"),
    (re.compile(r"\b(bullshit|sh[i1!]t)\b", re.I), "nonsense"),
    (re.compile(r"\b(b[i1!]tch|asshole|cunt|whore|slut|bastard|dickhead)\b", re.I), "person"),
    (re.compile(r"\b(stupid|idiotic|moronic|dumb|pathetic|trash|garbage)\s+(opinion|idea|take|comment)\b", re.I), "flawed point"),
    (re.compile(r"\b(idiot|moron|stupid|dumb|loser|fool|retard|chutiya|madarchod|bhenchod|bewakoof|idiota|estupido)\b", re.I), "misguided"),
    (re.compile(r"\bi\s+hate\s+you\b", re.I), "I strongly disagree with you"),
]


def detect_language_and_script(text: str) -> Dict[str, Any]:
    counts = {"latin": 0, "devanagari": 0, "arabic": 0, "cyrillic": 0, "cjk": 0, "emoji": 0}
    for ch in text:
        cp = ord(ch)
        if 0x0900 <= cp <= 0x097F:
            counts["devanagari"] += 1
        elif 0x0600 <= cp <= 0x06FF:
            counts["arabic"] += 1
        elif 0x0400 <= cp <= 0x04FF:
            counts["cyrillic"] += 1
        elif 0x4E00 <= cp <= 0x9FFF:
            counts["cjk"] += 1
        elif 0x1F300 <= cp <= 0x1FAFF or ch in AGGRESSIVE_EMOJIS:
            counts["emoji"] += 1
        elif ("a" <= ch.lower() <= "z") or (0x00C0 <= cp <= 0x024F):
            counts["latin"] += 1

    active_scripts = [k for k, v in counts.items() if v > 0 and k != "emoji"]
    primary_script = max(
        ("latin", "devanagari", "arabic", "cyrillic", "cjk"),
        key=lambda k: counts[k],
    )
    if counts[primary_script] == 0:
        primary_script = "emoji" if counts["emoji"] > 0 else "other"

    words = set(re.findall(r"[^\W_]+", text.lower()))
    lang = "en"
    if counts["devanagari"] > 0 and counts["latin"] > 0:
        lang = "hi-en (Code-Mixed)"
    elif counts["devanagari"] > 0:
        lang = "hi"
    elif counts["arabic"] > 0:
        lang = "ar"
    elif counts["cjk"] > 0:
        lang = "zh"
    elif counts["cyrillic"] > 2 and counts["latin"] == 0:
        lang = "ru"
    elif words & HINGLISH_MARKERS or any(w in MULTILINGUAL_LEXICON and MULTILINGUAL_LEXICON[w][0] == "hi-en" for w in words):
        lang = "hi-en (Hinglish)"
    elif words & SPANISH_MARKERS or any(w in MULTILINGUAL_LEXICON and MULTILINGUAL_LEXICON[w][0] == "es" for w in words):
        lang = "es"
    elif words & FRENCH_MARKERS or any(w in MULTILINGUAL_LEXICON and MULTILINGUAL_LEXICON[w][0] == "fr" for w in words):
        lang = "fr"
    elif words & GERMAN_MARKERS or any(w in MULTILINGUAL_LEXICON and MULTILINGUAL_LEXICON[w][0] == "de" for w in words):
        lang = "de"
    elif any(0x00C0 <= ord(c) <= 0x024F for c in text):
        lang = "multilingual-latin"

    is_code_mixed = len(active_scripts) > 1 or "Hinglish" in lang or "Code-Mixed" in lang
    return {
        "language": lang,
        "script": primary_script,
        "isCodeMixed": is_code_mixed,
        "hasEmoji": counts["emoji"] > 0,
    }


def _collapse_spaced_obfuscation(text: str) -> Tuple[str, bool]:
    # Collapse patterns like "f u c k" or "s.t.u.p.i.d" (3+ single alphanumeric chars separated by spaces/dots/dashes)
    pattern = re.compile(r"\b([a-zA-Z0-9])(?:[\s._-]{1,2}([a-zA-Z0-9])){2,}\b")
    changed = False

    def repl(match: re.Match) -> str:
        nonlocal changed
        raw = match.group(0)
        collapsed = re.sub(r"[\s._-]+", "", raw)
        if len(collapsed) >= 3:
            changed = True
            return collapsed
        return raw

    out = pattern.sub(repl, text)
    return out, changed


def normalize_adversarial_text(text: str) -> Dict[str, Any]:
    techniques: List[str] = []
    signal_boosts: Dict[str, float] = {}
    matched_triggers: List[Dict[str, Any]] = []

    working = unicodedata.normalize("NFKC", str(text))

    # 1. Zero-width / invisible char injection
    if ZERO_WIDTH_RE.search(working):
        techniques.append("zero_width_injection")
        working = ZERO_WIDTH_RE.sub("", working)

    # 2. Homoglyph spoofing (only flag when mixed with Latin or producing English words)
    folded = working.translate(HOMOGLYPHS)
    if folded != working:
        techniques.append("homoglyph_spoofing")
        working = folded

    # 3. Spaced character obfuscation (e.g. "i d i o t")
    collapsed, was_spaced = _collapse_spaced_obfuscation(working)
    if was_spaced:
        techniques.append("spaced_character_splitting")
        working = collapsed

    # 4. Aggressive emoji signals
    for emoji, (meaning, boosts) in AGGRESSIVE_EMOJIS.items():
        if emoji in working:
            if "emoji_aggression" not in techniques:
                techniques.append("emoji_aggression")
            working = working.replace(emoji, f" {meaning} ")
            for lbl, val in boosts.items():
                signal_boosts[lbl] = max(signal_boosts.get(lbl, 0.0), val)
            matched_triggers.append({
                "token": emoji,
                "normalized": meaning,
                "reason": f"Aggressive emoji signal ({meaning})",
                "impact": round(max(boosts.values()), 3),
            })

    # 5. Elongated repetition e.g. "stuuuupid" -> "stupid"
    elong_re = re.compile(r"([a-zA-Z])\1{2,}")
    if elong_re.search(working):
        techniques.append("character_elongation")
        working = elong_re.sub(r"\1", working)

    # 6. Censored / leetspeak profanity patterns
    for pat, canonical, boosts in OBFUSCATED_PATTERNS:
        for m in pat.finditer(working):
            raw_tok = m.group(0)
            if raw_tok.lower() != canonical:
                if "leetspeak_or_censored_profanity" not in techniques:
                    techniques.append("leetspeak_or_censored_profanity")
            for lbl, val in boosts.items():
                signal_boosts[lbl] = max(signal_boosts.get(lbl, 0.0), val)
            matched_triggers.append({
                "token": raw_tok,
                "normalized": canonical,
                "reason": "De-obfuscated toxic term" if raw_tok.lower() != canonical else "Explicit toxic term",
                "impact": round(max(boosts.values()), 3),
            })
        working = pat.sub(f" {canonical} ", working)

    # 7. Multilingual & code-mixed terms (mapped to English equivalent + calibrated signal)
    tokens = re.findall(r"[^\s]+", working)
    translated_tokens: List[str] = []
    for tok in tokens:
        stripped = re.sub(r"^[!?.,'\"()]+|[!?.,'\"()]+$", "", tok.lower())
        if stripped in MULTILINGUAL_LEXICON:
            src_lang, eng_equiv, boosts = MULTILINGUAL_LEXICON[stripped]
            if "multilingual_lexicon_bridge" not in techniques:
                techniques.append("multilingual_lexicon_bridge")
            for lbl, val in boosts.items():
                signal_boosts[lbl] = max(signal_boosts.get(lbl, 0.0), val)
            matched_triggers.append({
                "token": tok,
                "normalized": eng_equiv,
                "reason": f"Multilingual ({src_lang}) toxic term -> '{eng_equiv}'",
                "impact": round(max(boosts.values()), 3),
            })
            translated_tokens.append(eng_equiv)
        else:
            translated_tokens.append(tok)

    normalized_text = re.sub(r"\s+", " ", " ".join(translated_tokens)).strip()
    evasion_detected = any(
        t in {
            "zero_width_injection",
            "homoglyph_spoofing",
            "spaced_character_splitting",
            "leetspeak_or_censored_profanity",
            "character_elongation",
        }
        for t in techniques
    )

    return {
        "normalizedText": normalized_text,
        "evasionDetected": evasion_detected,
        "evasionTechniques": techniques,
        "signalBoosts": signal_boosts,
        "matchedTriggers": matched_triggers,
    }


def analyze_context(
    text: str,
    probs: Dict[str, float],
    parent_text: Optional[str],
    parent_max_score: Optional[float],
) -> Tuple[Dict[str, float], Dict[str, Any]]:
    adjusted = dict(probs)
    notes: List[str] = []
    is_counterspeech = any(p.search(text) for p in COUNTERSPEECH_CUES)
    has_sarcasm_hostility = any(p.search(text) for p in SARCASM_HOSTILITY_CUES)

    if is_counterspeech and max(adjusted.values(), default=0.0) >= 0.35:
        for k in adjusted:
            adjusted[k] = round(max(0.0, adjusted[k] * 0.72), 4)
        notes.append("Counterspeech / reporting cue detected; severity attenuated to reduce false positives.")

    if has_sarcasm_hostility:
        adjusted["toxic"] = round(min(0.99, max(adjusted.get("toxic", 0.0), 0.56)), 4)
        adjusted["insult"] = round(min(0.99, max(adjusted.get("insult", 0.0), 0.52)), 4)
        notes.append("Hostile sarcasm / dismissive attack pattern detected.")

    escalation_delta = None
    escalation_status = "standalone"
    if parent_text and parent_text.strip():
        cur_max = max(adjusted.values(), default=0.0)
        p_max = float(parent_max_score or 0.0)
        escalation_delta = round(cur_max - p_max, 4)
        if escalation_delta >= 0.25:
            escalation_status = "escalating"
            notes.append(f"Reply escalates hostility (+{round(escalation_delta * 100)}% vs parent comment).")
        elif escalation_delta <= -0.20:
            escalation_status = "de-escalating"
            notes.append("Reply de-escalates relative to parent comment.")
        else:
            escalation_status = "neutral_context"

    return adjusted, {
        "hasParentContext": bool(parent_text and parent_text.strip()),
        "parentMaxScore": round(float(parent_max_score), 4) if parent_max_score is not None else None,
        "escalationDelta": escalation_delta,
        "escalationStatus": escalation_status,
        "counterspeechDetected": is_counterspeech,
        "sarcasmCueDetected": has_sarcasm_hostility,
        "notes": notes,
    }


def compute_explainability(
    original_text: str,
    normalized_text: str,
    base_max_score: float,
    matched_triggers: List[Dict[str, Any]],
    batch_score_fn: Callable[[List[str]], List[float]],
) -> Dict[str, Any]:
    raw_words = re.findall(r"\S+", original_text)
    norm_words = re.findall(r"[a-zA-Z0-9']+", normalized_text.lower())

    # Map trigger tokens for fast lookup
    trigger_map = {t["token"].lower(): t for t in matched_triggers}
    trigger_norm_map = {t["normalized"].lower(): t for t in matched_triggers}

    # Build occlusion candidates (up to 24 unique content words >= 2 chars)
    candidates: List[str] = []
    seen = set()
    for w in norm_words:
        if len(w) >= 2 and w not in seen:
            seen.add(w)
            candidates.append(w)
        if len(candidates) >= 24:
            break

    occlusion_impacts: Dict[str, float] = {}
    if candidates and base_max_score >= 0.08:
        occluded_texts: List[str] = []
        for cand in candidates:
            occluded = re.sub(rf"\b{re.escape(cand)}\b", " ", normalized_text, flags=re.I)
            occluded = re.sub(r"\s+", " ", occluded).strip() or "neutral"
            occluded_texts.append(occluded)
        occluded_scores = batch_score_fn(occluded_texts)
        for cand, occ_score in zip(candidates, occluded_scores):
            occlusion_impacts[cand] = max(0.0, round(base_max_score - float(occ_score), 4))

    token_items: List[Dict[str, Any]] = []
    for raw_tok in raw_words[:80]:
        lower_raw = raw_tok.lower()
        clean_tok = re.sub(r"^[^a-zA-Z0-9]+|[^a-zA-Z0-9]+$", "", lower_raw)
        impact = 0.0
        reason = None

        if lower_raw in trigger_map:
            impact = max(impact, trigger_map[lower_raw]["impact"])
            reason = trigger_map[lower_raw]["reason"]
        elif clean_tok in trigger_map:
            impact = max(impact, trigger_map[clean_tok]["impact"])
            reason = trigger_map[clean_tok]["reason"]
        elif clean_tok in trigger_norm_map:
            impact = max(impact, trigger_norm_map[clean_tok]["impact"])
            reason = trigger_norm_map[clean_tok]["reason"]

        if clean_tok in occlusion_impacts:
            occ_imp = occlusion_impacts[clean_tok]
            if occ_imp > impact:
                impact = occ_imp
                if not reason and occ_imp >= 0.05:
                    reason = "Model occlusion attribution"

        severity = "high" if impact >= 0.25 else "medium" if impact >= 0.10 else "low" if impact >= 0.04 else "neutral"
        token_items.append({
            "token": raw_tok,
            "impact": round(float(impact), 4),
            "severity": severity,
            "reason": reason,
        })

    top_drivers = sorted(
        [t for t in token_items if t["impact"] >= 0.04],
        key=lambda x: x["impact"],
        reverse=True,
    )[:5]

    if top_drivers:
        driver_words = ", ".join(f"'{d['token']}'" for d in top_drivers[:3])
        summary = f"Key toxicity drivers: {driver_words}."
    elif base_max_score >= 0.40:
        summary = "Toxicity driven by overall phrasing pattern across the comment."
    else:
        summary = "No high-impact toxic tokens detected."

    return {
        "tokens": token_items,
        "topDrivers": top_drivers,
        "summary": summary,
    }


def generate_safe_rewrite(
    text: str,
    normalized_text: str,
    original_max_score: float,
    score_fn: Callable[[str], float],
) -> Optional[Dict[str, Any]]:
    if original_max_score < 0.35:
        return None

    rewritten = normalized_text if normalized_text else text
    for emoji in AGGRESSIVE_EMOJIS:
        rewritten = rewritten.replace(emoji, "")

    for pat, replacement in REWRITE_REPLACEMENTS:
        rewritten = pat.sub(replacement, rewritten)

    rewritten = re.sub(r"\s+", " ", rewritten).strip()
    if rewritten:
        rewritten = rewritten[0].upper() + rewritten[1:]

    # Fallback constructive framing if pattern replacement made no change or remains high
    rewritten_score = float(score_fn(rewritten)) if rewritten else original_max_score
    if rewritten.lower() == text.strip().lower() or rewritten_score >= 0.45:
        rewritten = (
            "I strongly disagree with this point and would like to share a different perspective respectfully."
        )
        rewritten_score = float(score_fn(rewritten))

    reduction = max(0.0, original_max_score - rewritten_score)
    return {
        "suggestedText": rewritten,
        "originalScore": round(original_max_score, 4),
        "rewrittenScore": round(rewritten_score, 4),
        "reductionPercent": round((reduction / max(original_max_score, 1e-6)) * 100, 1),
    }
