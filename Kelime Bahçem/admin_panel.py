"""
Kelime Bahçem — yerel yönetim paneli (Tkinter).
Çalıştır: python admin_panel.py
Ayarlar: data/game_config.json — kaydettikten sonra oyunu yeniden başlatın.
Doğru cevap simülasyonu sekmesinde görselli önizleme pygame gerektirmez.
"""
from __future__ import annotations

import copy
import os
import re
import tkinter as tk
from tkinter import messagebox, ttk

# Oyun sonu bildirim paneli: boş sepet metni (main.py ile aynı).
EMPTY_SEPET_BILDIRIM_MSG = "Bu sepet boş. Yaşasın!"
NOTIFICATION_PANEL_DRAW_SIZE = (704, 384)
BILDIRIM_KELIME_FONT_PX = 10
BILDIRIM_BASLIK_METNI = "Söylenemeyen Kelimeler"
BILDIRIM_BASLIK_FONT_PX = 12
# 704×384 bildirim_paneli.png yazı alanı (main.py NOTIFICATION_CONTENT_INSET_* ile aynı)
BILDIRIM_CONTENT_INSET_LEFT = 132
BILDIRIM_CONTENT_INSET_RIGHT = 124
BILDIRIM_CONTENT_INSET_TOP = 120
BILDIRIM_CONTENT_INSET_BOTTOM = 48
BILDIRIM_TITLE_BODY_GAP = 44
BILDIRIM_BODY_LINE_STEP_MIN = 13
BILDIRIM_WRAP_SAFETY = 28

import kb_config

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Harita önizlemesi ve oyun (main.py) ile aynı ağaç çizim boyutu; konum = midbottom.
TREE_PREVIEW_SMALL_WH = (32, 34)
TREE_PREVIEW_BIG_WH = (55, 78)

try:
    from PIL import Image, ImageTk

    _HAS_PIL = True
except ImportError:
    Image = ImageTk = None  # type: ignore
    _HAS_PIL = False

# Harita editörü: (iç anahtar, listbox etiketi)
_MAP_KEY_LABELS: list[tuple[str, str]] = [
    ("p0", "P — Ağaç 1 (midbottom)"),
    ("p1", "P — Ağaç 2 (midbottom)"),
    ("p2", "P — Ağaç 3 (midbottom)"),
    ("k0", "K — Ağaç 1 (midbottom)"),
    ("k1", "K — Ağaç 2 (midbottom)"),
    ("k2", "K — Ağaç 3 (midbottom)"),
    ("t0", "T — Ağaç 1 (midbottom)"),
    ("t1", "T — Ağaç 2 (midbottom)"),
    ("t2", "T — Ağaç 3 (midbottom)"),
    ("s0", "Sepet 1 (merkez)"),
    ("s1", "Sepet 2 (merkez)"),
    ("s2", "Sepet 3 (merkez)"),
    ("tab_p", "Tabela P (midbottom)"),
    ("tab_k", "Tabela K (midbottom)"),
    ("tab_t", "Tabela T (midbottom)"),
    ("word_pic", "Kelime görseli (sol üst)"),
]
_MAP_LABEL_BY_KEY = {k: lab for k, lab in _MAP_KEY_LABELS}


def _pairs_from_text(text: str) -> list[list[int]]:
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    out = []
    for ln in lines:
        parts = re.split(r"[\s,;]+", ln)
        nums = [int(x) for x in parts if x]
        if len(nums) >= 2:
            out.append([nums[0], nums[1]])
    return out


def _pairs_to_text(pairs: list) -> str:
    return "\n".join(f"{p[0]} {p[1]}" for p in pairs)


def _parse_word_locations_csv(text: str) -> dict[str, list[str]]:
    loc = {}
    for ln in text.strip().splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        parts = [p.strip() for p in ln.split(",")]
        if len(parts) < 3:
            continue
        word, ses, konum = parts[0], parts[1], parts[2]
        if word:
            loc[word] = [ses, konum]
    return loc


def _word_locations_to_csv(wil: dict) -> str:
    lines = ["# kelime, ses klasörü, konum (başta | ortada | sonda)", ""]
    for w in sorted(wil.keys()):
        v = wil[w]
        lines.append(f"{w},{v[0]},{v[1]}")
    return "\n".join(lines)


def _parse_special_matches(text: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for ln in text.strip().splitlines():
        ln = ln.strip()
        if not ln or ln.startswith("#"):
            continue
        if ":" not in ln:
            continue
        key, rest = ln.split(":", 1)
        key = key.strip()
        aliases = [a.strip() for a in rest.split(",") if a.strip()]
        if key and aliases:
            out[key] = aliases
    return out


def _special_matches_to_text(sm: dict) -> str:
    lines = ["# satır: hedef_kelime:alias1,alias2", ""]
    for k in sorted(sm.keys()):
        lines.append(f"{k}:{','.join(sm[k])}")
    return "\n".join(lines)


def _sim_basket_sets_from_wil(wil: dict) -> tuple[frozenset, frozenset, frozenset]:
    p = frozenset(w for w, v in wil.items() if len(v) >= 1 and v[0] == "p sesi")
    k = frozenset(w for w, v in wil.items() if len(v) >= 1 and v[0] == "k sesi")
    t = frozenset(w for w, v in wil.items() if len(v) >= 1 and v[0] == "t sesi")
    return p, k, t


def _sim_garden_active_slot(states: list[int]) -> int | None:
    for i in range(3):
        if states[i] < 2:
            return i
    return None


def _sim_apply_one_correct(
    word: str,
    p_g: list[int],
    k_g: list[int],
    t_g: list[int],
    p_set: frozenset,
    k_set: frozenset,
    t_set: frozenset,
) -> list[str]:
    """main.py ile aynı: doğru cevapta kelimenin bahçesinde soldan sıradaki (aktif) ağaç büyür; yanlışta ağaç değişmez."""
    out: list[str] = []
    if word in p_set:
        active = _sim_garden_active_slot(p_g)
        if active is None:
            out.append("P: tüm ağaçlar tamam → değişiklik yok.")
        else:
            st = p_g[active]
            if st == 0:
                p_g[active] = 1
                out.append(f"P ağacı {active + 1}: küçük (ilk doğru, durum 0→1).")
            elif st == 1:
                p_g[active] = 2
                out.append(f"P ağacı {active + 1}: büyük (ikinci doğru / büyüme, 1→2).")
            else:
                out.append(f"P ağacı {active + 1}: zaten büyük; ek etki yok.")
    elif word in k_set:
        active = _sim_garden_active_slot(k_g)
        if active is None:
            out.append("K: tüm ağaçlar tamam → değişiklik yok.")
        else:
            st = k_g[active]
            if st == 0:
                k_g[active] = 1
                out.append(f"K ağacı {active + 1}: küçük (0→1).")
            elif st == 1:
                k_g[active] = 2
                out.append(f"K ağacı {active + 1}: büyük (1→2).")
            else:
                out.append(f"K ağacı {active + 1}: zaten büyük; ek etki yok.")
    elif word in t_set:
        active = _sim_garden_active_slot(t_g)
        if active is None:
            out.append("T: tüm ağaçlar tamam → değişiklik yok.")
        else:
            st = t_g[active]
            if st == 0:
                t_g[active] = 1
                out.append(f"T ağacı {active + 1}: küçük (0→1).")
            elif st == 1:
                t_g[active] = 2
                out.append(f"T ağacı {active + 1}: büyük (1→2).")
            else:
                out.append(f"T ağacı {active + 1}: zaten büyük; ek etki yok.")
    else:
        out.append("Kelime hiçbir P / K / T sepetinde değil (CSV ses klasörü).")
    return out


def _find_game_background_path() -> str | None:
    for p in (
        os.path.join(SCRIPT_DIR, "assets", "background_1280x720.png"),
        os.path.join(SCRIPT_DIR, "Assets", "background_1280x720.png"),
        os.path.join(SCRIPT_DIR, "background_1280x720.png"),
    ):
        if os.path.isfile(p):
            return p
    return None


def _find_sepet_image_path() -> str | None:
    for p in (
        os.path.join(SCRIPT_DIR, "Assets", "sepet.png"),
        os.path.join(SCRIPT_DIR, "assets", "sepet.png"),
        os.path.join(SCRIPT_DIR, "Assets", "Sepet.png"),
        os.path.join(SCRIPT_DIR, "assets", "Sepet.png"),
    ):
        if os.path.isfile(p):
            return p
    return None


def _find_bildirim_panel_path() -> str | None:
    for p in (
        os.path.join(SCRIPT_DIR, "Assets", "bildirim_paneli.png"),
        os.path.join(SCRIPT_DIR, "assets", "bildirim_paneli.png"),
    ):
        if os.path.isfile(p):
            return p
    return None


def _admin_find_ui_ttf() -> str | None:
    for root_name in ("Assets", "assets"):
        fonts_root = os.path.join(SCRIPT_DIR, root_name, "fonts")
        if not os.path.isdir(fonts_root):
            continue
        found: list[str] = []
        for dirpath, _, filenames in os.walk(fonts_root):
            for fn in filenames:
                if fn.lower().endswith((".ttf", ".otf")):
                    found.append(os.path.join(dirpath, fn))
        if found:
            return sorted(found)[0]
    return None


def _find_tabela_image_paths() -> tuple[str | None, str | None, str | None]:
    p_cands = [
        os.path.join(SCRIPT_DIR, "Assets", "p sesi tabela.png"),
        os.path.join(SCRIPT_DIR, "Assets", "p_sesi_tabela.png"),
    ]
    k_cands = [
        os.path.join(SCRIPT_DIR, "Assets", "k sesi tabela.png"),
        os.path.join(SCRIPT_DIR, "Assets", "k_sesi_tabela.png"),
    ]
    t_cands = [
        os.path.join(SCRIPT_DIR, "Assets", "t sesi tabela.png"),
        os.path.join(SCRIPT_DIR, "Assets", "t_sesi_tabela.png"),
    ]
    return (
        next((p for p in p_cands if os.path.isfile(p)), None),
        next((p for p in k_cands if os.path.isfile(p)), None),
        next((p for p in t_cands if os.path.isfile(p)), None),
    )


_WIL_POS_ALIASES: dict[str, tuple[str, ...]] = {
    "başta": ("başta", "basta"),
    "ortada": ("ortada",),
    "sonda": ("sonda",),
}


def _admin_resolve_word_image_path(word: str, wil: dict) -> str | None:
    """Formdaki kelime→klasör CSV ile görsel yolu (game_logic ile aynı klasör kuralları)."""
    if not word or word not in wil or len(wil[word]) < 2:
        return None
    sound_sub, pos_key = str(wil[word][0]).strip(), str(wil[word][1]).strip()
    pos_folders = _WIL_POS_ALIASES.get(pos_key, (pos_key,))
    exts = (".png", ".jpg", ".jpeg", ".webp")
    bases = [word, word.lower()]
    folded = (
        word.replace("ı", "i")
        .replace("İ", "i")
        .replace("ş", "s")
        .replace("ğ", "g")
        .replace("ü", "u")
        .replace("ö", "o")
        .replace("ç", "c")
    )
    if folded not in bases:
        bases.append(folded)
    for root in ("Assets", "assets"):
        for pos_folder in pos_folders:
            for base in bases:
                for ext in exts:
                    path = os.path.join(SCRIPT_DIR, root, sound_sub, pos_folder, base + ext)
                    if os.path.isfile(path):
                        return path
    return None


def _find_tree_image_paths() -> tuple[str | None, str | None]:
    """main.py ile aynı dosya adı önceliği; yoksa (None, None)."""
    small_cands = [
        os.path.join(SCRIPT_DIR, "assets", "küçük_ağaç.png"),
        os.path.join(SCRIPT_DIR, "Assets", "küçük_ağaç.png"),
        os.path.join(SCRIPT_DIR, "assets", "küçük_apaç.png"),
        os.path.join(SCRIPT_DIR, "Assets", "küçük_apaç.png"),
        os.path.join(SCRIPT_DIR, "assets", "kucuk_agac.png"),
        os.path.join(SCRIPT_DIR, "Assets", "kucuk_agac.png"),
        os.path.join(SCRIPT_DIR, "küçük_ağaç.png"),
        os.path.join(SCRIPT_DIR, "küçük_apaç.png"),
        os.path.join(SCRIPT_DIR, "kucuk_agac.png"),
    ]
    big_cands = [
        os.path.join(SCRIPT_DIR, "assets", "büyük_ağaç.png"),
        os.path.join(SCRIPT_DIR, "Assets", "büyük_ağaç.png"),
        os.path.join(SCRIPT_DIR, "assets", "buyuk_agac.png"),
        os.path.join(SCRIPT_DIR, "Assets", "buyuk_agac.png"),
        os.path.join(SCRIPT_DIR, "büyük_ağaç.png"),
        os.path.join(SCRIPT_DIR, "buyuk_agac.png"),
    ]
    small = next((p for p in small_cands if os.path.isfile(p)), None)
    big = next((p for p in big_cands if os.path.isfile(p)), None)
    return small, big


def _pil_line_width(draw, text: str, font) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    return max(1, bbox[2] - bbox[0])


def _pil_wrap_lines(draw, body: str, font, max_w: int) -> list[str]:
    words = body.replace("\n", " ").split()
    if not words:
        return []
    lines = [words[0]]
    for w in words[1:]:
        test = lines[-1] + " " + w
        if _pil_line_width(draw, test, font) <= max_w:
            lines[-1] = test
        else:
            lines.append(w)
    return lines


def _pil_wrap_single_line(draw, line: str, font, max_w: int) -> list[str]:
    if _pil_line_width(draw, line, font) <= max_w:
        return [line]
    out: list[str] = []
    cur = ""
    for ch in line:
        test = cur + ch
        if _pil_line_width(draw, test, font) <= max_w:
            cur = test
        else:
            if cur:
                out.append(cur)
            cur = ch
    if cur:
        out.append(cur)
    return out


def _pil_wrap_body_block_lines(draw, block: str, font, max_w: int) -> list[str]:
    mw = max(16, int(max_w))
    parts = _pil_wrap_lines(draw, block, font, mw)
    out: list[str] = []
    for p in parts:
        out.extend(_pil_wrap_single_line(draw, p, font, mw))
    return out


def _pil_lines_notification_body(draw, body: str, font, max_w: int) -> list[str]:
    """Blok başına kelime sarması; taşan satır karaktere bölünür."""
    mw = max(16, int(max_w))
    lines_out: list[str] = []
    for block in body.strip().split("\n"):
        b = block.strip()
        if not b:
            continue
        lines_out.extend(_pil_wrap_body_block_lines(draw, b, font, mw))
    return lines_out


def _pil_wrap_title_lines(draw, title: str, font, max_w: int) -> list[str]:
    parts = _pil_wrap_lines(draw, title.strip(), font, max_w)
    out: list[str] = []
    for p in parts:
        out.extend(_pil_wrap_single_line(draw, p, font, max_w))
    return out


def _one_xy_from_text_widget(txt: tk.Text) -> tuple[int, int]:
    nums = [int(x) for x in re.findall(r"-?\d+", txt.get("1.0", tk.END))]
    if len(nums) >= 2:
        return nums[0], nums[1]
    return 0, 0


class AdminApp:
    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Kelime Bahçem — Yönetim Paneli")
        self.root.minsize(720, 560)
        self.root.geometry("900x640")

        self._cfg = copy.deepcopy(kb_config.load_game_config())
        self._map_canvas = None
        self._map_listbox = None
        self._map_tree_syncing = False
        self._map_tree_photo_refs: list = []
        self._sim_game_canvas = None
        self._sim_photo_refs: list = []
        self._sim_bg_photo = None
        self._sim_natural: tuple[int, int] | None = None
        self._sim_display: tuple[int, int] | None = None
        self._sim_missed_r2: dict[int, list[str]] = {0: [], 1: [], 2: []}
        self._sim_bildirim_win: tk.Toplevel | None = None
        self._build()
        self._load_into_widgets()
        if _HAS_PIL and self._sim_game_canvas is not None:
            self.root.after(400, self._sim_redraw_game_preview)

    def _build(self) -> None:
        self.vars_spin: dict[str, tk.StringVar] = {}
        for key in ("tree_grow", "basket_throw", "pulse_ms"):
            self.vars_spin[key] = tk.StringVar(value="0")
        for key in ("basket_scale", "pulse_scale"):
            self.vars_spin[key] = tk.StringVar(value="0.0")

        nb = ttk.Notebook(self.root)
        nb.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        # --- Genel ---
        f0 = ttk.Frame(nb, padding=8)
        nb.add(f0, text="Genel / Ses girişi")
        ttk.Label(f0, text="Giriş ses metni (TTS):").pack(anchor=tk.W)
        self.txt_intro = tk.Text(f0, height=8, wrap=tk.WORD, font=("Segoe UI", 10))
        self.txt_intro.pack(fill=tk.BOTH, expand=True, pady=4)

        g = ttk.LabelFrame(f0, text="Süre ve ölçekler (ms veya ondalık)", padding=8)
        g.pack(fill=tk.X, pady=8)
        self._spin_row(g, 0, "Ağaç büyüme animasyonu (ms):", "tree_grow")
        self._spin_row(g, 1, "Sepete atma süresi (ms):", "basket_throw")
        self._spin_row(g, 2, "Sepette son ölçek:", "basket_scale", is_float=True)
        self._spin_row(g, 3, "Buton büyütme ölçeği:", "pulse_scale", is_float=True)
        self._spin_row(g, 4, "Buton nabız süresi (ms):", "pulse_ms")

        # --- Sepet ---
        f1 = ttk.Frame(nb, padding=8)
        nb.add(f1, text="Sepet")
        r1 = ttk.Frame(f1)
        r1.pack(fill=tk.X)
        ttk.Label(r1, text="Sepet çizim W:").pack(side=tk.LEFT)
        self.sepet_w = tk.Spinbox(r1, from_=1, to=500, width=6)
        self.sepet_w.pack(side=tk.LEFT, padx=4)
        ttk.Label(r1, text="H:").pack(side=tk.LEFT)
        self.sepet_h = tk.Spinbox(r1, from_=1, to=500, width=6)
        self.sepet_h.pack(side=tk.LEFT, padx=4)
        self.sepet_center_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(r1, text="Koordinatlar sepet merkezi", variable=self.sepet_center_var).pack(
            side=tk.LEFT, padx=12
        )

        ttk.Label(f1, text="Sepet konumları (satır başına: x y)").pack(anchor=tk.W, pady=(12, 0))
        self.txt_sepet_pos = tk.Text(f1, height=5, font=("Consolas", 10))
        self.txt_sepet_pos.pack(fill=tk.BOTH, expand=False, pady=4)

        r2 = ttk.Frame(f1)
        r2.pack(fill=tk.X, pady=8)
        for i, label, attr in [
            (0, "P sepet indeksi:", "p_ix"),
            (1, "K sepet indeksi:", "k_ix"),
            (2, "T sepet indeksi:", "t_ix"),
        ]:
            ttk.Label(r2, text=label).grid(row=0, column=i * 2, sticky=tk.W, padx=(0, 4))
            sp = tk.Spinbox(r2, from_=0, to=2, width=4)
            sp.grid(row=0, column=i * 2 + 1, padx=(0, 16))
            setattr(self, attr, sp)

        # --- Ağaçlar ---
        f2 = ttk.Frame(nb, padding=8)
        nb.add(f2, text="Bahçe ağaçları")
        ttk.Label(
            f2,
            text="Her bölüm: 3 satır (ağaç başına x y), alt orta (midbottom).",
        ).pack(anchor=tk.W)
        for name, attr in [("P sesi", "txt_tree_p"), ("K sesi", "txt_tree_k"), ("T sesi", "txt_tree_t")]:
            ttk.Label(f2, text=name).pack(anchor=tk.W, pady=(8, 0))
            t = tk.Text(f2, height=4, font=("Consolas", 10))
            t.pack(fill=tk.X, pady=2)
            setattr(self, attr, t)

        # --- Tabela & kelime görseli ---
        f3 = ttk.Frame(nb, padding=8)
        nb.add(f3, text="Tabela & kelime resmi")
        r3 = ttk.Frame(f3)
        r3.pack(fill=tk.X)
        ttk.Label(r3, text="Tabela W:").pack(side=tk.LEFT)
        self.tab_w = tk.Spinbox(r3, from_=1, to=400, width=6)
        self.tab_w.pack(side=tk.LEFT, padx=4)
        ttk.Label(r3, text="H:").pack(side=tk.LEFT)
        self.tab_h = tk.Spinbox(r3, from_=1, to=400, width=6)
        self.tab_h.pack(side=tk.LEFT, padx=4)

        ttk.Label(f3, text="Tabela konumları (x y, bir satırda bir tane)").pack(anchor=tk.W, pady=(12, 0))
        self.txt_tab_p = tk.Text(f3, height=1, font=("Consolas", 10))
        self.txt_tab_p.pack(fill=tk.X)
        ttk.Label(f3, text="K").pack(anchor=tk.W)
        self.txt_tab_k = tk.Text(f3, height=1, font=("Consolas", 10))
        self.txt_tab_k.pack(fill=tk.X)
        ttk.Label(f3, text="T").pack(anchor=tk.W)
        self.txt_tab_t = tk.Text(f3, height=1, font=("Consolas", 10))
        self.txt_tab_t.pack(fill=tk.X)

        ttk.Label(f3, text="Söylenen kelime görseli sol üst (x y):").pack(anchor=tk.W, pady=(12, 0))
        self.txt_word_pic = tk.Text(f3, height=1, font=("Consolas", 10))
        self.txt_word_pic.pack(fill=tk.X)

        # --- Kelimeler ---
        f4 = ttk.Frame(nb, padding=8)
        nb.add(f4, text="Kelimeler")
        ttk.Label(f4, text="Oyun kelime sırası (her satırda bir kelime):").pack(anchor=tk.W)
        self.txt_words = tk.Text(f4, height=12, font=("Consolas", 10))
        self.txt_words.pack(fill=tk.BOTH, expand=True, pady=4)

        # --- Kelime görselleri CSV ---
        f5 = ttk.Frame(nb, padding=8)
        nb.add(f5, text="Kelime → klasör")
        ttk.Label(
            f5,
            text="CSV: kelime, ses klasörü, konum  —  örnek: patates,p sesi,başta",
        ).pack(anchor=tk.W)
        self.txt_wil = tk.Text(f5, height=16, font=("Consolas", 10))
        self.txt_wil.pack(fill=tk.BOTH, expand=True, pady=4)

        # --- Vosk eşleştirme ---
        f6 = ttk.Frame(nb, padding=8)
        nb.add(f6, text="Vosk takma adlar")
        ttk.Label(f6, text="Satır başına: hedef_kelime:duyulan1,duyulan2").pack(anchor=tk.W)
        self.txt_special = tk.Text(f6, height=12, font=("Consolas", 10))
        self.txt_special.pack(fill=tk.BOTH, expand=True, pady=4)

        # --- Doğru cevap simülasyonu (oyun mantığı; pygame yok) ---
        fsim = ttk.Frame(nb, padding=8)
        nb.add(fsim, text="Doğru cevap simülasyonu")
        ttk.Label(
            fsim,
            text=(
                "Formdaki «Kelimeler» ve «Kelime → klasör» CSV ile doğru cevapta, kelimenin ait olduğu bahçede "
                "soldan sıradaki (henüz bitmemiş) ağaç büyür — kelimenin listedeki çift sırası aranmaz; yanlışta "
                "ağaçlar değişmez. «Yanlış» bildirim listesine yazar. Sepet panellerini aşağıdan önizleyebilirsiniz."
            ),
            wraplength=820,
        ).pack(anchor=tk.W, pady=(0, 8))
        self._sim_p = [0, 0, 0]
        self._sim_k = [0, 0, 0]
        self._sim_t = [0, 0, 0]
        self._sim_word_idx = 0
        self._sim_lbl_state = ttk.Label(fsim, text="", font=("Consolas", 10))
        self._sim_lbl_state.pack(anchor=tk.W, pady=4)
        self._sim_lbl_next = ttk.Label(fsim, text="", font=("Segoe UI", 10))
        self._sim_lbl_next.pack(anchor=tk.W)
        sim_btns = ttk.Frame(fsim)
        sim_btns.pack(fill=tk.X, pady=8)
        ttk.Button(sim_btns, text="Sıfırla", command=self._sim_reset).pack(side=tk.LEFT, padx=(0, 8))
        ttk.Button(sim_btns, text="Sonraki kelimeye doğru cevap ver", command=self._sim_step).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        ttk.Button(sim_btns, text="Kalan tüm kelimeleri doğru say (otomatik)", command=self._sim_run_rest).pack(
            side=tk.LEFT, padx=(0, 8)
        )
        sim_btns2 = ttk.Frame(fsim)
        sim_btns2.pack(fill=tk.X, pady=(0, 4))
        ttk.Button(
            sim_btns2,
            text="Yanlış cevap (2. tur bildirim listesine ekle; ağaç değişmez)",
            command=self._sim_wrong_step,
        ).pack(side=tk.LEFT, padx=(0, 8))
        sim_bild = ttk.LabelFrame(
            fsim,
            text="Oyun bitince bildirim panelleri (önizleme — bildirim_paneli.png)",
            padding=6,
        )
        sim_bild.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(
            sim_bild,
            text=(
                "Oyunda oyun bittikten sonra sepete tıklanınca açılan paneli burada önizleyin. "
                "«Yanlış» ile kelimeyi ilgili sepet listesine ekleyin; boş sepette kutlama metni gösterilir."
            ),
            font=("Segoe UI", 9),
            wraplength=860,
        ).pack(anchor=tk.W, pady=(0, 6))
        btnf_bild = ttk.Frame(sim_bild)
        btnf_bild.pack(fill=tk.X)
        for sep_i in (0, 1, 2):
            ttk.Button(
                btnf_bild,
                text=f"Sepet {sep_i} bildirim paneli",
                command=lambda i=sep_i: self._sim_open_bildirim_for_sepet(i),
            ).pack(side=tk.LEFT, padx=(0, 8), pady=2)
        if _HAS_PIL:
            sim_paned = ttk.Panedwindow(fsim, orient=tk.HORIZONTAL)
            sim_paned.pack(fill=tk.BOTH, expand=True, pady=(4, 8))
            sim_left = ttk.Frame(sim_paned)
            sim_right = ttk.Frame(sim_paned)
            sim_paned.add(sim_left, weight=6)
            sim_paned.add(sim_right, weight=4)
            lf_vis = ttk.LabelFrame(
                sim_left,
                text="Görselli oyun önizlemesi (formdaki koordinatlar; pygame başlatmadan)",
                padding=6,
            )
            lf_vis.pack(fill=tk.BOTH, expand=True)
            br_vis = ttk.Frame(lf_vis)
            br_vis.pack(fill=tk.X, pady=(0, 4))
            ttk.Button(br_vis, text="Önizlemeyi yenile", command=self._sim_redraw_game_preview).pack(side=tk.LEFT)
            ttk.Label(
                br_vis,
                text="Arka plan + tabela (altta) + ağaçlar + sepet + kelime görseli — oyundaki çizim sırasıyla.",
                font=("Segoe UI", 8),
            ).pack(side=tk.LEFT, padx=(10, 0))
            self._sim_game_canvas = tk.Canvas(lf_vis, bg="#1a1a1a", highlightthickness=0, width=960, height=540)
            self._sim_game_canvas.pack(fill=tk.BOTH, expand=True)
            ttk.Label(sim_right, text="Günlük:").pack(anchor=tk.W, pady=(0, 2))
            sim_wrap = ttk.Frame(sim_right)
            sim_wrap.pack(fill=tk.BOTH, expand=True)
        else:
            ttk.Label(
                fsim,
                text="Görselli önizleme için Pillow gerekir:  pip install Pillow",
                font=("Segoe UI", 10),
            ).pack(anchor=tk.W, pady=(6, 0))
            ttk.Label(fsim, text="Günlük:").pack(anchor=tk.W, pady=(8, 0))
            sim_wrap = ttk.Frame(fsim)
            sim_wrap.pack(fill=tk.BOTH, expand=True, pady=4)
        sb_sim = ttk.Scrollbar(sim_wrap)
        sb_sim.pack(side=tk.RIGHT, fill=tk.Y)
        self.txt_sim_log = tk.Text(
            sim_wrap, height=14, font=("Consolas", 9), yscrollcommand=sb_sim.set, wrap=tk.WORD
        )
        self.txt_sim_log.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        sb_sim.config(command=self.txt_sim_log.yview)

        # --- Harita önizleme (oyun arka planı + tıklayarak koordinat) ---
        fmap = ttk.Frame(nb, padding=8)
        nb.add(fmap, text="Harita önizleme")
        self._map_photo = None
        self._map_natural: tuple[int, int] | None = None
        self._map_display: tuple[int, int] | None = None
        self._map_coords: dict[str, tuple[int, int]] = {}
        self._map_key_order = [k for k, _ in _MAP_KEY_LABELS]
        if not _HAS_PIL:
            ttk.Label(
                fmap,
                text="Harita önizlemesi için Pillow gerekir. Terminalde:  pip install Pillow",
                font=("Segoe UI", 11),
            ).pack(anchor=tk.W, pady=20)
        else:
            top_m = ttk.Frame(fmap)
            top_m.pack(fill=tk.X)
            ttk.Button(top_m, text="Formdan yükle", command=self._map_refresh_from_form).pack(side=tk.LEFT, padx=4)
            ttk.Button(top_m, text="İşaretleri forma yaz", command=self._map_apply_to_form).pack(side=tk.LEFT, padx=4)
            ttk.Label(
                top_m,
                text="Soldan nokta seçin, görselde tıklayın. Sonra «İşaretleri forma yaz» → Kaydet.",
            ).pack(side=tk.LEFT, padx=12)

            self._map_show_tree_overlay = tk.BooleanVar(value=True)
            tree_bar = ttk.LabelFrame(
                fmap,
                text="Haritada ağaç simülasyonu (küçük/büyük; «Doğru cevap simülasyonu» ile aynı durum)",
                padding=6,
            )
            tree_bar.pack(fill=tk.X, pady=(0, 6))
            ttk.Checkbutton(
                tree_bar,
                text="Ağaç görsellerini haritada göster (PNG yoksa yeşil ikon)",
                variable=self._map_show_tree_overlay,
                command=self._map_redraw_markers,
            ).pack(anchor=tk.W)
            ttk.Label(
                tree_bar,
                text=(
                    "0 = boş, 1 = küçük (32×34), 2 = büyük (55×78). "
                    "Konum: P/K/T ağaç işaretleri (p0…p2 …); oyunda doğru cevap her zaman bu bahçede sıradaki ağaca uygulanır."
                ),
                font=("Segoe UI", 9),
            ).pack(anchor=tk.W)
            self._map_tree_vars_p = [tk.IntVar(value=0) for _ in range(3)]
            self._map_tree_vars_k = [tk.IntVar(value=0) for _ in range(3)]
            self._map_tree_vars_t = [tk.IntVar(value=0) for _ in range(3)]

            def _trace_tree_spins(*_args):
                self._map_on_tree_spin_changed()

            for _v in self._map_tree_vars_p + self._map_tree_vars_k + self._map_tree_vars_t:
                _v.trace_add("write", _trace_tree_spins)

            spin_fr = ttk.Frame(tree_bar)
            spin_fr.pack(fill=tk.X, pady=4)
            for grp_lbl, vars_ in (
                ("P sesi", self._map_tree_vars_p),
                ("K sesi", self._map_tree_vars_k),
                ("T sesi", self._map_tree_vars_t),
            ):
                fr = ttk.Frame(spin_fr)
                fr.pack(fill=tk.X, pady=1)
                ttk.Label(fr, text=grp_lbl, width=9).pack(side=tk.LEFT)
                for j, iv in enumerate(vars_):
                    ttk.Label(fr, text=f"{j + 1}:").pack(side=tk.LEFT, padx=(8, 0))
                    tk.Spinbox(fr, from_=0, to=2, width=4, textvariable=iv).pack(side=tk.LEFT, padx=(2, 0))

            mid_m = ttk.Frame(fmap)
            mid_m.pack(fill=tk.BOTH, expand=True, pady=6)

            lb_fr = ttk.Frame(mid_m)
            lb_fr.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
            sb_lb = ttk.Scrollbar(lb_fr)
            sb_lb.pack(side=tk.RIGHT, fill=tk.Y)
            self._map_listbox = tk.Listbox(
                lb_fr, width=34, height=22, font=("Segoe UI", 9), yscrollcommand=sb_lb.set, exportselection=False
            )
            self._map_listbox.pack(side=tk.LEFT, fill=tk.Y)
            sb_lb.config(command=self._map_listbox.yview)
            for _k, lab in _MAP_KEY_LABELS:
                self._map_listbox.insert(tk.END, lab)
            self._map_listbox.select_set(0)
            self._map_listbox.bind("<<ListboxSelect>>", lambda _e: self._map_redraw_markers())

            cv_fr = ttk.Frame(mid_m)
            cv_fr.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            self._map_canvas = tk.Canvas(cv_fr, bg="#2b2b2b", highlightthickness=0, width=900, height=620)
            self._map_canvas.pack(fill=tk.BOTH, expand=True)
            self._map_canvas.bind("<Button-1>", self._map_on_canvas_click)

            self._map_lbl_xy = ttk.Label(fmap, text="Oyun koordinatı: —", font=("Segoe UI", 10))
            self._map_lbl_xy.pack(anchor=tk.W, pady=4)

        nb.bind("<<NotebookTabChanged>>", self._on_notebook_tab_changed)

        # Alt butonlar
        bar = ttk.Frame(self.root, padding=8)
        bar.pack(fill=tk.X, side=tk.BOTTOM)
        ttk.Button(bar, text="Dosyadan yeniden yükle", command=self._reload_file).pack(side=tk.LEFT, padx=4)
        ttk.Button(bar, text="Varsayılana sıfırla (bellek)", command=self._reset_defaults).pack(side=tk.LEFT, padx=4)
        ttk.Button(bar, text="Kaydet (game_config.json)", command=self._save).pack(side=tk.RIGHT, padx=4)
        ttk.Label(
            bar,
            text=f"Dosya: {kb_config.CONFIG_PATH}",
            font=("Segoe UI", 9),
        ).pack(side=tk.LEFT, padx=12)

    def _spin_row(self, parent, row: int, label: str, key: str, is_float: bool = False) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky=tk.W, pady=2)
        sp = tk.Spinbox(
            parent,
            width=12,
            textvariable=self.vars_spin[key],
            from_=0,
            to=99999,
            increment="0.01" if is_float else 1,
        )
        sp.grid(row=row, column=1, sticky=tk.W, padx=8, pady=2)

    def _load_into_widgets(self) -> None:
        c = self._cfg
        ui = c["ui"]
        self.txt_intro.delete("1.0", tk.END)
        self.txt_intro.insert(tk.END, c.get("intro_voice_message", ""))

        self.vars_spin["tree_grow"].set(str(ui.get("tree_grow_duration_ms", 650)))
        self.vars_spin["basket_throw"].set(str(ui.get("basket_throw_duration_ms", 800)))
        self.vars_spin["basket_scale"].set(str(ui.get("basket_throw_end_scale", 0.42)))
        self.vars_spin["pulse_scale"].set(str(ui.get("button_pulse_scale", 1.12)))
        self.vars_spin["pulse_ms"].set(str(ui.get("button_pulse_duration_ms", 220)))

        self.sepet_w.delete(0, tk.END)
        self.sepet_w.insert(0, str(ui["sepet_display_size"][0]))
        self.sepet_h.delete(0, tk.END)
        self.sepet_h.insert(0, str(ui["sepet_display_size"][1]))
        self.sepet_center_var.set(bool(ui.get("sepet_position_as_center", True)))

        self.txt_sepet_pos.delete("1.0", tk.END)
        self.txt_sepet_pos.insert(tk.END, _pairs_to_text(ui["sepet_positions"]))

        self.p_ix.delete(0, tk.END)
        self.p_ix.insert(0, str(ui.get("p_sesi_sepet_index", 0)))
        self.k_ix.delete(0, tk.END)
        self.k_ix.insert(0, str(ui.get("k_sesi_sepet_index", 1)))
        self.t_ix.delete(0, tk.END)
        self.t_ix.insert(0, str(ui.get("t_sesi_sepet_index", 2)))

        self.txt_tree_p.delete("1.0", tk.END)
        self.txt_tree_p.insert(tk.END, _pairs_to_text(ui["p_bahce_agac_midbottom"]))
        self.txt_tree_k.delete("1.0", tk.END)
        self.txt_tree_k.insert(tk.END, _pairs_to_text(ui["k_bahce_agac_midbottom"]))
        self.txt_tree_t.delete("1.0", tk.END)
        self.txt_tree_t.insert(tk.END, _pairs_to_text(ui["t_bahce_agac_midbottom"]))

        self.tab_w.delete(0, tk.END)
        self.tab_w.insert(0, str(ui["tabela_display_size"][0]))
        self.tab_h.delete(0, tk.END)
        self.tab_h.insert(0, str(ui["tabela_display_size"][1]))
        tp = ui["tabela_p_sesi_midbottom"]
        tk_ = ui["tabela_k_sesi_midbottom"]
        tt = ui["tabela_t_sesi_midbottom"]
        self.txt_tab_p.delete("1.0", tk.END)
        self.txt_tab_p.insert(tk.END, f"{tp[0]} {tp[1]}")
        self.txt_tab_k.delete("1.0", tk.END)
        self.txt_tab_k.insert(tk.END, f"{tk_[0]} {tk_[1]}")
        self.txt_tab_t.delete("1.0", tk.END)
        self.txt_tab_t.insert(tk.END, f"{tt[0]} {tt[1]}")

        wp = ui["word_picture_topleft"]
        self.txt_word_pic.delete("1.0", tk.END)
        self.txt_word_pic.insert(tk.END, f"{wp[0]} {wp[1]}")

        self.txt_words.delete("1.0", tk.END)
        self.txt_words.insert(tk.END, "\n".join(c.get("words", [])))

        self.txt_wil.delete("1.0", tk.END)
        wil = c.get("word_image_location", {})
        self.txt_wil.insert(tk.END, _word_locations_to_csv(wil))

        self.txt_special.delete("1.0", tk.END)
        sm = c.get("special_matches", {})
        self.txt_special.insert(tk.END, _special_matches_to_text(sm))

        self._sim_reset(silent=True)

    def _sim_read_words_wil_quiet(self) -> tuple[list[str], dict] | None:
        words = [ln.strip() for ln in self.txt_words.get("1.0", tk.END).splitlines() if ln.strip()]
        wil = _parse_word_locations_csv(self.txt_wil.get("1.0", tk.END))
        if not words or any(w not in wil for w in words):
            return None
        return words, wil

    def _sim_try_words_wil(self) -> tuple[list[str], dict] | None:
        words = [ln.strip() for ln in self.txt_words.get("1.0", tk.END).splitlines() if ln.strip()]
        wil = _parse_word_locations_csv(self.txt_wil.get("1.0", tk.END))
        if not words:
            messagebox.showwarning("Simülasyon", "Kelime listesi boş.")
            return None
        missing = [w for w in words if w not in wil]
        if missing:
            messagebox.showwarning(
                "Simülasyon",
                "Bazı kelimeler CSV'de yok:\n" + ", ".join(missing[:12]) + ("…" if len(missing) > 12 else ""),
            )
            return None
        return words, wil

    def _sim_close_bildirim_win_safe(self) -> None:
        w = getattr(self, "_sim_bildirim_win", None)
        if w is not None:
            try:
                if w.winfo_exists():
                    w.destroy()
            except tk.TclError:
                pass
        self._sim_bildirim_win = None

    def _sim_word_sepet_index(self, word: str, wil: dict) -> int | None:
        """Formdaki P/K/T sepet indekslerine göre kelimenin düştüğü sepet (0–2)."""
        p_set, k_set, t_set = _sim_basket_sets_from_wil(wil)
        pi = self._sim_safe_ui_int(self.p_ix, 0)
        ki = self._sim_safe_ui_int(self.k_ix, 1)
        ti = self._sim_safe_ui_int(self.t_ix, 2)
        if word in p_set:
            return pi
        if word in k_set:
            return ki
        if word in t_set:
            return ti
        return None

    def _sim_wrong_step(self) -> None:
        """Oyunda 2. turda hâlâ yanlış kalan liste için kelimeyi sepet grubuna ekler; ağaç durmaz."""
        data = self._sim_try_words_wil()
        if data is None:
            self._sim_refresh_header()
            return
        words, wil = data
        if self._sim_word_idx >= len(words):
            messagebox.showinfo("Simülasyon", "Tüm kelimeler zaten işlendi. Sıfırlayın veya listeyi değiştirin.")
            self._sim_refresh_header()
            return
        word = words[self._sim_word_idx]
        sepet_i = self._sim_word_sepet_index(word, wil)
        lines = [f"--- {self._sim_word_idx + 1}/{len(words)} «{word}» (yanlış — bildirim listesi) ---"]
        if sepet_i is None:
            lines.append("Kelime P/K/T CSV gruplarında değişmedi; sepet listesine eklenmedi.")
        else:
            bucket = self._sim_missed_r2.setdefault(sepet_i, [])
            if word not in bucket:
                bucket.append(word)
            lines.append(f"Sepet {sepet_i} listesine eklendi (oyun sonu bildirim panelinde gösterilir).")
        self._sim_append_log(lines)
        self._sim_word_idx += 1
        self._sim_refresh_header()
        self._map_sync_spinboxes_from_sim()

    def _sim_open_bildirim_for_sepet(self, sepet_index: int) -> None:
        """Oyundaki bildirim_paneli.png + metin önizlemesi (Pillow)."""
        missed = list(self._sim_missed_r2.get(sepet_index, []))
        body = "\n".join(f"- {w}" for w in missed) if missed else EMPTY_SEPET_BILDIRIM_MSG
        self._sim_close_bildirim_win_safe()
        top = tk.Toplevel(self.root)
        self._sim_bildirim_win = top
        top.title(f"Bildirim paneli — sepet {sepet_index}")
        top.transient(self.root)

        def _close() -> None:
            self._sim_close_bildirim_win_safe()

        top.protocol("WM_DELETE_WINDOW", _close)

        if not _HAS_PIL:
            f_txt = ttk.Frame(
                top,
                padding=(
                    BILDIRIM_CONTENT_INSET_LEFT,
                    BILDIRIM_CONTENT_INSET_TOP,
                    BILDIRIM_CONTENT_INSET_RIGHT,
                    BILDIRIM_CONTENT_INSET_BOTTOM,
                ),
            )
            f_txt.pack(fill=tk.BOTH)
            ttk.Label(
                f_txt,
                text=BILDIRIM_BASLIK_METNI,
                font=("Segoe UI", BILDIRIM_BASLIK_FONT_PX, "bold"),
                anchor=tk.CENTER,
            ).pack(fill=tk.X)
            ttk.Label(
                f_txt,
                text=body,
                wraplength=580,
                font=("Segoe UI", BILDIRIM_KELIME_FONT_PX),
            ).pack(anchor=tk.W, pady=(BILDIRIM_TITLE_BODY_GAP, 0))
            ttk.Button(top, text="Kapat", command=_close).pack(pady=8)
            return

        from PIL import ImageDraw, ImageFont

        pw, ph = NOTIFICATION_PANEL_DRAW_SIZE
        panel_path = _find_bildirim_panel_path()
        if panel_path:
            try:
                im = Image.open(panel_path).convert("RGBA")
                im = im.resize((pw, ph), Image.Resampling.LANCZOS)
            except OSError:
                im = Image.new("RGBA", (pw, ph), (48, 48, 56, 255))
        else:
            im = Image.new("RGBA", (pw, ph), (48, 48, 56, 255))
        draw = ImageDraw.Draw(im)
        font_path = _admin_find_ui_ttf()
        pad_left = BILDIRIM_CONTENT_INSET_LEFT
        pad_right = BILDIRIM_CONTENT_INSET_RIGHT
        pad_top = BILDIRIM_CONTENT_INSET_TOP
        pad_bottom = BILDIRIM_CONTENT_INSET_BOTTOM
        inner_w = pw - pad_left - pad_right
        inner_bottom = ph - pad_bottom
        max_w = max(32, inner_w - BILDIRIM_WRAP_SAFETY)
        try:
            font_title = (
                ImageFont.truetype(font_path, BILDIRIM_BASLIK_FONT_PX) if font_path else ImageFont.load_default()
            )
        except OSError:
            font_title = ImageFont.load_default()
        title_lines = _pil_wrap_title_lines(draw, BILDIRIM_BASLIK_METNI, font_title, max_w)
        title_max_w = 0
        for tl in title_lines:
            bbox = draw.textbbox((0, 0), tl, font=font_title)
            title_max_w = max(title_max_w, bbox[2] - bbox[0])
        body_x = pad_left + (inner_w - title_max_w) // 2 if title_max_w else pad_left
        body_wrap_w = max(32, pad_left + inner_w - body_x - BILDIRIM_WRAP_SAFETY)
        lh_title = max(12, int(BILDIRIM_BASLIK_FONT_PX * 1.22))
        y = float(pad_top)
        for tline in title_lines:
            if y + lh_title > inner_bottom:
                break
            bbox = draw.textbbox((0, 0), tline, font=font_title)
            tw = bbox[2] - bbox[0]
            x_title = pad_left + (inner_w - tw) // 2
            draw.text((x_title, int(y)), tline, fill=(28, 28, 40), font=font_title)
            y += lh_title
        y += BILDIRIM_TITLE_BODY_GAP
        fs = BILDIRIM_KELIME_FONT_PX
        try:
            font = ImageFont.truetype(font_path, fs) if font_path else ImageFont.load_default()
        except OSError:
            font = ImageFont.load_default()
        lines = _pil_lines_notification_body(draw, body, font, body_wrap_w)
        line_step = max(BILDIRIM_BODY_LINE_STEP_MIN, int(round(fs * 1.38)))
        max_lines = max(1, max(0, int(inner_bottom - y)) // line_step)
        lines = lines[:max_lines]
        for line in lines:
            if y + line_step > inner_bottom:
                break
            draw.text((body_x, int(y)), line, fill=(35, 35, 50), font=font)
            y += line_step
        ph_img = ImageTk.PhotoImage(im)
        top._panel_photo = ph_img
        ttk.Label(top, image=ph_img).pack(padx=10, pady=10)
        ttk.Button(top, text="Kapat", command=_close).pack(pady=(0, 10))

    def _sim_safe_ui_int(self, spin: tk.Spinbox, default: int) -> int:
        try:
            s = spin.get().strip()
            if s == "":
                return default
            return int(s)
        except (ValueError, tk.TclError, AttributeError):
            return default

    def _sim_redraw_game_preview(self) -> None:
        """Doğru cevap simülasyonu sekmesindeki tuval: form koordinatları + görseller (pygame yok)."""
        if not _HAS_PIL or self._sim_game_canvas is None:
            return
        c = self._sim_game_canvas
        c.delete("all")
        self._sim_photo_refs.clear()
        self._sim_bg_photo = None
        coords = self._map_read_coords_from_widgets()
        bgp = _find_game_background_path()
        if not bgp:
            c.create_text(
                20,
                24,
                anchor=tk.NW,
                fill="#aaa",
                font=("Segoe UI", 11),
                text="background_1280x720.png bulunamadı.\nAssets klasörüne ekleyin.",
            )
            return
        try:
            img = Image.open(bgp).convert("RGBA")
        except OSError:
            c.create_text(20, 24, anchor=tk.NW, fill="#f88", text="Arka plan dosyası okunamadı.")
            return
        nw, nh = img.size
        maxw, maxh = 960, 540
        sc = min(maxw / nw, maxh / nh, 1.0)
        dw, dh = max(1, int(nw * sc)), max(1, int(nh * sc))
        img = img.resize((dw, dh), Image.Resampling.LANCZOS)
        self._sim_bg_photo = ImageTk.PhotoImage(img)
        self._sim_natural = (nw, nh)
        self._sim_display = (dw, dh)
        c.config(width=dw, height=dh)
        c.create_image(0, 0, anchor=tk.NW, image=self._sim_bg_photo)

        tw = self._sim_safe_ui_int(self.tab_w, 90)
        th = self._sim_safe_ui_int(self.tab_h, 110)
        for key, path in zip(("tab_p", "tab_k", "tab_t"), _find_tabela_image_paths()):
            if not path or key not in coords:
                continue
            gx, gy = coords[key]
            cx, cy = gx * dw / nw, gy * dh / nh
            try:
                tim = Image.open(path).convert("RGBA")
                tim = tim.resize((tw, th), Image.Resampling.LANCZOS)
                ph = ImageTk.PhotoImage(tim)
                self._sim_photo_refs.append(ph)
                c.create_image(cx, cy, anchor=tk.S, image=ph, tags="sim_ui")
            except OSError:
                pass

        self._draw_trees_on_preview_canvas(
            c, coords, nw, nh, dw, dh, self._sim_photo_refs, tags="sim_tree"
        )

        sp_path = _find_sepet_image_path()
        sw = self._sim_safe_ui_int(self.sepet_w, 100)
        sh = self._sim_safe_ui_int(self.sepet_h, 100)
        use_center = bool(self.sepet_center_var.get())
        if sp_path:
            try:
                sep_base = Image.open(sp_path).convert("RGBA").resize((sw, sh), Image.Resampling.LANCZOS)
                anc = tk.CENTER if use_center else tk.NW
                for i in range(3):
                    sk = f"s{i}"
                    if sk not in coords:
                        continue
                    gx, gy = coords[sk]
                    cx, cy = gx * dw / nw, gy * dh / nh
                    seph = ImageTk.PhotoImage(sep_base.copy())
                    self._sim_photo_refs.append(seph)
                    c.create_image(cx, cy, anchor=anc, image=seph, tags="sim_ui")
            except OSError:
                pass

        data = self._sim_read_words_wil_quiet()
        if data is None:
            c.create_text(
                10,
                10,
                anchor=tk.NW,
                fill="#ccc",
                font=("Segoe UI", 9),
                text="Kelime listesi / Kelime→klasör CSV uyumsuz — önizleme kısmi.",
            )
        else:
            words, wil = data
            n = len(words)
            if self._sim_word_idx >= n:
                c.create_text(
                    dw - 10,
                    dh - 10,
                    anchor=tk.SE,
                    fill="#e0e0e0",
                    font=("Segoe UI", 9),
                    text="Tüm kelimeler simüle edildi.",
                )
            else:
                word = words[self._sim_word_idx]
                wip = _admin_resolve_word_image_path(word, wil)
                if wip and "word_pic" in coords:
                    try:
                        wim = Image.open(wip).convert("RGBA")
                        ww, hh = wim.size
                        cap = 200
                        s = min(1.0, cap / max(ww, 1), cap / max(hh, 1))
                        nw2, nh2 = max(1, int(ww * s)), max(1, int(hh * s))
                        wim = wim.resize((nw2, nh2), Image.Resampling.LANCZOS)
                        wph = ImageTk.PhotoImage(wim)
                        self._sim_photo_refs.append(wph)
                        gx, gy = coords["word_pic"]
                        cx, cy = gx * dw / nw, gy * dh / nh
                        c.create_image(cx, cy, anchor=tk.NW, image=wph, tags="sim_ui")
                    except OSError:
                        pass

    def _sim_refresh_header(self) -> None:
        self._sim_lbl_state.config(
            text=f"P bahçesi: {self._sim_p}    K: {self._sim_k}    T: {self._sim_t}    (0=yok, 1=küçük, 2=büyük)"
        )
        data = self._sim_read_words_wil_quiet()
        if data is None:
            self._sim_lbl_next.config(text="Sıradaki kelime: Kelimeler / CSV formu eksik veya uyumsuz.")
        else:
            words, _wil = data
            n = len(words)
            if self._sim_word_idx >= n:
                self._sim_lbl_next.config(
                    text=f"Tüm kelimeler işlendi ({n}). Sepet bildirim önizlemelerini açarak listeleri görün."
                )
            else:
                w = words[self._sim_word_idx]
                self._sim_lbl_next.config(
                    text=(
                        f"Sıra ({self._sim_word_idx + 1}/{n}): «{w}» — "
                        "Doğru: «Sonraki kelimeye doğru cevap» / Yanlış: bildirim listesine ekler."
                    )
                )
        self._sim_redraw_game_preview()

    def _sim_append_log(self, lines: list[str]) -> None:
        self.txt_sim_log.insert(tk.END, "\n".join(lines) + "\n")
        self.txt_sim_log.see(tk.END)

    def _sim_reset(self, silent: bool = False) -> None:
        self._sim_p = [0, 0, 0]
        self._sim_k = [0, 0, 0]
        self._sim_t = [0, 0, 0]
        self._sim_word_idx = 0
        self._sim_missed_r2 = {0: [], 1: [], 2: []}
        self._sim_close_bildirim_win_safe()
        self.txt_sim_log.delete("1.0", tk.END)
        self._sim_refresh_header()
        self._map_sync_spinboxes_from_sim()
        if not silent:
            self._sim_append_log(["— Simülasyon sıfırlandı. —"])

    def _sim_step(self) -> None:
        data = self._sim_try_words_wil()
        if data is None:
            self._sim_refresh_header()
            return
        words, wil = data
        if self._sim_word_idx >= len(words):
            messagebox.showinfo("Simülasyon", "Tüm kelimeler zaten işlendi. Sıfırlayın veya listeyi değiştirin.")
            self._sim_refresh_header()
            return
        p_set, k_set, t_set = _sim_basket_sets_from_wil(wil)
        word = words[self._sim_word_idx]
        header = [f"--- {self._sim_word_idx + 1}/{len(words)} «{word}» (doğru varsayımı) ---"]
        lines = _sim_apply_one_correct(word, self._sim_p, self._sim_k, self._sim_t, p_set, k_set, t_set)
        self._sim_append_log(header + lines)
        self._sim_word_idx += 1
        self._sim_refresh_header()
        self._map_sync_spinboxes_from_sim()

    def _sim_run_rest(self) -> None:
        data = self._sim_try_words_wil()
        if data is None:
            self._sim_refresh_header()
            return
        words, wil = data
        p_set, k_set, t_set = _sim_basket_sets_from_wil(wil)
        n = 0
        while self._sim_word_idx < len(words):
            word = words[self._sim_word_idx]
            header = [f"--- {self._sim_word_idx + 1}/{len(words)} «{word}» ---"]
            lines = _sim_apply_one_correct(word, self._sim_p, self._sim_k, self._sim_t, p_set, k_set, t_set)
            self._sim_append_log(header + lines)
            self._sim_word_idx += 1
            n += 1
        self._sim_refresh_header()
        self._sim_append_log([f"— Otomatik tur bitti ({n} adım). —"])
        self._map_sync_spinboxes_from_sim()

    def _collect_config(self) -> dict | None:
        try:
            ui = {}
            ui["tree_grow_duration_ms"] = int(self.vars_spin["tree_grow"].get())
            ui["basket_throw_duration_ms"] = int(self.vars_spin["basket_throw"].get())
            ui["basket_throw_end_scale"] = float(self.vars_spin["basket_scale"].get())
            ui["button_pulse_scale"] = float(self.vars_spin["pulse_scale"].get())
            ui["button_pulse_duration_ms"] = int(self.vars_spin["pulse_ms"].get())

            ui["sepet_display_size"] = [int(self.sepet_w.get()), int(self.sepet_h.get())]
            ui["sepet_position_as_center"] = self.sepet_center_var.get()
            sepet_pairs = _pairs_from_text(self.txt_sepet_pos.get("1.0", tk.END))
            if len(sepet_pairs) < 1:
                raise ValueError("En az bir sepet konumu gerekli.")
            ui["sepet_positions"] = sepet_pairs

            ui["p_sesi_sepet_index"] = int(self.p_ix.get())
            ui["k_sesi_sepet_index"] = int(self.k_ix.get())
            ui["t_sesi_sepet_index"] = int(self.t_ix.get())

            p_tr = _pairs_from_text(self.txt_tree_p.get("1.0", tk.END))
            k_tr = _pairs_from_text(self.txt_tree_k.get("1.0", tk.END))
            t_tr = _pairs_from_text(self.txt_tree_t.get("1.0", tk.END))
            if len(p_tr) != 3 or len(k_tr) != 3 or len(t_tr) != 3:
                raise ValueError("Her bahçede tam 3 ağaç konumu (3 satır x y) olmalı.")
            ui["p_bahce_agac_midbottom"] = p_tr
            ui["k_bahce_agac_midbottom"] = k_tr
            ui["t_bahce_agac_midbottom"] = t_tr

            ui["tabela_display_size"] = [int(self.tab_w.get()), int(self.tab_h.get())]

            def _one_pair(txt: tk.Text) -> list[int]:
                nums = [int(x) for x in re.findall(r"-?\d+", txt.get("1.0", tk.END))]
                if len(nums) < 2:
                    raise ValueError("Tabela / kelime resmi için x y gerekli.")
                return [nums[0], nums[1]]

            ui["tabela_p_sesi_midbottom"] = _one_pair(self.txt_tab_p)
            ui["tabela_k_sesi_midbottom"] = _one_pair(self.txt_tab_k)
            ui["tabela_t_sesi_midbottom"] = _one_pair(self.txt_tab_t)
            ui["word_picture_topleft"] = _one_pair(self.txt_word_pic)

            words = [ln.strip() for ln in self.txt_words.get("1.0", tk.END).splitlines() if ln.strip()]
            if not words:
                raise ValueError("En az bir kelime gerekli.")

            wil = _parse_word_locations_csv(self.txt_wil.get("1.0", tk.END))
            for w in words:
                if w not in wil:
                    raise ValueError(f"Kelime '{w}' için görsel klasörü (CSV) tanımlı değil.")

            sm = _parse_special_matches(self.txt_special.get("1.0", tk.END))

            return {
                "intro_voice_message": self.txt_intro.get("1.0", tk.END).rstrip(),
                "words": words,
                "word_image_location": wil,
                "special_matches": sm,
                "ui": ui,
            }
        except (ValueError, TypeError) as e:
            messagebox.showerror("Doğrulama hatası", str(e))
            return None

    def _save(self) -> None:
        cfg = self._collect_config()
        if cfg is None:
            return
        try:
            kb_config.save_game_config(cfg)
            self._cfg = copy.deepcopy(cfg)
            messagebox.showinfo("Kaydedildi", "Ayarlar kaydedildi.\nOyunu kapatıp yeniden açın.")
        except OSError as e:
            messagebox.showerror("Kayıt hatası", str(e))

    def _reload_file(self) -> None:
        self._cfg = copy.deepcopy(kb_config.load_game_config())
        self._load_into_widgets()
        messagebox.showinfo("Yüklendi", "Dosyadan okundu.")

    def _reset_defaults(self) -> None:
        if not messagebox.askyesno("Onay", "Tüm alanlar varsayılan değerlere dönsün mü?"):
            return
        self._cfg = copy.deepcopy(kb_config.DEFAULT_GAME_CONFIG)
        self._load_into_widgets()

    def _on_notebook_tab_changed(self, event: tk.Event) -> None:
        if not _HAS_PIL:
            return
        try:
            nb = event.widget
            if nb.select() == "":
                return
            tab = nb.tab(nb.select(), "text")
            if tab == "Harita önizleme":
                self.root.after(120, self._map_on_harita_tab_selected)
            elif tab == "Doğru cevap simülasyonu":
                self.root.after(80, self._sim_redraw_game_preview)
        except tk.TclError:
            pass

    def _map_on_harita_tab_selected(self) -> None:
        self._map_refresh_from_form()
        self._map_sync_spinboxes_from_sim()

    def _map_read_coords_from_widgets(self) -> dict[str, tuple[int, int]]:
        d: dict[str, tuple[int, int]] = {}
        ui = kb_config.load_game_config()["ui"]

        def pad3(pairs: list, cfg_key: str) -> list:
            dft = [list(t) for t in ui.get(cfg_key, [[400, 300], [400, 320], [400, 340]])][:3]
            while len(dft) < 3:
                dft.append([400, 300 + len(dft) * 20])
            out = [list(p) for p in pairs][:3]
            while len(out) < 3:
                out.append(list(dft[len(out)]))
            return out

        pp = pad3(_pairs_from_text(self.txt_tree_p.get("1.0", tk.END)), "p_bahce_agac_midbottom")
        for i in range(3):
            d[f"p{i}"] = (int(pp[i][0]), int(pp[i][1]))
        kk = pad3(_pairs_from_text(self.txt_tree_k.get("1.0", tk.END)), "k_bahce_agac_midbottom")
        for i in range(3):
            d[f"k{i}"] = (int(kk[i][0]), int(kk[i][1]))
        tt = pad3(_pairs_from_text(self.txt_tree_t.get("1.0", tk.END)), "t_bahce_agac_midbottom")
        for i in range(3):
            d[f"t{i}"] = (int(tt[i][0]), int(tt[i][1]))
        sp = _pairs_from_text(self.txt_sepet_pos.get("1.0", tk.END))
        dft_sp = [list(p) for p in ui.get("sepet_positions", [[400, 300], [400, 320], [400, 340]])][:3]
        while len(dft_sp) < 3:
            dft_sp.append([400, 300])
        while len(sp) < 3:
            sp.append(list(dft_sp[len(sp)]))
        sp = sp[:3]
        for i in range(3):
            d[f"s{i}"] = (int(sp[i][0]), int(sp[i][1]))
        d["tab_p"] = _one_xy_from_text_widget(self.txt_tab_p)
        d["tab_k"] = _one_xy_from_text_widget(self.txt_tab_k)
        d["tab_t"] = _one_xy_from_text_widget(self.txt_tab_t)
        d["word_pic"] = _one_xy_from_text_widget(self.txt_word_pic)
        return d

    def _map_refresh_from_form(self) -> None:
        if not _HAS_PIL or self._map_canvas is None:
            return
        self._map_coords = self._map_read_coords_from_widgets()
        path = _find_game_background_path()
        c = self._map_canvas
        c.delete("all")
        if not path:
            c.create_text(
                24,
                32,
                anchor=tk.NW,
                fill="#fff",
                font=("Segoe UI", 11),
                text="Arka plan bulunamadı.\nassets/ veya Assets/ içine\nbackground_1280x720.png koyun.",
            )
            self._map_natural = None
            self._map_display = None
            self._map_redraw_markers()
            return
        img = Image.open(path).convert("RGBA")
        nw, nh = img.size
        maxw, maxh = 980, 620
        sc = min(maxw / nw, maxh / nh, 1.0)
        dw, dh = max(1, int(nw * sc)), max(1, int(nh * sc))
        img = img.resize((dw, dh), Image.Resampling.LANCZOS)
        self._map_photo = ImageTk.PhotoImage(img)
        self._map_natural = (nw, nh)
        self._map_display = (dw, dh)
        c.create_image(0, 0, anchor=tk.NW, image=self._map_photo)
        c.config(scrollregion=(0, 0, dw, dh))
        self._map_redraw_markers()

    def _map_on_canvas_click(self, event: tk.Event) -> None:
        if not _HAS_PIL or self._map_listbox is None or not self._map_natural or not self._map_display:
            return
        nw, nh = self._map_natural
        dw, dh = self._map_display
        gx = int(event.x * nw / dw)
        gy = int(event.y * nh / dh)
        gx = max(0, min(nw - 1, gx))
        gy = max(0, min(nh - 1, gy))
        sel = self._map_listbox.curselection()
        if not sel:
            return
        key = self._map_key_order[int(sel[0])]
        self._map_coords[key] = (gx, gy)
        self._map_lbl_xy.config(
            text=f"Oyun: ({gx}, {gy})  —  {_MAP_LABEL_BY_KEY.get(key, key)}  (formaya yazmayı unutmayın)"
        )
        self._map_redraw_markers()

    def _map_on_tree_spin_changed(self) -> None:
        if self._map_tree_syncing or not _HAS_PIL or not hasattr(self, "_map_tree_vars_p"):
            return
        try:
            for i in range(3):
                self._sim_p[i] = max(0, min(2, int(self._map_tree_vars_p[i].get())))
                self._sim_k[i] = max(0, min(2, int(self._map_tree_vars_k[i].get())))
                self._sim_t[i] = max(0, min(2, int(self._map_tree_vars_t[i].get())))
        except (tk.TclError, ValueError):
            return
        self._sim_refresh_header()
        self._map_redraw_markers()

    def _map_sync_spinboxes_from_sim(self) -> None:
        if not _HAS_PIL or not hasattr(self, "_map_tree_vars_p"):
            return
        self._map_tree_syncing = True
        try:
            for i in range(3):
                self._map_tree_vars_p[i].set(self._sim_p[i])
                self._map_tree_vars_k[i].set(self._sim_k[i])
                self._map_tree_vars_t[i].set(self._sim_t[i])
        finally:
            self._map_tree_syncing = False
        if self._map_canvas is not None:
            self._map_redraw_markers()
        if self._sim_game_canvas is not None:
            self._sim_redraw_game_preview()

    def _map_draw_tree_placeholder(
        self, c: tk.Canvas, cx: float, cy: float, *, small: bool, tags: str = "tree_sim"
    ) -> None:
        tw, th = TREE_PREVIEW_SMALL_WH if small else TREE_PREVIEW_BIG_WH
        stem_h = max(10.0, float(th) * 0.14)
        half_w = float(tw) * 0.46
        top_y = cy - float(th)
        stem_top = cy - stem_h
        c.create_polygon(
            cx,
            top_y,
            cx - half_w,
            stem_top,
            cx + half_w,
            stem_top,
            fill="#2e7d32",
            outline="#1b5e20",
            width=2,
            tags=tags,
        )
        trunk_half = max(4.0, float(tw) * 0.07)
        c.create_rectangle(
            cx - trunk_half,
            stem_top,
            cx + trunk_half,
            cy,
            fill="#5d4037",
            outline="",
            tags=tags,
        )

    def _map_place_tree_image(
        self,
        c: tk.Canvas,
        path: str,
        cx: float,
        cy: float,
        *,
        size: tuple[int, int],
        photo_refs: list | None = None,
        tags: str = "tree_sim",
    ) -> None:
        tw, th = size
        refs = photo_refs if photo_refs is not None else self._map_tree_photo_refs
        try:
            im = Image.open(path).convert("RGBA")
            im = im.resize((tw, th), Image.Resampling.LANCZOS)
            ph = ImageTk.PhotoImage(im)
            refs.append(ph)
            c.create_image(cx, cy, anchor=tk.S, image=ph, tags=tags)
        except OSError:
            self._map_draw_tree_placeholder(c, cx, cy, small=size == TREE_PREVIEW_SMALL_WH, tags=tags)

    def _draw_trees_on_preview_canvas(
        self,
        canvas: tk.Canvas,
        coords: dict,
        nw: int,
        nh: int,
        dw: int,
        dh: int,
        photo_refs: list,
        *,
        tags: str = "tree_sim",
    ) -> None:
        small_path, big_path = _find_tree_image_paths()
        for prefix, states in (("p", self._sim_p), ("k", self._sim_k), ("t", self._sim_t)):
            for i in range(3):
                st = states[i]
                if st == 0:
                    continue
                key = f"{prefix}{i}"
                if key not in coords:
                    continue
                gx, gy = coords[key]
                cx = gx * dw / nw
                cy = gy * dh / nh
                if st >= 2:
                    if big_path:
                        self._map_place_tree_image(
                            canvas, big_path, cx, cy, size=TREE_PREVIEW_BIG_WH, photo_refs=photo_refs, tags=tags
                        )
                    else:
                        self._map_draw_tree_placeholder(canvas, cx, cy, small=False, tags=tags)
                else:
                    if small_path:
                        self._map_place_tree_image(
                            canvas, small_path, cx, cy, size=TREE_PREVIEW_SMALL_WH, photo_refs=photo_refs, tags=tags
                        )
                    else:
                        self._map_draw_tree_placeholder(canvas, cx, cy, small=True, tags=tags)

    def _map_draw_tree_overlays(self) -> None:
        if (
            not _HAS_PIL
            or self._map_canvas is None
            or not self._map_natural
            or not self._map_display
            or not hasattr(self, "_map_show_tree_overlay")
        ):
            return
        if not self._map_show_tree_overlay.get():
            return
        c = self._map_canvas
        nw, nh = self._map_natural
        dw, dh = self._map_display
        self._draw_trees_on_preview_canvas(
            c, self._map_coords, nw, nh, dw, dh, self._map_tree_photo_refs, tags="tree_sim"
        )

    def _map_redraw_markers(self) -> None:
        if not _HAS_PIL or self._map_canvas is None or not self._map_natural or not self._map_display:
            return
        c = self._map_canvas
        c.delete("marker")
        c.delete("tree_sim")
        self._map_tree_photo_refs.clear()
        nw, nh = self._map_natural
        dw, dh = self._map_display
        # Önce ağaçlar (oyundaki gibi midbottom), sonra işaretçiler — tıklama noktası görünür kalsın.
        self._map_draw_tree_overlays()
        sel = self._map_listbox.curselection() if self._map_listbox else ()
        sel_key = self._map_key_order[int(sel[0])] if sel else None
        for key in self._map_key_order:
            if key not in self._map_coords:
                continue
            gx, gy = self._map_coords[key]
            cx = gx * dw / nw
            cy = gy * dh / nh
            col = "#00e676" if key == sel_key else "#ff5252"
            r = 7
            c.create_oval(cx - r, cy - r, cx + r, cy + r, outline=col, width=2, tags="marker")
            c.create_line(cx - 12, cy, cx + 12, cy, fill=col, width=1, tags="marker")
            c.create_line(cx, cy - 12, cx, cy + 12, fill=col, width=1, tags="marker")

    def _map_apply_to_form(self) -> None:
        if not _HAS_PIL:
            return
        d = self._map_coords
        try:
            self.txt_tree_p.delete("1.0", tk.END)
            self.txt_tree_p.insert(tk.END, _pairs_to_text([list(d[f"p{i}"]) for i in range(3)]))
            self.txt_tree_k.delete("1.0", tk.END)
            self.txt_tree_k.insert(tk.END, _pairs_to_text([list(d[f"k{i}"]) for i in range(3)]))
            self.txt_tree_t.delete("1.0", tk.END)
            self.txt_tree_t.insert(tk.END, _pairs_to_text([list(d[f"t{i}"]) for i in range(3)]))
            self.txt_sepet_pos.delete("1.0", tk.END)
            self.txt_sepet_pos.insert(tk.END, _pairs_to_text([list(d[f"s{i}"]) for i in range(3)]))
            tx, ty = d["tab_p"]
            self.txt_tab_p.delete("1.0", tk.END)
            self.txt_tab_p.insert(tk.END, f"{tx} {ty}")
            tx, ty = d["tab_k"]
            self.txt_tab_k.delete("1.0", tk.END)
            self.txt_tab_k.insert(tk.END, f"{tx} {ty}")
            tx, ty = d["tab_t"]
            self.txt_tab_t.delete("1.0", tk.END)
            self.txt_tab_t.insert(tk.END, f"{tx} {ty}")
            wx, wy = d["word_pic"]
            self.txt_word_pic.delete("1.0", tk.END)
            self.txt_word_pic.insert(tk.END, f"{wx} {wy}")
        except KeyError as e:
            messagebox.showerror("Eksik nokta", f"Tüm işaretler tanımlı değil: {e}")
            return
        messagebox.showinfo(
            "Güncellendi",
            "Sepet, Bahçe ağaçları ve Tabela sekmelerindeki koordinatlar güncellendi.\n"
            "Kalıcı olması için alttan «Kaydet» ile game_config.json yazın.",
        )

    def run(self) -> None:
        self.root.mainloop()


def main() -> None:
    os.chdir(SCRIPT_DIR)
    kb_config.export_default_config_file()
    AdminApp().run()


if __name__ == "__main__":
    main()
