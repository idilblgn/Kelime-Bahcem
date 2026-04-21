"""Kelime Bahçem oyun ayarları: data/game_config.json (UTF-8)."""
from __future__ import annotations

import json
import os
import copy

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(SCRIPT_DIR, "data", "game_config.json")

DEFAULT_GAME_CONFIG: dict = {
    "intro_voice_message": (
        "Merhaba! Kelime Bahçem oyununa hoşgeldin! Ben senin minik yardımcınım. Bugün birlikte çok eğlenceli bir oyun oynayacağız. "
        "Sana kelimeler söyleyeceğim, sen de cevap vermek için sağ alttaki mikrofon simgesine tıklayıp konuşacaksın. "
        "Eğer doğru cevabı verirsen, ağacımız büyüyecek ve bir sonraki kelimeye geçeceğiz. Eğer yanlış cevap verirsen hiç üzülme, "
        "çünkü kelimemizi sepete atıp ağacımızı büyütmek için tekrar kelimemizi söylemeyi deneyeceğiz. Haydi başlayalım!"
    ),
    "words": [
        "patates",
        "pasta",
        "lapa",
        "ıspanak",
        "dolap",
        "kitap",
        "kamyon",
        "kaplumbağa",
        "baykuş",
        "takvim",
        "balık",
        "salıncak",
        "tabaka",
        "timsah",
        "çatal",
        "kahvaltı",
        "ceket",
        "emanet",
    ],
    "word_image_location": {
        "patates": ["p sesi", "başta"],
        "pasta": ["p sesi", "başta"],
        "lapa": ["p sesi", "ortada"],
        "ıspanak": ["p sesi", "ortada"],
        "dolap": ["p sesi", "sonda"],
        "kitap": ["p sesi", "sonda"],
        "kamyon": ["k sesi", "başta"],
        "kaplumbağa": ["k sesi", "başta"],
        "baykuş": ["k sesi", "ortada"],
        "takvim": ["k sesi", "ortada"],
        "balık": ["k sesi", "sonda"],
        "salıncak": ["k sesi", "sonda"],
        "tabaka": ["t sesi", "başta"],
        "timsah": ["t sesi", "başta"],
        "çatal": ["t sesi", "ortada"],
        "kahvaltı": ["t sesi", "ortada"],
        "ceket": ["t sesi", "sonda"],
        "emanet": ["t sesi", "sonda"],
    },
    "special_matches": {
        "lapa": ["lafa"],
        "kaplumbağa": ["baba"],
        "baykuş": ["bay kuş"],
    },
    "ui": {
        "sepet_display_size": [100, 100],
        "sepet_position_as_center": True,
        "sepet_positions": [[399, 358], [779, 311], [445, 558]],
        "p_sesi_sepet_index": 0,
        "k_sesi_sepet_index": 1,
        "t_sesi_sepet_index": 2,
        "p_bahce_agac_midbottom": [[260, 565], [410, 565], [560, 565]],
        "k_bahce_agac_midbottom": [[880, 565], [1030, 565], [1180, 565]],
        "t_bahce_agac_midbottom": [[560, 770], [710, 770], [860, 770]],
        "tree_grow_duration_ms": 650,
        "tabela_display_size": [90, 110],
        "tabela_p_sesi_midbottom": [591, 312],
        "tabela_k_sesi_midbottom": [994, 393],
        "tabela_t_sesi_midbottom": [643, 661],
        "word_picture_topleft": [490, -15],
        "basket_throw_duration_ms": 800,
        "basket_throw_end_scale": 0.42,
        "button_pulse_scale": 1.12,
        "button_pulse_duration_ms": 220,
        # Özel ağaç PNG (null = varsayılan dosya adları; örn. "Assets/agac_kucuk.png")
        "tree_image_small": None,
        "tree_image_big": None,
    },
}


def _deep_merge(base: dict, override: dict) -> dict:
    out = copy.deepcopy(base)
    for k, v in override.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def load_game_config() -> dict:
    if not os.path.isfile(CONFIG_PATH):
        return copy.deepcopy(DEFAULT_GAME_CONFIG)
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            loaded = json.load(f)
        if not isinstance(loaded, dict):
            return copy.deepcopy(DEFAULT_GAME_CONFIG)
        return _deep_merge(DEFAULT_GAME_CONFIG, loaded)
    except (OSError, json.JSONDecodeError):
        return copy.deepcopy(DEFAULT_GAME_CONFIG)


def save_game_config(config: dict) -> None:
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def export_default_config_file() -> None:
    """İlk kurulum: varsayılan dosyayı yazar."""
    if os.path.isfile(CONFIG_PATH):
        return
    save_game_config(copy.deepcopy(DEFAULT_GAME_CONFIG))
