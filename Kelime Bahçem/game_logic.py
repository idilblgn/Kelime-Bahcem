import os

import kb_config

_cfg = kb_config.load_game_config()
words = list(_cfg["words"])
# Kelime görseli: Assets/<ses>/<konum>/<kelime>.png  (data/game_config.json)
WORD_IMAGE_LOCATION = {k: tuple(v) for k, v in _cfg["word_image_location"].items()}
SPECIAL_MATCHES = {k: set(v) for k, v in _cfg.get("special_matches", {}).items()}

# Soldaki (P sesi) sepete yanlışta atılacak kelime görselleri — "p sesi" klasöründeki tüm kelimeler.
P_SESI_LEFT_BASKET_WORDS = frozenset(
    word for word, (sound_dir, _) in WORD_IMAGE_LOCATION.items() if sound_dir == "p sesi"
)

# P sepetinin sağındaki (K sesi) sepete yanlışta atılacak kelimeler — "k sesi" klasöründeki tüm kelimeler.
K_SESI_RIGHT_BASKET_WORDS = frozenset(
    word for word, (sound_dir, _) in WORD_IMAGE_LOCATION.items() if sound_dir == "k sesi"
)

# En alttaki (T sesi) sepete yanlışta atılacak kelimeler — "t sesi" klasöründeki tüm kelimeler.
T_SESI_BOTTOM_BASKET_WORDS = frozenset(
    word for word, (sound_dir, _) in WORD_IMAGE_LOCATION.items() if sound_dir == "t sesi"
)


def ordered_words_for_sound(sound_dir):
    """Oyun `words` sırasına göre ilgili sepetteki kelimeler (P/K/T grubu filtresi)."""
    if sound_dir == "p sesi":
        group = P_SESI_LEFT_BASKET_WORDS
    elif sound_dir == "k sesi":
        group = K_SESI_RIGHT_BASKET_WORDS
    elif sound_dir == "t sesi":
        group = T_SESI_BOTTOM_BASKET_WORDS
    else:
        return []
    return [w for w in words if w in group]


_POSITION_FOLDER_ALIASES = {
    "başta": ("başta", "basta"),
    "ortada": ("ortada",),
    "sonda": ("sonda",),
}


def _word_image_basename_variants(word):
    w = word.strip()
    variants = []
    for v in (w, w.lower()):
        if v and v not in variants:
            variants.append(v)
    folded = (
        w.replace("ı", "i")
        .replace("İ", "i")
        .replace("ş", "s")
        .replace("ğ", "g")
        .replace("ü", "u")
        .replace("ö", "o")
        .replace("ç", "c")
    )
    if folded not in variants:
        variants.append(folded)
    return variants


def resolve_word_image_path(word):
    if not word or word not in WORD_IMAGE_LOCATION:
        return None
    sound_sub, pos_key = WORD_IMAGE_LOCATION[word]
    pos_folders = _POSITION_FOLDER_ALIASES.get(pos_key, (pos_key,))
    exts = (".png", ".jpg", ".jpeg", ".webp")
    for root in ("Assets", "assets"):
        for pos_folder in pos_folders:
            for base in _word_image_basename_variants(word):
                for ext in exts:
                    path = os.path.join(root, sound_sub, pos_folder, base + ext)
                    if os.path.isfile(path):
                        return path
    return None


current_index = 0

def get_current_word():
    return words[current_index]

def check_word(user_word):
    normalized_user_word = user_word.lower().strip()
    target_word = words[current_index]

    if normalized_user_word == target_word:
        return True

    return normalized_user_word in SPECIAL_MATCHES.get(target_word, set())

def next_word():
    global current_index
    if current_index < len(words) - 1:
        current_index += 1
        return True
    return False