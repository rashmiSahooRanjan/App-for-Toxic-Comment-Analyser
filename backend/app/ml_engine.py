import json
import pickle
import re
from typing import Any, Dict, List, Optional

import h5py
import keras
import numpy as np
from fastapi import HTTPException
from tensorflow.keras.models import load_model
from tensorflow.keras.preprocessing.sequence import pad_sequences

from app.config import MAX_LEN, MAX_WORDS, MODEL_PATH, TOKENIZER_PATH
from app.intelligence import (
    DOMAIN_PROFILES,
    analyze_context,
    compute_explainability,
    detect_language_and_script,
    generate_safe_rewrite,
    normalize_adversarial_text,
)

LABELS = ["toxic", "severe_toxic", "obscene", "threat", "insult", "identity_hate"]

model = None
tokenizer = None
load_error: Optional[str] = None


def _load_compatible_model():
    try:
        return load_model(MODEL_PATH, compile=False)
    except TypeError as exc:
        if (
            MODEL_PATH.suffix.lower() not in {".h5", ".hdf5"}
            or "quantization_config" not in str(exc)
        ):
            raise

    with h5py.File(MODEL_PATH, "r") as f:
        config = json.loads(f.attrs["model_config"])

    def strip_empty_quantization_config(value):
        if isinstance(value, dict):
            if value.get("quantization_config") is None:
                value.pop("quantization_config", None)
            for child in value.values():
                strip_empty_quantization_config(child)
        elif isinstance(value, list):
            for child in value:
                strip_empty_quantization_config(child)

    strip_empty_quantization_config(config)
    loaded = keras.models.model_from_json(
        json.dumps(config),
        custom_objects={"Functional": keras.Model},
    )
    loaded.load_weights(MODEL_PATH)
    return loaded


def clean_text(text: str) -> str:
    text = str(text).lower()
    text = re.sub(r"http\S+|www\S+", " ", text)
    text = re.sub(r"\[.*?\]", " ", text)
    text = re.sub(r"[^a-z0-9\s!?.,']", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def load_artifacts():
    global model, tokenizer, load_error
    try:
        if not MODEL_PATH.exists():
            raise FileNotFoundError(f"Model not found: {MODEL_PATH}")
        if not TOKENIZER_PATH.exists():
            raise FileNotFoundError(f"Tokenizer not found: {TOKENIZER_PATH}")
        model = _load_compatible_model()
        with TOKENIZER_PATH.open("rb") as f:
            tokenizer = pickle.load(f)
        load_error = None
    except Exception as exc:
        model = None
        tokenizer = None
        load_error = str(exc)


def ensure_ready():
    if model is None or tokenizer is None:
        raise HTTPException(
            status_code=503,
            detail={"message": "ML artifacts are not loaded", "error": load_error},
        )


def get_health() -> Dict[str, Any]:
    return {
        "status": "ok" if model is not None else "degraded",
        "modelLoaded": model is not None,
        "tokenizerLoaded": tokenizer is not None,
        "shieldAvailable": True,
        "error": load_error,
    }


def get_model_info() -> Dict[str, Any]:
    ensure_ready()
    return {
        "name": "LinguaShield BiLSTM + Multilingual Shield Engine",
        "framework": "Python FastAPI + Keras / TensorFlow + Anti-Evasion XAI",
        "inputShape": list(model.input_shape),
        "outputShape": list(model.output_shape),
        "vocabularySize": MAX_WORDS,
        "sequenceLength": MAX_LEN,
        "labels": LABELS,
        "preprocessing": (
            "Unicode NFKC & homoglyph fold -> anti-evasion leetspeak/spaced-char recovery "
            "-> multilingual/emoji bridge -> clean_text -> tokenizer -> post padding"
        ),
        "architecture": (
            "Embedding(60000,128) -> BiLSTM(64) -> BiLSTM(64) -> GlobalAveragePooling + "
            "GlobalMaxPooling -> Dense(128) -> Dropout(0.4) -> Dense(64) -> Dropout(0.3) "
            "-> Dense(6,sigmoid) + Shield & XAI Calibration"
        ),
        "modelPath": str(MODEL_PATH.name),
        "capabilities": [
            "Anti-Evasion Normalization (Homoglyphs, Zero-Width, Leetspeak)",
            "Multilingual & Code-Mixed Lexicon Bridge",
            "Occlusion Token-Level XAI Attribution",
            "Verified Constructive Rewrite Nudge",
            "Domain Sensitivity Profiles & Parent Context Escalation",
        ],
    }


def _raw_bilstm_predict(cleaned_texts: List[str]) -> List[Dict[str, float]]:
    ensure_ready()
    seqs = tokenizer.texts_to_sequences(cleaned_texts)
    pads = pad_sequences(seqs, maxlen=MAX_LEN, padding="post", truncating="post")
    preds = model.predict(pads, verbose=0)
    return [
        {label: float(np.clip(row[i], 0, 1)) for i, label in enumerate(LABELS)}
        for row in preds
    ]


def _effective_threshold(base_threshold: float, domain_profile: str) -> float:
    profile = DOMAIN_PROFILES.get(domain_profile, DOMAIN_PROFILES["standard"])
    return round(float(np.clip(base_threshold + profile["thresholdOffset"], 0.05, 0.95)), 2)


def _apply_shield_calibration(
    raw_probs: Dict[str, float],
    signal_boosts: Dict[str, float],
    domain_profile: str,
) -> Dict[str, float]:
    profile = DOMAIN_PROFILES.get(domain_profile, DOMAIN_PROFILES["standard"])
    multipliers = profile["multipliers"]
    calibrated: Dict[str, float] = {}
    for label in LABELS:
        base_val = raw_probs.get(label, 0.0)
        boost_val = signal_boosts.get(label, 0.0)
        combined = max(base_val, boost_val)
        if base_val > 0.25 and boost_val > 0.25:
            combined = min(0.99, combined + 0.10 * min(base_val, boost_val))
        calibrated[label] = round(
            float(np.clip(combined * multipliers.get(label, 1.0), 0.0, 0.999)), 4
        )
    return calibrated


def predict_many(
    texts: List[str],
    threshold: float,
    enable_shield: bool = True,
    domain_profile: str = "standard",
) -> List[Dict[str, Any]]:
    ensure_ready()
    lang_metas = [detect_language_and_script(t) for t in texts]
    if enable_shield:
        adv_metas = [normalize_adversarial_text(t) for t in texts]
        cleaned = [clean_text(m["normalizedText"] or t) for t, m in zip(texts, adv_metas)]
    else:
        adv_metas = [
            {
                "normalizedText": t,
                "evasionDetected": False,
                "evasionTechniques": [],
                "signalBoosts": {},
                "matchedTriggers": [],
            }
            for t in texts
        ]
        cleaned = [clean_text(t) for t in texts]

    raw_prob_rows = _raw_bilstm_predict(cleaned)
    eff_threshold = _effective_threshold(threshold, domain_profile) if enable_shield else threshold
    results = []
    for original, clean, raw_probs, lang_meta, adv_meta in zip(
        texts, cleaned, raw_prob_rows, lang_metas, adv_metas
    ):
        probs = (
            _apply_shield_calibration(raw_probs, adv_meta["signalBoosts"], domain_profile)
            if enable_shield
            else {k: round(v, 4) for k, v in raw_probs.items()}
        )
        active = [label for label, score in probs.items() if score >= eff_threshold]
        max_score = max(probs.values()) if probs else 0.0
        risk = "high" if max_score >= 0.75 else "moderate" if max_score >= eff_threshold else "low"
        uncertain = 0.35 <= max_score <= 0.65
        results.append(
            {
                "text": original,
                "cleanedText": clean,
                "probabilities": probs,
                "rawModelProbabilities": {k: round(v, 4) for k, v in raw_probs.items()},
                "labels": active,
                "isToxic": bool(active),
                "riskLevel": risk,
                "maxScore": round(float(max_score), 4),
                "threshold": eff_threshold,
                "baseThreshold": threshold,
                "domainProfile": domain_profile if domain_profile in DOMAIN_PROFILES else "standard",
                "shieldEnabled": enable_shield,
                "language": lang_meta["language"],
                "script": lang_meta["script"],
                "isCodeMixed": lang_meta["isCodeMixed"],
                "evasionDetected": adv_meta["evasionDetected"],
                "evasionTechniques": adv_meta["evasionTechniques"],
                "needsHumanReview": uncertain or (max_score >= 0.75 and lang_meta["isCodeMixed"]),
            }
        )
    return results


def predict_single_advanced(
    text: str,
    threshold: float = 0.5,
    enable_shield: bool = True,
    domain_profile: str = "standard",
    parent_text: Optional[str] = None,
    include_explainability: bool = True,
    include_rewrite: bool = True,
) -> Dict[str, Any]:
    base_res = predict_many(
        [text],
        threshold,
        enable_shield=enable_shield,
        domain_profile=domain_profile,
    )[0]

    adv_meta = (
        normalize_adversarial_text(text)
        if enable_shield
        else {"normalizedText": text, "matchedTriggers": [], "signalBoosts": {}}
    )

    parent_max: Optional[float] = None
    if parent_text and parent_text.strip():
        parent_res = predict_many(
            [parent_text],
            threshold,
            enable_shield=enable_shield,
            domain_profile=domain_profile,
        )[0]
        parent_max = parent_res["maxScore"]

    probs = base_res["probabilities"]
    context_info = {
        "hasParentContext": False,
        "parentMaxScore": None,
        "escalationDelta": None,
        "escalationStatus": "standalone",
        "counterspeechDetected": False,
        "sarcasmCueDetected": False,
        "notes": [],
    }

    if enable_shield:
        probs, context_info = analyze_context(text, probs, parent_text, parent_max)
        eff_threshold = base_res["threshold"]
        active = [label for label, score in probs.items() if score >= eff_threshold]
        max_score = max(probs.values()) if probs else 0.0
        risk = "high" if max_score >= 0.75 else "moderate" if max_score >= eff_threshold else "low"
        base_res.update(
            {
                "probabilities": probs,
                "labels": active,
                "isToxic": bool(active),
                "riskLevel": risk,
                "maxScore": round(float(max_score), 4),
                "needsHumanReview": (0.35 <= max_score <= 0.65)
                or context_info["counterspeechDetected"],
            }
        )

    base_res["contextAnalysis"] = context_info
    base_res["parentText"] = parent_text

    def batch_max_score(variants: List[str]) -> List[float]:
        cleaned_vars = [clean_text(v) for v in variants]
        raw_rows = _raw_bilstm_predict(cleaned_vars)
        out: List[float] = []
        for v, raw_row in zip(variants, raw_rows):
            if enable_shield:
                v_adv = normalize_adversarial_text(v)
                cal = _apply_shield_calibration(raw_row, v_adv["signalBoosts"], domain_profile)
                out.append(max(cal.values(), default=0.0))
            else:
                out.append(max(raw_row.values(), default=0.0))
        return out

    if include_explainability:
        base_res["explainability"] = compute_explainability(
            original_text=text,
            normalized_text=adv_meta["normalizedText"] or text,
            base_max_score=base_res["maxScore"],
            matched_triggers=adv_meta["matchedTriggers"],
            batch_score_fn=batch_max_score,
        )

    if include_rewrite and (base_res["isToxic"] or base_res["maxScore"] >= 0.35):
        base_res["rewriteSuggestion"] = generate_safe_rewrite(
            text=text,
            normalized_text=adv_meta["normalizedText"] or text,
            original_max_score=base_res["maxScore"],
            score_fn=lambda txt: batch_max_score([txt])[0],
        )
    else:
        base_res["rewriteSuggestion"] = None

    return base_res


def compare_pipelines(
    texts: List[str],
    threshold: float = 0.5,
    domain_profile: str = "standard",
) -> Dict[str, Any]:
    legacy = predict_many(texts, threshold, enable_shield=False, domain_profile="standard")
    shielded = predict_many(texts, threshold, enable_shield=True, domain_profile=domain_profile)
    comparisons = []
    caught_by_shield = 0
    for leg, shd in zip(legacy, shielded):
        if not leg["isToxic"] and shd["isToxic"]:
            caught_by_shield += 1
        comparisons.append(
            {
                "text": leg["text"],
                "language": shd["language"],
                "evasionDetected": shd["evasionDetected"],
                "evasionTechniques": shd["evasionTechniques"],
                "legacy": {
                    "isToxic": leg["isToxic"],
                    "maxScore": leg["maxScore"],
                    "labels": leg["labels"],
                    "riskLevel": leg["riskLevel"],
                },
                "shielded": {
                    "isToxic": shd["isToxic"],
                    "maxScore": shd["maxScore"],
                    "labels": shd["labels"],
                    "riskLevel": shd["riskLevel"],
                },
                "scoreDelta": round(shd["maxScore"] - leg["maxScore"], 4),
            }
        )
    return {
        "count": len(comparisons),
        "caughtByShield": caught_by_shield,
        "evasionCount": sum(1 for c in comparisons if c["evasionDetected"]),
        "comparisons": comparisons,
    }
