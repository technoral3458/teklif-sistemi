import os

APP_NAME    = "B2B Teklif Sistemi"
VERSION     = "3.0.0"
SECRET_KEY  = os.getenv("SECRET_KEY", "change-this-secret-in-production-32chars!")

BASE_DIR    = os.path.dirname(os.path.abspath(__file__))
DATA_DIR    = os.path.join(BASE_DIR, "data")
IMAGES_DIR    = os.path.join(BASE_DIR, "static", "img", "uploads")
CONTRACTS_DIR = os.path.join(BASE_DIR, "static", "contracts")
DOCS_DIR = os.path.join(BASE_DIR, "static", "docs")

os.makedirs(DATA_DIR,      exist_ok=True)
os.makedirs(IMAGES_DIR,    exist_ok=True)
os.makedirs(CONTRACTS_DIR, exist_ok=True)
os.makedirs(DOCS_DIR, exist_ok=True)

FACTORY_DB = os.path.join(DATA_DIR, "factory.db")
USERS_DB   = os.path.join(DATA_DIR, "users.db")

MAX_IMAGE_MB        = 5
ALLOWED_IMAGE_EXTS  = {"png", "jpg", "jpeg", "webp"}

ADMIN_EMAIL   = os.getenv("ADMIN_EMAIL",   "admin@example.com")
ADMIN_PASS    = os.getenv("ADMIN_PASS",    "Admin123!")
ADMIN_COMPANY = os.getenv("ADMIN_COMPANY", "Yönetim")

# ── Kurulum başına ayarlar ────────────────────────────────────────────────
# Sistem aynı koddan birden çok bağımsız kurulum olarak çalıştırılabilir:
# her kurulumun kendi klasörü, kendi veritabanı ve kendi portu olur
# (bkz. deploy/setup-instance.sh). Buradaki iki değer kurulumu ayarlar.

# Yeni kullanıcıların ve giriş/servis sayfalarının başlangıç dili.
DEFAULT_LANG = os.getenv("DEFAULT_LANG", "tr")

# Tanıtım kurulumu mu? Açıksa her ekranda "DEMO" şeridi görünür ve
# verilerin örnek olduğu belirtilir.
DEMO_MODE = os.getenv("DEMO_MODE", "0").strip().lower() in ("1", "true", "yes", "on")

# Tanıtım hesabı. Yalnızca DEMO_MODE açıkken giriş ekranında gösterilir;
# gerçek kurulumda bu değerler boş bırakılır ve hiçbir yerde görünmez.
DEMO_EMAIL = os.getenv("DEMO_EMAIL", "") if DEMO_MODE else ""
DEMO_PASS  = os.getenv("DEMO_PASS", "") if DEMO_MODE else ""

SMTP_HOST = os.getenv("SMTP_HOST", "")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASS = os.getenv("SMTP_PASS", "")
SMTP_FROM = os.getenv("SMTP_FROM", os.getenv("ADMIN_EMAIL", "noreply@example.com"))

CURRENCIES       = ["USD", "EUR", "TRY", "RMB"]
OFFER_STATUSES   = ["Beklemede", "Onaylandı", "Reddedildi", "Sipariş Verildi", "İptal"]
PAYMENT_METHODS  = ["Nakit", "Banka Havalesi / EFT", "Çek", "Senet", "Kredi Kartı", "Diğer"]
QTY_TYPES        = ["MANUAL", "FIXED_1", "PER_MACHINE"]
OPTION_SCOPES    = ["GLOBAL", "MODEL_SPECIFIC"]

LANGS = {
    "tr": "🇹🇷 Türkçe",
    "en": "🇬🇧 English",
    "zh": "🇨🇳 中文",
    "ro": "🇷🇴 Română",
}

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
