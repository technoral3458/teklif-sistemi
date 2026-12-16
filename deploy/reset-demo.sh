#!/bin/bash
# Bir tanıtım kurulumunu sıfırlar: içindeki her şeyi siler, demo hesabını
# yeniden açar ve örnek verileri geri koyar.
#
# Kullanım:
#   bash reset-demo.sh demo            # örnek verilerle
#   bash reset-demo.sh demo --empty    # tamamen boş
#
# Servisin ortam değişkenlerini kendi unit dosyasından okur; şifreyi ya da
# dili iki yerde tutmak gerekmez.

set -e

NAME="${1:-}"
shift || true

if [ -z "$NAME" ]; then
  echo "Kullanım: bash reset-demo.sh <ad> [--empty]"
  exit 1
fi

APP_DIR="/opt/teklif-${NAME}"
SERVICE="ersanb2b-${NAME}"
UNIT="/etc/systemd/system/${SERVICE}.service"

[ -d "$APP_DIR" ] || { echo "HATA: $APP_DIR yok."; exit 1; }
[ -f "$UNIT" ]    || { echo "HATA: $UNIT yok."; exit 1; }

# Unit dosyasındaki Environment= satırlarını ortama al
while IFS= read -r line; do
  export "${line#Environment=}"
done < <(grep '^Environment=' "$UNIT")

if [ "${DEMO_MODE:-0}" != "1" ]; then
  echo "HATA: ${SERVICE} tanıtım kurulumu değil (DEMO_MODE=1 yok)."
  echo "Bu betik bütün verileri siler; gerçek kurulumda çalıştırılmaz."
  exit 1
fi

echo "'${NAME}' kurulumu sıfırlanıyor..."
systemctl stop "$SERVICE"
cd "$APP_DIR"
venv/bin/python seed_demo.py --lang "${DEFAULT_LANG:-ro}" "$@"
systemctl start "$SERVICE"
echo "Bitti. Servis yeniden başlatıldı."
