"""Önceden kaydedilmiş sesler: öncelik .mp3 (SDL_mixer streaming / pygame.mixer.music).

- Yol çözümü: önce ``ses_yollari`` (SISTEM_SESLERI / KELIME_SESLERI), yoksa ``data/speech_audio.json``.
- Yerel mp3'ler yalnızca ``Assets/ses_dosyalari`` (veya ``assets/ses_dosyalari``) altında aranır; klasör oluşturulmaz.
- Çalma: pygame.mixer.music (MP3 akışı; Sound ile MP3 çoğu Windows kurulumunda güvenilir değil).
- Süre: mutagen (MP3/OGG/…) varsa gerçek süre; yoksa Sound veya güvenli üst sınır.
- Dosya: manifestte uzantı yoksa .mp3 / .ogg / .wav sırayla denenir.
"""
from __future__ import annotations

import json
import os
import random
import threading

import pygame

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
SPEECH_MANIFEST_PATH = os.path.join(SCRIPT_DIR, "data", "speech_audio.json")

# MP3 öncelikli; mutagen yoksa yine .mp3 yolu çözülür, süre tahmini kısa üst sınıra düşer.
_AUDIO_EXT_FALLBACK = (".mp3", ".MP3", ".ogg", ".OGG", ".wav", ".WAV")


def _audio_ext_ok(fn: str) -> bool:
    return os.path.splitext(fn)[1].lower() in (".mp3", ".ogg", ".wav", ".opus")

_DEFAULT_MANIFEST: dict = {
    "directory": "Assets/ses_dosyalari",
    "clips": {},
    "kelimemiz_template": "{kelime}.mp3",
}

_manifest: dict | None = None
_audio_lock = threading.Lock()
_mixer_tuned_for_mp3 = False
# Oyun sesleri yalnızca burada (kökte ses_dosyalari oluşturulmaz / kullanılmaz).
_ASSETS_SES_CANDIDATES = (
    os.path.join(SCRIPT_DIR, "Assets", "ses_dosyalari"),
    os.path.join(SCRIPT_DIR, "assets", "ses_dosyalari"),
)
# Aynı klasör / aynı dosya listesi için ardışık speak() uyarılarını tekrarlama (intro + kelimemiz vb.)
_speech_miss_last_fp: object | None = None


def _ensure_mixer_for_mp3_streaming() -> None:
    """MP3 streaming için buffer/freq; pygame.init sonrası bir kez uygulanır."""
    global _mixer_tuned_for_mp3
    if _mixer_tuned_for_mp3:
        return
    try:
        if pygame.mixer.get_init():
            pygame.mixer.quit()
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=8192)
        pygame.mixer.set_num_channels(16)
    except pygame.error:
        pass
    _mixer_tuned_for_mp3 = True


def _deep_merge_manifest(loaded: dict) -> dict:
    out = json.loads(json.dumps(_DEFAULT_MANIFEST))
    if "directory" in loaded:
        out["directory"] = loaded["directory"]
    if "kelimemiz_template" in loaded:
        out["kelimemiz_template"] = loaded["kelimemiz_template"]
    clips = dict(out.get("clips") or {})
    clips.update(loaded.get("clips") or {})
    out["clips"] = clips
    for k, v in loaded.items():
        if k not in ("directory", "kelimemiz_template", "clips") and not str(k).startswith("_"):
            out[k] = v
    return out


def load_speech_manifest() -> dict:
    global _manifest
    if _manifest is not None:
        return _manifest
    if os.path.isfile(SPEECH_MANIFEST_PATH):
        try:
            with open(SPEECH_MANIFEST_PATH, encoding="utf-8") as f:
                raw = json.load(f)
            _manifest = _deep_merge_manifest(raw) if isinstance(raw, dict) else dict(_DEFAULT_MANIFEST)
        except (OSError, json.JSONDecodeError):
            _manifest = dict(_DEFAULT_MANIFEST)
    else:
        _manifest = dict(_DEFAULT_MANIFEST)
    return _manifest


def reload_speech_manifest() -> dict:
    global _manifest
    _manifest = None
    return load_speech_manifest()


def ensure_speech_manifest_file() -> None:
    """İlk kurulum: varsayılan manifest yoksa yazar (mevcut dosyanın üzerine yazmaz)."""
    if os.path.isfile(SPEECH_MANIFEST_PATH):
        return
    os.makedirs(os.path.dirname(SPEECH_MANIFEST_PATH), exist_ok=True)
    to_write = dict(_DEFAULT_MANIFEST)
    to_write["_yorum"] = (
        "Oyun kelimeleri: kelimemiz_template (varsayılan {kelime}.mp3). Sabit replikler: clips veya clip_id.mp3. "
        "Uzantı yazmazsanız .mp3 / .ogg / .wav denenir."
    )
    with open(SPEECH_MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(to_write, f, ensure_ascii=False, indent=2)


def _ascii_audio_filename(name: str) -> str:
    """Diskte ASCII kayıtlı dosya adları için (bahçem / bahcem gibi)."""
    t = name
    for a, b in (
        ("ç", "c"),
        ("Ç", "C"),
        ("ğ", "g"),
        ("Ğ", "G"),
        ("ı", "i"),
        ("İ", "i"),
        ("ö", "o"),
        ("Ö", "O"),
        ("ş", "s"),
        ("Ş", "S"),
        ("ü", "u"),
        ("Ü", "U"),
    ):
        t = t.replace(a, b)
    return t


def _safe_join_under_base(base_abs: str, rel: str) -> str | None:
    if not rel or ".." in rel.replace("\\", "/") or os.path.isabs(rel):
        return None
    path = os.path.abspath(os.path.join(base_abs, rel))
    base_n = os.path.normcase(os.path.abspath(base_abs.rstrip(os.sep + "/")))
    path_n = os.path.normcase(path)
    sep_n = os.path.normcase(os.sep)
    if path_n != base_n and not path_n.startswith(base_n + sep_n):
        return None
    return path


def _existing_audio_path(base_abs: str, rel: str) -> str | None:
    """Güvenli birleşim + dosya varlığı; uzantı yoksa bilinen ses uzantıları dener."""
    rel = rel.strip()
    if not rel:
        return None
    cand = _safe_join_under_base(base_abs, rel)
    if cand and os.path.isfile(cand):
        return cand
    root, ext = os.path.splitext(rel)
    if ext == "":
        for sfx in _AUDIO_EXT_FALLBACK:
            p = _safe_join_under_base(base_abs, root + sfx)
            if p and os.path.isfile(p):
                return p
    asc = _ascii_audio_filename(rel)
    if asc != rel:
        cand = _safe_join_under_base(base_abs, asc)
        if cand and os.path.isfile(cand):
            return cand
        r2, e2 = os.path.splitext(asc)
        if e2 == "":
            for sfx in _AUDIO_EXT_FALLBACK:
                p = _safe_join_under_base(base_abs, r2 + sfx)
                if p and os.path.isfile(p):
                    return p
    if " " in rel:
        alt = rel.replace(" ", "_")
        if alt != rel:
            cand = _safe_join_under_base(base_abs, alt)
            if cand and os.path.isfile(cand):
                return cand
            alt2 = _ascii_audio_filename(alt)
            if alt2 != alt:
                cand = _safe_join_under_base(base_abs, alt2)
                if cand and os.path.isfile(cand):
                    return cand
    rel_key = rel.lower()
    asc_key = _ascii_audio_filename(rel).lower()
    try:
        for fn in os.listdir(base_abs):
            if fn.lower() == rel_key:
                p = _safe_join_under_base(base_abs, fn)
                if p and os.path.isfile(p):
                    return p
            if _ascii_audio_filename(fn).lower() == asc_key:
                p = _safe_join_under_base(base_abs, fn)
                if p and os.path.isfile(p):
                    return p
    except OSError:
        pass
    # Aynı kök ad, farklı uzantı (manifest .mp3, diskte .ogg vb.)
    rel_stem = _ascii_audio_filename(os.path.splitext(rel)[0]).lower()
    rel_stem_raw = os.path.splitext(rel)[0].lower()
    try:
        for fn in os.listdir(base_abs):
            if not _audio_ext_ok(fn):
                continue
            fn_stem = _ascii_audio_filename(os.path.splitext(fn)[0]).lower()
            fn_stem_raw = os.path.splitext(fn)[0].lower()
            if fn_stem != rel_stem and fn_stem_raw != rel_stem_raw:
                continue
            p = _safe_join_under_base(base_abs, fn)
            if p and os.path.isfile(p):
                return p
    except OSError:
        pass
    # Uzun dosya adları: Explorer/kopyada kısalmış veya manifest daha uzun (ortak kök)
    if len(rel_stem) >= 20:
        try:
            best_fn: str | None = None
            best_score = 0
            for fn in os.listdir(base_abs):
                if not _audio_ext_ok(fn):
                    continue
                stem = _ascii_audio_filename(os.path.splitext(fn)[0]).lower()
                if len(stem) < 10:
                    continue
                if rel_stem.startswith(stem) or stem.startswith(rel_stem):
                    score = min(len(stem), len(rel_stem))
                    if score > best_score:
                        best_score = score
                        best_fn = fn
            if best_fn is not None and best_score >= 12:
                p = _safe_join_under_base(base_abs, best_fn)
                if p and os.path.isfile(p):
                    return p
        except OSError:
            pass
    return None


def _resolved_speech_directory(_m: dict) -> str:
    """Yerel ses kökü: yalnızca ``Assets/ses_dosyalari`` veya ``assets/ses_dosyalari`` (manifest ``directory`` yok sayılır)."""
    for p in _ASSETS_SES_CANDIDATES:
        if os.path.isdir(p):
            return os.path.abspath(p)
    return os.path.abspath(_ASSETS_SES_CANDIDATES[0])


def _fuzz_kelimemiz_prefix(base_abs: str) -> str | None:
    """Kelimemiz.mp3 yoksa adında 'kelimemiz' geçen yalnızca bir ses dosyası."""
    key = "kelimemiz"
    matches: list[str] = []
    try:
        for fn in os.listdir(base_abs):
            if not _audio_ext_ok(fn):
                continue
            if key in _ascii_audio_filename(fn).lower():
                matches.append(fn)
    except OSError:
        return None
    if len(matches) != 1:
        return None
    p = _safe_join_under_base(base_abs, matches[0])
    return p if p and os.path.isfile(p) else None


def _fuzz_kelimemiz_word(base_abs: str, kelime: str) -> str | None:
    """{kelime}.mp3 bulunamazsa kök adı kelimeyle eşleşen tek bir ses dosyası."""
    raw = kelime.strip()
    want = _ascii_audio_filename(raw).lower()
    if len(want) < 2:
        return None
    want_raw = raw.lower()
    matches: list[str] = []
    try:
        for fn in os.listdir(base_abs):
            if not _audio_ext_ok(fn):
                continue
            stem = _ascii_audio_filename(os.path.splitext(fn)[0]).lower()
            stem_raw = os.path.splitext(fn)[0].lower()
            if stem == want or stem_raw == want_raw:
                matches.append(fn)
    except OSError:
        return None
    if not matches:
        return None
    stems = {_ascii_audio_filename(os.path.splitext(f)[0]).lower() for f in matches}
    if len(stems) != 1:
        return None
    mp3s = [f for f in matches if f.lower().endswith(".mp3")]
    pick = mp3s[0] if mp3s else sorted(matches)[0]
    p = _safe_join_under_base(base_abs, pick)
    return p if p and os.path.isfile(p) else None


def _speech_miss_fingerprint(base_abs: str) -> object:
    """Aynı uyarıyı (boş klasör, aynı dosya listesi, geçersiz yol) tekrar yazdırmamak için."""
    base_n = os.path.normcase(os.path.abspath(base_abs))
    if not os.path.isdir(base_abs):
        return ("invalid", base_n)
    try:
        names = tuple(sorted(f for f in os.listdir(base_abs) if _audio_ext_ok(f)))
    except OSError as e:
        return ("read_err", base_n, str(e))
    return ("dir", base_n, names)


def _log_speech_miss(base_abs: str) -> None:
    global _speech_miss_last_fp
    fp = _speech_miss_fingerprint(base_abs)
    if fp == _speech_miss_last_fp:
        return
    _speech_miss_last_fp = fp
    if os.path.isdir(base_abs):
        try:
            names = sorted(f for f in os.listdir(base_abs) if _audio_ext_ok(f))
            if not names:
                print(f"[ses] Ses klasöründe .mp3/.ogg/.wav yok: {base_abs}")
            else:
                sample = ", ".join(names[:40])
                tail = f" (+{len(names) - 40} dosya)" if len(names) > 40 else ""
                print(
                    f"[ses] Manifestteki isimle eşleşen dosya yok. Klasör: {base_abs}\n"
                    f"      Mevcut ses dosyaları ({len(names)}): {sample}{tail}"
                )
        except OSError as e:
            print(f"[ses] Ses klasörü okunamadı ({base_abs}): {e}")
    else:
        print(f"[ses] Ses klasörü yolu geçerli değil: {base_abs}")
    print(f"[ses] Ayar dosyası: {SPEECH_MANIFEST_PATH}")


def _rel_project_path(rel: str) -> str:
    return os.path.normpath(os.path.join(SCRIPT_DIR, rel.replace("/", os.sep)))


def _resolve_dogru_cevap_random_path() -> str | None:
    """Diskte bulunan övgü mp3'lerinden biri (harika_söyledin / çok_güzel_söyledin / süper_başardın)."""
    groups = (
        ("harika_söyledin.mp3", "harika_soyledin.mp3"),
        ("çok_güzel_söyledin.mp3", "cok_guzel_soyledin.mp3"),
        ("süper_başardın.mp3", "super_basardi.mp3", "super_basardin.mp3"),
    )
    found: list[str] = []
    for variants in groups:
        hit: str | None = None
        for name in variants:
            for sub in ("Assets", "assets"):
                p = _rel_project_path(os.path.join(sub, "ses_dosyalari", name))
                if os.path.isfile(p):
                    hit = os.path.abspath(p)
                    break
            if hit:
                break
        if hit:
            found.append(hit)
    if not found:
        return None
    return random.choice(found)


def _resolve_from_ses_yollari(clip_id: str, kelime: str | None = None) -> list[str]:
    """ses_yollari.SISTEM_SESLERI / KELIME_SESLERI (diskte varsa)."""
    try:
        import ses_yollari as sy
    except ImportError:
        return []

    def _if_file(p: str | None) -> str | None:
        if p and os.path.isfile(p):
            return p
        return None

    if clip_id == "dogru_cevap":
        pick = _resolve_dogru_cevap_random_path()
        if pick:
            return [pick]

    if clip_id == "kelimemiz":
        if not kelime:
            return []
        out: list[str] = []
        km = _if_file(_rel_project_path(sy.SISTEM_SESLERI.get("kelimemiz") or ""))
        if km:
            out.append(km)
        wrel = sy.KELIME_SESLERI.get(kelime) or f"Assets/ses_dosyalari/{kelime}.mp3"
        wp = _if_file(_rel_project_path(wrel))
        if not wp:
            for base_try in _ASSETS_SES_CANDIDATES:
                if os.path.isdir(base_try):
                    wp = _existing_audio_path(os.path.abspath(base_try), f"{kelime}.mp3")
                    if wp:
                        break
        if wp:
            out.append(wp)
        return out

    sistem_key = sy.CLIP_ID_TO_SISTEM.get(clip_id)
    if not sistem_key:
        return []
    rel = sy.SISTEM_SESLERI.get(sistem_key)
    p = _if_file(_rel_project_path(rel or ""))
    return [p] if p else []


def _resolve_speech_paths_manifest(clip_id: str, kelime: str | None = None) -> list[str]:
    """data/speech_audio.json + ses klasörü (eski davranış)."""
    m = load_speech_manifest()
    base_abs = _resolved_speech_directory(m)
    if not os.path.isdir(base_abs):
        try:
            subs = ", ".join(sorted(x for x in os.listdir(SCRIPT_DIR) if os.path.isdir(os.path.join(SCRIPT_DIR, x))))
        except OSError:
            subs = "(okunamadı)"
        print(f"[ses] Ses klasörü yok: {base_abs}\n      Proje kökündeki klasörler: {subs}")
        return []
    clips = m.get("clips") or {}
    if clip_id == "kelimemiz":
        if not kelime:
            return []
        if clips.get("kelimemiz"):
            p = _existing_audio_path(base_abs, clips["kelimemiz"])
            return [p] if p else []
        out: list[str] = []
        pref = clips.get("kelimemiz_prefix") or m.get("kelimemiz_prefix")
        if pref:
            p = _existing_audio_path(base_abs, pref)
            if not p:
                p = _fuzz_kelimemiz_prefix(base_abs)
            if p:
                out.append(p)
        tpl = m.get("kelimemiz_template") or "{kelime}.mp3"
        wrel = tpl.replace("{kelime}", kelime)
        wp = _existing_audio_path(base_abs, wrel)
        if not wp:
            wp = _fuzz_kelimemiz_word(base_abs, kelime)
        if wp:
            out.append(wp)
        return out
    rel = clips.get(clip_id) or f"{clip_id}.mp3"
    p = _existing_audio_path(base_abs, rel)
    if p:
        return [p]
    if clip_id == "intro":
        for fb in ("intro.mp3", "kelime_bahcem_intro_voice_message.mp3", "kelime_bahçem_intro_voice_message.mp3"):
            p2 = _existing_audio_path(base_abs, fb)
            if p2:
                return [p2]
    return []


def resolve_speech_paths(clip_id: str, kelime: str | None = None) -> list[str]:
    """Önce ses_yollari sabitleri, yoksa manifest."""
    paths = _resolve_from_ses_yollari(clip_id, kelime)
    if paths:
        return paths
    return _resolve_speech_paths_manifest(clip_id, kelime)


def prefetch_speech_background(clip_id: str, kelime: str | None = None) -> None:
    """Dosya tabanlı modda yer tutucu; istenirse ileride ön yükleme eklenebilir."""
    del clip_id, kelime


def _probe_duration_ms(path: str) -> int:
    """MP3/OGG/WAV süresi: önce mutagen, sonra pygame.Sound, son çare üst sınır."""
    try:
        from mutagen import File as mutagen_file

        meta = mutagen_file(path)
        if meta is not None and meta.info is not None:
            ln = getattr(meta.info, "length", None)
            if ln is not None and float(ln) > 0:
                ms = int(float(ln) * 1000) + 500
                return max(800, min(ms, 600_000))
    except Exception:
        pass
    try:
        snd = pygame.mixer.Sound(path)
        ms = int(float(snd.get_length()) * 1000) + 400
        return max(600, min(ms, 600_000))
    except pygame.error:
        return 5_000


def speak(
    *,
    clip_id: str,
    kelime: str | None = None,
    should_stop=None,
    on_while_playing=None,
    on_stopped=None,
    on_segment_started=None,
) -> bool:
    global _speech_miss_last_fp
    paths = resolve_speech_paths(clip_id, kelime)
    if not paths:
        m = load_speech_manifest()
        _log_speech_miss(_resolved_speech_directory(m))
        if on_stopped:
            on_stopped(False)
        return True

    _speech_miss_last_fp = None

    interrupted = False
    clock = pygame.time.Clock()
    n_paths = len(paths)

    for seg_idx, path in enumerate(paths):
        path = os.path.normpath(os.path.abspath(path))
        if not os.path.isfile(path):
            print(f"[ses] yol dosya değil: {path}")
            continue

        with _audio_lock:
            _ensure_mixer_for_mp3_streaming()
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=8192)
            try:
                pygame.mixer.music.stop()
                pygame.mixer.music.unload()
            except (pygame.error, AttributeError):
                pass
            try:
                pygame.mixer.music.load(path)
                pygame.mixer.music.set_volume(1.0)
                pygame.mixer.music.play()
            except pygame.error as e:
                print(f"[ses] music.load/play başarısız ({os.path.basename(path)}): {e}")
                continue

        if on_segment_started:
            on_segment_started(seg_idx, path, n_paths)

        t_spin = pygame.time.get_ticks()
        while not pygame.mixer.music.get_busy() and pygame.time.get_ticks() - t_spin < 800:
            if on_while_playing:
                on_while_playing()
            if should_stop and should_stop():
                pygame.mixer.music.stop()
                interrupted = True
                break
            clock.tick(30)
        if interrupted:
            break

        t0 = pygame.time.get_ticks()
        dur_ms = _probe_duration_ms(path)
        ever_busy = pygame.mixer.music.get_busy()
        max_end = t0 + 600_000
        while True:
            if on_while_playing:
                on_while_playing()
            if should_stop and should_stop():
                pygame.mixer.music.stop()
                interrupted = True
                break
            now = pygame.time.get_ticks()
            busy = pygame.mixer.music.get_busy()
            if busy:
                ever_busy = True
            if ever_busy and not busy:
                break
            if not ever_busy and now - t0 > max(3000, dur_ms):
                break
            if now > max_end:
                pygame.mixer.music.stop()
                break
            clock.tick(30)

        try:
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()
        except (pygame.error, AttributeError):
            pass

        if interrupted:
            break

    if on_stopped:
        on_stopped(interrupted)
    return not interrupted


def _normalize_play_path(yol: str) -> str:
    if os.path.isabs(yol):
        return os.path.normpath(yol)
    return _rel_project_path(yol)


def sesi_cal(yol: str) -> bool:
    """Mp3 çalar; bitene kadar beklemez (üst üste kısa replikler için)."""
    path = _normalize_play_path(yol)
    if not os.path.isfile(path):
        print(f"[ses] sesi_cal: dosya yok: {path}")
        return False
    with _audio_lock:
        _ensure_mixer_for_mp3_streaming()
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=8192)
        try:
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()
        except (pygame.error, AttributeError):
            pass
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(1.0)
            pygame.mixer.music.play()
        except pygame.error as e:
            print(f"[ses] sesi_cal: {e}")
            return False
    return True


def sesi_cal_ve_bekle(yol: str) -> bool:
    """Mp3 çalar ve parça bitene kadar döner (pygame.time.Clock().tick(30))."""
    if not sesi_cal(yol):
        return False
    clock = pygame.time.Clock()
    while pygame.mixer.music.get_busy():
        clock.tick(30)
    return True
