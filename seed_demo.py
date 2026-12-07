#!/usr/bin/env python3
"""Tanıtım (demo) kurulumunu hazırlar veya sıfırlar.

Sistem aynı koddan birden çok bağımsız kurulum olarak çalışabilir; her
kurulumun kendi klasörü ve kendi veritabanı vardır (deploy/setup-instance.sh).
Bu betik, bir kurulumu müşteriye gösterilecek hâle getirir: içindeki her şeyi
siler, demo hesabını açar ve isteğe bağlı olarak birkaç örnek kayıt bırakır.

Kullanım (kurulumun kendi klasöründe çalıştırılır):

    python3 seed_demo.py                    # örnek verilerle hazırla
    python3 seed_demo.py --empty            # tamamen boş, sadece demo hesabı
    python3 seed_demo.py --lang en          # arayüz dili (ro / en / tr / zh)
    python3 seed_demo.py --email a@b.com --password Parola123

DİKKAT: Çalıştırıldığı kurulumdaki TÜM verileri siler. Gerçek kurulumda
asla çalıştırmayın; betik bunu önlemek için DEMO_MODE=1 arar.
"""

import argparse
import json
import os
import shutil
import sqlite3
import sys

import config
import db.factory as fdb
import db.users as udb


# ─────────────────────────── örnek veriler ───────────────────────────
# Bilerek yalın ve markasız: müşteri kendi ürünlerini girecek, bunlar
# yalnızca sistemin nasıl göründüğünü göstermek için duruyor.

CATEGORIES = [
    # (tr, en, ro, hat yapılabilir mi)
    ("CNC İşleme",      "CNC Machining",    "Prelucrare CNC",     1),
    ("Kenar Bantlama",  "Edge Banding",     "Aplicare cant",      1),
    ("Presleme",        "Pressing",         "Presare",            0),
]

MODELS = [
    dict(cat="CNC İşleme", price=48500, currency="EUR",
         tr=("CNC Router 2100", "Mobilya üretimi için 3 eksenli CNC işleme merkezi."),
         en=("CNC Router 2100", "3-axis CNC machining centre for furniture production."),
         ro=("Router CNC 2100", "Centru de prelucrare CNC cu 3 axe pentru producția de mobilier."),
         specs=[("Çalışma alanı", "2100 x 1300 mm", "Working area: 2100 x 1300 mm",
                 "Suprafață de lucru: 2100 x 1300 mm"),
                ("Spindle gücü", "9 kW", "Spindle power: 9 kW", "Putere electromandrină: 9 kW"),
                ("Hızlı ilerleme", "60 m/dak", "Rapid traverse: 60 m/min",
                 "Avans rapid: 60 m/min"),
                ("Ağırlık", "2400 kg", "Weight: 2400 kg", "Greutate: 2400 kg")]),
    dict(cat="Kenar Bantlama", price=27900, currency="EUR",
         tr=("Kenar Bantlama KB-450", "Otomatik yapıştırma ve zımpara üniteli kenar bantlama makinesi."),
         en=("Edge Bander KB-450", "Edge banding machine with automatic gluing and sanding units."),
         ro=("Mașină de aplicat cant KB-450", "Mașină de aplicat cant cu unități automate de încleiere și șlefuire."),
         specs=[("Bant kalınlığı", "0,4 – 3 mm", "Banding thickness: 0.4 – 3 mm",
                 "Grosime cant: 0,4 – 3 mm"),
                ("İlerleme hızı", "18 m/dak", "Feed speed: 18 m/min", "Viteză de avans: 18 m/min"),
                ("Isıtma gücü", "6 kW", "Heating power: 6 kW", "Putere de încălzire: 6 kW")]),
    dict(cat="Presleme", price=19500, currency="EUR",
         tr=("Membran Pres MP-2700", "Vakumlu membran pres, çift tablalı."),
         en=("Membrane Press MP-2700", "Vacuum membrane press, double table."),
         ro=("Presă cu membrană MP-2700", "Presă cu membrană în vid, cu masă dublă."),
         specs=[("Tabla ölçüsü", "2700 x 1300 mm", "Table size: 2700 x 1300 mm",
                 "Dimensiune masă: 2700 x 1300 mm"),
                ("Isıtma", "Kızılötesi", "Heating: Infrared", "Încălzire: cu infraroșu")]),
]

OPTIONS = [
    (("Toz Emiş Ünitesi", "Makine üstü toz ve talaş emiş sistemi."),
     ("Dust Extraction Unit", "On-board dust and chip extraction system."),
     ("Unitate de aspirație praf", "Sistem de aspirație a prafului și așchiilor montat pe mașină."),
     2400, "EUR"),
    (("Otomatik Yağlama", "Lineer kızaklar için merkezi otomatik yağlama."),
     ("Automatic Lubrication", "Central automatic lubrication for linear guides."),
     ("Lubrifiere automată", "Lubrifiere automată centralizată pentru ghidaje liniare."),
     950, "EUR"),
    (("Vakum Pompası 250 m³/s", "Yüksek kapasiteli kuru tip vakum pompası."),
     ("Vacuum Pump 250 m³/s", "High-capacity dry-type vacuum pump."),
     ("Pompă de vid 250 m³/s", "Pompă de vid de tip uscat, de mare capacitate."),
     3800, "EUR"),
    (("Barkod Okuyucu", "Parça takibi için el tipi barkod okuyucu."),
     ("Barcode Scanner", "Handheld barcode scanner for part tracking."),
     ("Scaner coduri de bare", "Scaner portabil de coduri de bare pentru urmărirea pieselor."),
     600, "EUR"),
]

CUSTOMERS = [
    dict(name="Demo Mobila SRL", contact_person="Andrei Popescu",
         email="contact@demo-mobila.ro", phone="+40 721 000 001",
         city="București", country="România", currency="EUR"),
    dict(name="Demo Woodworks Ltd.", contact_person="John Carter",
         email="sales@demo-woodworks.com", phone="+44 20 0000 0002",
         city="Manchester", country="United Kingdom", currency="EUR"),
]


def _specs_json(rows, idx):
    """Teknik özellik listesini ilgili dilin JSON'una çevirir."""
    return json.dumps(
        [{"title": r[0], "desc": r[idx], "img": "", "line": False} for r in rows],
        ensure_ascii=False)


# ─────────────────────────────── işlemler ───────────────────────────────

def wipe():
    """Kurulumdaki bütün verileri siler: veritabanları ve yüklenen dosyalar."""
    for path in (config.FACTORY_DB, config.USERS_DB):
        for suffix in ("", "-wal", "-shm"):
            f = path + suffix
            if os.path.exists(f):
                os.remove(f)
    for d in (config.IMAGES_DIR, config.CONTRACTS_DIR, config.DOCS_DIR,
              os.path.join(config.DATA_DIR, "service"),
              os.path.join(config.DATA_DIR, "parametric")):
        if os.path.isdir(d):
            shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d, exist_ok=True)


def seed(with_samples: bool, lang: str, company_name: str):
    fdb.init()
    udb.init()

    fdb.save_company(company_name=company_name, address="", phone="",
                     website="", tax_id="", email="")

    # Yönetici hesabının dili kurulumun diline çekilir
    admin = udb.get_admin()
    if admin:
        udb.update_profile(admin["id"], lang=lang)

    if not with_samples:
        return {"categories": 0, "models": 0, "options": 0, "customers": 0}

    cat_ids = {}
    for tr, en, ro, is_line in CATEGORIES:
        fdb.add_cat(tr, "", name_en=en, name_zh="", is_line_capable=is_line, name_ro=ro)
    for c in fdb.get_cats():
        cat_ids[c["name"]] = c["id"]

    for m in MODELS:
        fdb.add_model(
            name=m["tr"][0], description=m["tr"][1],
            name_en=m["en"][0], description_en=m["en"][1],
            name_ro=m["ro"][0], description_ro=m["ro"][1],
            specs=_specs_json(m["specs"], 1),
            specs_en=_specs_json(m["specs"], 2),
            specs_ro=_specs_json(m["specs"], 3),
            category_id=cat_ids.get(m["cat"]),
            base_price=m["price"], currency=m["currency"],
            is_line=0, line_configs="2,3,4", catalog_sort=999,
        )

    for tr, en, ro, price, cur in OPTIONS:
        fdb.add_option(
            name=tr[0], description=tr[1],
            name_en=en[0], description_en=en[1],
            name_ro=ro[0], description_ro=ro[1],
            price=price, currency=cur, scope="GLOBAL", qty_type="MANUAL",
        )

    for c in CUSTOMERS:
        fdb.add_customer(**c)

    return {"categories": len(CATEGORIES), "models": len(MODELS),
            "options": len(OPTIONS), "customers": len(CUSTOMERS)}


def main():
    ap = argparse.ArgumentParser(description="Tanıtım kurulumunu hazırlar/sıfırlar.")
    ap.add_argument("--empty", action="store_true",
                    help="örnek kayıt ekleme, sadece boş sistem ve demo hesabı")
    ap.add_argument("--lang", default=os.getenv("DEFAULT_LANG", "ro"),
                    choices=["tr", "en", "zh", "ro"], help="arayüz dili")
    ap.add_argument("--email", default=os.getenv("DEMO_EMAIL") or os.getenv("ADMIN_EMAIL", ""),
                    help="demo yönetici e-postası")
    ap.add_argument("--password", default=os.getenv("DEMO_PASS") or os.getenv("ADMIN_PASS", ""),
                    help="demo yönetici şifresi")
    ap.add_argument("--company", default=os.getenv("ADMIN_COMPANY", "Demo"),
                    help="giriş ekranında görünecek ad")
    ap.add_argument("--force", action="store_true",
                    help="DEMO_MODE kapalı olsa da çalıştır (dikkatli kullanın)")
    a = ap.parse_args()

    if not config.DEMO_MODE and not a.force:
        sys.exit("DEMO_MODE kapalı. Bu betik bütün verileri siler; gerçek kurulumda\n"
                 "çalıştırılmasın diye yalnızca DEMO_MODE=1 ile çalışır.\n"
                 "Gerçekten istiyorsanız --force ekleyin.")
    if not a.email or not a.password:
        sys.exit("Demo hesabı için --email ve --password verin "
                 "(ya da DEMO_EMAIL / DEMO_PASS ortam değişkenlerini ayarlayın).")

    print(f"Veri klasörü : {config.DATA_DIR}")
    print("Tüm veriler siliniyor...")
    wipe()

    # Hesap, init() sırasında ADMIN_EMAIL/ADMIN_PASS ile açılıyor.
    os.environ["ADMIN_EMAIL"] = a.email
    os.environ["ADMIN_PASS"] = a.password
    os.environ["ADMIN_COMPANY"] = a.company
    import importlib
    importlib.reload(config)
    importlib.reload(udb)
    importlib.reload(fdb)

    counts = seed(not a.empty, a.lang, a.company)

    print("Hazır.")
    print(f"  Giriş     : {a.email}")
    print(f"  Şifre     : {a.password}")
    print(f"  Dil       : {a.lang}")
    if counts["models"]:
        print(f"  Örnek veri: {counts['categories']} kategori, {counts['models']} model, "
              f"{counts['options']} opsiyon, {counts['customers']} müşteri")
    else:
        print("  Örnek veri: yok (boş kurulum)")


if __name__ == "__main__":
    main()
