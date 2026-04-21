import json
import os

import speech_recognition as sr
from vosk import KaldiRecognizer, Model


DEFAULT_VOSK_MODEL_PATH = os.path.join(
    "vosk-model-small-tr-0.3",
    "vosk-model-small-tr-0.3",
)


def _build_vosk_candidate_paths(model_path):
    normalized = os.path.normpath(model_path)
    folder_name = os.path.basename(normalized)
    nested_path = os.path.join(normalized, folder_name)
    return [normalized, nested_path]


def _recognize_with_vosk(audio, model_path):
    for candidate_path in _build_vosk_candidate_paths(model_path):
        if not os.path.isdir(candidate_path):
            continue

        try:
            model = Model(candidate_path)
            recognizer = KaldiRecognizer(model, 16000)
            raw_audio = audio.get_raw_data(convert_rate=16000, convert_width=2)
            recognizer.AcceptWaveform(raw_audio)
            result = json.loads(recognizer.FinalResult())
            text = result.get("text", "").strip()
            return text or None
        except Exception:
            continue

    return None


def _recognize_with_speech_recognition(recognizer, audio, language):
    try:
        text = recognizer.recognize_google(audio, language=language)
        return text.strip()
    except (sr.UnknownValueError, sr.RequestError):
        return None


def listen_once(
    timeout=8,
    phrase_time_limit=6,
    language="tr-TR",
    vosk_model_path=DEFAULT_VOSK_MODEL_PATH,
):
    recognizer = sr.Recognizer()

    try:
        with sr.Microphone(sample_rate=16000) as source:
            print("Dinleniyor...")
            recognizer.adjust_for_ambient_noise(source, duration=1.0)
            audio = recognizer.listen(
                source,
                timeout=timeout,
                phrase_time_limit=phrase_time_limit,
            )
    except sr.WaitTimeoutError:
        return None

    text = _recognize_with_vosk(audio, vosk_model_path)
    if text:
        return text

    return _recognize_with_speech_recognition(recognizer, audio, language)
