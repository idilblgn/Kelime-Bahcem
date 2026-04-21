# Kelime Bahçem

Çocuklar için sesli komutla oynanan, **P / K / T** seslerine yönelik eğlenceli bir Türkçe kelime öğrenme oyunu. Oyuncu, ekranda gösterilen kelimeyi mikrofona söyler; doğru söylediğinde ilgili bahçedeki ağaç büyür, yanlış söylediğinde kelime ilgili sepete düşer ve ikinci turda tekrar denenir.

Oyun; **Pygame** tabanlı görsel arayüz, **Vosk** (çevrimdışı) ve **Google Speech Recognition** (çevrimiçi yedek) ile Türkçe ses tanıma, **MP3** ses klipleri ile sesli asistan ve **Tkinter** tabanlı yönetim paneli içerir.

> Bu projenin tasarımında **Ankara Medipol Üniversitesi** öğrencilerinden fikir alınmıştır.

---

## İçindekiler

- [Öne Çıkan Özellikler](#öne-çıkan-özellikler)
- [Ekran Düzeni](#ekran-düzeni)
- [Oyun Akışı](#oyun-akışı)
- [Gereksinimler](#gereksinimler)
- [Kurulum](#kurulum)
- [Çalıştırma](#çalıştırma)
- [Yönetim Paneli](#yönetim-paneli)
- [Klasör Yapısı](#klasör-yapısı)
- [Yapılandırma (`data/game_config.json`)](#yapılandırma-datagame_configjson)
- [Ses Dosyaları](#ses-dosyaları)
- [Kelime Görselleri](#kelime-görselleri)
- [Sorun Giderme](#sorun-giderme)

---

## Öne Çıkan Özellikler

- **3 ses grubu × 6 kelime = 18 kelime:** P sesi, K sesi, T sesi (başta / ortada / sonda).
- **Sesli giriş:** Mikrofon butonuna tıklayıp kelimeyi söyleme.
- **Çevrimdışı Türkçe tanıma:** `vosk-model-small-tr-0.3` modeli. Başarısız olursa Google Speech Recognition’a düşer.
- **Canlı animasyonlar:** Doğru cevapta ağaç belirir ve büyür, yanlış cevapta kelime görseli sepete fırlar.
- **İki tur:** İlk tur tüm kelimeleri sorar; yanlış söylenenler ikinci turda tekrar sorulur.
- **Konuşan asistan:** Ses çalarken ağız animasyonu `pygame.mixer.music` ile senkron çalışır.
- **Oyun sonu özeti:** Söylenemeyen kelimeler, ait oldukları sepete tıklanarak bildirim panelinde görülür.
- **Yönetim paneli (Tkinter):** Kelime listesi, özel eşleşmeler, harita koordinatları ve bildirim paneli metni üzerinde değişiklik yapılabilir.

## Ekran Düzeni

- **Sol bahçe (P sesi):** 3 ağaç, önünde 1 sepet.
- **Sağ bahçe (K sesi):** 3 ağaç, önünde 1 sepet.
- **Alt bahçe (T sesi):** 3 ağaç, önünde 1 sepet.
- **Sol altta:** Konuşan yardımcı asistan.
- **Sağ üstte:** Geri (ana menü) butonu.
- **Sağ altta:** Mikrofon butonu.
- **Üst ortada:** O anki kelimenin görseli.

## Oyun Akışı

1. Menüde **Başlat**’a tıklanır.
2. Asistan oyunu ve kuralları anlatan intro sesini çalar.
3. Sırayla kelime söylenir:
   - **Doğru** cevapta: ilgili bahçede sıradaki ağaç büyür, `dogru_cevap` sesi çalar.
   - **Yanlış** cevapta: kelime görseli ilgili sepete doğru uçar, `yanlis_cevap` sesi çalar ve kelime 2. tura saklanır.
   - **Ses algılanamazsa**: `seni_duyamadim` sesi çalar ve kelime tekrar sorulur.
4. 1. tur sonunda yanlış kalan kelimeler 2. turda tek sefer daha sorulur.
5. Oyun bittiğinde **sepetlere tıklanarak** söylenemeyen kelimeler listesi görülebilir. **Geri** düğmesi ana menüye döndürür.

## Gereksinimler

- **Python 3.10+** (Windows için hazırlanmıştır; macOS / Linux’ta da çalışır)
- **Mikrofon** (ses girişi için)
- **İnternet** (yalnızca Google fallback için; Vosk çevrimdışı çalışır)

### Python Paketleri

`requirements.txt` içindeki paketler:

```
pygame>=2.5.0
mutagen>=1.47
Pillow>=10.0.0
```

Ek olarak ses tanıma için şunlar da gereklidir (kurulumu aşağıda):

- `SpeechRecognition`
- `vosk`
- `PyAudio` (mikrofon için; Windows’ta genellikle tekerlek (wheel) hazırdır)

## Kurulum

```bash
git clone <repo-url>
cd "Kelime Bahçem"

python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
pip install SpeechRecognition vosk pyaudio
```

> **Not:** Windows’ta `pyaudio` kurulumunda hata alırsanız `pip install pipwin && pipwin install pyaudio` komutunu deneyebilirsiniz.

### Vosk Türkçe Modeli

Proje, köksüzdeki `vosk-model-small-tr-0.3/` klasörü içinde Türkçe küçük modeli kullanır. Model yoksa [Vosk Models](https://alphacephei.com/vosk/models) sayfasından `vosk-model-small-tr-0.3` indirilip proje köküne çıkarılmalıdır. Beklenen yapı:

```
Kelime Bahçem/
└── vosk-model-small-tr-0.3/
    └── vosk-model-small-tr-0.3/
        ├── am/
        ├── conf/
        └── ...
```

## Çalıştırma

```bash
python main.py
```

İlk çalıştırmada `data/game_config.json` otomatik oluşturulur.

## Yönetim Paneli

Oyun yapılandırmasını (kelime listesi, özel eşleşmeler, sepet/ağaç/tabela koordinatları, bildirim paneli metni vb.) grafiksel olarak düzenlemek için:

```bash
python admin_panel.py
```

Değişiklikler `data/game_config.json` dosyasına kaydedilir. Oyun yeniden başlatıldığında yeni ayarlar okunur.

## Klasör Yapısı

```
Kelime Bahçem/
├── main.py                 # Oyun giriş noktası (Pygame)
├── game_logic.py           # Kelime listesi, görsel yolu çözümü, doğrulama
├── kb_config.py            # game_config.json yükleme / kaydetme
├── speech.py               # MP3 çalma, sesli asistan, klip yönetimi
├── ses_yollari.py          # Sabit ses dosyası yolları
├── listen.py               # Mikrofon + Vosk/Google ses tanıma
├── admin_panel.py          # Tkinter yönetim paneli
├── button_find.py          # UI koordinat yardımcıları
├── requirements.txt
├── data/
│   ├── game_config.json    # Oyun ayarları (ilk çalıştırmada oluşur)
│   └── speech_audio.json   # Ses klibi manifesti
├── Assets/
│   ├── background_1280x720.png
│   ├── Baslat.png, Cıkıs.png, geri_butonu.png, mikrofon.png
│   ├── yardımcı_asistan1.png / yardımcı_asistan2.png (ağız açık / kapalı)
│   ├── küçük_ağaç.png, büyük_ağaç.png
│   ├── sepet.png, bildirim_paneli.png
│   ├── p_sesi_tabela.png, k_sesi_tabela.png, t_sesi_tabela.png
│   ├── fonts/              # UI yazı tipi (.ttf / .otf)
│   ├── ses_dosyalari/      # Asistan ve kelime MP3 sesleri
│   ├── p sesi/{başta,ortada,sonda}/<kelime>.png
│   ├── k sesi/{başta,ortada,sonda}/<kelime>.png
│   └── t sesi/{başta,ortada,sonda}/<kelime>.png
└── vosk-model-small-tr-0.3/
    └── vosk-model-small-tr-0.3/...
```

## Yapılandırma (`data/game_config.json`)

Önemli alanlar:

- `words`: Oyun sırasında sorulacak kelimelerin listesi (varsayılan 18 kelime).
- `word_image_location`: Her kelimenin görselinin hangi ses klasöründe ve konumda (`başta`/`ortada`/`sonda`) olduğu.
- `special_matches`: Bir kelime için doğru sayılacak alternatif tanıma sonuçları (örn. `"lapa": ["lafa"]`, `"baykuş": ["bay kuş"]`). Ses tanıma modelinin küçük yanlışlarını esnetmek için kullanılır.
- `ui`:
  - `sepet_positions`, `p_bahce_agac_midbottom`, `k_bahce_agac_midbottom`, `t_bahce_agac_midbottom`: Ekran üzerindeki sepet ve ağaç koordinatları.
  - `tabela_*_midbottom`: Her ses bahçesinin tabela konumu.
  - `word_picture_topleft`: Kelime görselinin ekrandaki köşe konumu.
  - `tree_grow_duration_ms`, `basket_throw_duration_ms`, `button_pulse_duration_ms`: Animasyon süreleri.
  - `tree_image_small`, `tree_image_big`: Özel ağaç PNG yolu (boş bırakılırsa varsayılan dosya adları kullanılır).

## Ses Dosyaları

Sesler `Assets/ses_dosyalari/` altında **MP3** olarak beklenir. Sabit yollar `ses_yollari.py` içinde; manifest `data/speech_audio.json` içinden okunur.

Sistem sesleri (`ses_yollari.SISTEM_SESLERI`):

| Klip | Dosya |
| --- | --- |
| intro | `kelime_bahçem_intro.mp3` |
| kelimemiz | `Kelimemiz.mp3` |
| dogru | `çok_güzel_söyledin.mp3` (alternatifleri varsa rastgele seçilir) |
| yanlis | `cevabın_doğru_değil.mp3` |
| geri_gidiyor | `geri_gidiyor.mp3` |
| duyamadim | `Seni_duyamadım.mp3` |
| yanlis_kelimeler | `Şimdi_yanlış_söylediğin_kelimeleri.mp3` |
| tamamlandi | `Harikasın_tüm_kelimeleri_tamamladın.mp3` |
| oyun_bitti | `oyun_bitti.mp3` |
| p_k, k_t | Bahçeler arası geçiş sesleri |

Menü arka plan sesi için `Assets/ses_dosyalari/kuş_sesi.mp3` (ASCII yedek: `kus_sesi.mp3`).

Her kelime için kelime sesi: `Assets/ses_dosyalari/<kelime>.mp3`.

## Kelime Görselleri

Her kelime için görsel şu desene göre aranır:

```
Assets/<ses klasörü>/<konum>/<kelime>.<png|jpg|jpeg|webp>
```

- `<ses klasörü>`: `p sesi`, `k sesi` veya `t sesi`
- `<konum>`: `başta`, `ortada`, `sonda` (ASCII yedek: `basta`)
- `<kelime>`: Türkçe karakterli (`patates`) veya ASCII’ye katlanmış (`patates`) ad kabul edilir.

Örnek:

```
Assets/p sesi/başta/patates.png
Assets/k sesi/ortada/baykuş.png
Assets/t sesi/sonda/emanet.png
```

## Sorun Giderme

- **Ses çıkmıyor / “Menü arka plan sesi çalınamadı” uyarısı:** `Assets/ses_dosyalari/` altında ilgili MP3’ün bulunduğundan emin olun. `mutagen` paketi yüklü değilse süre tahmini kısıtlanır ama çalma çalışmalıdır.
- **Mikrofon tanınmıyor / `listen_once` sürekli `None` dönüyor:** `pyaudio` kurulumunu ve mikrofon izinlerini (Windows: *Ayarlar → Gizlilik → Mikrofon*) kontrol edin.
- **Kelime doğru söylendiği halde yanlış sayılıyor:** `data/game_config.json` içindeki `special_matches` alanına, tanıma motorunun döndürdüğü yakın varyantı ekleyin.
- **Görsel bulunamadı hataları (`... bulunamadi ...`):** Dosyanın adını ve klasör konumunu kontrol edin. Türkçe karakter kullanılamıyorsa ASCII yedek adlar (örn. `kucuk_agac.png`) da kabul edilir.
- **Vosk modeli bulunamıyor:** `vosk-model-small-tr-0.3/vosk-model-small-tr-0.3/` iç içe klasör yapısına dikkat edin.
- **Pencere boyutu / ekran öğeleri yanlış yerde:** `admin_panel.py` → *Harita* sekmesinden koordinatları düzeltin ve kaydedin.

---

## Teşekkür

Projenin içerik ve tasarım aşamasında görüşleriyle katkı sağlayan **Ankara Medipol Üniversitesi** öğrencilerine teşekkür ederiz.

---

İyi oyunlar!
