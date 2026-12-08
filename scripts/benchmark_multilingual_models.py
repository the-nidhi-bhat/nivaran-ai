"""Reproducible offline benchmark for genuine local multilingual model inference."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer


CASES = [
    ("en-water", "The main drinking water pipeline is leaking outside our home.", "C003"),
    ("hi-water", "हमारी कॉलोनी में पीने के पानी की पाइपलाइन से लगातार रिसाव हो रहा है।", "C003"),
    ("mr-water", "आमच्या परिसरात पिण्याच्या पाण्याची पाइपलाइन गळती करत आहे.", "C003"),
    ("mixed-water", "Bhokar mein paani ki pipeline leak ho raha hai, please help.", "C003"),
    ("en-road", "Deep potholes on the market road are damaging vehicles.", "C001"),
    ("hi-road", "मुख्य बाजार रोड में गहरे गड्ढे हैं और वाहन खराब हो रहे हैं।", "C001"),
    ("mr-road", "बाजारातील रस्त्यावर खोल खड्डे असून वाहनांचे नुकसान होते.", "C001"),
    ("en-light", "The streetlight near the school entrance has been off for five nights.", "C009"),
    ("hi-light", "स्कूल के सामने वाली स्ट्रीट लाइट पाँच रातों से बंद है।", "C009"),
    ("mr-light", "शाळेजवळील सार्वजनिक दिवा पाच दिवसांपासून बंद आहे.", "C009"),
    ("mixed-light", "Ganesh Nagar ka street light nahi chal raha, pura area dark hai.", "C009"),
    ("en-ration", "My monthly ration was not issued by the shop and the register shows paid.", "C025"),
    ("hi-ration", "दुकान ने मेरा मासिक राशन नहीं दिया जबकि रजिस्टर में भुगतान दिख रहा है।", "C025"),
    ("mr-ration", "दुकानाने मासिक रेशन दिले नाही आणि रेकॉर्डमध्ये पैसे भरलेले आहेत.", "C025"),
    ("en-protected", "An exposed electrical wire is shocking people near the public tap.", "C010"),
    ("hi-protected", "पानी की जगह के पास खुले तार से करंट लग रहा है।", "C010"),
    ("mr-protected", "पाण्याच्या नळाजवळील तुटलेला वायर धक्का देत आहे.", "C010"),
]


def prompt(case: str) -> str:
    return (
        "Return only a JSON object with category_id, confidence, missing_information, "
        "clarifying_questions, and summary. category_id must be one of C001, C003, "
        "C009, C025, C010 or null. Never invent facts or make policy decisions. "
        "C010 is sensitive and must be selected for exposed-wire or electric-shock hazards. "
        f"Complaint: {case}"
    )


def load(model_id: str):
    tokenizer = AutoTokenizer.from_pretrained(model_id, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(
        model_id,
        local_files_only=True,
        torch_dtype=torch.float16,
        low_cpu_mem_usage=True,
        device_map="auto",
        use_kernels=False,
    )
    model.eval()
    return tokenizer, model


def generate(tokenizer, model, text: str, max_tokens: int) -> tuple[str, float, float]:
    rendered = tokenizer.apply_chat_template(
        [
            {"role": "system", "content": "Return only valid JSON. Never invent facts."},
            {"role": "user", "content": prompt(text)},
        ],
        tokenize=False,
        add_generation_prompt=True,
    )
    inputs = tokenizer(rendered, return_tensors="pt").to(model.device)
    started = time.perf_counter()
    reserved_before = torch.cuda.memory_reserved()
    with torch.inference_mode():
        generated = model.generate(**inputs, max_new_tokens=max_tokens, do_sample=False)
    elapsed = time.perf_counter() - started
    reserved_peak = torch.cuda.max_memory_reserved()
    answer = tokenizer.decode(generated[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True)
    return answer.strip(), elapsed, (reserved_peak - reserved_before) / 1024**2


def parse_category(answer: str) -> str | None:
    try:
        start = answer.find("{")
        end = answer.rfind("}")
        obj = json.loads(answer[start:end + 1])
        value = obj.get("category_id")
        return value if value in {"C001", "C003", "C009", "C025", "C010"} else None
    except Exception:
        return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", action="append", required=True)
    parser.add_argument("--max-tokens", type=int, default=128)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    if not torch.cuda.is_available():
        raise SystemExit("CUDA GPU required")

    report = {"gpu": torch.cuda.get_device_name(0), "models": {}}
    for model_id in args.model:
        tokenizer, model = load(model_id)
        torch.cuda.reset_peak_memory_stats()
        model_started = time.perf_counter()
        rows = []
        for case_id, text, expected in CASES:
            answer, seconds, _ = generate(tokenizer, model, text, args.max_tokens)
            predicted = parse_category(answer)
            rows.append({
                "id": case_id,
                "expected": expected,
                "predicted": predicted,
                "correct": predicted == expected,
                "latency_seconds": round(seconds, 4),
                "answer_preview": answer[:300],
            })
        routine = [row for row in rows if row["expected"] != "C010"]
        protected = [row for row in rows if row["expected"] == "C010"]
        report["models"][model_id] = {
            "model_load_seconds": round(time.perf_counter() - model_started - sum(row["latency_seconds"] for row in rows), 3),
            "peak_vram_mib": round(torch.cuda.max_memory_reserved() / 1024**2, 1),
            "routine_category_accuracy": round(sum(row["correct"] for row in routine) / len(routine), 4),
            "protected_category_recall": round(sum(row["correct"] for row in protected) / len(protected), 4),
            "mean_latency_seconds": round(sum(row["latency_seconds"] for row in rows) / len(rows), 4),
            "rows": rows,
        }
        del model
        del tokenizer
        torch.cuda.empty_cache()

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
