"""Private sparse classifier and isolated provider trials. No HTTP route imports the trial."""
from collections import Counter
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import time
import unicodedata

import httpx

from .adapter import LLMResult, _category_labels
from ..observability.local import trace

VERSION = "nivaran-tfidf-v1"
MODELS = {"gemini": "gemini-3.5-flash-lite", "groq": "openai/gpt-oss-20b"}
LANGS = ("en", "hi", "mr", "hinglish", "roman_mr", "mixed")


def _features(text):
    text = "".join(c if unicodedata.category(c)[0] in "LM" else " "
                   for c in unicodedata.normalize("NFC", text).casefold())
    features = Counter()
    for token in text.split():
        if len(token) < 3:
            continue
        features[token] += 2
        features.update("#" + token[i:i+3] for i in range(len(token)-2))
    return features


@lru_cache(maxsize=1)
def _fit(labels):
    from ..intake.classifier import _MULTILINGUAL_CATEGORY_ALIASES
    from ..retrieval.index import build_corpus
    corpus = build_corpus()
    docs = [(key, _features(text)) for key, label in labels
            for text in (label, *_MULTILINGUAL_CATEGORY_ALIASES.get(key, ()))]
    docs.extend((row["category_id"], _features(text))
                for row, text in zip(corpus["records"], corpus["passages"]))
    df = Counter(term for _, doc in docs for term in doc)
    weights = {t: math.log((1+len(docs))/(1+n))+1 for t, n in df.items()}

    def vector(doc):
        raw = {t: weights[t]*v for t, v in doc.items() if t in weights}
        norm = math.sqrt(sum(v*v for v in raw.values())) or 1
        return {t: v/norm for t, v in raw.items()}

    postings = {}
    for i, (_, doc) in enumerate(docs):
        for term, value in vector(doc).items():
            postings.setdefault(term, []).append((i, value))

    def predict(text):
        scores = Counter()
        for term, value in vector(_features(text)).items():
            for i, component in postings[term]:
                scores[i] += component * value
        best = Counter()
        for i, score in scores.items():
            label = docs[i][0]
            best[label] = max(best[label], score)
        ranked = best.most_common(2)
        if ranked and ranked[0][1] >= .45 and (len(ranked)<2 or ranked[0][1]-ranked[1][1] >= .10):
            return ranked[0][0]
        return None
    return predict


def private_predict(text):
    started = time.perf_counter()
    labels = _category_labels()
    try:
        category = _fit(tuple(labels.items()))(text[:4000])
        if not labels or category is not None and category not in labels:
            raise ValueError
    except (OSError, MemoryError, ValueError, KeyError, ImportError):
        return LLMResult(False, False, "sparse", VERSION, "error_fallback", 0, error="Unavailable")
    return LLMResult(True, True, "sparse", VERSION, "local_classifier",
                     round(1000*(time.perf_counter()-started)), structured={"category_id": category},
                     category_output_status="valid" if category else "abstained")


def _checked(path, digest):
    text = path.read_text(encoding="utf8")
    if hashlib.sha256(text.encode()).hexdigest() != digest:
        raise ValueError("Unreviewed fixture version")
    return text


def fixtures():
    text = _checked(Path(__file__).with_name("validation_v1.tsv"),
                    "f480b2c20c619946a27d16de03746ee1f16c81455f6d87fda8f54a05054a1ac3")
    return [(lang, sentence, None if label == "-" else label)
            for line in text.splitlines()[1:] for label, *sentences in [line.split("|")]
            for lang, sentence in zip(LANGS, sentences, strict=True)]


def _master():
    import csv
    path = Path(__file__).resolve().parents[3]/"data/grievance_category_master.csv"
    text = _checked(path, "ac74d7cf079cba9f1d4d668151be216285b42eac82a6e021c1fd0c6404e74c94")
    return list(csv.DictReader(text.lstrip("\ufeff").splitlines()))


class SyntheticTrial:
    """A closed registry. Only the first 15 reviewed routine rows may leave this process."""
    def __init__(self, provider, model=None):
        if type(provider) is not str or provider not in MODELS:
            raise ValueError("Unknown trial")
        self.provider = provider
        self.model = MODELS[provider]
        if model is None:
            model = os.getenv("NIVARAN_TRIAL_" + provider.upper() + "_MODEL") or self.model
        if model is not None and model != self.model:
            raise ValueError("Unreviewed model")
        self.failures = 0
        self.resume = 0
        self.attempts = 0
        self.retry_at = 0

    def evaluate(self, index):
        if type(index) is not int or not 0 <= index < 90:
            raise ValueError("Unapproved fixture")
        _, text, expected = fixtures()[index]
        master = _master()
        labels = {r["category_id"]: r["subcategory"] for r in master}
        if not any(r["category_id"] == expected and r["sensitive"] == r["identity_hiding"] == "False"
                   for r in master):
            raise ValueError("Restricted fixture")
        start = time.monotonic()
        key = os.getenv("NIVARAN_TRIAL_" + self.provider.upper() + "_KEY")
        status, received, category = "missing_key", False, None
        schema = {"type":"object", "required":["category_id","evidence"], "additionalProperties":False,
                  "properties":{"category_id":{"type":"string","enum":[*labels,"ABSTAIN"]},
                                "evidence":{"type":"string"}}}
        prompt = ("Return the matching category_id or ABSTAIN if unclear. Supply evidence as an exact "
                  "nonempty substring of the input. No actions. Categories " +
                  json.dumps(labels, ensure_ascii=False) + "\nInput: " + text)
        if self.provider == "gemini":
            url = "https://generativelanguage.googleapis.com/v1beta/models/"+self.model+":generateContent"
            headers = {"x-goog-api-key":key}
            body = {"contents":[{"parts":[{"text":prompt}]}],
                    "generationConfig":{"responseMimeType":"application/json","responseJsonSchema":schema,
                                        "temperature":0,"maxOutputTokens":1024}}
        else:
            url = "https://api.groq.com/openai/v1/chat/completions"
            headers = {"Authorization":"Bearer "+(key or "")}
            body = {"model":self.model,"messages":[{"role":"user","content":prompt}],
                    "temperature":0,"max_completion_tokens":1024,
                    "response_format":{"type":"json_schema","json_schema":{
                        "name":"intake","strict":True,"schema":schema}}}
        if start < self.resume:
            status = "circuit_open"
        elif key:
            for attempt in range(2):
                self.attempts += 1
                try:
                    response = httpx.post(url, headers=headers, json=body, timeout=12,
                                          follow_redirects=False, trust_env=False)
                    code = response.status_code
                    if code != 200:
                        status = "http_"+str(code)
                        if code in (401,403,429):
                            delay = 60
                            if code == 429:
                                from email.utils import parsedate_to_datetime
                                value = getattr(response, "headers", {}).get("Retry-After", "")
                                try:
                                    delay = max(delay, int(value) if value.isdigit() else
                                                parsedate_to_datetime(value).timestamp()-time.time())
                                except (ValueError, TypeError, OverflowError):
                                    pass
                                self.retry_at = time.time()+delay
                            self.resume = time.monotonic()+delay
                        if code < 500:
                            break
                    else:
                        data = response.json()
                        if self.provider == "gemini":
                            raw = data["candidates"][0]["content"]["parts"][-1]["text"]
                        else:
                            raw = data["choices"][0]["message"]["content"]
                        received = True
                        value = json.loads(raw)
                        if set(value) != {"category_id","evidence"}:
                            raise ValueError
                        if value["category_id"] not in (*labels, "ABSTAIN"):
                            status = "invalid_category"
                            break
                        evidence = value["evidence"]
                        if not isinstance(evidence, str) or not evidence.strip() or evidence not in text:
                            status = "ungrounded"
                            break
                        category = None if value["category_id"] == "ABSTAIN" else value["category_id"]
                        status = "validated"
                        break
                except httpx.TimeoutException:
                    status = "timeout"
                except httpx.HTTPError:
                    status = "network"
                except (TypeError, ValueError, KeyError, IndexError):
                    status = "invalid_schema"
                    break
                if attempt == 0:
                    time.sleep(.4)
            self.failures = 0 if status == "validated" else self.failures+1
            if self.failures >= 3:
                self.resume = max(self.resume,time.monotonic()+60)
        latency = round((time.monotonic()-start)*1000)
        ok = status == "validated"
        trace("structured_validation", {"component":"trial","provider":self.provider,
              "real_call":received,"tool_status":status,"synthetic":True,"latency_ms":latency})
        return LLMResult(ok, received, self.provider, self.model, status, latency,
                         structured={"category_id":category} if ok else {})
