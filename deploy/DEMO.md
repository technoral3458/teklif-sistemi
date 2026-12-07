# Tanıtım (demo) kurulumu

Sistem aynı koddan birden çok **bağımsız kurulum** olarak çalıştırılabilir.
Her kurulumun kendi klasörü, kendi veritabanı, kendi yüklenen dosyaları, kendi
portu ve kendi servisi vardır. Kurulumlar birbirinin verisini göremez — ayrım
kod içinde değil, dosya sisteminde yapılır. Gerçek kurulum (`/opt/teklif-sistemi`)
hiç etkilenmez.

## 1. Yeni kurulum açma

```bash
cd /opt/teklif-sistemi
bash deploy/setup-instance.sh demo 8502
```

Bu komut:
- `/opt/teklif-demo` klasörüne kodu klonlar, sanal ortamı kurar
- `ersanb2b-demo` servisini 8502 portunda başlatır
- Kuruluma **kendine ait bir oturum anahtarı** üretir

## 2. Ayarları yapma

`/etc/systemd/system/ersanb2b-demo.service` dosyasını açıp düzenleyin:

```ini
Environment=ADMIN_EMAIL=demo@firmaniz.com
Environment=ADMIN_PASS=BuradaGucluBirSifre
Environment=ADMIN_COMPANY=Demo B2B
Environment=DEMO_MODE=1
Environment=DEMO_EMAIL=demo@firmaniz.com
Environment=DEMO_PASS=BuradaGucluBirSifre
Environment=DEFAULT_LANG=ro
```

| Ayar | Ne işe yarar |
|---|---|
| `DEMO_MODE=1` | Her sayfanın üstünde turuncu **DEMO** şeridi çıkar ve giriş ekranında demo hesabı gösterilir |
| `DEMO_EMAIL` / `DEMO_PASS` | Giriş ekranında gösterilen ve "Demo bilgileriyle doldur" düğmesine yazılan hesap |
| `DEFAULT_LANG` | Açılış dili: `ro`, `en`, `tr`, `zh`. Yeni açılan hesaplar da bu dille başlar |

`DEMO_MODE` kapalıyken `DEMO_EMAIL` / `DEMO_PASS` tamamen yok sayılır —
gerçek kurulumda yanlışlıkla şifre görünmez.

Sonra:
```bash
systemctl restart ersanb2b-demo
```

## 3. Demo verisini yükleme / sıfırlama

```bash
bash /opt/teklif-demo/deploy/reset-demo.sh demo          # örnek verilerle
bash /opt/teklif-demo/deploy/reset-demo.sh demo --empty  # tamamen boş
```

Bu komut kurulumdaki **her şeyi siler**, demo hesabını yeniden açar ve
örnek kayıtları koyar. Güvenlik için yalnızca `DEMO_MODE=1` olan
kurulumlarda çalışır.

Örnek veri seti (markasız, müşteri kendi ürünlerini girecek):
3 kategori, 3 makine modeli, 4 opsiyon, 2 müşteri — hepsi TR/EN/RO.

### Düzenli sıfırlama (isteğe bağlı)

Demo her gece temizlensin isterseniz:

```bash
cat > /etc/systemd/system/demo-reset.service <<'EOF'
[Unit]
Description=Demo kurulumunu sıfırla
[Service]
Type=oneshot
ExecStart=/bin/bash /opt/teklif-demo/deploy/reset-demo.sh demo
EOF

cat > /etc/systemd/system/demo-reset.timer <<'EOF'
[Unit]
Description=Demo kurulumunu her gece sıfırla
[Timer]
OnCalendar=*-*-* 03:17:00
Persistent=true
[Install]
WantedBy=timers.target
EOF

systemctl daemon-reload && systemctl enable --now demo-reset.timer
```

## 4. Alan adı bağlama (nginx kullanıyorsanız)

```nginx
server {
    server_name demo.ersanmakina.net;
    location / {
        proxy_pass http://127.0.0.1:8502;
        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

`X-Forwarded-For` başlığı önemli: kayıt ekranındaki IP sınırı bunu okur.

## 5. Gerçek müşteri kurulumu

Demo değil de bir müşteriye kalıcı kurulum veriyorsanız aynı betiği
kullanın, sadece `DEMO_*` satırlarını **silin**:

```bash
bash deploy/setup-instance.sh romanya 8503
# unit dosyasında DEMO_* satırlarını sil, DEFAULT_LANG=ro bırak
systemctl restart ersanb2b-romanya
```

Kurulum boş açılır; müşteri kendi yöneticisiyle girip kategorilerini,
modellerini ve opsiyonlarını kendisi oluşturur.

## Kurulumları görme / kaldırma

```bash
systemctl list-units 'ersanb2b-*'            # çalışan kurulumlar
systemctl stop ersanb2b-demo && systemctl disable ersanb2b-demo
rm -rf /opt/teklif-demo /etc/systemd/system/ersanb2b-demo.service
systemctl daemon-reload
```

## Güncelleme

Her kurulum ayrı ayrı güncellenir:

```bash
cd /opt/teklif-demo && git pull origin claude/new-server-setup-71krv9 \
  && venv/bin/pip install -r requirements.txt -q \
  && systemctl restart ersanb2b-demo
```
