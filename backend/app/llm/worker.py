"""Isolated, offline-only local LLM inference worker."""
import json
import os
import sys
import time


def main() -> int:
    started = time.time()
    try:
        request = json.loads(sys.stdin.read())
        prompt = str(request.get("prompt") or "")[:4096]
        model_id = os.getenv("NIVARAN_LLM_MODEL", "Qwen/Qwen2.5-1.5B-Instruct")
        max_tokens = max(1, min(int(os.getenv("NIVARAN_LLM_MAX_TOKENS", "256")), 256))
        timeout = max(1, int(os.getenv("NIVARAN_LLM_TIMEOUT", "30")))

        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        tokenizer = AutoTokenizer.from_pretrained(
            model_id, local_files_only=True, trust_remote_code=False
        )
        model = AutoModelForCausalLM.from_pretrained(
            model_id,
            local_files_only=True,
            trust_remote_code=False,
            torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
            low_cpu_mem_usage=True,
            device_map="auto" if torch.cuda.is_available() else None,
            use_kernels=False,
        )
        if not torch.cuda.is_available():
            model = model.to("cpu")

        messages = [
            {
                "role": "system",
                "content": (
                    "Return ONLY valid JSON. Extract advisory fields. Never invent facts. "
                    "Never make policy decisions or authorize actions."
                ),
            },
            {"role": "user", "content": prompt},
        ]
        try:
            rendered = tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
        except Exception:
            rendered = prompt
        inputs = tokenizer(rendered, return_tensors="pt")
        if torch.cuda.is_available():
            inputs = inputs.to(model.device)
        with torch.inference_mode():
            generated = model.generate(
                **inputs,
                max_new_tokens=max_tokens,
                do_sample=False,
                max_time=timeout,
                repetition_penalty=1.05,
            )
        text = tokenizer.decode(
            generated[0][inputs["input_ids"].shape[1]:],
            skip_special_tokens=True,
        ).strip()
        print(json.dumps({
            "real_call": True,
            "model_id": model_id,
            "latency_ms": int((time.time() - started) * 1000),
            "text": text,
        }))
        return 0
    except Exception as exc:
        print(json.dumps({
            "real_call": False,
            "error_type": type(exc).__name__,
            "latency_ms": int((time.time() - started) * 1000),
        }))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
