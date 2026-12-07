#!/bin/bash
# Aynı koddan yeni, bağımsız bir kurulum açar.
#
# Her kurulumun kendi klasörü, kendi veritabanı, kendi yüklenen dosyaları,
# kendi portu ve kendi servisi olur. Kurulumlar birbirinin verisini göremez;
# ayrım kod içinde değil, dosya sisteminde yapılır.
#
# Kullanım:
#   bash setup-instance.sh demo 8502
#   bash setup-instance.sh romanya 8503
#
# Sonrasında /etc/systemd/system/ersanb2b-<ad>.service dosyasındaki
# şifreleri ve DEMO ayarlarını düzenleyin.

set -e

NAME="${1:-}"
PORT="${2:-}"
REPO_URL="https://github.com/technoral3458/teklif-sistemi.git"
BRANCH="claude/new-server-setup-71krv9"

if [ -z "$NAME" ] || [ -z "$PORT" ]; then
  echo "Kullanım: bash setup-instance.sh <ad> <port>"
  echo "Örnek   : bash setup-instance.sh demo 8502"
  exit 1
fi

APP_DIR="/opt/teklif-${NAME}"
SERVICE="ersanb2b-${NAME}"

if [ -e "$APP_DIR" ]; then
  echo "HATA: $APP_DIR zaten var. Başka bir ad seçin ya da klasörü kaldırın."
  exit 1
fi
if ss -ltn 2>/dev/null | grep -q ":${PORT} "; then
  echo "HATA: ${PORT} portu kullanımda. Başka bir port seçin."
  exit 1
fi

echo "=== '${NAME}' kurulumu, port ${PORT} ==="

git clone -b "$BRANCH" "$REPO_URL" "$APP_DIR"
python3 -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install --upgrade pip -q
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt" -q
mkdir -p "$APP_DIR/data" "$APP_DIR/static/img/uploads"

# Her kuruluma kendine ait bir oturum anahtarı: biri ele geçse diğerinin
# oturum çerezleri geçerli olmasın.
SECRET=$(head -c 48 /dev/urandom | base64 | tr -d '\n/+=' | head -c 48)

cat > "/etc/systemd/system/${SERVICE}.service" <<UNIT
[Unit]
Description=B2B Teklif Sistemi — ${NAME}
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=${APP_DIR}
ExecStart=${APP_DIR}/venv/bin/uvicorn main:app --host 0.0.0.0 --port ${PORT} --workers 2
Restart=always
RestartSec=5
Environment=PYTHONUNBUFFERED=1
Environment=SECRET_KEY=${SECRET}
Environment=ADMIN_EMAIL=admin@${NAME}.local
Environment=ADMIN_PASS=DEGISTIRIN
Environment=ADMIN_COMPANY=${NAME}
# Tanıtım kurulumu için şu üçünü doldurun (gerçek müşteri kurulumunda silin):
#Environment=DEMO_MODE=1
#Environment=DEMO_EMAIL=demo@ornek.com
#Environment=DEMO_PASS=Demo2026
# Arayüz başlangıç dili: tr / en / ro / zh
Environment=DEFAULT_LANG=en

[Install]
WantedBy=multi-user.target
UNIT

systemctl daemon-reload
systemctl enable "$SERVICE"
systemctl start "$SERVICE"

echo ""
echo "=== Kuruldu ==="
echo "Klasör : $APP_DIR"
echo "Servis : $SERVICE"
echo "Adres  : http://$(hostname -I | awk '{print $1}'):${PORT}"
echo ""
echo "SIRADAKİ ADIMLAR"
echo "1) /etc/systemd/system/${SERVICE}.service dosyasını açın:"
echo "   - ADMIN_PASS değerini değiştirin"
echo "   - tanıtım kurulumuysa DEMO_* satırlarının başındaki # işaretini kaldırın"
echo "   - DEFAULT_LANG değerini ayarlayın (ro / en / tr / zh)"
echo "2) systemctl restart ${SERVICE}"
echo "3) Tanıtım verisi yüklemek / sıfırlamak için:"
echo "   bash ${APP_DIR}/deploy/reset-demo.sh ${NAME}"
