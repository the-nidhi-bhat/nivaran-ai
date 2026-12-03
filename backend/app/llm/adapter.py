"""Provider-independent LLM adapter with structured output, validation, and safe fallback."""
from __future__ import annotations

import json
import os
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any

_ALLOWED_PRIORITIES = {"CRITICAL", "HIGH", "MEDIUM", "LOW"}
_ALLOWED_SENTIMENTS = {"negative", "neutral", "positive", "distressed", "angry", "urgent"}
_CATEGORY_CACHE: dict[str, Any] = {"path": None, "mtime": None, "ids": set()}


def _default_data_dir() -> str:
    # backend/app/llm/adapter.py -> repo/data
    here = os.path.dirname(os.path.abspath(__file__))
    return os.getenv("NIVARAN_DATA_DIR") or os.path.normpath(os.path.join(here, "..", "..", "..", "data"))


def _load_allowed_categories(data_dir: str | None = None) -> set[str]:
    """Load active Category Master IDs from the authoritative CSV. Fail-closed on read errors."""
    base = data_dir or _default_data_dir()
    csv_path = os.path.join(base, "grievance_category_master.csv")
    try:
        mtime = os.path.getmtime(csv_path)
    except Exception:
        # Fall back to cached IDs if available; otherwise empty (fail-closed)
        return set(_CATEGORY_CACHE.get("ids") or set())
    if _CATEGORY_CACHE.get("path") == csv_path and _CATEGORY_CACHE.get("mtime") == mtime:
        return set(_CATEGORY_CACHE["ids"])
    ids: set[str] = set()
    try:
        import csv
        with open(csv_path, newline="", encoding="utf-8-sig") as fp:
            reader = csv.DictReader(fp)
            for row in reader:
                cid = str(row.get("category_id") or "").strip().upper()
                if re.fullmatch(r"C\d{3,}", cid):
                    ids.add(cid)
    except Exception:
        return set(_CATEGORY_CACHE.get("ids") or set())
    _CATEGORY_CACHE.update({"path": csv_path, "mtime": mtime, "ids": ids})
    return set(ids)


@dataclass
class LLMResult:
    """Result of an LLM inference call. Never fabricate - real_call=True only on actual inference."""

    ok: bool
    real_call: bool
    provider: str
    model_id: str
    mode: str  # "llm_inference" | "deterministic_fallback" | "error_fallback" | "disabled"
    latency_ms: int
    text: str = ""
    structured: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    raw_response_preview: str = ""  # truncated, sanitized

    def to_audit_dict(self) -> dict[str, Any]:
        return {
            "ok": self.ok,
            "real_call": self.real_call,
            "provider": self.provider,
            "model_id": self.model_id,
            "mode": self.mode,
            "latency_ms": self.latency_ms,
            "error": self.error,
        }


def _sanitize_preview(text: str, limit: int = 200) -> str:
    """Truncate and strip potential secrets/PII patterns from preview."""
    t = re.sub(r"[A-Za-z0-9_\-]{24,}", "[REDACTED]", text or "")
    t = re.sub(r"\b\d{10,}\b", "[REDACTED]", t)
    return t[:limit]


def _extract_json(text: str) -> dict[str, Any] | None:
    """Extract first JSON object from model output."""
    if not text:
        return None
    # Try direct parse
    try:
        obj = json.loads(text)
        if isinstance(obj, dict):
            return obj
    except Exception:
        pass
    # Try to find JSON block
    m = re.search(r"\{[\s\S]*\}", text)
    if m:
        try:
            obj = json.loads(m.group(0))
            if isinstance(obj, dict):
                return obj
        except Exception:
            pass
    return None


def _validate_structured(data: dict[str, Any] | None, allowed_categories: set[str] | None = None) -> dict[str, Any]:
    """Validate and sanitize LLM-structured output against known constraints."""
    if not isinstance(data, dict):
        return {}

    out: dict[str, Any] = {}
    allowed = allowed_categories if allowed_categories is not None else _load_allowed_categories()

    # Category - must be in active Category Master or null
    cat = data.get("category_id") or data.get("category")
    if isinstance(cat, str):
        cat = cat.strip().upper()
        if allowed and cat in allowed:
            out["category_id"] = cat
        elif not allowed and re.fullmatch(r"C\d{3,}", cat):
            # No category master available - keep as advisory hint but mark unverified
            out["category_id_unverified"] = cat

    # Confidence - clamp to [0,1], advisory only
    conf = data.get("confidence")
    if isinstance(conf, (int, float)):
        out["confidence"] = max(0.0, min(1.0, float(conf)))

    # Priority
    prio = data.get("priority") or data.get("urgency")
    if isinstance(prio, str) and prio.upper() in _ALLOWED_PRIORITIES:
        out["priority"] = prio.upper()

    # Sentiment
    sent = data.get("sentiment")
    if isinstance(sent, str) and sent.lower() in _ALLOWED_SENTIMENTS:
        out["sentiment"] = sent.lower()

    # Summary - plain text, bounded
    summary = data.get("summary") or data.get("brief_summary")
    if isinstance(summary, str):
        out["summary"] = summary.strip()[:500]

    # Missing info / clarification questions
    missing = data.get("missing_information") or data.get("missing_fields") or data.get("clarification_needed")
    if isinstance(missing, list):
        out["missing_information"] = [str(x).strip()[:200] for x in missing[:5] if str(x).strip()]
    elif isinstance(missing, str) and missing.strip():
        out["missing_information"] = [missing.strip()[:200]]

    clar = data.get("clarifying_questions") or data.get("questions")
    if isinstance(clar, list):
        out["clarifying_questions"] = [str(x).strip()[:200] for x in clar[:3] if str(x).strip()]

    # Extracted fields
    loc = data.get("location") or data.get("broad_location")
    if isinstance(loc, str) and loc.strip():
        out["location_hint"] = loc.strip()[:120]

    issue = data.get("issue_type") or data.get("problem")
    if isinstance(issue, str) and issue.strip():
        out["issue_type"] = issue.strip()[:120]

    # Multi-issue detection
    multi = data.get("multiple_issues") or data.get("is_multi_issue")
    if isinstance(multi, bool):
        out["multiple_issues"] = multi
    issues = data.get("issues")
    if isinstance(issues, list):
        out["issues"] = [str(x).strip()[:200] for x in issues[:5] if str(x).strip()]

    # Language detected
    lang = data.get("language") or data.get("detected_language")
    if isinstance(lang, str) and lang.lower() in {"en", "hi", "mr", "mixed", "unknown"}:
        out["detected_language"] = lang.lower()

    # Risk flags - advisory only
    risk = data.get("risk_flags") or data.get("risks")
    if isinstance(risk, list):
        out["risk_flags"] = [str(x).strip()[:100] for x in risk[:5] if str(x).strip()]

    # Never allow LLM to set policy/authorization fields
    for forbidden in ["auto_close", "auto_resolve", "is_sensitive", "human_review_required",
                      "policy_override", "authorized", "role", "admin"]:
        out.pop(forbidden, None)

    return out



def _normalize_for_grounding(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", (text or "").lower())).strip()


def _ground_structured(structured: dict[str, Any], description: str, broad_location: str = "") -> dict[str, Any]:
    """Drop advisory fields not grounded in citizen-provided text. Never invent facts."""
    if not isinstance(structured, dict) or not structured:
        return {}
    out = dict(structured)
    src = _normalize_for_grounding(f"{description} {broad_location}")
    src_tokens = set(t for t in src.split() if len(t) >= 3)

    # Location hint must appear in source text
    loc = out.get("location_hint")
    if isinstance(loc, str) and loc.strip():
        loc_n = _normalize_for_grounding(loc)
        if loc_n and loc_n not in src and not any(t in src_tokens for t in loc_n.split() if len(t) >= 3):
            out.pop("location_hint", None)
            out["location_hint_grounding"] = "dropped_unverified"

    # Summary: keep only if it has some lexical overlap with source (very loose guard)
    summ = out.get("summary")
    if isinstance(summ, str) and summ.strip():
        summ_tokens = set(t for t in _normalize_for_grounding(summ).split() if len(t) >= 3)
        overlap = len(summ_tokens & src_tokens)
        # For non-Latin scripts, token overlap heuristic is unreliable; keep but mark unverified.
        non_latin = sum(1 for ch in summ if ord(ch) > 127)
        if src_tokens and overlap == 0:
            if non_latin > max(10, len(summ) * 0.2):
                out["summary_grounding"] = "unverified_non_latin"
            else:
                out.pop("summary", None)
                out["summary_grounding"] = "dropped_unverified"

    # Issue type / issues: drop tokens not grounded at all
    issue = out.get("issue_type")
    if isinstance(issue, str) and issue.strip():
        it_tokens = set(t for t in _normalize_for_grounding(issue).split() if len(t) >= 3)
        if src_tokens and not (it_tokens & src_tokens):
            out.pop("issue_type", None)

    if isinstance(out.get("issues"), list):
        grounded_issues = []
        for it in out["issues"]:
            it_tokens = set(t for t in _normalize_for_grounding(str(it)).split() if len(t) >= 3)
            if not src_tokens or (it_tokens & src_tokens):
                grounded_issues.append(it)
        if grounded_issues:
            out["issues"] = grounded_issues
        else:
            out.pop("issues", None)

    out["grounding_applied"] = True
    return out
class LLMAdapter:
    """Configurable, provider-independent LLM adapter."""

    def __init__(self) -> None:
        self.provider = os.getenv("NIVARAN_LLM_PROVIDER", "local").strip().lower()
        self.model_id = os.getenv("NIVARAN_LLM_MODEL", "").strip()
        self.api_key = os.getenv("NIVARAN_LLM_API_KEY", "").strip()
        self.base_url = os.getenv("NIVARAN_LLM_BASE_URL", "").strip()
        self.timeout = int(os.getenv("NIVARAN_LLM_TIMEOUT", "30"))
        self.max_tokens = int(os.getenv("NIVARAN_LLM_MAX_TOKENS", "256"))
        self._local_pipeline = None
        self._local_load_error: str | None = None
        self._local_model_id = ""
        self._cache: dict[str, LLMResult] = {}
        self._cache_order: list[str] = []
        self._cache_max = 32
        self._cache_enabled = os.getenv("NIVARAN_LLM_CACHE", "0").strip() == "1"
        self._infer_lock = threading.Lock()

        if not self.model_id:
            if self.provider == "local":
                self.model_id = "Qwen/Qwen2.5-0.5B-Instruct"
            elif self.provider == "openai_compatible":
                self.model_id = "gpt-3.5-turbo"
            else:
                self.model_id = "none"

    def status(self) -> dict[str, Any]:
        """Report adapter configuration without exposing secrets."""
        return {
            "provider": self.provider,
            "model_id": self.model_id,
            "configured": self.provider != "none",
            "has_api_key": bool(self.api_key),
            "base_url_set": bool(self.base_url),
            "timeout_seconds": self.timeout,
            "max_tokens": self.max_tokens,
            "local_loaded": self._local_pipeline is not None,
            "local_load_error": self._local_load_error,
        }

    def _load_local(self):
        """Lazy-load a local transformers text-generation pipeline."""
        if self._local_pipeline is not None:
            return self._local_pipeline
        if self._local_load_error:
            return None
        try:
            import torch
            from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline

            model_id = self.model_id or "Qwen/Qwen2.5-0.5B-Instruct"
            # Prefer GPU if available, fall back to CPU
            device = 0 if torch.cuda.is_available() else -1
            dtype = torch.float16 if torch.cuda.is_available() else torch.float32

            tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=True)
            load_kwargs = {
                "dtype": dtype,
                "device_map": "auto" if torch.cuda.is_available() else None,
                "trust_remote_code": True,
                "low_cpu_mem_usage": True,
            }
            # transformers 5.x may attempt hub kernels (triton/rotary) on GPU; disable for Windows/offline safety.
            load_kwargs["use_kernels"] = False
            try:
                model = AutoModelForCausalLM.from_pretrained(model_id, **load_kwargs)
            except TypeError:
                # Fallback for older transformers arg names / unsupported kwargs
                load_kwargs.pop("use_kernels", None)
                if "dtype" in load_kwargs:
                    load_kwargs["torch_dtype"] = load_kwargs.pop("dtype")
                try:
                    model = AutoModelForCausalLM.from_pretrained(model_id, **load_kwargs)
                except TypeError:
                    load_kwargs.pop("torch_dtype", None)
                    load_kwargs["dtype"] = dtype
                    model = AutoModelForCausalLM.from_pretrained(model_id, **load_kwargs)
            if not torch.cuda.is_available():
                model = model.to("cpu")

            self._local_pipeline = pipeline(
                "text-generation",
                model=model,
                tokenizer=tokenizer,
            )
            self._local_model_id = model_id
            return self._local_pipeline
        except Exception as exc:
            self._local_load_error = f"{type(exc).__name__}: {str(exc)[:200]}"
            return None

    def _generate_local(self, prompt: str) -> LLMResult:
        t0 = time.time()
        # Prevent uncontrolled inference accumulation when clients cancel/timeout.
        if not self._infer_lock.acquire(blocking=False):
            return LLMResult(
                ok=False, real_call=False, provider="local", model_id=self.model_id,
                mode="busy_fallback", latency_ms=int((time.time() - t0) * 1000),
                error="Inference busy; please retry or submit manually.",
            )
        try:
            pipe = self._load_local()
            if pipe is None:
                return LLMResult(
                    ok=False, real_call=False, provider="local", model_id=self.model_id,
                    mode="error_fallback", latency_ms=int((time.time() - t0) * 1000),
                    error=self._local_load_error or "Local model unavailable",
                )
            try:
                import torch
                messages = [
                    {"role": "system", "content": (
                        "You are a grievance intake assistant for a public grievance system. "
                        "Extract structured information from citizen complaints. "
                        "Return ONLY valid JSON. Never include markdown fences. "
                        "Never make policy decisions, never authorize actions, never determine legal liability."
                    )},
                    {"role": "user", "content": prompt},
                ]
                gen_kwargs = {
                    "max_new_tokens": min(self.max_tokens, 256),
                    "do_sample": False,
                    "return_full_text": False,
                }
                # pad token guard
                if getattr(pipe.tokenizer, "pad_token_id", None) is None and getattr(pipe.tokenizer, "eos_token_id", None) is not None:
                    gen_kwargs["pad_token_id"] = pipe.tokenizer.eos_token_id
                with torch.inference_mode():
                    try:
                        text = pipe.tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
                        out = pipe(text, **gen_kwargs)
                    except Exception:
                        out = pipe(prompt, **gen_kwargs)

                generated = ""
                if out and isinstance(out, list):
                    generated = out[0].get("generated_text", "") or ""
                generated = str(generated).strip()
                structured = _validate_structured(_extract_json(generated), _load_allowed_categories())
                latency = int((time.time() - t0) * 1000)
                return LLMResult(
                    ok=True, real_call=True, provider="local", model_id=self._local_model_id or self.model_id,
                    mode="llm_inference", latency_ms=latency, text=generated,
                    structured=structured, raw_response_preview=_sanitize_preview(generated),
                )
            except Exception as exc:
                return LLMResult(
                    ok=False, real_call=False, provider="local", model_id=self.model_id,
                    mode="error_fallback", latency_ms=int((time.time() - t0) * 1000),
                    error=f"{type(exc).__name__}: {str(exc)[:200]}",
                )
        finally:
            self._infer_lock.release()

    def _generate_openai_compatible(self, prompt: str) -> LLMResult:
        t0 = time.time()
        if not self.api_key or not self.base_url:
            return LLMResult(
                ok=False, real_call=False, provider="openai_compatible", model_id=self.model_id,
                mode="error_fallback", latency_ms=0,
                error="Missing NIVARAN_LLM_API_KEY or NIVARAN_LLM_BASE_URL",
            )
        try:
            import urllib.request

            url = self.base_url.rstrip("/") + "/chat/completions"
            payload = json.dumps({
                "model": self.model_id,
                "messages": [
                    {"role": "system", "content": (
                        "You are a grievance intake assistant. Return ONLY valid JSON. "
                        "Never make policy decisions or authorize actions."
                    )},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0,
                "max_tokens": self.max_tokens,
            }).encode("utf-8")
            req = urllib.request.Request(url, data=payload, headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            })
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = json.loads(resp.read().decode("utf-8"))
            text = ""
            try:
                text = body["choices"][0]["message"]["content"] or ""
            except Exception:
                text = json.dumps(body)[:500]
            structured = _validate_structured(_extract_json(text))
            return LLMResult(
                ok=True, real_call=True, provider="openai_compatible", model_id=self.model_id,
                mode="llm_inference", latency_ms=int((time.time() - t0) * 1000),
                text=text, structured=structured, raw_response_preview=_sanitize_preview(text),
            )
        except Exception as exc:
            return LLMResult(
                ok=False, real_call=False, provider="openai_compatible", model_id=self.model_id,
                mode="error_fallback", latency_ms=int((time.time() - t0) * 1000),
                error=f"{type(exc).__name__}: {str(exc)[:200]}",
            )

    def generate(self, prompt: str) -> LLMResult:
        """Generate an advisory response. Never raises; returns fallback on failure."""
        if self.provider == "none" or not self.provider:
            return LLMResult(
                ok=True, real_call=False, provider="none", model_id="none",
                mode="disabled", latency_ms=0, text="", structured={},
                error=None,
            )
        cache_key = None
        if self._cache_enabled:
            cm_mtime = _CATEGORY_CACHE.get("mtime")
            cache_key = f"{self.provider}|{self.model_id}|{cm_mtime}|{hash(prompt)}"
            cached = self._cache.get(cache_key)
            if cached is not None and cached.ok:
                return cached
        if self.provider == "openai_compatible":
            result = self._generate_openai_compatible(prompt)
        else:
            result = self._generate_local(prompt)
        if self._cache_enabled and cache_key and result.ok:
            # Store without raw text/preview to reduce sensitive retention
            safe = LLMResult(
                ok=result.ok, real_call=result.real_call, provider=result.provider,
                model_id=result.model_id, mode=result.mode, latency_ms=result.latency_ms,
                text="", structured=dict(result.structured), error=result.error, raw_response_preview="",
            )
            self._cache[cache_key] = safe
            self._cache_order.append(cache_key)
            while len(self._cache_order) > self._cache_max:
                old_k = self._cache_order.pop(0)
                self._cache.pop(old_k, None)
        return result

    def _trace(self, result: "LLMResult", language: str = "") -> None:
        try:
            from app.observability import trace
            s = result.structured or {}
            trace("llm_inference", {
                "component": "llm_adapter",
                "provider": result.provider,
                "model_id": result.model_id,
                "mode": result.mode,
                "real_call": result.real_call,
                "latency_ms": result.latency_ms,
                "error_type": type(result.error).__name__ if result.error else None,
                "category_id": s.get("category_id"),
                "detected_language": s.get("detected_language") or language,
                "grounding_applied": s.get("grounding_applied"),
                "summary_grounding": s.get("summary_grounding"),
                "multiple_issues": s.get("multiple_issues"),
                "fallback_used": result.mode != "llm_inference",
            })
        except Exception:
            pass

    def analyze_grievance(self, description: str, language: str = "en", broad_location: str = "") -> LLMResult:
        """Analyze a grievance description and return structured advisory extraction."""
        allowed = sorted(_load_allowed_categories())
        cat_hint = ", ".join(allowed[:30]) if allowed else "active Category Master IDs"
        if len(allowed) > 30:
            cat_hint += ", ..."
        prompt = (
            "Analyze this citizen grievance and return JSON with keys: "
            f"category_id (one of active Category Master IDs [{cat_hint}] or null), "
            "confidence (0-1, advisory only), "
            "priority (CRITICAL/HIGH/MEDIUM/LOW), sentiment, summary (short), "
            "missing_information (list), clarifying_questions (list, max 3), "
            "location_hint, issue_type, multiple_issues (bool), issues (list if multiple), "
            "detected_language (en/hi/mr/mixed). "
            "Only extract facts present in the complaint. Do not invent location, incident, or duration. "
            "Do NOT make policy decisions. Do NOT authorize actions.\n\n"
            f"Language hint: {language}\n"
            f"Broad location: {broad_location}\n"
            f"Complaint: {description[:1500]}"
        )
        result = self.generate(prompt)
        if result.ok and result.structured:
            grounded = _ground_structured(result.structured, description, broad_location)
            result = LLMResult(
                ok=result.ok, real_call=result.real_call, provider=result.provider,
                model_id=result.model_id, mode=result.mode, latency_ms=result.latency_ms,
                text=result.text, structured=grounded, error=result.error,
                raw_response_preview=result.raw_response_preview,
            )
        self._trace(result, language)
        return result


# Singleton
_adapter: LLMAdapter | None = None


def get_llm_adapter() -> LLMAdapter:
    global _adapter
    if _adapter is None:
        _adapter = LLMAdapter()
    return _adapter
