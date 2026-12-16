"""Teklif sistemi tanıtım videosu — gerçek arayüzün ekran kaydı.

Kullanım:
    python3 record_promo.py <taban_url> <kullanici> <sifre> <cikti_klasoru>

Kendi sunucunuzda kendi verinizle çalıştırırsanız video sizin
makineleriniz ve logonuzla oluşur.
"""
import asyncio, os, sys
from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8899"
USER = sys.argv[2] if len(sys.argv) > 2 else "admin@example.com"
PASS = sys.argv[3] if len(sys.argv) > 3 else "Admin123!"
OUT = sys.argv[4] if len(sys.argv) > 4 else "/tmp/promo"
PJOB = sys.argv[5] if len(sys.argv) > 5 else ""
from _studio import OVERLAY, Director, VW, VH, find_chrome, to_mp4  # noqa: E402

CHROME = find_chrome()


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as pw:
        br = await pw.chromium.launch(executable_path=CHROME,
                                      args=["--force-device-scale-factor=1"])
        ctx = await br.new_context(viewport={"width": VW, "height": VH},
                                   record_video_dir=OUT,
                                   record_video_size={"width": VW, "height": VH},
                                   locale="tr-TR")
        await ctx.add_init_script(OVERLAY)
        pg = await ctx.new_page()
        d = Director(pg, BASE)

        # ══ AÇILIŞ ══
        await pg.goto(BASE + "/login", wait_until="networkidle")
        await d.card("B2B Teklif Sistemi", "Teklif hazırlamak\nartık dakikalar sürüyor",
                     "Makine satışınızın tamamı tek panelde",
                     ["Hızlı teklif", "Otomatik PDF", "Müşteri self-servis"], 4200)

        # ══ 1 · GİRİŞ ══
        await d.say("Panele girin", "Bayileriniz ve üreticileriniz de aynı sistemde", "1")
        await d.hold(900)
        await d.type_in("input[name=email]", USER, 42)
        await d.type_in("input[name=password]", PASS, 42)
        await d.click("button[type=submit]", 1500)
        await pg.wait_for_load_state("networkidle")

        # ══ 2 · TEKLİF SİHİRBAZI ══
        await d.goto("/offers/new")
        await d.say("Müşteriyi seçin", "Kayıtlı müşteri ya da anında yeni kayıt", "2")
        await d.hold(1100)
        await d.to("#wCustomerId")
        await pg.select_option("#wCustomerId", index=1)
        await d.hold(1000)
        await d.click("#wstep1 button.btn-primary", 900)

        await d.say("Makineyi seçin", "Fiyatlar listede, arama yok, hesap yok", "3")
        await d.hold(1400)
        await d.scroll(260, 14, 22)
        await d.hold(700)
        await d.click(".model-card", 1200)
        await d.quiet()
        await d.hold(500)
        await d.click("#wstep2 button.btn-primary", 1000)

        await d.say("Opsiyonları işaretleyin", "Toplam tutar anında güncellenir", "4")
        await d.hold(1100)
        for sel in [".option-row:nth-of-type(1) input[type=checkbox]",
                    ".option-row:nth-of-type(2) input[type=checkbox]",
                    ".option-row:nth-of-type(4) input[type=checkbox]"]:
            await d.click(sel, 780)
        await d.hold(1100)
        await d.click("#wstep3 button.btn-primary", 1000)

        await d.say("Teslim ve ödeme", "Son adım — ve teklif hazır", "5")
        await d.hold(900)
        await d.type_in("#wDeliveryTime", "90 gün", 62)
        await d.type_in("#wDeliveryMethod", "Alıcı fabrikasına teslim", 32)
        await d.hold(700)
        await d.quiet()
        await d.click("#wstep4 button[type=submit]", 2600)
        await pg.wait_for_load_state("networkidle")

        # ══ 3 · TEKLİF HAZIR ══
        await d.say("Teklif hazır", "Baştan sona bir dakikadan kısa", "✓")
        await d.hold(2200)
        await d.scroll(420, 20, 26)
        await d.hold(1500)
        await d.scroll(-420, 16, 20)
        await d.quiet()
        await d.hold(500)

        # ══ 4 · BELGELER ══
        await d.say("Tek tıkla profesyonel belgeler",
                    "Teklif PDF · Ürün kataloğu · Teknik özellikler · Instagram görseli")
        await d.hold(1300)
        for sel in ['a[href$="/pdf-view"]', 'a[href$="/catalog-pdf"]',
                    'a[href$="/teknik-pdf"]', 'a[href$="/social-card"]']:
            await d.to(sel, 460)
            await d.hold(620)
        await d.hold(700)
        await d.quiet()

        # ══ 5 · MÜŞTERİ SELF-SERVİS ══
        await d.goto("/teklif-al")
        await d.say("Müşteriniz kendi makinesini kursun",
                    "Üyelik yok — talep doğrudan panelinize düşer", "+")
        await d.hold(1900)
        await d.scroll(300, 14, 24)
        await d.hold(900)
        try:
            await d.click(".pq-model-card", 900)
            await d.click("#pqStep1Next", 1800)
            await d.say("Seçenekleri kendisi işaretler",
                        "Fiyat görünmez — talep size gelir", "+")
            await d.hold(1900)
            await d.scroll(300, 14, 24)
            await d.hold(1300)
        except Exception:
            await d.hold(1200)
        await d.quiet()

        # ══ 6 · SERVİS TALEBİ ══
        await d.goto("/servis-talebi")
        await d.say("Arıza bildirimi de burada",
                    "Müşteri fotoğrafıyla bildirir, panelde takip edersiniz", "+")
        await d.hold(2000)
        await d.scroll(340, 16, 24)
        await d.hold(1600)
        await d.quiet()

        # ══ 7 · PARAMETRİK KESİM (3B) ══
        if PJOB:
            await d.goto(f"/parametric/{PJOB}")
            await d.say("Ve dahası: parametrik kesim",
                        "Resimden 3B panele, CNC'ye hazır DXF çıktısı", "+")
            await d.hold(2400)
            box = await pg.query_selector("#p3dCanvas")
            if box:
                b = await box.bounding_box()
                cx, cy = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
                await pg.mouse.move(cx, cy, steps=14)
                await pg.mouse.down()
                for i in range(46):                       # fareyle döndürme
                    await pg.mouse.move(cx + i * 7, cy - i * 1.6, steps=1)
                    await d.hold(26)
                await pg.mouse.up()
                await d.hold(1500)
            await d.quiet()
            await d.hold(400)

        # ══ KAPANIŞ ══
        await d.card("Tek panel, tüm süreç",
                     "Daha hızlı teklif,\ndaha çok satış",
                     "Teklif · Sipariş · Üretim takibi · Cari · Servis",
                     ["Dakikalar içinde teklif", "Otomatik belgeler",
                      "7/24 müşteri self-servis"], 4800)

        await ctx.close()
        await br.close()
    print("kayıt tamam →", OUT)


asyncio.run(main())
