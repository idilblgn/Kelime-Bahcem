"""Sabit ses yolları — proje köküne göre göreli; sesler ``Assets/ses_dosyalari`` altında."""

SISTEM_SESLERI = {
    "intro": "Assets/ses_dosyalari/kelime_bahçem_intro.mp3",
    "kelimemiz": "Assets/ses_dosyalari/Kelimemiz.mp3",
    # dogru_cevap: speech.py diskte bulunan harika_söyledin / çok_güzel_söyledin / süper_başardın arasından rastgele seçer; hiçbiri yoksa bu yol kullanılır.
    "dogru": "Assets/ses_dosyalari/çok_güzel_söyledin.mp3",
    "yanlis": "Assets/ses_dosyalari/cevabın_doğru_değil.mp3",
    "geri_gidiyor": "Assets/ses_dosyalari/geri_gidiyor.mp3",
    "duyamadim": "Assets/ses_dosyalari/Seni_duyamadım.mp3",
    "yanlis_kelimeler": "Assets/ses_dosyalari/Şimdi_yanlış_söylediğin_kelimeleri.mp3",
    "tamamlandi": "Assets/ses_dosyalari/Harikasın_tüm_kelimeleri_tamamladın.mp3",
    "oyun_bitti": "Assets/ses_dosyalari/oyun_bitti.mp3",
    # Bahçe geçişleri: `words` listesinde her 6 kelimeden sonra (1. tur, doğru cevap sonrası).
    "p_k": "Assets/ses_dosyalari/p_k.mp3",
    "k_t": "Assets/ses_dosyalari/k_t.mp3",
}

KELIME_SESLERI = {
    "balık": "Assets/ses_dosyalari/balık.mp3",
    "baykuş": "Assets/ses_dosyalari/baykuş.mp3",
    "ceket": "Assets/ses_dosyalari/ceket.mp3",
    "çatal": "Assets/ses_dosyalari/çatal.mp3",
    "dolap": "Assets/ses_dosyalari/dolap.mp3",
    "emanet": "Assets/ses_dosyalari/emanet.mp3",
    "ıspanak": "Assets/ses_dosyalari/ıspanak.mp3",
    "kahvaltı": "Assets/ses_dosyalari/kahvaltı.mp3",
    "kamyon": "Assets/ses_dosyalari/kamyon.mp3",
    "kaplumbağa": "Assets/ses_dosyalari/kaplumbağa.mp3",
    "kitap": "Assets/ses_dosyalari/kitap.mp3",
    "lapa": "Assets/ses_dosyalari/lapa.mp3",
    "pasta": "Assets/ses_dosyalari/pasta.mp3",
    "patates": "Assets/ses_dosyalari/patates.mp3",
    "salıncak": "Assets/ses_dosyalari/salıncak.mp3",
    "tabaka": "Assets/ses_dosyalari/tabaka.mp3",
    "takvim": "Assets/ses_dosyalari/takvim.mp3",
    "timsah": "Assets/ses_dosyalari/timsah.mp3",
}

# main.py clip_id -> SISTEM_SESLERI anahtarı
CLIP_ID_TO_SISTEM = {
    "intro": "intro",
    "seni_duyamadim": "duyamadim",
    "dogru_cevap": "dogru",
    "yanlis_cevap": "yanlis",
    "geri_gidiyor": "geri_gidiyor",
    "tum_kelimeler": "tamamlandi",
    "ikinci_tur": "yanlis_kelimeler",
    "oyun_bitti": "oyun_bitti",
    "p_k": "p_k",
    "k_t": "k_t",
}
