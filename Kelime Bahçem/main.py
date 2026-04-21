import os

import kb_config
import game_logic
import pygame
from listen import listen_once
from speech import ensure_speech_manifest_file, prefetch_speech_background, speak

kb_config.export_default_config_file()
ensure_speech_manifest_file()
_CFG = kb_config.load_game_config()
_UI = _CFG["ui"]
INTRO_VOICE_MESSAGE = _CFG["intro_voice_message"]

# Sepet: ekranda çizim boyutu; koordinatlar merkez hizalı (button_find ile uyumlu).
SEPET_DISPLAY_SIZE = tuple(_UI["sepet_display_size"])
SEPET_POSITION_AS_CENTER = bool(_UI.get("sepet_position_as_center", True))
SEPET_POSITIONS = [tuple(p) for p in _UI["sepet_positions"]]

P_SESI_SEPET_INDEX = int(_UI["p_sesi_sepet_index"])
K_SESI_SEPET_INDEX = int(_UI["k_sesi_sepet_index"])
T_SESI_SEPET_INDEX = int(_UI["t_sesi_sepet_index"])

# Ses bahçeleri: 3 ağaç; koordinat = görselin alt kenarının ortası (midbottom).
P_BAHCE_AGAC_MIDBOTTOM = [tuple(p) for p in _UI["p_bahce_agac_midbottom"]]
K_BAHCE_AGAC_MIDBOTTOM = [tuple(p) for p in _UI["k_bahce_agac_midbottom"]]
T_BAHCE_AGAC_MIDBOTTOM = [tuple(p) for p in _UI["t_bahce_agac_midbottom"]]

TREE_GROW_DURATION_MS = max(1, int(_UI["tree_grow_duration_ms"]))

# Ağaç görselleri (yönetim paneli harita önizlemesi ile aynı boyut; konum = midbottom).
TREE_DISPLAY_SIZE_SMALL = (32, 34)
TREE_DISPLAY_SIZE_BIG = (55, 78)

TABELA_DISPLAY_SIZE = tuple(_UI["tabela_display_size"])
TABELA_P_SESI_MIDBOTTOM = tuple(_UI["tabela_p_sesi_midbottom"])
TABELA_K_SESI_MIDBOTTOM = tuple(_UI["tabela_k_sesi_midbottom"])
TABELA_T_SESI_MIDBOTTOM = tuple(_UI["tabela_t_sesi_midbottom"])

WORD_PICTURE_TOPLEFT = tuple(_UI["word_picture_topleft"])

# Kelime sırası (varsayılan 18 kelime): 6 P + 6 K + 6 T; 1. turda doğru cevaptan sonra geçiş sesleri.
BAHCE_TRANSITION_EVERY_N_WORDS = 6
# 2. tur: yanlış + sepete düşüşten sonra, aynı sepetteki sıradaki kelimenin çıkışından önce bekleme (ms).
ROUND2_SAME_SEPET_PAUSE_AFTER_WRONG_MS = 200

# Bildirim paneli (oyun sonu sepet özeti): sabit çizim boyutu + açılış/kapanış süreleri (ms).
NOTIFICATION_PANEL_SIZE = (704, 384)
NOTIFICATION_PANEL_OPEN_MS = 420
NOTIFICATION_PANEL_CLOSE_MS = 300
NOTIFICATION_PANEL_FONT_PX = 10
NOTIFICATION_PANEL_TITLE = "Söylenemeyen Kelimeler"
NOTIFICATION_TITLE_FONT_PX = 12
# 704×384 bildirim_paneli.png: krem kartın içi (görsele göre üst + yanlar biraz geniş).
NOTIFICATION_CONTENT_INSET_LEFT = 132
NOTIFICATION_CONTENT_INSET_RIGHT = 124
NOTIFICATION_CONTENT_INSET_TOP = 120
NOTIFICATION_CONTENT_INSET_BOTTOM = 48
NOTIFICATION_TITLE_BODY_GAP_DESIGN = 44
NOTIFICATION_BODY_LINE_GAP_MIN = 13
# Sarma genişliği (ölçülen metin genişliği ile glif taşması arasında pay bırakır).
NOTIFICATION_TEXT_WRAP_SAFETY = 28

_MAIN_DIR = os.path.dirname(os.path.abspath(__file__))


def _find_menu_ambience_music_path():
    """Menü döngü sesi: ``Assets/ses_dosyalari/kuş_sesi.mp3`` (ASCII yedek adı ile)."""
    for name in ("kuş_sesi.mp3", "kus_sesi.mp3"):
        for sub in ("Assets", "assets"):
            p = os.path.join(_MAIN_DIR, sub, "ses_dosyalari", name)
            if os.path.isfile(p):
                return p
    return None


def _stop_menu_ambience_music():
    try:
        pygame.mixer.music.stop()
        pygame.mixer.music.unload()
    except (pygame.error, AttributeError):
        pass


def _tree_image_candidates_from_config(which: str) -> list[str]:
    """game_config ui.tree_image_small / tree_image_big — proje köküne göre göreli yol."""
    key = "tree_image_small" if which == "small" else "tree_image_big"
    val = _UI.get(key)
    if val is None:
        return []
    if not isinstance(val, str):
        return []
    rel = val.strip()
    if not rel:
        return []
    return [
        os.path.normpath(os.path.join(_MAIN_DIR, rel.replace("/", os.sep))),
        rel.replace("/", os.sep),
    ]

BASKET_THROW_DURATION_MS = int(_UI["basket_throw_duration_ms"])
BASKET_THROW_END_SCALE = float(_UI["basket_throw_end_scale"])

BUTTON_PULSE_SCALE = float(_UI["button_pulse_scale"])
BUTTON_PULSE_DURATION_MS = int(_UI["button_pulse_duration_ms"])

# Yardımcı tavşan: ses çalarken ağız (pygame.mixer.music.get_busy ile senkron).
ASSISTANT_MOUTH_SWITCH_MS = 140


def _smoothstep01(t):
    t = max(0.0, min(1.0, float(t)))
    return t * t * (3.0 - 2.0 * t)


def _blit_tabela_midbottom(screen, surf, midbottom_xy):
    rect = surf.get_rect(midbottom=midbottom_xy)
    screen.blit(surf, rect.topleft)


def _draw_tree_grow_transition(screen, tree_small, tree_big, midbottom, t):
    t = max(0.0, min(1.0, float(t)))
    ease = _smoothstep01(t)
    sw, sh = tree_small.get_size()
    bw, bh = tree_big.get_size()
    s_scale = 1.0 + 0.2 * (1.0 - ease)
    b_scale = 0.55 + 0.45 * ease
    ss = pygame.transform.smoothscale(
        tree_small, (max(1, int(sw * s_scale)), max(1, int(sh * s_scale)))
    )
    bs = pygame.transform.smoothscale(
        tree_big, (max(1, int(bw * b_scale)), max(1, int(bh * b_scale)))
    )
    ss.set_alpha(int(255 * (1.0 - ease)))
    bs.set_alpha(int(255 * ease))
    screen.blit(ss, ss.get_rect(midbottom=midbottom).topleft)
    screen.blit(bs, bs.get_rect(midbottom=midbottom).topleft)


def _draw_tree_appear_transition(screen, tree_small, midbottom, t):
    """Küçük ağacın ilk belirmesi (0→1): büyüme geçişine benzer ölçek + opaklık."""
    t = max(0.0, min(1.0, float(t)))
    ease = _smoothstep01(t)
    sw, sh = tree_small.get_size()
    scale = 0.22 + 0.78 * ease
    surf = pygame.transform.smoothscale(
        tree_small, (max(1, int(sw * scale)), max(1, int(sh * scale)))
    )
    surf.set_alpha(max(1, min(255, int(255 * ease))))
    screen.blit(surf, surf.get_rect(midbottom=midbottom).topleft)


def _draw_bahce_agaclari_states(screen, tree_small, tree_big, midbottom_positions, states, garden_id, grow_anim):
    for i, mb in enumerate(midbottom_positions):
        if grow_anim and grow_anim["g"] == garden_id and grow_anim["slot"] == i:
            elapsed = pygame.time.get_ticks() - grow_anim["t0"]
            tr = min(1.0, elapsed / float(TREE_GROW_DURATION_MS))
            if grow_anim.get("kind") == "appear":
                _draw_tree_appear_transition(screen, tree_small, mb, tr)
            else:
                _draw_tree_grow_transition(screen, tree_small, tree_big, mb, tr)
        elif states[i] == 0:
            continue
        elif states[i] == 1:
            screen.blit(tree_small, tree_small.get_rect(midbottom=mb).topleft)
        else:
            screen.blit(tree_big, tree_big.get_rect(midbottom=mb).topleft)


def _garden_active_slot(states):
    """Bahçede sıradaki ağaç: soldan ilk tamamlanmamış (state < 2). Doğru cevap bu slota uygulanır (yanlışta sıra değişmez)."""
    for i in range(3):
        if states[i] < 2:
            return i
    return None


def blit_button_scaled(screen, image, rect, scale):
    if scale != 1.0:
        w, h = image.get_size()
        sw, sh = max(1, int(w * scale)), max(1, int(h * scale))
        scaled = pygame.transform.smoothscale(image, (sw, sh))
        draw_rect = scaled.get_rect(center=rect.center)
        screen.blit(scaled, draw_rect.topleft)
    else:
        screen.blit(image, rect.topleft)


def load_word_picture_surface(word):
    path = game_logic.resolve_word_image_path(word)
    if path is None:
        return None
    try:
        return pygame.image.load(path).convert_alpha()
    except (pygame.error, OSError):
        return None


def split_turkish_syllables(text):
    vowels = "aeiouöüıAEIOUÖÜIİ"
    cleaned_words = []
    current_word = ""

    for char in text:
        if char.isalpha():
            current_word += char
        elif current_word:
            cleaned_words.append(current_word)
            current_word = ""
    if current_word:
        cleaned_words.append(current_word)

    syllables = []
    for word in cleaned_words:
        word_syllables = []
        start = 0
        i = 0

        while i < len(word):
            if word[i] in vowels:
                consonant_start = i + 1
                j = consonant_start
                while j < len(word) and word[j] not in vowels:
                    j += 1

                if j >= len(word):
                    word_syllables.append(word[start:])
                    start = len(word)
                    break

                consonant_count = j - consonant_start
                cut = consonant_start if consonant_count <= 1 else consonant_start + 1
                word_syllables.append(word[start:cut])
                start = cut
                i = cut
                continue
            i += 1

        if start < len(word):
            word_syllables.append(word[start:])

        syllables.extend([part for part in word_syllables if part])

    return syllables


def find_image_path(candidates, missing_message):
    image_path = next((path for path in candidates if os.path.exists(path)), None)
    if image_path is None:
        raise FileNotFoundError(missing_message)
    return image_path


def _resolve_ui_font_path():
    """Assets/fonts altındaki ilk .ttf / .otf (Press Start 2P vb.)."""
    for root_name in ("Assets", "assets"):
        fonts_root = os.path.join(_MAIN_DIR, root_name, "fonts")
        if not os.path.isdir(fonts_root):
            continue
        found = []
        for dirpath, _, filenames in os.walk(fonts_root):
            for fn in filenames:
                low = fn.lower()
                if low.endswith((".ttf", ".otf")):
                    found.append(os.path.join(dirpath, fn))
        if found:
            return sorted(found)[0]
    return None


def _sepet_collision_rects(sepet_image):
    rects = []
    for sepet_xy in SEPET_POSITIONS:
        if SEPET_POSITION_AS_CENTER:
            rects.append(sepet_image.get_rect(center=sepet_xy))
        else:
            rects.append(sepet_image.get_rect(topleft=sepet_xy))
    return rects


def _partition_missed_words_by_sepet(remaining_wrong_words):
    """İkinci tur sonunda hâlâ yanlış kalan kelimeleri sepet (bahçe) indeksine göre grupla."""
    out = {P_SESI_SEPET_INDEX: [], K_SESI_SEPET_INDEX: [], T_SESI_SEPET_INDEX: []}
    for w in remaining_wrong_words:
        if w in game_logic.P_SESI_LEFT_BASKET_WORDS:
            out[P_SESI_SEPET_INDEX].append(w)
        elif w in game_logic.K_SESI_RIGHT_BASKET_WORDS:
            out[K_SESI_SEPET_INDEX].append(w)
        elif w in game_logic.T_SESI_BOTTOM_BASKET_WORDS:
            out[T_SESI_SEPET_INDEX].append(w)
    return out


def _sepet_index_for_word(word):
    """Kelimenin yanlışta düştüğü sepet indeksi (P/K/T); grupta değilse None."""
    if word in game_logic.P_SESI_LEFT_BASKET_WORDS:
        return P_SESI_SEPET_INDEX
    if word in game_logic.K_SESI_RIGHT_BASKET_WORDS:
        return K_SESI_SEPET_INDEX
    if word in game_logic.T_SESI_BOTTOM_BASKET_WORDS:
        return T_SESI_SEPET_INDEX
    return None


def _text_pixel_width(font, text):
    return font.render(text, True, (0, 0, 0)).get_width()


def _wrap_paragraph_to_width(text, font, max_width):
    words = text.split()
    if not words:
        return []
    lines = [words[0]]
    for w in words[1:]:
        test = lines[-1] + " " + w
        if _text_pixel_width(font, test) <= max_width:
            lines[-1] = test
        else:
            lines.append(w)
    return lines


def _make_panel_text_font(font_path, pixel_size):
    if font_path and os.path.isfile(font_path):
        return pygame.font.Font(font_path, pixel_size)
    return pygame.font.Font(None, max(8, min(32, int(pixel_size))))


def _fit_wrapped_lines(body, font_path, max_width, max_height, start_size=22):
    for size in range(start_size, 7, -1):
        font = _make_panel_text_font(font_path, size)
        lines = _wrap_paragraph_to_width(body, font, max_width)
        lh = font.get_linesize()
        if len(lines) * lh <= max_height:
            return font, lines
    font = _make_panel_text_font(font_path, 8)
    return font, _wrap_paragraph_to_width(body, font, max_width)


def _wrap_single_line_to_width_pygame(font, line, max_width):
    """Tek satırı piksel genişliğine göre böl (uzun madde satırları için)."""
    if _text_pixel_width(font, line) <= max_width:
        return [line]
    out = []
    cur = ""
    for ch in line:
        test = cur + ch
        if _text_pixel_width(font, test) <= max_width:
            cur = test
        else:
            if cur:
                out.append(cur)
            cur = ch
    if cur:
        out.append(cur)
    return out


def _wrap_title_lines_pygame(font, title, max_width):
    """Başlık: önce kelime sınırı, gerekirse tek kelimeyi karaktere böler (taşma olmaz)."""
    parts = _wrap_paragraph_to_width(title.strip(), font, max_width)
    out = []
    for p in parts:
        out.extend(_wrap_single_line_to_width_pygame(font, p, max_width))
    return out


def _wrap_body_block_lines_pygame(font, block, max_width):
    """Gövde: kelime sınırı + gerekirse karaktere böl (uzun cümle ve '- kelime' satırları)."""
    mw = max(16, int(max_width))
    parts = _wrap_paragraph_to_width(block, font, mw)
    out = []
    for p in parts:
        out.extend(_wrap_single_line_to_width_pygame(font, p, mw))
    return out


def _notification_panel_lines(body_text, font_path, max_width):
    """Bildirim metni: satır başına blok; blok içi kelime sarması, taşan tek kelime karaktere bölünür."""
    font = _make_panel_text_font(font_path, NOTIFICATION_PANEL_FONT_PX)
    mw = max(16, int(max_width))
    lines_out = []
    for block in body_text.strip().split("\n"):
        b = block.strip()
        if not b:
            continue
        lines_out.extend(_wrap_body_block_lines_pygame(font, b, mw))
    return font, lines_out


def _blit_notification_panel_overlay_animated(
    screen, panel_base, body_text, font_path, ease01, text_color=(35, 35, 42)
):
    """Yazıları ölçekli panel yüzeyine çizer (ekran koordinat hatası olmaz); çerçeve içi inset ile beyaz alanda."""
    if ease01 <= 0.001:
        return
    t = _smoothstep01(ease01)
    pw, ph = NOTIFICATION_PANEL_SIZE
    scale = 0.12 + 0.88 * t
    w = max(2, int(pw * scale))
    h = max(2, int(ph * scale))
    scaled_panel = pygame.transform.smoothscale(panel_base, (w, h)).convert_alpha()
    scr = screen.get_rect()
    drop_px = int((1.0 - t) * 52)
    pr_full = scaled_panel.get_rect(center=(scr.centerx, scr.centery + drop_px))

    sx = w / float(pw)
    sy = h / float(ph)
    ix_left = max(4, int(round(NOTIFICATION_CONTENT_INSET_LEFT * sx)))
    ix_right = max(4, int(round(NOTIFICATION_CONTENT_INSET_RIGHT * sx)))
    iy = max(8, int(round(NOTIFICATION_CONTENT_INSET_TOP * sy)))
    ib = max(6, int(round(NOTIFICATION_CONTENT_INSET_BOTTOM * sy)))
    inner = pygame.Rect(ix_left, iy, max(4, w - ix_left - ix_right), max(4, h - iy - ib))

    ta = max(1, min(255, int(255 * t)))
    if t >= 0.14 and inner.width >= 8 and inner.height >= 8:
        wrap_w = max(32, inner.width - NOTIFICATION_TEXT_WRAP_SAFETY)
        old_clip = scaled_panel.get_clip()
        scaled_panel.set_clip(inner)
        try:
            title_font = _make_panel_text_font(font_path, NOTIFICATION_TITLE_FONT_PX)
            title_lines = _wrap_title_lines_pygame(title_font, NOTIFICATION_PANEL_TITLE, wrap_w)
            title_max_w = max(
                (_text_pixel_width(title_font, tl) for tl in title_lines),
                default=0,
            )
            body_x = inner.left + (inner.width - title_max_w) // 2 if title_max_w else inner.left
            body_wrap_w = max(32, inner.right - body_x - NOTIFICATION_TEXT_WRAP_SAFETY)
            title_lh = max(1, title_font.get_linesize())
            y = float(inner.top)
            for tline in title_lines:
                if y + title_lh > inner.bottom:
                    break
                tsurf = title_font.render(tline, True, text_color).convert_alpha()
                tsurf.set_alpha(ta)
                tx = inner.left + (inner.width - tsurf.get_width()) // 2
                scaled_panel.blit(tsurf, (tx, int(y)))
                y += title_lh
            gap = max(8, int(round(NOTIFICATION_TITLE_BODY_GAP_DESIGN * sy)))
            y += gap
            font, lines = _notification_panel_lines(body_text, font_path, body_wrap_w)
            line_step = max(font.get_linesize(), int(round(NOTIFICATION_BODY_LINE_GAP_MIN * sy)))
            max_lines = max(1, max(0, int(inner.bottom - y)) // max(1, line_step))
            lines = lines[:max_lines]
            for line in lines:
                if y + line_step > inner.bottom:
                    break
                surf = font.render(line, True, text_color).convert_alpha()
                surf.set_alpha(ta)
                scaled_panel.blit(surf, (body_x, int(y)))
                y += line_step
        finally:
            scaled_panel.set_clip(old_clip)

    scaled_panel.set_alpha(max(1, min(255, int(255 * t))))
    screen.blit(scaled_panel, pr_full.topleft)


def show_menu_screen():
    prefetch_speech_background("intro")
    image_candidates = [
        os.path.join("assets", "kelime_bahçem_menu.png"),
        os.path.join("Assets", "kelime_bahçem_menu.png"),
        os.path.join("assets", "Kelime_Bahçem_menu.png"),
        os.path.join("Assets", "Kelime_Bahçem_menu.png"),
        "kelime_bahçem_menu.png",
        "Kelime_Bahçem_menu.png",
    ]
    image_path = find_image_path(
        image_candidates,
        "Kelime_Bahçem_menu.png bulunamadi. Dosyayi assets/ veya Assets/ klasorune ekleyin.",
    )
    exit_candidates = [
        os.path.join("assets", "Cıkıs.png"),
        os.path.join("Assets", "Cıkıs.png"),
        os.path.join("assets", "cıkıs.png"),
        os.path.join("Assets", "cıkıs.png"),
        os.path.join("assets", "Cikis.png"),
        os.path.join("Assets", "Cikis.png"),
        "Cıkıs.png",
        "cıkıs.png",
        "Cikis.png",
    ]
    exit_path = find_image_path(
        exit_candidates, "Cıkıs.png bulunamadi. Dosyayi assets/ veya Assets/ klasorune ekleyin."
    )
    start_candidates = [
        os.path.join("assets", "Baslat.png"),
        os.path.join("Assets", "Baslat.png"),
        os.path.join("assets", "Başlat.png"),
        os.path.join("Assets", "Başlat.png"),
        "Baslat.png",
        "Başlat.png",
    ]
    start_path = find_image_path(
        start_candidates,
        "Baslat.png bulunamadi. Dosyayi assets/ veya Assets/ klasorune ekleyin.",
    )
    background_candidates = [
        os.path.join("assets", "background_1280x720.png"),
        os.path.join("Assets", "background_1280x720.png"),
        "background_1280x720.png",
    ]
    background_path = find_image_path(
        background_candidates,
        "background_1280x720.png bulunamadi. Dosyayi assets/ veya Assets/ klasorune ekleyin.",
    )
    back_candidates = [
        os.path.join("assets", "geri_butonu.png"),
        os.path.join("Assets", "geri_butonu.png"),
        os.path.join("assets", "Geri_butonu.png"),
        os.path.join("Assets", "Geri_butonu.png"),
        "geri_butonu.png",
        "Geri_butonu.png",
    ]
    back_path = find_image_path(
        back_candidates,
        "geri_butonu.png bulunamadi. Dosyayi assets/ veya Assets/ klasorune ekleyin.",
    )
    assistant_idle_candidates = [
        os.path.join("assets", "yardımcı_asistan1.png"),
        os.path.join("Assets", "yardımcı_asistan1.png"),
        os.path.join("assets", "yardimci_asistan1.png"),
        os.path.join("Assets", "yardimci_asistan1.png"),
        "yardımcı_asistan1.png",
        "yardimci_asistan1.png",
    ]
    assistant_talking_candidates = [
        os.path.join("assets", "yardımcı_asistan2.png"),
        os.path.join("Assets", "yardımcı_asistan2.png"),
        os.path.join("assets", "yardimci_asistan2.png"),
        os.path.join("Assets", "yardimci_asistan2.png"),
        "yardımcı_asistan2.png",
        "yardimci_asistan2.png",
    ]
    assistant_idle_path = find_image_path(
        assistant_idle_candidates,
        "yardımcı_asistan1.png bulunamadi. Dosyayi assets/ veya Assets/ klasorune ekleyin.",
    )
    assistant_talking_path = find_image_path(
        assistant_talking_candidates,
        "yardımcı_asistan2.png bulunamadi. Dosyayi assets/ veya Assets/ klasorune ekleyin.",
    )
    microphone_candidates = [
        os.path.join("assets", "mikrofon.png"),
        os.path.join("Assets", "mikrofon.png"),
        os.path.join("assets", "Mikrofon.png"),
        os.path.join("Assets", "Mikrofon.png"),
        "mikrofon.png",
        "Mikrofon.png",
    ]
    microphone_path = find_image_path(
        microphone_candidates,
        "mikrofon.png bulunamadi. Dosyayi assets/ veya Assets/ klasorune ekleyin.",
    )
    sepet_candidates = [
        os.path.join("assets", "sepet.png"),
        os.path.join("Assets", "sepet.png"),
        os.path.join("assets", "Sepet.png"),
        os.path.join("Assets", "Sepet.png"),
        "sepet.png",
        "Sepet.png",
    ]
    sepet_path = find_image_path(
        sepet_candidates,
        "sepet.png bulunamadi. Dosyayi assets/ veya Assets/ klasorune ekleyin.",
    )
    tree_small_candidates = _tree_image_candidates_from_config("small") + [
        os.path.join("assets", "küçük_ağaç.png"),
        os.path.join("Assets", "küçük_ağaç.png"),
        os.path.join("assets", "küçük_apaç.png"),
        os.path.join("Assets", "küçük_apaç.png"),
        os.path.join("assets", "kucuk_agac.png"),
        os.path.join("Assets", "kucuk_agac.png"),
        "küçük_ağaç.png",
        "küçük_apaç.png",
        "kucuk_agac.png",
    ]
    tree_small_path = find_image_path(
        tree_small_candidates,
        "küçük_ağaç.png bulunamadi. Dosyayi assets/ veya Assets/ klasorune ekleyin.",
    )
    tree_big_candidates = _tree_image_candidates_from_config("big") + [
        os.path.join("assets", "büyük_ağaç.png"),
        os.path.join("Assets", "büyük_ağaç.png"),
        os.path.join("assets", "buyuk_agac.png"),
        os.path.join("Assets", "buyuk_agac.png"),
        "büyük_ağaç.png",
        "buyuk_agac.png",
    ]
    tree_big_path = find_image_path(
        tree_big_candidates,
        "büyük_ağaç.png bulunamadi. Dosyayi assets/ veya Assets/ klasorune ekleyin.",
    )
    tabela_p_candidates = [
        os.path.join("assets", "p sesi tabela.png"),
        os.path.join("Assets", "p sesi tabela.png"),
        os.path.join("assets", "p_sesi_tabela.png"),
        os.path.join("Assets", "p_sesi_tabela.png"),
        "p sesi tabela.png",
        "p_sesi_tabela.png",
    ]
    tabela_p_path = find_image_path(
        tabela_p_candidates,
        "p sesi tabela.png bulunamadi. Dosyayi assets/ veya Assets/ klasorune ekleyin.",
    )
    tabela_k_candidates = [
        os.path.join("assets", "k sesi tabela.png"),
        os.path.join("Assets", "k sesi tabela.png"),
        os.path.join("assets", "k_sesi_tabela.png"),
        os.path.join("Assets", "k_sesi_tabela.png"),
        "k sesi tabela.png",
        "k_sesi_tabela.png",
    ]
    tabela_k_path = find_image_path(
        tabela_k_candidates,
        "k sesi tabela.png bulunamadi. Dosyayi assets/ veya Assets/ klasorune ekleyin.",
    )
    tabela_t_candidates = [
        os.path.join("assets", "t sesi tabela.png"),
        os.path.join("Assets", "t sesi tabela.png"),
        os.path.join("assets", "t_sesi_tabela.png"),
        os.path.join("Assets", "t_sesi_tabela.png"),
        "t sesi tabela.png",
        "t_sesi_tabela.png",
    ]
    tabela_t_path = find_image_path(
        tabela_t_candidates,
        "t sesi tabela.png bulunamadi. Dosyayi assets/ veya Assets/ klasorune ekleyin.",
    )

    pygame.init()
    menu_image = pygame.image.load(image_path)
    exit_image = pygame.image.load(exit_path)
    start_image = pygame.image.load(start_path)
    game_background_image = pygame.image.load(background_path)
    back_image = pygame.image.load(back_path)
    assistant_idle_image = pygame.image.load(assistant_idle_path)
    assistant_talking_image = pygame.image.load(assistant_talking_path)
    microphone_image = pygame.image.load(microphone_path)
    sepet_image = pygame.image.load(sepet_path)
    sepet_image = pygame.transform.smoothscale(sepet_image, SEPET_DISPLAY_SIZE)
    width, height = menu_image.get_size()
    screen = pygame.display.set_mode((width, height))
    pygame.display.set_caption("Kelime Bahcem")
    tree_small_image = pygame.transform.smoothscale(
        pygame.image.load(tree_small_path).convert_alpha(), TREE_DISPLAY_SIZE_SMALL
    )
    tree_big_image = pygame.transform.smoothscale(
        pygame.image.load(tree_big_path).convert_alpha(), TREE_DISPLAY_SIZE_BIG
    )
    tabela_p_image = pygame.transform.smoothscale(
        pygame.image.load(tabela_p_path).convert_alpha(), TABELA_DISPLAY_SIZE
    )
    tabela_k_image = pygame.transform.smoothscale(
        pygame.image.load(tabela_k_path).convert_alpha(), TABELA_DISPLAY_SIZE
    )
    tabela_t_image = pygame.transform.smoothscale(
        pygame.image.load(tabela_t_path).convert_alpha(), TABELA_DISPLAY_SIZE
    )
    start_button_x = 350
    start_button_y = 400
    start_button_rect = start_image.get_rect(topleft=(start_button_x, start_button_y))
    exit_button_x = 700
    exit_button_y = 400
    exit_button_rect = exit_image.get_rect(topleft=(exit_button_x, exit_button_y))
    back_button_rect = back_image.get_rect(topleft=(1196, 20))
    assistant_rect = assistant_idle_image.get_rect(topleft=(20, 450))
    microphone_rect = microphone_image.get_rect(topleft=(1196, 636))

    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=8192)
    except pygame.error:
        pass
    _ambience_path = _find_menu_ambience_music_path()
    if _ambience_path:
        try:
            pygame.mixer.music.load(_ambience_path)
            pygame.mixer.music.set_volume(0.5)
            pygame.mixer.music.play(-1)
        except pygame.error as e:
            print(f"[ses] Menü arka plan sesi çalınamadı: {e}")

    start_pulse_until_ms = 0
    exit_pulse_until_ms = 0
    pending_menu_start = False
    menu_clock = pygame.time.Clock()

    def menu_button_scale(until_ms):
        return BUTTON_PULSE_SCALE if pygame.time.get_ticks() < until_ms else 1.0

    waiting = True
    while waiting:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                _stop_menu_ambience_music()
                pygame.quit()
                raise SystemExit
            if event.type == pygame.MOUSEBUTTONDOWN:
                if start_button_rect.collidepoint(event.pos):
                    start_pulse_until_ms = pygame.time.get_ticks() + BUTTON_PULSE_DURATION_MS
                    pending_menu_start = True
                    break
                if exit_button_rect.collidepoint(event.pos):
                    exit_pulse_until_ms = pygame.time.get_ticks() + BUTTON_PULSE_DURATION_MS
                    screen.blit(menu_image, (0, 0))
                    blit_button_scaled(
                        screen, start_image, start_button_rect, menu_button_scale(start_pulse_until_ms)
                    )
                    blit_button_scaled(
                        screen, exit_image, exit_button_rect, menu_button_scale(exit_pulse_until_ms)
                    )
                    pygame.display.flip()
                    _stop_menu_ambience_music()
                    pygame.quit()
                    raise SystemExit

        if pending_menu_start and pygame.time.get_ticks() >= start_pulse_until_ms:
            waiting = False

        if not waiting:
            break

        screen.blit(menu_image, (0, 0))
        blit_button_scaled(screen, start_image, start_button_rect, menu_button_scale(start_pulse_until_ms))
        blit_button_scaled(screen, exit_image, exit_button_rect, menu_button_scale(exit_pulse_until_ms))
        pygame.display.flip()
        menu_clock.tick(60)

    _stop_menu_ambience_music()

    return (
        screen,
        game_background_image,
        back_image,
        back_button_rect,
        assistant_idle_image,
        assistant_talking_image,
        assistant_rect,
        microphone_image,
        microphone_rect,
        sepet_image,
        tree_small_image,
        tree_big_image,
        tabela_p_image,
        tabela_k_image,
        tabela_t_image,
    )


def draw_game_screen(
    screen,
    game_background_image,
    back_image,
    back_button_rect,
    assistant_idle_image,
    assistant_talking_image,
    assistant_rect,
    microphone_image,
    microphone_rect,
    sepet_image,
    word_picture_surface,
    assistant_is_talking,
    back_button_scale=1.0,
    microphone_scale=1.0,
    tree_small_image=None,
    tree_big_image=None,
    garden_p=None,
    garden_k=None,
    garden_t=None,
    tabela_p_image=None,
    tabela_k_image=None,
    tabela_t_image=None,
    flying_word=None,
    tree_grow_animation=None,
    pre_flip_extra=None,
):
    screen.blit(game_background_image, (0, 0))
    # Tabelalar önce: aksi halde K/T tabelaları sağdaki üçüncü ağaçların üstünü kapatıyordu.
    if tabela_p_image is not None:
        _blit_tabela_midbottom(screen, tabela_p_image, TABELA_P_SESI_MIDBOTTOM)
    if tabela_k_image is not None:
        _blit_tabela_midbottom(screen, tabela_k_image, TABELA_K_SESI_MIDBOTTOM)
    if tabela_t_image is not None:
        _blit_tabela_midbottom(screen, tabela_t_image, TABELA_T_SESI_MIDBOTTOM)
    if (
        tree_small_image is not None
        and tree_big_image is not None
        and garden_p is not None
        and garden_k is not None
        and garden_t is not None
    ):
        _draw_bahce_agaclari_states(
            screen, tree_small_image, tree_big_image, P_BAHCE_AGAC_MIDBOTTOM, garden_p, "p", tree_grow_animation
        )
        _draw_bahce_agaclari_states(
            screen, tree_small_image, tree_big_image, K_BAHCE_AGAC_MIDBOTTOM, garden_k, "k", tree_grow_animation
        )
        _draw_bahce_agaclari_states(
            screen, tree_small_image, tree_big_image, T_BAHCE_AGAC_MIDBOTTOM, garden_t, "t", tree_grow_animation
        )
    for sepet_xy in SEPET_POSITIONS:
        if SEPET_POSITION_AS_CENTER:
            sepet_draw_rect = sepet_image.get_rect(center=sepet_xy)
            screen.blit(sepet_image, sepet_draw_rect.topleft)
        else:
            screen.blit(sepet_image, sepet_xy)
    if word_picture_surface is not None:
        screen.blit(word_picture_surface, WORD_PICTURE_TOPLEFT)
    blit_button_scaled(screen, back_image, back_button_rect, back_button_scale)
    blit_button_scaled(screen, microphone_image, microphone_rect, microphone_scale)
    if assistant_is_talking:
        screen.blit(assistant_talking_image, assistant_rect.topleft)
    else:
        screen.blit(assistant_idle_image, assistant_rect.topleft)
    if flying_word is not None:
        fw_surf, fw_topleft = flying_word
        screen.blit(fw_surf, fw_topleft)
    if pre_flip_extra is not None:
        pre_flip_extra(screen)
    pygame.display.flip()


def handle_game_events(back_button_rect, microphone_rect=None):
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            raise SystemExit
        if event.type == pygame.MOUSEBUTTONDOWN:
            if back_button_rect.collidepoint(event.pos):
                return "back_to_menu"
            if microphone_rect is not None and microphone_rect.collidepoint(event.pos):
                return "microphone_click"
    return None


def handle_post_game_events(back_button_rect, sepet_rects):
    """Oyun bitti ekranı: sepet tıklaması veya geri (panel açıksa kapatma dışarıda)."""
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            raise SystemExit
        if event.type == pygame.MOUSEBUTTONDOWN:
            for i, rect in enumerate(sepet_rects):
                if rect.collidepoint(event.pos):
                    return ("sepet", i)
            if back_button_rect.collidepoint(event.pos):
                return ("back", None)
    return (None, None)


def run_game():
    while True:
        (
            screen,
            game_background_image,
            back_image,
            back_button_rect,
            assistant_idle_image,
            assistant_talking_image,
            assistant_rect,
            microphone_image,
            microphone_rect,
            sepet_image,
            tree_small_image,
            tree_big_image,
            tabela_p_image,
            tabela_k_image,
            tabela_t_image,
        ) = show_menu_screen()
        p_garden_trees = [0, 0, 0]
        k_garden_trees = [0, 0, 0]
        t_garden_trees = [0, 0, 0]

        tree_grow_animation = None

        assistant_is_talking = False
        mic_pulse_until_ms = 0
        back_pulse_until_ms = 0
        current_word_picture = None

        def get_microphone_scale():
            return BUTTON_PULSE_SCALE if pygame.time.get_ticks() < mic_pulse_until_ms else 1.0

        def get_back_button_scale():
            return BUTTON_PULSE_SCALE if pygame.time.get_ticks() < back_pulse_until_ms else 1.0

        _DRAW_DEFAULT = object()

        def game_draw(
            word_surf=_DRAW_DEFAULT,
            assistant_talk=_DRAW_DEFAULT,
            back_scale=_DRAW_DEFAULT,
            mic_scale=_DRAW_DEFAULT,
            flying_word=None,
            pre_flip_extra=None,
        ):
            ws = current_word_picture if word_surf is _DRAW_DEFAULT else word_surf
            at = assistant_is_talking if assistant_talk is _DRAW_DEFAULT else assistant_talk
            bs = get_back_button_scale() if back_scale is _DRAW_DEFAULT else back_scale
            ms = get_microphone_scale() if mic_scale is _DRAW_DEFAULT else mic_scale
            draw_game_screen(
                screen,
                game_background_image,
                back_image,
                back_button_rect,
                assistant_idle_image,
                assistant_talking_image,
                assistant_rect,
                microphone_image,
                microphone_rect,
                sepet_image,
                ws,
                at,
                bs,
                ms,
                tree_small_image,
                tree_big_image,
                p_garden_trees,
                k_garden_trees,
                t_garden_trees,
                tabela_p_image,
                tabela_k_image,
                tabela_t_image,
                flying_word,
                tree_grow_animation,
                pre_flip_extra=pre_flip_extra,
            )

        def run_tree_appear_for_slot(garden_states, slot, garden_key):
            """İlk küçük ağaç (durum 0→1) — animasyon bitene kadar slotta 0 kalır."""
            nonlocal tree_grow_animation, back_pulse_until_ms, should_return_to_menu
            tree_grow_animation = {
                "g": garden_key,
                "slot": slot,
                "t0": pygame.time.get_ticks(),
                "kind": "appear",
            }
            anim_clock = pygame.time.Clock()
            while True:
                if handle_game_events(back_button_rect, None) == "back_to_menu":
                    back_pulse_until_ms = pygame.time.get_ticks() + BUTTON_PULSE_DURATION_MS
                    tree_grow_animation = None
                    game_draw()
                    should_return_to_menu = True
                    return False
                now = pygame.time.get_ticks()
                t = (now - tree_grow_animation["t0"]) / float(TREE_GROW_DURATION_MS)
                if t >= 1.0:
                    tree_grow_animation = None
                    garden_states[slot] = 1
                    game_draw()
                    return True
                game_draw()
                anim_clock.tick(60)

        def run_tree_grow_for_slot(garden_states, slot, garden_key):
            nonlocal tree_grow_animation, back_pulse_until_ms, should_return_to_menu
            tree_grow_animation = {
                "g": garden_key,
                "slot": slot,
                "t0": pygame.time.get_ticks(),
                "kind": "grow",
            }
            anim_clock = pygame.time.Clock()
            while True:
                if handle_game_events(back_button_rect, None) == "back_to_menu":
                    back_pulse_until_ms = pygame.time.get_ticks() + BUTTON_PULSE_DURATION_MS
                    tree_grow_animation = None
                    game_draw()
                    should_return_to_menu = True
                    return False
                now = pygame.time.get_ticks()
                t = (now - tree_grow_animation["t0"]) / float(TREE_GROW_DURATION_MS)
                if t >= 1.0:
                    tree_grow_animation = None
                    garden_states[slot] = 2
                    game_draw()
                    return True
                game_draw()
                anim_clock.tick(60)

        game_draw()
        pending_words = list(game_logic.words)
        should_return_to_menu = False
        assistant_last_draw_state = None
        assistant_mouth_last_switch_ms = 0

        def show_assistant_idle():
            nonlocal assistant_is_talking, assistant_last_draw_state
            assistant_is_talking = False
            assistant_last_draw_state = assistant_is_talking
            game_draw()

        def speak_with_back_control(mouth_text, *, clip_id, kelime=None, keep_kelime_picture=False):
            nonlocal should_return_to_menu, assistant_is_talking, assistant_last_draw_state, assistant_mouth_last_switch_ms, current_word_picture
            _ = mouth_text  # clip metni; ağız animasyonu pygame.mixer.music ile senkron.
            if clip_id == "kelimemiz" and kelime is not None and not keep_kelime_picture:
                current_word_picture = None
            assistant_is_talking = False
            assistant_last_draw_state = None
            assistant_mouth_last_switch_ms = pygame.time.get_ticks()

            def should_stop():
                nonlocal back_pulse_until_ms
                if handle_game_events(back_button_rect, None) == "back_to_menu":
                    back_pulse_until_ms = pygame.time.get_ticks() + BUTTON_PULSE_DURATION_MS
                    return True
                return False

            def on_while_playing():
                nonlocal assistant_is_talking, assistant_last_draw_state, assistant_mouth_last_switch_ms
                if pygame.mixer.music.get_busy():
                    now_ms = pygame.time.get_ticks()
                    if now_ms - assistant_mouth_last_switch_ms > ASSISTANT_MOUTH_SWITCH_MS:
                        assistant_is_talking = not assistant_is_talking
                        assistant_mouth_last_switch_ms = now_ms
                else:
                    if assistant_is_talking:
                        assistant_is_talking = False
                if assistant_last_draw_state != assistant_is_talking:
                    assistant_last_draw_state = assistant_is_talking
                    game_draw()

            def on_stopped(_interrupted):
                show_assistant_idle()

            def _kelimemiz_segment_started(seg_idx, _path, n_paths):
                nonlocal current_word_picture
                if n_paths >= 2 and seg_idx == 0:
                    current_word_picture = None
                    game_draw()
                    return
                if n_paths >= 2 and seg_idx == 1:
                    current_word_picture = load_word_picture_surface(kelime)
                elif n_paths == 1:
                    current_word_picture = load_word_picture_surface(kelime)
                game_draw()

            speak_kw = dict(
                clip_id=clip_id,
                kelime=kelime,
                should_stop=should_stop,
                on_while_playing=on_while_playing,
                on_stopped=on_stopped,
            )
            if clip_id == "kelimemiz" and kelime is not None and not keep_kelime_picture:
                speak_kw["on_segment_started"] = _kelimemiz_segment_started

            completed = speak(**speak_kw)
            if not completed:
                should_return_to_menu = True
            return completed

        def wait_for_microphone_or_back():
            nonlocal mic_pulse_until_ms, back_pulse_until_ms
            clock = pygame.time.Clock()
            while True:
                game_draw()
                result = handle_game_events(back_button_rect, microphone_rect)
                if result == "back_to_menu":
                    back_pulse_until_ms = pygame.time.get_ticks() + BUTTON_PULSE_DURATION_MS
                    game_draw()
                    return "back"
                if result == "microphone_click":
                    mic_pulse_until_ms = pygame.time.get_ticks() + BUTTON_PULSE_DURATION_MS
                    game_draw()
                    return "mic"
                clock.tick(60)

        def wait_idle_ms(ms):
            nonlocal back_pulse_until_ms
            clock = pygame.time.Clock()
            t0 = pygame.time.get_ticks()
            while pygame.time.get_ticks() - t0 < int(ms):
                if handle_game_events(back_button_rect, None) == "back_to_menu":
                    back_pulse_until_ms = pygame.time.get_ticks() + BUTTON_PULSE_DURATION_MS
                    game_draw()
                    return False
                game_draw()
                clock.tick(60)
            return True

        def animate_wrong_word_into_basket(sepet_index):
            nonlocal back_pulse_until_ms
            surf = current_word_picture
            if surf is None:
                return True
            w0, h0 = surf.get_size()
            start_center = (
                WORD_PICTURE_TOPLEFT[0] + w0 // 2,
                WORD_PICTURE_TOPLEFT[1] + h0 // 2,
            )
            end_center = SEPET_POSITIONS[sepet_index]
            anim_clock = pygame.time.Clock()
            t0 = pygame.time.get_ticks()
            while True:
                if handle_game_events(back_button_rect, None) == "back_to_menu":
                    back_pulse_until_ms = pygame.time.get_ticks() + BUTTON_PULSE_DURATION_MS
                    game_draw(word_surf=None, flying_word=None)
                    return False
                now = pygame.time.get_ticks()
                t = (now - t0) / float(BASKET_THROW_DURATION_MS)
                if t >= 1.0:
                    t = 1.0
                e = _smoothstep01(t)
                cx = start_center[0] + (end_center[0] - start_center[0]) * e
                cy = start_center[1] + (end_center[1] - start_center[1]) * e
                scale = 1.0 + (BASKET_THROW_END_SCALE - 1.0) * e
                sw = max(1, int(w0 * scale))
                sh = max(1, int(h0 * scale))
                scaled = pygame.transform.smoothscale(surf, (sw, sh))
                pos = scaled.get_rect(center=(int(cx), int(cy))).topleft
                game_draw(word_surf=None, flying_word=(scaled, pos))
                if t >= 1.0:
                    return True
                anim_clock.tick(60)

        def animate_word_exiting_basket_to_picture(word):
            """2. turda soru öncesi: kelime görseli ilgili sepetten kelime alanına doğru çıkar (sepete atışın tersi)."""
            nonlocal back_pulse_until_ms
            surf = load_word_picture_surface(word)
            if surf is None:
                return True
            sepet_i = _sepet_index_for_word(word)
            if sepet_i is None:
                return True
            w0, h0 = surf.get_size()
            end_center = (
                WORD_PICTURE_TOPLEFT[0] + w0 // 2,
                WORD_PICTURE_TOPLEFT[1] + h0 // 2,
            )
            start_center = SEPET_POSITIONS[sepet_i]
            anim_clock = pygame.time.Clock()
            t0 = pygame.time.get_ticks()
            while True:
                if handle_game_events(back_button_rect, None) == "back_to_menu":
                    back_pulse_until_ms = pygame.time.get_ticks() + BUTTON_PULSE_DURATION_MS
                    game_draw(word_surf=None, flying_word=None)
                    return False
                now = pygame.time.get_ticks()
                t = (now - t0) / float(BASKET_THROW_DURATION_MS)
                if t >= 1.0:
                    t = 1.0
                e = _smoothstep01(t)
                cx = start_center[0] + (end_center[0] - start_center[0]) * e
                cy = start_center[1] + (end_center[1] - start_center[1]) * e
                scale = BASKET_THROW_END_SCALE + (1.0 - BASKET_THROW_END_SCALE) * e
                sw = max(1, int(w0 * scale))
                sh = max(1, int(h0 * scale))
                scaled = pygame.transform.smoothscale(surf, (sw, sh))
                pos = scaled.get_rect(center=(int(cx), int(cy))).topleft
                game_draw(word_surf=None, flying_word=(scaled, pos))
                if t >= 1.0:
                    break
                anim_clock.tick(60)
            game_draw(word_surf=None, flying_word=None)
            return True

        def run_post_game_basket_panel_loop(missed_by_sepet):
            """Oyun bitti sesinden sonra: otomatik menü yok; sepete tıklanınca bildirim_paneli + kalan kelimeler."""
            nonlocal back_pulse_until_ms
            panel_candidates = [
                os.path.join(_MAIN_DIR, "Assets", "bildirim_paneli.png"),
                os.path.join(_MAIN_DIR, "assets", "bildirim_paneli.png"),
                os.path.join("Assets", "bildirim_paneli.png"),
                os.path.join("assets", "bildirim_paneli.png"),
                "bildirim_paneli.png",
            ]
            panel_path = find_image_path(
                panel_candidates,
                "bildirim_paneli.png bulunamadı. Assets klasörüne ekleyin.",
            )
            panel_raw = pygame.image.load(panel_path).convert_alpha()
            panel_base = pygame.transform.smoothscale(panel_raw, NOTIFICATION_PANEL_SIZE).convert_alpha()
            font_path = _resolve_ui_font_path()
            sepet_rects = _sepet_collision_rects(sepet_image)
            panel_state = None

            def _body_for_sepet(idx):
                words_here = list(missed_by_sepet.get(idx, []))
                if words_here:
                    return "\n".join(f"- {w}" for w in words_here)
                return "Bu sepet boş. Yaşasın!"

            def overlay_before_flip(dest_screen):
                if panel_state is None or panel_state["ease"] <= 0.001:
                    return
                _blit_notification_panel_overlay_animated(
                    dest_screen,
                    panel_base,
                    panel_state["body"],
                    font_path,
                    panel_state["ease"],
                )

            clock = pygame.time.Clock()
            while True:
                dt = clock.tick(60)
                kind, data = handle_post_game_events(back_button_rect, sepet_rects)
                if kind == "back":
                    back_pulse_until_ms = pygame.time.get_ticks() + BUTTON_PULSE_DURATION_MS
                    if panel_state is not None:
                        if panel_state["phase"] == "closing":
                            panel_state = None
                        else:
                            panel_state["phase"] = "closing"
                    else:
                        game_draw()
                        return
                elif kind == "sepet":
                    idx = data
                    if panel_state is None:
                        panel_state = {
                            "sepet_i": idx,
                            "body": _body_for_sepet(idx),
                            "ease": 0.0,
                            "phase": "opening",
                        }
                    elif panel_state["phase"] == "closing":
                        pass
                    elif panel_state["sepet_i"] == idx:
                        panel_state["phase"] = "closing"
                    else:
                        panel_state["sepet_i"] = idx
                        panel_state["body"] = _body_for_sepet(idx)
                        panel_state["ease"] = 0.0
                        panel_state["phase"] = "opening"

                if panel_state is not None:
                    ph = panel_state["phase"]
                    if ph == "opening":
                        panel_state["ease"] = min(
                            1.0, panel_state["ease"] + float(dt) / float(NOTIFICATION_PANEL_OPEN_MS)
                        )
                        if panel_state["ease"] >= 1.0:
                            panel_state["ease"] = 1.0
                            panel_state["phase"] = "open"
                    elif ph == "closing":
                        panel_state["ease"] = max(
                            0.0, panel_state["ease"] - float(dt) / float(NOTIFICATION_PANEL_CLOSE_MS)
                        )
                        if panel_state["ease"] <= 0.0:
                            panel_state = None
                    elif ph == "open":
                        panel_state["ease"] = 1.0

                game_draw(pre_flip_extra=overlay_before_flip)

        if not speak_with_back_control(INTRO_VOICE_MESSAGE, clip_id="intro"):
            continue

        # En fazla iki tur: ilk tur + yanlışlar için bir tekrar turu.
        r2_prev_wrong_sepet = None
        for round_number in range(1, 3):
            wrong_words = []

            for current_word in pending_words:
                game_logic.current_index = game_logic.words.index(current_word)
                current_word_picture = None
                show_assistant_idle()
                game_draw()
                if handle_game_events(back_button_rect, None) == "back_to_menu":
                    back_pulse_until_ms = pygame.time.get_ticks() + BUTTON_PULSE_DURATION_MS
                    game_draw()
                    should_return_to_menu = True
                    break

                if round_number == 2 and r2_prev_wrong_sepet is not None:
                    prev_s = r2_prev_wrong_sepet
                    r2_prev_wrong_sepet = None
                    cur_s = _sepet_index_for_word(current_word)
                    if cur_s is not None and prev_s is not None and cur_s == prev_s:
                        if not wait_idle_ms(ROUND2_SAME_SEPET_PAUSE_AFTER_WRONG_MS):
                            should_return_to_menu = True
                            break

                kelimemiz_keep_picture = False
                if round_number == 2:
                    if not animate_word_exiting_basket_to_picture(current_word):
                        should_return_to_menu = True
                        break
                    _pic = load_word_picture_surface(current_word)
                    if _pic is not None:
                        current_word_picture = _pic
                        kelimemiz_keep_picture = True

                if not speak_with_back_control(
                    f"Kelimemiz: {current_word}",
                    clip_id="kelimemiz",
                    kelime=current_word,
                    keep_kelime_picture=kelimemiz_keep_picture,
                ):
                    break

                user_word = None
                while user_word is None:
                    show_assistant_idle()
                    activation = wait_for_microphone_or_back()
                    if activation == "back":
                        should_return_to_menu = True
                        break

                    user_word = listen_once()
                    if user_word is None:
                        if not speak_with_back_control(
                            "Seni duyamadım. Lütfen kelimeyi tekrar söyler misin?", clip_id="seni_duyamadim"
                        ):
                            break
                        if not speak_with_back_control(
                            f"Kelimemiz: {current_word}",
                            clip_id="kelimemiz",
                            kelime=current_word,
                            keep_kelime_picture=(round_number == 2 and current_word_picture is not None),
                        ):
                            break

                if should_return_to_menu:
                    break

                print(f"Algilanan kelime: {user_word}")

                if game_logic.check_word(user_word):
                    # Yanlış cevapta ağaç değişmez. Doğru cevapta kelimenin bahçesinde sıradaki (aktif) ağaç büyür;
                    # kelimenin “çift” sırası ile eşleştirme yapılmaz (bir önceki yanlıştan sonra da aynı sıra devam eder).
                    if current_word in game_logic.P_SESI_LEFT_BASKET_WORDS:
                        active = _garden_active_slot(p_garden_trees)
                        if active is not None:
                            st = p_garden_trees[active]
                            if st == 0:
                                if not run_tree_appear_for_slot(p_garden_trees, active, "p"):
                                    break
                            elif st == 1:
                                if not run_tree_grow_for_slot(p_garden_trees, active, "p"):
                                    break
                    elif current_word in game_logic.K_SESI_RIGHT_BASKET_WORDS:
                        active = _garden_active_slot(k_garden_trees)
                        if active is not None:
                            st = k_garden_trees[active]
                            if st == 0:
                                if not run_tree_appear_for_slot(k_garden_trees, active, "k"):
                                    break
                            elif st == 1:
                                if not run_tree_grow_for_slot(k_garden_trees, active, "k"):
                                    break
                    elif current_word in game_logic.T_SESI_BOTTOM_BASKET_WORDS:
                        active = _garden_active_slot(t_garden_trees)
                        if active is not None:
                            st = t_garden_trees[active]
                            if st == 0:
                                if not run_tree_appear_for_slot(t_garden_trees, active, "t"):
                                    break
                            elif st == 1:
                                if not run_tree_grow_for_slot(t_garden_trees, active, "t"):
                                    break
                    if not speak_with_back_control(
                        "Çok güzel söyledin! Harikasın! Ağacımız büyüyor.", clip_id="dogru_cevap"
                    ):
                        break
                    if round_number == 1:
                        wi = game_logic.words.index(current_word)
                        n_words = len(game_logic.words)
                        step = BAHCE_TRANSITION_EVERY_N_WORDS
                        if n_words >= step and wi == step - 1:
                            if not speak_with_back_control("", clip_id="p_k"):
                                break
                        elif n_words >= 2 * step and wi == 2 * step - 1:
                            if not speak_with_back_control("", clip_id="k_t"):
                                break
                else:
                    yanlis_clip = "geri_gidiyor" if round_number == 2 else "yanlis_cevap"
                    if not speak_with_back_control(
                        "Pek doğru görünmedi. Kelime sepete gidiyor, sonra tekrar deneyebilirsin.",
                        clip_id=yanlis_clip,
                    ):
                        break
                    thrown_into_basket = False
                    if current_word in game_logic.P_SESI_LEFT_BASKET_WORDS:
                        if not animate_wrong_word_into_basket(P_SESI_SEPET_INDEX):
                            should_return_to_menu = True
                            break
                        thrown_into_basket = True
                    elif current_word in game_logic.K_SESI_RIGHT_BASKET_WORDS:
                        if not animate_wrong_word_into_basket(K_SESI_SEPET_INDEX):
                            should_return_to_menu = True
                            break
                        thrown_into_basket = True
                    elif current_word in game_logic.T_SESI_BOTTOM_BASKET_WORDS:
                        if not animate_wrong_word_into_basket(T_SESI_SEPET_INDEX):
                            should_return_to_menu = True
                            break
                        thrown_into_basket = True
                    wrong_words.append(current_word)
                    if round_number == 2:
                        r2_prev_wrong_sepet = (
                            _sepet_index_for_word(current_word) if thrown_into_basket else None
                        )

            if should_return_to_menu:
                break

            if not wrong_words:
                current_word_picture = None
                show_assistant_idle()
                if not speak_with_back_control(
                    "Harikasın, tüm kelimeleri tamamladın. Gerçekten çok iyi çalıştın!",
                    clip_id="tum_kelimeler",
                ):
                    break
                break

            if round_number == 1:
                if not speak_with_back_control(
                    "Şimdi yanlış söylediğin kelimeleri sadece bir kez daha soracağım. Seninle birlikte tekrar deneyebiliriz.",
                    clip_id="ikinci_tur",
                ):
                    break
                pending_words = wrong_words
            else:
                current_word_picture = None
                show_assistant_idle()
                missed_round2 = list(wrong_words)
                if not speak_with_back_control(
                    "Oyun bitti. Benimle oynadığın için teşekkürler. İkinci turda kalan kelimeleri görmek için ilgili bahçenin sepetine tıklayabilirsin. Ana menüye dönmek için geri düğmesine bas.",
                    clip_id="oyun_bitti",
                ):
                    break
                run_post_game_basket_panel_loop(_partition_missed_words_by_sepet(missed_round2))

        # Oyun bitti özetinden veya geri ile menüye dönülür; başlat ile yeni oyun.


if __name__ == "__main__":
    run_game()
