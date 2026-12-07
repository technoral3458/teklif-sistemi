from fastapi.templating import Jinja2Templates
from translations import get_T
from auth import get_impersonator
from config import DEFAULT_LANG, DEMO_MODE, ADMIN_COMPANY

templates = Jinja2Templates(directory="templates")
templates.env.globals['_T'] = get_T
templates.env.globals['_get_impersonator'] = get_impersonator
# Kurulum ayarları her şablonda okunabilsin
templates.env.globals['DEFAULT_LANG'] = DEFAULT_LANG
templates.env.globals['DEMO_MODE'] = DEMO_MODE
templates.env.globals['INSTANCE_NAME'] = ADMIN_COMPANY


def _pending_requests_count():
    try:
        import db.factory as fdb
        del_count = sum(1 for r in fdb.get_deletion_requests(status="pending") if True)
        price_count = fdb.pending_price_requests_count()
        rollback_count = sum(1 for r in fdb.get_stage_rollback_requests(status="pending") if True)
        service_count = sum(1 for r in fdb.get_service_requests()
                            if r["status"] in ("Yeni", "İnceleniyor", "Servis Planlandı"))
        return del_count + price_count + rollback_count + service_count
    except Exception:
        return 0

templates.env.globals['_pending_requests_count'] = _pending_requests_count


def _count_quote_requests():
    try:
        import db.factory as fdb
        return fdb.count_new_quote_requests()
    except Exception:
        return 0

templates.env.globals['_count_quote_requests'] = _count_quote_requests
