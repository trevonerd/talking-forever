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
WOW_VOCABULARY = (
    "Tauren, Troll, Orgrimmar, Dalaran, Darnassus, Azeroth, Kalimdor, Thrall, Sylvanas, Jaina, "
    "Onyxia, Ragnaros, Nefarian, Karazhan. "
    "LFG, LFM, DPS, PvP, PvE, tank, healer, aggro, cooldown, CC, mana, raid, loot, "
    "pull, wipe, buff, debuff, dispel, taunt, rez, AoE, DoT, AFK, GG, BiS."
)
WOW_LOCALE_TERMS = {
    "en": "Human, Dwarf, Night Elf, Gnome, Orc, Undead, Forsaken. Warrior, Paladin, Hunter, Rogue, Priest, "
          "Shaman, Mage, Warlock, Druid. Stormwind, Ironforge, Thunder Bluff, Undercity, Booty Bay, "
          "Blackrock Mountain, Molten Core, Warsong Gulch, Alterac Valley, Arathi Basin, Horde, Alliance. "
          "We meet in Orgrimmar. A Tauren shaman casts a spell. A Tauren druid joins the Horde.",
    "it": "Umano, Nano, Elfo della Notte, Gnomo, Orco, Non Morto, Reietto. Guerriero, Paladino, Cacciatore, "
          "Ladro, Sacerdote, Sciamano, Mago, Stregone, Druido. Roccavento, Forgiardente, Picco del Tuono, "
          "Sepulcra, Baia del Bottino, Nucleo Ardente, Orda, Alleanza. "
          "Ci troviamo a Orgrimmar. Lo sciamano Tauren lancia un incantesimo. Il druido Tauren combatte per l'Orda.",
    "auto": "Orgrimmar. Tauren, Tauren shaman, Druido Tauren.",
}
REV = "5359861c739e955e79d9a303bcbc70fb988958b1"
TRANSLATION_LANGUAGES = frozenset((
    "af am ar ast az ba be bg bn br bs ca ceb cs cy da de el en es et fa ff fi fr fy ga gd gl gu ha he hi hr ht hu hy "
    "id ig ilo is it ja jv ka kk km kn ko lb lg ln lo lt lv mg mk ml mn mr ms my ne nl no ns oc or pa pl ps pt ro "
    "ru sd si sk sl so sq sr ss su sv sw ta th tl tn tr uk ur uz vi wo xh yi yo zh zu"
).split())
MULTILINGUAL = {
    "repo": "VoragoStudios/gct-m2m100-1.2b-ct2",
    "rev": "d99c594e2558b39d3fafa6f0e5375fa982dbcc3a",
    "folder": "m2m100-1.2b",
    "files": {
        "config.json": (233, "72901fbd8abd89fb5cf4a388f26fc681f5c4c58a1e1a88b30b879f107270e7ee"),
        "model.bin": (1249655188, "61a68b96c0e4a10a09a1944f9e6627a8854dccf53a0127817808bb976ce94b4f"),
        "shared_vocabulary.json": (2924622, "18916ac68f9ac8fbd5250ca603dcb3861aac8672924d93a8dadc82eb3147f941"),
        "sentencepiece.bpe.model": (2423393, "d8f7c76ed2a5e0822be39f0a4f95a55eb19c78f4593ce609e2edbc2aea4d380a"),
    },
}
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

def translation_language(code):
    return "jv" if code == "jw" else code

def translation_model(language, target):
    language = translation_language(language)
    if target == "off" or language == target:
        return None
    pair = f"{language}-{target}"
    if pair in TRANSLATORS:
        return pair
    if target == "en":
        return None
    if language != "auto" and language not in TRANSLATION_LANGUAGES:
        raise ValueError(f"Translation from {language.upper()} is unavailable. Choose transcription or English.")
    return "m2m100"

def acquire(name, size, sha, url, shipped, cache, progress, stopping=None):
    if stopping and stopping.is_set(): raise InterruptedError("Closing")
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
                if stopping and stopping.is_set(): raise InterruptedError("Closing")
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
        self.stopping=threading.Event()
        self.shipped, self.cache = Path(shipped), Path(cache)
        self.model = self.key = self.mt = self.mt_pair = None

    def shutdown(self):
        self.stopping.set()

    def prepare(self, cfg, progress):
        from pywhispercpp.model import Model
        pair = translation_model(cfg["language"], cfg["target"])
        profile = cfg["profile"]
        # Turbo transcribes. Use Small for Whisper's direct speech translation.
        if profile=="Precision" and cfg["target"]=="en" and cfg["language"]!="en" and pair is None:
            profile="Quality"
        key = profile, cfg["backend"]
        if key != self.key:
            short, size, sha = PROFILES[key[0]]
            name = f"ggml-{short}.bin"
            url = f"https://huggingface.co/ggerganov/whisper.cpp/resolve/{REV}/{name}"
            path = acquire(name, size, sha, url, self.shipped, self.cache, progress, self.stopping)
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
            multilingual = pair == "m2m100"
            spec = MULTILINGUAL if multilingual else TRANSLATORS[pair]
            folder = spec["folder"] if multilingual else "big-"+pair
            paths=[]
            for filename,(size,sha) in spec["files"].items():
                url=f"https://huggingface.co/{spec['repo']}/resolve/{spec['rev']}/{filename}"
                paths.append(acquire(folder+"/"+filename,size,sha,url,self.shipped,self.cache,progress,self.stopping))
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
            source = sp.SentencePieceProcessor(model_file=str(directory/("sentencepiece.bpe.model" if multilingual else "source.spm")))
            target = source if multilingual else sp.SentencePieceProcessor(model_file=str(directory/"target.spm"))
            self.mt = (ctranslate2.Translator(str(directory), device="cpu", compute_type="int8", intra_threads=3), source, target)
            self.mt_pair = pair

    def recognize(self, pcm, cfg, cancelled, *, preview=None):
        self.uncertain=False
        audio = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
        # Give the decoder acoustic context after a word that ends at key-up.
        audio = np.pad(audio, (0, max(3200, 16000 - len(audio))))
        lang = cfg["language"]
        if lang == "auto" and (preview or self.mt_pair == "m2m100"):
            (lang, _), _ = self.model.auto_detect_language(audio)
        if cancelled():
            return ""
        direct_english = cfg["target"] == "en" and lang != "en" and self.mt_pair is None
        text = self.decode(audio, lang, direct_english and preview is None, cancelled)
        if not text:
            return ""
        if preview:
            preview(lang, literal(text))
            if direct_english:
                return literal(self.decode(audio, lang, True, cancelled))
        if self.mt_pair and translation_language(lang) != cfg["target"] and not cancelled():
            text = self.translate(text, translation_language(lang), cfg["target"])
        return literal(text) if not cancelled() else ""

    def decode(self, audio, lang, translate, cancelled):
        if cancelled():
            return ""
        prompt = (WOW_VOCABULARY + " " + WOW_LOCALE_TERMS.get(lang, "")).rstrip()
        segments = self.model.transcribe(audio, language=lang, translate=translate,
                            initial_prompt=prompt, extract_probability=True,
                            abort_callback=cancelled)
        spoken = [s for s in segments if s.text.strip() and
                  not re.fullmatch(r"\s*[\[(].*?[\])]\s*", s.text)]
        if cancelled() or not any(s.probability >= .30 for s in spoken):
            return ""
        # Flag mixed confidence without dropping possible names or negations.
        if any(s.probability<.30 for s in spoken): self.uncertain=True
        return " ".join(s.text.strip() for s in spoken)

    def translate(self, text, language=None, target_language=None):
        translator, source, target = self.mt
        multilingual = self.mt_pair == "m2m100"
        if multilingual and (language not in TRANSLATION_LANGUAGES or target_language not in TRANSLATION_LANGUAGES):
            raise ValueError("This language pair is unavailable. Choose a supported spoken language or translate to English.")
        if self.mt_pair == "en-it":
            # In group-chat phrases, "party" has the WoW group sense.
            text = re.sub(r"\bparty(?=\s+(?:is ready|leader|member|chat)\b)", "group", text, flags=re.IGNORECASE)
            text = re.sub(r"\b(?:I am|I['’]m) out of mana\b", "I have no mana left", text, flags=re.IGNORECASE)
        elif self.mt_pair == "it-en":
            text = re.sub(r"\b(fare da (tank|healer|dps)) se vi manca(?=[.!?]|$)",
                          r"\1 se vi serve un \2", text, flags=re.IGNORECASE)
        # OPUS-MT can stop at the first sentence when a recording contains several.
        sentences = [part for part in re.split(r"(?<=[。！？])\s*|(?<=[!?؟])\s+|(?<=\.)(?<!\b\w\.)\s+",text.strip()) if part]
        inputs = [source.encode(sentence, out_type=str) + ["</s>"] for sentence in sentences]
        options = {}
        if multilingual:
            for tokens in inputs:
                tokens.insert(0, f"__{language}__")
            target_token = f"__{target_language}__"
            options["target_prefix"] = [[target_token] for _ in inputs]
        limits = [min(300, 12 + 3 * len(tokens)) for tokens in inputs]
        results = translator.translate_batch(inputs, beam_size=4,
                                              max_decoding_length=max(limits), no_repeat_ngram_size=3, **options)
        translated = []
        for tokens, limit, result in zip(inputs, limits, results, strict=True):
            words = result.hypotheses[0]
            if multilingual:
                if not words or words[0] != target_token:
                    raise ValueError("Incomplete translation")
                words = words[1:]
            if len(words) >= limit or len(words) > 3 * len(tokens) + 6:
                raise ValueError("Translation too long")
            sentence = target.decode(words).strip()
            if not sentence:
                raise ValueError("Incomplete translation")
            translated.append(sentence)
        return " ".join(translated)
