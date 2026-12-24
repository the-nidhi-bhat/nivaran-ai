"""Local IndicConformer 600M CTC inference. Never download during a request."""
import hashlib
import json
from pathlib import Path


ASSETS = {
    "encoder_int8.onnx": "3774237363aeeaa787cbc6ca365fb518d1497b711520a4a0ea42ef1f765ca9d8",
    "ctc_decoder_int8.onnx": "ab956e59af5797ca2a1435cdf077e86d2b28406b087c4737ef57397ee1215408",
    "hanning_window.json": "1feb80a8f0196c78af4513f5fe7ca7bf9b0a9764e53d078c6a7af960d8efda5b",
    "language_indices.json": "4216c65ed7ab5acd3fe95b01f899637085e419997b0e75816a6caa58c113d856",
    "mel_filters.json": "a48de194763e82cd45915888d9b56c2f6f9f9fc219a7983847c00a21440e0c93",
    "vocab.json": "eda380b3ba4507cb0850b6d0666298babe07eaf3f299b2d08f91db4b491a59bf",
}


def verify_assets(root: Path):
    for name, expected in ASSETS.items():
        digest = hashlib.sha256()
        with (root / name).open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != expected:
            raise ValueError("Unexpected IndicConformer asset")


def decode_ctc(tokens, vocab):
    previous = None
    pieces = []
    for token in tokens:
        if token != previous and 0 < token < len(vocab) - 1:
            pieces.append(vocab[token])
        previous = token
    return "".join(pieces).replace("▁", " ").strip()


class IndicRecognizer:
    def __init__(self, root: Path):
        verify_assets(root)
        import numpy as np
        import onnxruntime as ort

        def read(name):
            return json.loads((root / name).read_text(encoding="utf-8"))

        self.vocab = read("vocab.json")
        self.indices = read("language_indices.json")
        self.filters = np.asarray(read("mel_filters.json"), dtype=np.float32)
        self.window = np.pad(np.asarray(read("hanning_window.json"), dtype=np.float32), 56)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.enable_cpu_mem_arena = False
        options.log_severity_level = 3

        def session(name):
            return ort.InferenceSession(str(root / name), options, providers=["CPUExecutionProvider"])

        self.encoder = session("encoder_int8.onnx")
        self.decoder = session("ctc_decoder_int8.onnx")

    def features(self, samples):
        import numpy as np

        # NeMo-style pre-emphasis, centered 25 ms Hann window, 10 ms stride.
        signal = samples.copy()
        signal[1:] -= 0.97 * samples[:-1]
        frames = np.lib.stride_tricks.sliding_window_view(
            np.pad(signal, 256, mode="reflect"), 512
        )[::160][:len(signal) // 160]
        power = np.abs(np.fft.rfft(frames * self.window)) ** 2
        mel = np.log(power @ self.filters + 2 ** -24)
        mel = (mel - mel.mean(axis=0)) / (mel.std(axis=0, ddof=1) + 1e-5)
        return np.ascontiguousarray(mel.T[None], dtype=np.float32)

    def transcribe(self, path, language):
        import numpy as np
        from faster_whisper.audio import decode_audio

        samples = decode_audio(str(path), sampling_rate=16000)
        if len(samples) < 1600 or np.max(np.abs(samples)) < 1e-4:
            return ""
        # Bound attention memory. Prefer quiet breaks for longer recordings.
        pieces = []
        while len(samples) >= 1600:
            end = len(samples)
            if end > 25 * 16000:
                levels = np.abs(samples[20 * 16000:25 * 16000]).reshape(-1, 800).mean(axis=1)
                end = 20 * 16000 + int(levels.argmin()) * 800 + 400
            audio, samples = samples[:end], samples[end:]
            if np.max(np.abs(audio)) < 1e-4:
                continue
            features = self.features(audio)
            inputs = {"audio_signal": features, "length": np.array([features.shape[2]], dtype=np.int64)}
            encoded = self.encoder.run(None, inputs)[0]
            logits = self.decoder.run(None, {"encoder_output": encoded})[0][0]
            tokens = logits[:, self.indices[language]].argmax(axis=1)
            text = decode_ctc(tokens, self.vocab[language])
            if text:
                pieces.append(text)
        return " ".join(pieces)
