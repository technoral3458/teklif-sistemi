import datetime
import os
import uuid
import threading
from fastapi import APIRouter, Request, Form, UploadFile, File
from fastapi.responses import RedirectResponse
from typing import Optional

import db.factory as fdb
import db.users as udb
import auth
from config import CURRENCIES, PAYMENT_METHODS, IMAGES_DIR, DOCS_DIR

router = APIRouter(prefix="/orders")
from tmpl import templates


def _notify(event_label: str, details: dict):
    """Fire-and-forget admin email notification."""
    def _send():
        try:
            from email_utils import send_admin_notification
            send_admin_notification(event_label, details)
        except Exception:
            pass
    threading.Thread(target=_send, daemon=True).start()


def _enrich(orders):
    customers = {c["id"]: c for c in fdb.get_customers()}
    models    = {m["id"]: m for m in fdb.get_models()}
    mfr_users = {u["id"]: u for u in udb.all_manufacturers()}
    dealer_users = {u["id"]: u for u in udb.all_users() if u["role"] == "dealer"}
    for o in orders:
        c = customers.get(o["customer_id"]) or {}
        m = models.get(o["model_id"]) or {}
        o["customer_name"] = c.get("name", "-")
        o["model_name"]    = m.get("name", "-")
        mfr = mfr_users.get(o.get("manufacturer_id"))
        o["manufacturer_name"] = mfr["company_name"] if mfr else "-"
        dlr = dealer_users.get(o.get("dealer_id"))
        o["dealer_name"] = dlr["company_name"] if dlr else "-"
    return orders


@router.get("")
async def orders_list(request: Request):
    user = auth.require_user(request)
    role = user["role"]
    if role == "admin":
        orders = [o for o in fdb.get_offers() if o.get("status") != "Beklemede"]
    elif auth.is_mfr(user):
        mfr_id = udb.effective_mfr_id(user)
        orders = [o for o in fdb.get_offers() if o.get("manufacturer_id") == mfr_id and o.get("status") not in ("Beklemede",)]
    elif role == "dealer":
        orders = fdb.get_offers(dealer_id=user["id"])
        orders = [o for o in orders if o["status"] not in ("Beklemede",)]
    else:
        orders = []
    orders = _enrich(orders)
    manufacturers = udb.all_manufacturers()
    return templates.TemplateResponse(request, "orders.html", {
        "user": user,
        "orders": orders,
        "manufacturers": manufacturers,
        "active_page": "orders",
    })


@router.get("/{oid}")
async def order_detail(request: Request, oid: int):
    user = auth.require_user(request)
    offer = fdb.get_offer(oid)
    if not offer:
        return RedirectResponse("/orders", 303)
    items = fdb.get_offer_items(oid)
    options = {o["id"]: o for o in fdb.get_options()}
    lang = user.get("lang", "tr")
    for it in items:
        opt = options.get(it["option_id"]) or {}
        name_key = f"name_{lang}" if lang != "tr" else "name"
        it["option_name"] = opt.get(name_key) or opt.get("name", "-")
    stages = fdb.get_order_stages(oid)
    customers = {c["id"]: c for c in fdb.get_customers()}
    models    = {m["id"]: m for m in fdb.get_models()}
    mfr_users = {u["id"]: u for u in udb.all_manufacturers()}
    dealer_users = {u["id"]: u for u in udb.all_users() if u["role"] in ("dealer","admin")}
    customer = customers.get(offer["customer_id"]) or {}
    model    = models.get(offer["model_id"]) or {}
    mfr      = mfr_users.get(offer.get("manufacturer_id"))
    dlr      = dealer_users.get(offer.get("dealer_id"))
    offer["customer_name"]     = customer.get("name", "-")
    offer["model_name"]        = model.get("name", "-")
    offer["manufacturer_name"] = mfr["company_name"] if mfr else "-"
    offer["dealer_name"]       = dlr["company_name"] if dlr else "-"
    manufacturers = list(mfr_users.values())
    mfr_id = udb.effective_mfr_id(user)
    # default manufacturer comes from model if not yet assigned
    default_mfr_id = model.get("manufacturer_id") or 0
    steps = fdb.get_production_steps()
    proformas = fdb.get_order_proformas(oid)
    documents = fdb.get_order_documents(oid)
    return templates.TemplateResponse(request, "order_detail.html", {
        "user": user,
        "offer": offer,
        "items": items,
        "stages": stages,
        "manufacturers": manufacturers,
        "default_mfr_id": default_mfr_id,
        "currencies": CURRENCIES,
        "payment_methods": PAYMENT_METHODS,
        "active_page": "orders",
        "effective_mfr_id": mfr_id,
        "can_confirm": udb.has_action(user, "order_confirm"),
        "can_status":  udb.has_action(user, "order_status"),
        "can_stage":   udb.has_action(user, "order_stage"),
        "show_prices": user["role"] != "manufacturer",
        "production_steps": steps,
        "proformas": proformas,
        "documents": documents,
        "rollback_requests": fdb.get_stage_rollback_requests(order_id=oid),
    })


@router.get("/{oid}/production-pdf")
async def production_pdf(request: Request, oid: int, dl: int = 0):
    user = auth.require_user(request)
    offer = fdb.get_offer(oid)
    if not offer:
        return RedirectResponse("/orders", 303)
    mfr_id = udb.effective_mfr_id(user)
    if user["role"] != "admin" and offer.get("manufacturer_id") != mfr_id:
        return RedirectResponse("/orders", 303)

    lang = user.get("lang", "tr")
    items = fdb.get_offer_items(oid)
    opts = {o["id"]: o for o in fdb.get_options()}

    for item in items:
        opt = opts.get(item.get("option_id"), {})
        item["option_name"] = (opt.get(f"name_{lang}") or opt.get("name", "-")) if lang != "tr" else opt.get("name", "-")
        item["description"] = (opt.get(f"description_{lang}") or opt.get("description", "")) if lang != "tr" else opt.get("description", "")
        item["image_path"] = opt.get("image_path", "") or ""

    model = fdb.get_model(offer["model_id"]) if offer.get("model_id") else {}
    model = model or {}
    model_name = (model.get(f"name_{lang}") or model.get("name") or "") if lang != "tr" else (model.get("name") or "")
    model_name = model_name or offer.get("model_name") or ""

    from routers.offers import _best_display_image, _parse_specs, _filter_specs
    display_image = _best_display_image(model, offer, items, opts)
    specs = _filter_specs(_parse_specs(model, lang), items, opts, model, offer)

    company = fdb.get_company() or {}
    mfr_map = {u["id"]: u for u in udb.all_manufacturers()}
    mfr = mfr_map.get(offer.get("manufacturer_id"))
    offer["manufacturer_name"] = mfr["company_name"] if mfr else "-"
    customer = fdb.get_customer(offer["customer_id"]) if offer.get("customer_id") else {}
    offer["customer_name"] = (customer or {}).get("name", "-")

    _L = {
        "tr": {
            "title": "ÜRETİM EMRİ",
            "order_no": "Sipariş No", "date": "Tarih",
            "manufacturer": "Üretici", "model": "Model",
            "qty": "Adet", "deadline": "Termin",
            "machine_specs": "MAKİNE STANDART ÖZELLİKLERİ",
            "std_features": "Standart Özellikler",
            "selected_options": "SEÇİLEN OPSİYONLAR VE DONANIM",
            "option_img": "Görsel", "option_desc": "Donanım Açıklaması",
            "option_qty": "Adet", "notes": "Notlar",
            "summary_title": "ÜRETİM EMRİ ÖZETİ",
            "included_options": "Dahil Opsiyonlar / Donanımlar",
            "pcs": "adet",
            "footer": "Bu üretim emri üretici onayı için düzenlenmiştir.",
            "customer": "Müşteri",
        },
        "en": {
            "title": "PRODUCTION ORDER",
            "order_no": "Order No", "date": "Date",
            "manufacturer": "Manufacturer", "model": "Model",
            "qty": "Quantity", "deadline": "Deadline",
            "machine_specs": "STANDARD MACHINE SPECIFICATIONS",
            "std_features": "Standard Features",
            "selected_options": "SELECTED OPTIONS & EQUIPMENT",
            "option_img": "Image", "option_desc": "Equipment Description",
            "option_qty": "Qty", "notes": "Notes",
            "summary_title": "PRODUCTION ORDER SUMMARY",
            "included_options": "Included Options / Equipment",
            "pcs": "pcs",
            "footer": "This production order has been prepared for manufacturer approval.",
            "customer": "Customer",
        },
        "zh": {
            "title": "生产工单",
            "order_no": "订单编号", "date": "日期",
            "manufacturer": "制造商", "model": "型号",
            "qty": "数量", "deadline": "交货期",
            "machine_specs": "机器标准规格",
            "std_features": "标准特性",
            "selected_options": "已选配件与设备",
            "option_img": "图片", "option_desc": "设备描述",
            "option_qty": "数量", "notes": "备注",
            "summary_title": "生产工单摘要",
            "included_options": "包含配件/设备",
            "pcs": "件",
            "footer": "本生产工单已准备好等待制造商确认。",
            "customer": "客户",
        },
        "ro": {
            "title": "COMANDĂ DE PRODUCȚIE",
            "order_no": "Nr. comandă", "date": "Data",
            "manufacturer": "Producător", "model": "Model",
            "qty": "Cantitate", "deadline": "Termen de livrare",
            "machine_specs": "Specificații standard ale mașinii",
            "std_features": "Dotări standard",
            "selected_options": "OPȚIUNI ȘI ECHIPAMENTE SELECTATE",
            "option_img": "Imagine", "option_desc": "Descrierea echipamentului",
            "option_qty": "Cant.", "notes": "Observații",
            "summary_title": "REZUMATUL COMENZII DE PRODUCȚIE",
            "included_options": "Opțiuni / echipamente incluse",
            "pcs": "buc",
            "footer": "Această comandă de producție a fost pregătită pentru aprobarea producătorului.",
            "customer": "Client",
        },
    }
    lbl = _L.get(lang, _L["tr"])

    from fastapi.responses import Response as _R
    html_str = templates.get_template("production_order_pdf.html").render({
        "offer": offer, "items": items, "model": model,
        "model_name": model_name, "specs": specs,
        "display_image": display_image, "company": company,
        "lang": lang, "lbl": lbl,
    })
    from weasyprint import HTML as WH
    pdf_bytes = WH(string=html_str, base_url="http://127.0.0.1:8501/").write_pdf()
    fname = f"UretimEmri_{offer['offer_no']}.pdf"
    disposition = "attachment" if dl else "inline"
    return _R(pdf_bytes, media_type="application/pdf",
              headers={"Content-Disposition": f'{disposition}; filename="{fname}"'})


@router.post("/{oid}/approve")
async def approve_order(request: Request, oid: int,
                        manufacturer_id: int = Form(0),
                        admin_notes: str = Form("")):
    auth.require_admin(request)
    if not manufacturer_id:
        offer = fdb.get_offer(oid)
        model = fdb.get_model(offer["model_id"]) if offer else None
        manufacturer_id = (model or {}).get("manufacturer_id") or 0
    fdb.approve_order(oid, manufacturer_id or None, admin_notes)
    offer = fdb.get_offer(oid)
    _notify("Admin Siparişi Onayladı", {
        "Sipariş No": f"#{oid}",
        "Müşteri": (offer or {}).get("customer_name", "-"),
        "Notlar": admin_notes or "-",
    })
    return RedirectResponse(f"/orders/{oid}", 303)


@router.post("/{oid}/reset-status")
async def reset_order_status(request: Request, oid: int):
    auth.require_admin(request)
    fdb.reset_order_status(oid)
    return RedirectResponse(f"/orders/{oid}?msg=Sipariş+durumu+sıfırlandı&msg_type=info", 303)


@router.post("/{oid}/reset-mfr")
async def reset_mfr_confirmation(request: Request, oid: int):
    auth.require_admin(request)
    fdb.reset_mfr_confirmation(oid)
    return RedirectResponse(f"/orders/{oid}?msg=Üretici+onayı+sıfırlandı&msg_type=info", 303)


@router.post("/{oid}/reassign")
async def reassign_manufacturer(request: Request, oid: int,
                                manufacturer_id: int = Form(0)):
    auth.require_admin(request)
    if manufacturer_id:
        fdb.reassign_order_manufacturer(oid, manufacturer_id)
    return RedirectResponse(f"/orders/{oid}", 303)


@router.post("/{oid}/reject")
async def reject_order(request: Request, oid: int,
                       admin_notes: str = Form("")):
    auth.require_admin(request)
    fdb.reject_order(oid, admin_notes)
    return RedirectResponse(f"/orders/{oid}", 303)


@router.post("/{oid}/confirm")
async def confirm_order(request: Request, oid: int,
                        termin_date: str = Form(""),
                        mfr_notes: str = Form(""),
                        serial_number: str = Form("")):
    user = auth.require_user(request)
    if not udb.has_action(user, "order_confirm"):
        return RedirectResponse(f"/orders/{oid}", 303)
    offer = fdb.get_offer(oid)
    mfr_id = udb.effective_mfr_id(user)
    if offer and offer.get("manufacturer_id") == mfr_id:
        fdb.mfr_confirm_order(oid, termin_date, mfr_notes, serial_number)
        _notify("Üretici Siparişi Onayladı", {
            "Sipariş No": f"#{oid}",
            "Üretici": user.get("company_name", "-"),
            "Termin": termin_date or "-",
            "Not": mfr_notes or "-",
        })
    return RedirectResponse(f"/orders/{oid}", 303)


@router.post("/{oid}/status")
async def update_status(request: Request, oid: int,
                        mfr_status: str = Form(...),
                        mfr_status_date: str = Form("")):
    user = auth.require_user(request)
    if not udb.has_action(user, "order_status") and user["role"] != "admin":
        return RedirectResponse(f"/orders/{oid}", 303)
    offer = fdb.get_offer(oid)
    mfr_id = udb.effective_mfr_id(user)
    if offer and (offer.get("manufacturer_id") == mfr_id or user["role"] == "admin"):
        fdb.update_mfr_status(oid, mfr_status, mfr_status_date)
        steps = fdb.get_production_steps(active_only=False)
        step = next((s for s in steps if s["code"] == mfr_status), None)
        status_label = step["label_tr"] if step else mfr_status
        _notify("Sipariş Durumu Güncellendi", {
            "Sipariş No": f"#{oid}",
            "Üretici": user.get("company_name", "-"),
            "Yeni Durum": status_label,
        })
    return RedirectResponse(f"/orders/{oid}", 303)


@router.post("/{oid}/stage")
async def add_stage(request: Request, oid: int,
                    stage_code: str = Form(""),
                    notes: str = Form(""),
                    stage_date: str = Form(""),
                    photo: Optional[UploadFile] = File(None)):
    user = auth.require_user(request)
    if not udb.has_action(user, "order_stage") and user["role"] != "admin":
        return RedirectResponse(f"/orders/{oid}", 303)
    offer = fdb.get_offer(oid)
    mfr_id = udb.effective_mfr_id(user)
    if not offer or (user["role"] != "admin" and offer.get("manufacturer_id") != mfr_id):
        return RedirectResponse(f"/orders/{oid}", 303)

    # Notes are mandatory
    if not notes.strip():
        return RedirectResponse(f"/orders/{oid}?stage_error=notes_required", 303)

    # Validate: stage_code must be a forward step (sort_order > current)
    steps = fdb.get_production_steps()
    step_map = {s["code"]: s for s in steps}
    current_sort = 0
    if offer.get("mfr_status") and offer["mfr_status"] in step_map:
        current_sort = step_map[offer["mfr_status"]]["sort_order"]
    if stage_code not in step_map or step_map[stage_code]["sort_order"] <= current_sort:
        return RedirectResponse(f"/orders/{oid}?stage_error=invalid_step", 303)

    if not stage_date:
        stage_date = datetime.date.today().isoformat()

    step = step_map[stage_code]
    stage_name = step["label_tr"]

    photo_path = ""
    if photo and photo.filename:
        ext = os.path.splitext(photo.filename)[1].lower() or ".jpg"
        fname = f"stage_{oid}_{uuid.uuid4().hex[:8]}{ext}"
        os.makedirs(IMAGES_DIR, exist_ok=True)
        content = await photo.read()
        with open(os.path.join(IMAGES_DIR, fname), "wb") as f:
            f.write(content)
        photo_path = f"img/uploads/{fname}"

    fdb.add_order_stage(oid, stage_code, stage_name, notes.strip(), stage_date, photo_path)
    fdb.update_mfr_status(oid, stage_code, stage_date)
    _notify("Üretim Aşaması Güncellendi", {
        "Sipariş No": f"#{oid}",
        "Üretici": user.get("company_name", "-"),
        "Aşama": stage_name,
        "Tarih": stage_date,
        "Not": notes,
    })
    return RedirectResponse(f"/orders/{oid}", 303)


@router.post("/{oid}/rollback-request")
async def stage_rollback_request(request: Request, oid: int,
                                  reason: str = Form(""),
                                  target_stage_code: str = Form("")):
    user = auth.require_user(request)
    if not reason.strip():
        return RedirectResponse(f"/orders/{oid}", 303)
    offer = fdb.get_offer(oid)
    mfr_id = udb.effective_mfr_id(user)
    if not offer or (user["role"] != "admin" and offer.get("manufacturer_id") != mfr_id):
        return RedirectResponse(f"/orders/{oid}", 303)
    fdb.create_stage_rollback_request(oid, user["id"], reason.strip(), target_stage_code)
    _notify("Geri Alma Talebi Oluşturuldu", {
        "Sipariş No": f"#{oid}",
        "Üretici": user.get("company_name", "-"),
        "Neden": reason,
        "Hedef Aşama": target_stage_code,
    })
    return RedirectResponse(f"/orders/{oid}", 303)


@router.post("/rollback-requests/{rid}/approve")
async def approve_rollback(request: Request, rid: int, admin_notes: str = Form("")):
    user = auth.require_admin(request)
    reqs = fdb.get_stage_rollback_requests()
    req = next((r for r in reqs if r["id"] == rid), None)
    if not req or req["status"] != "pending":
        return RedirectResponse("/orders", 303)
    fdb.apply_stage_rollback(req["order_id"], req["target_stage_code"])
    fdb.resolve_stage_rollback_request(rid, "approved", user["id"], admin_notes)
    # Add a rollback audit stage entry
    steps = fdb.get_production_steps(active_only=False)
    step = next((s for s in steps if s["code"] == req["target_stage_code"]), None)
    stage_name = f"[Geri Alındı] → {step['label_tr']}" if step else "[Geri Alındı]"
    fdb.add_order_stage(req["order_id"], req["target_stage_code"], stage_name,
                        f"Yönetici onayıyla geri alındı. {admin_notes}".strip(),
                        datetime.date.today().isoformat())
    return RedirectResponse(f"/orders/{req['order_id']}", 303)


@router.post("/rollback-requests/{rid}/reject")
async def reject_rollback(request: Request, rid: int, admin_notes: str = Form("")):
    user = auth.require_admin(request)
    reqs = fdb.get_stage_rollback_requests()
    req = next((r for r in reqs if r["id"] == rid), None)
    if not req or req["status"] != "pending":
        return RedirectResponse("/orders", 303)
    fdb.resolve_stage_rollback_request(rid, "rejected", user["id"], admin_notes)
    return RedirectResponse(f"/orders/{req['order_id']}", 303)


@router.post("/proforma/delete")
async def delete_proforma(request: Request, id: int = Form(...), order_id: int = Form(...)):
    user = auth.require_user(request)
    offer = fdb.get_offer(order_id)
    mfr_id = udb.effective_mfr_id(user)
    if user["role"] != "admin" and (not offer or offer.get("manufacturer_id") != mfr_id):
        return RedirectResponse("/orders", 303)
    import os as _os
    from config import BASE_DIR as _BASE
    fpath = fdb.del_order_proforma(id)
    if fpath:
        full = _os.path.join(_BASE, "static", fpath)
        if _os.path.exists(full):
            _os.remove(full)
    return RedirectResponse(f"/orders/{order_id}", 303)


@router.post("/document/delete")
async def delete_document(request: Request, id: int = Form(...), order_id: int = Form(...)):
    user = auth.require_user(request)
    offer = fdb.get_offer(order_id)
    mfr_id = udb.effective_mfr_id(user)
    if user["role"] != "admin" and (not offer or offer.get("manufacturer_id") != mfr_id):
        return RedirectResponse("/orders", 303)
    import os as _os
    from config import BASE_DIR as _BASE
    fpath = fdb.del_order_document(id)
    if fpath:
        full = _os.path.join(_BASE, "static", fpath)
        if _os.path.exists(full):
            _os.remove(full)
    return RedirectResponse(f"/orders/{order_id}", 303)


@router.post("/stage/delete")
async def del_stage(request: Request,
                    id: int = Form(...),
                    order_id: int = Form(...)):
    auth.require_user(request)
    fdb.del_order_stage(id)
    return RedirectResponse(f"/orders/{order_id}", 303)


@router.post("/{oid}/proforma")
async def upload_proforma(request: Request, oid: int,
                          proforma_file: UploadFile = File(...)):
    import os as _os, urllib.parse as _up
    user = auth.require_user(request)
    offer = fdb.get_offer(oid)
    if not offer:
        return RedirectResponse("/orders", 303)
    # Allow admin or any manufacturer user that can see this order
    if user["role"] != "admin" and not auth.is_mfr(user):
        return RedirectResponse(f"/orders/{oid}?msg=Yetkisiz+işlem&msg_type=error", 303)
    if not proforma_file or not proforma_file.filename:
        return RedirectResponse(f"/orders/{oid}?msg=Dosya+seçilmedi&msg_type=error", 303)
    try:
        ext = _os.path.splitext(proforma_file.filename)[1].lower() or ".pdf"
        fname = f"proforma_{oid}_{uuid.uuid4().hex[:8]}{ext}"
        dest = _os.path.join(DOCS_DIR, fname)
        _os.makedirs(DOCS_DIR, exist_ok=True)
        content = await proforma_file.read()
        if not content:
            return RedirectResponse(f"/orders/{oid}?msg=Dosya+boş&msg_type=error", 303)
        with open(dest, "wb") as f:
            f.write(content)
        fdb.add_order_proforma(oid, f"docs/{fname}", proforma_file.filename, user["id"])
        return RedirectResponse(f"/orders/{oid}?msg=Proforma+yüklendi&msg_type=success", 303)
    except Exception as e:
        err = _up.quote(f"Yükleme hatası: {e}")
        return RedirectResponse(f"/orders/{oid}?msg={err}&msg_type=error", 303)


@router.post("/{oid}/document")
async def upload_document(request: Request, oid: int,
                           doc_file: UploadFile = File(...),
                           doc_type: str = Form("")):
    user = auth.require_user(request)
    offer = fdb.get_offer(oid)
    if not offer:
        return RedirectResponse("/orders", 303)
    mfr_id = udb.effective_mfr_id(user)
    if user["role"] != "admin" and offer.get("manufacturer_id") != mfr_id:
        return RedirectResponse("/orders", 303)
    if not doc_file or not doc_file.filename:
        return RedirectResponse(f"/orders/{oid}", 303)
    import os as _os
    ext = _os.path.splitext(doc_file.filename)[1].lower() or ".pdf"
    fname = f"doc_{oid}_{uuid.uuid4().hex[:8]}{ext}"
    dest = _os.path.join(DOCS_DIR, fname)
    _os.makedirs(DOCS_DIR, exist_ok=True)
    content = await doc_file.read()
    with open(dest, "wb") as f:
        f.write(content)
    fdb.add_order_document(oid, f"docs/{fname}", doc_file.filename, doc_type, user["id"])
    return RedirectResponse(f"/orders/{oid}", 303)


@router.post("/{oid}/serial")
async def set_serial(request: Request, oid: int, serial_number: str = Form("")):
    user = auth.require_user(request)
    offer = fdb.get_offer(oid)
    if not offer:
        return RedirectResponse("/orders", 303)
    mfr_id = udb.effective_mfr_id(user)
    if user["role"] != "admin" and offer.get("manufacturer_id") != mfr_id:
        return RedirectResponse("/orders", 303)
    fdb.set_order_serial(oid, serial_number.strip())
    return RedirectResponse(f"/orders/{oid}", 303)
