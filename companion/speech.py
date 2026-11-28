"""Offline speech segmentation and model inference. Inputs are mono 16 kHz PCM."""
from collections import deque
from pathlib import Path
import hashlib
import os
import re
import threading
import unicodedata
import urllib.request

import numpy as np
import webrtcvad
from acceleration import VULKAN

PROFILES = {
    "Fast": ("tiny-q5_1", 32152673, "818710568da3ca15689e31a743197b520007872ff9576237bda97bd1b469c3d7"),
    "Balanced": ("base-q5_1", 59707625, "422f1ae452ade6f30a004d7e5c6a43195e4433bc370bf23fac9cc591f01a8898"),
    "Quality": ("small-q5_1", 190085487, "ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb"),
    "Precision": ("large-v3-turbo-q5_0", 574041195, "394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2"),
}
REV = "5359861c739e955e79d9a303bcbc70fb988958b1"
TRANSLATORS = {'it-en': {'repo': 'VoragoStudios/gct-opus-mt-tc-big-it-en-ct2',
           'rev': '0f3d97f59e65e95730fc784a2060aacc42044237',
           'files': {'config.json': [233, '72901fbd8abd89fb5cf4a388f26fc681f5c4c58a1e1a88b30b879f107270e7ee'],
                     'model.bin': [235260753, '5595dc853728446cabec34bc47b1634fb388cc0396004080f766b70a374067d6'],
                     'shared_vocabulary.json': [1024215, '51008eafa076154c3a96b439b956b3ae3942510f3108067026dced8219289f8a'],
                     'source.spm': [820134, '4e900c0f10324efc6ac67a5246cec9b0faf693ea1ea9fa1786a9f3755a59a73a'],
                     'target.spm': [802852, '8e6799550a391c7a30ae95869c4692a00352e05fdf1ffcf9b50d96f08b0327bf']}},
 'en-it': {'repo': 'VoragoStudios/gct-opus-mt-tc-big-en-it-ct2',
           'rev': '1aa739854af70f56f7a99fd4b4c1d7047570cc97',
           'files': {'config.json': [233, '72901fbd8abd89fb5cf4a388f26fc681f5c4c58a1e1a88b30b879f107270e7ee'],
                     'model.bin': [235260753, '56f3c2c9119c64018b05a07e221e6064fd15cf761d9d0418a29e72d0d41f0f43'],
                     'shared_vocabulary.json': [1024215, '51008eafa076154c3a96b439b956b3ae3942510f3108067026dced8219289f8a'],
                     'source.spm': [802852, '50e828d41b3ea6c89ef4c3312cb74ba3d942f4d313ec19c5115aa535cb5ba286'],
                     'target.spm': [820134, 'cf5ee094f498d8391ff2bbd52c4488c3d53f72175ff9b3e8094bfd45ffc77c59']}}}

def acquire(name, size, sha, url, shipped, cache, progress):
    for path in (shipped / name, cache / name):
        if path.is_file() and path.stat().st_size == size:
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() == sha:
                    return path
    path = cache / name
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part")
    h = hashlib.sha256()
    done = 0
    try:
        with urllib.request.urlopen(url, timeout=30) as source, part.open("wb") as out:
            while chunk := source.read(512 * 1024):
                done += len(chunk)
                if done > size:
                    raise ValueError("Model size")
                out.write(chunk)
                h.update(chunk)
                progress(name, done, size)
        if done != size or h.hexdigest() != sha:
            raise ValueError("Model checksum")
        part.replace(path)
    finally:
        part.unlink(missing_ok=True)
    return path

def literal(text):
    # Make controls, links and leading commands inert even with native paste.
    text = "".join(" " if unicodedata.category(c) in ("Cc","Cf") else c for c in text)
    text = " ".join(text.replace("|", "¦").split())
    return "／" + text[1:] if text.startswith("/") else text

def pieces(text, limit=240):
    """Split at words, or code points for a single oversized word."""
    out = []
    while text:
        text = literal(text)
        end = len(text.encode("utf-8")[:limit].decode("utf-8", "ignore"))
        if end < len(text):
            boundary = text.rfind(" ", 0, end + 1)
            if boundary > 0:
                end = boundary
        out.append(literal(text[:end]))
        text = text[end:].lstrip()
    return [p for p in out if p]

class Segmenter:
    def __init__(self, pause_ms=750, floor_db=-48, min_voiced=7):
        self.min_voiced = min_voiced
        self.vad = webrtcvad.Vad(2)
        self.pause = max(1, round(pause_ms / 30))
        self.floor = (32768 * 10 ** (floor_db / 20)) ** 2
        self.reset()

    def reset(self):
        self.pre = deque(maxlen=8)
        self.frames = []
        self.voiced = self.quiet = 0

    def has_voice(self, frame):
        samples = np.frombuffer(frame, dtype="<i2").astype(np.float32)
        loud = np.mean(samples * samples) >= self.floor
        return self.vad.is_speech(frame, 16000) and loud

    def feed(self, frame, continuous):
        voice = self.has_voice(frame)
        if not self.frames and not voice:
            self.pre.append(frame)
            return
        if not self.frames:
            self.frames.extend(self.pre)
            self.pre.clear()
        self.frames.append(frame)
        self.voiced += int(voice)
        self.quiet = 0 if voice else self.quiet + 1
        if (continuous and self.quiet >= self.pause) or len(self.frames) >= 900:
            return self.finish()

    def finish(self):
        data = b"".join(self.frames) if self.voiced >= self.min_voiced else b""
        self.reset()
        return data

class Engine:
    def __init__(self, shipped, cache):
        self.shipped, self.cache = Path(shipped), Path(cache)
        self.model = self.key = self.mt = self.mt_pair = None

    def prepare(self, cfg, progress):
        from pywhispercpp.model import Model
        pair = None
        if cfg["target"]=="it":
            pair="en-it"
        elif cfg["target"]=="en" and cfg.get("language")=="it":
            pair="it-en"
        profile = cfg["profile"]
        # Turbo transcribes. Use Small for Whisper's direct speech translation.
        if profile=="Precision" and cfg["target"]=="en" and pair is None:
            profile="Quality"
        key = profile, cfg["backend"]
        if key != self.key:
            short, size, sha = PROFILES[key[0]]
            name = f"ggml-{short}.bin"
            url = f"https://huggingface.co/ggerganov/whisper.cpp/resolve/{REV}/{name}"
            path = acquire(name, size, sha, url, self.shipped, self.cache, progress)
            gpu = cfg["backend"] == "Auto" and VULKAN is not None
            def load(use_gpu):
                return Model(str(path), n_threads=min(4, max(1, (os.cpu_count() or 2)//2)),
                             context_params={"use_gpu": use_gpu}, redirect_whispercpp_logs_to=None,
                             print_progress=False, print_realtime=False, print_timestamps=False,
                             no_context=True, suppress_blank=True, suppress_nst=True)
            try:
                self.model = load(gpu)
            except RuntimeError:
                if not gpu:
                    raise
                self.model = load(False)
            self.key = key
        if pair!=self.mt_pair:
            self.mt = self.mt_pair = None
        if pair and self.mt is None:
            import ctranslate2
            import sentencepiece as sp
            spec=TRANSLATORS[pair]
            folder="big-"+pair
            paths=[]
            for filename,(size,sha) in spec["files"].items():
                url=f"https://huggingface.co/{spec['repo']}/resolve/{spec['rev']}/{filename}"
                paths.append(acquire(folder+"/"+filename,size,sha,url,self.shipped,self.cache,progress))
            directory = paths[0].parent
            if any(path.parent != directory for path in paths):
                # A repaired model may span the shipped folder and the writable cache.
                import shutil
                directory = self.cache / folder
                directory.mkdir(parents=True, exist_ok=True)
                for path in paths:
                    if path.parent != directory:
                        part = directory / (path.name + ".part")
                        shutil.copyfile(path, part)
                        part.replace(directory / path.name)
            self.mt = (ctranslate2.Translator(str(directory), device="cpu", compute_type="int8", intra_threads=3),
                       sp.SentencePieceProcessor(model_file=str(directory/"source.spm")),
                       sp.SentencePieceProcessor(model_file=str(directory/"target.spm")))
            self.mt_pair = pair

    def recognize(self, pcm, cfg, cancelled):
        audio = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
        # Give the decoder acoustic context after a word that ends at key-up.
        audio = np.pad(audio, (0, max(3200, 16000 - len(audio))))
        to_it = cfg["target"] == "it"
        lang = "en" if to_it else cfg["language"]
        segments = self.model.transcribe(audio, language=lang, translate=cfg["target"] == "en" and self.mt_pair is None,
                            initial_prompt=cfg["vocabulary"] or "", extract_probability=True,
                            abort_callback=cancelled)
        spoken = [s for s in segments if s.text.strip() and
                  not re.fullmatch(r"\s*[\[(].*?[\])]\s*", s.text)]
        if not any(s.probability >= .30 for s in spoken):
            return ""
        text = " ".join(s.text.strip() for s in spoken)
        if cancelled() or not text:
            return ""
        if self.mt_pair:
            text = self.translate(text)
        return literal(text)

    def translate(self, text):
        translator, source, target = self.mt
        if self.mt_pair == "en-it":
            # In group-chat phrases, "party" has the WoW group sense.
            text = re.sub(r"\bparty(?=\s+(?:is ready|leader|member|chat)\b)", "group", text, flags=re.IGNORECASE)
            text = re.sub(r"\b(?:I am|I['’]m) out of mana\b", "I have no mana left", text, flags=re.IGNORECASE)
        elif self.mt_pair == "it-en":
            text = re.sub(r"\b(fare da (tank|healer|dps)) se vi manca(?=[.!?]|$)",
                          r"\1 se vi serve un \2", text, flags=re.IGNORECASE)
        # OPUS-MT can stop at the first sentence when a recording contains several.
        sentences = re.split(r"(?<=[!?])\s+|(?<=\.)(?<!\b\w\.)\s+", text.strip())
        inputs = [source.encode(sentence, out_type=str) + ["</s>"] for sentence in sentences]
        limits = [min(300, 12 + 3 * len(tokens)) for tokens in inputs]
        results = translator.translate_batch(inputs, beam_size=4,
                                              max_decoding_length=max(limits), no_repeat_ngram_size=3)
        translated = []
        for tokens, limit, result in zip(inputs, limits, results, strict=True):
            words = result.hypotheses[0]
            if len(words) >= limit or len(words) > 3 * len(tokens) + 6:
                raise ValueError("Translation too long / Traduzione troppo lunga")
            sentence = target.decode(words).strip()
            if not sentence:
                raise ValueError("Incomplete translation / Traduzione incompleta")
            translated.append(sentence)
        return " ".join(translated)
