# Tanıtım Videoları

`record_promo.py`, çalışan sistemin arayüzünü gezerek tanıtım videosu kaydeder.
Ekranda hareket eden bir imleç, tıklama efekti, Türkçe altyazılar ve açılış/kapanış
kartları videoya gömülür. Sahte ekran görüntüsü değildir — gerçek sistemin kaydıdır.

## Çalıştırma

```bash
pip install playwright imageio-ffmpeg
python3 -m playwright install chromium

python3 promo/record_promo.py https://panel.firmaniz.com kullanici@firma.com 'SIFRE' ./promo_out
```

Beşinci parametre olarak bir parametrik kesim işinin numarasını verirseniz
3B döndürme sahnesi de eklenir:

```bash
python3 promo/record_promo.py https://panel.firmaniz.com kullanici@firma.com 'SIFRE' ./promo_out 12
```

Çıktı `promo_out/` içine `.webm` olarak düşer. MP4'e çevirmek için:

```bash
FF=$(python3 -c "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())")
$FF -i promo_out/*.webm -vf "scale=1920:1080:flags=lanczos,fps=30" \
    -c:v libx264 -preset slow -crf 20 -pix_fmt yuv420p -movflags +faststart tanitim.mp4
```

## Dikkat

- Kayıt sırasında sistemde **gerçek bir teklif oluşur**. Video bittikten sonra
  o teklifi silebilirsiniz.
- Kendi sunucunuzda çalıştırırsanız video sizin logonuz, makineleriniz ve
  müşterilerinizle oluşur. Müşteri adları videoda görüneceği için, paylaşmadan
  önce isimleri kontrol edin.
- Video sessizdir; müzik/seslendirme eklemek isterseniz montaj programında ekleyin.

## Sahne akışı

Açılış kartı → giriş → müşteri seç → makine seç → opsiyonlar (fiyat canlı güncellenir)
→ teslim bilgileri → teklif hazır → belgeler → müşteri self-servis yapılandırıcı
→ servis talebi → parametrik kesim 3B → kapanış kartı.

Sahneleri, altyazıları ve süreleri `record_promo.py` içindeki `main()` fonksiyonundan
düzenleyebilirsiniz.


---

# Çince Yönetim Eğitimi — `record_admin_zh.py`

Sıfırdan ürün kataloğu kurmayı anlatan **Çince** eğitim videosu:
kategori → opsiyon → özellik kütüphanesi → makine modeli.

```bash
python3 promo/record_admin_zh.py http://127.0.0.1:8899 admin@ornek.com 'SIFRE' ./promo_zh
```

Çıktı: `promo_zh/admin_tutorial_zh.mp4` (1920×1080, 30 fps, ~2 dk).

Video arayüzü otomatik olarak Çince'ye çevirir; altyazılar ve açılış/kapanış
kartları da Çince'dir.

## Dikkat

- Kayıt sırasında sistemde **gerçek kayıtlar oluşur**: bir kategori, bir
  opsiyon, bir kütüphane özelliği ve bir makine modeli. **Tanıtım
  kurulumunda çalıştırın** (bkz. `deploy/DEMO.md`); gerçek kurulumda
  çalıştırırsanız video bittikten sonra bu kayıtları silin.
- Makine, opsiyon ve özellik adları sizin verinizdir; videoda göründüğü için
  paylaşmadan önce kontrol edin.

## Ortak altyapı — `_studio.py`

İmleç, tıklama efekti, altyazı ve tam ekran kart katmanı ile `Director`
burada. Yazı tipi yığınında CJK fontları da var (Çince altyazılar kutu
olarak çıkmaz).

Ekran kaydı için Playwright'ın kendi video kaydı (`record_video_dir`)
kullanılmıyor — bazı ortamlarda sessizce boş çıkıyor. Bunun yerine
`FrameRecorder` kareleri ekran görüntüsü olarak yakalar ve her karenin
gerçek zaman damgasıyla ffmpeg'in concat çözücüsünde birleştirir; hız
sapması olmaz.
