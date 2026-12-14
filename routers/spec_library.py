"""Özellik kütüphanesi — makinelerin standart özellikleri için paylaşılan havuz.

Bir özelliği bir kez yazıp birden çok makineye eklemek için. Makineye
eklenirken satır kopyalanır, bağlanmaz: değer makineye göre değişebiliyor
(ör. "Spindle Gücü" bir makinede 9 kW, diğerinde 12 kW). Satırda yalnızca
hangi kütüphane kaydından geldiği (lib_id) hatırlanır.
"""

from urllib.parse import urlencode

from fastapi import APIRouter, Request, Form
from fastapi.responses import JSONResponse, RedirectResponse

import auth
import db.factory as fdb
from tmpl import templates

router = APIRouter(prefix="/ozellik-kutuphanesi")


def _redir(msg, kind="success"):
    return RedirectResponse("/ozellik-kutuphanesi?" + urlencode({"msg": msg, "msg_type": kind}), 303)


@router.get("")
async def library_page(request: Request, grp: str = ""):
    user = auth.require_admin(request)
    entries = fdb.get_spec_library(grp or None)
    usage = fdb.spec_lib_usage()
    for e in entries:
        e["used_in"] = usage.get(e["id"], 0)

    # Makinelerde olup kütüphanede olmayanları işaretle; "aktar" düğmesi
    # kaç yeni kayıt geleceğini gösterebilsin.
    in_lib = {fdb._norm_title(e["title"]) for e in fdb.get_spec_library()}
    scan = fdb.scan_model_specs()
    for s in scan:
        s["in_library"] = fdb._norm_title(s["title"]) in in_lib
    return templates.TemplateResponse(request, "spec_library.html", {
        "user": user,
        "entries": entries,
        "groups": fdb.spec_library_groups(),
        "selected_grp": grp,
        "models": fdb.get_models(),
        "scan": scan,
        "active_page": "spec_library",
        "msg": request.query_params.get("msg"),
        "msg_type": request.query_params.get("msg_type", "info"),
    })


@router.get("/api/list")
async def library_api(request: Request):
    """Model formundaki seçim penceresi bunu okur."""
    auth.require_user(request)
    return JSONResponse({"entries": fdb.get_spec_library(),
                         "groups": fdb.spec_library_groups()})


@router.post("/save")
async def save_entry(request: Request,
                     id: int = Form(0),
                     title: str = Form(...),
                     description: str = Form(""),
                     description_en: str = Form(""),
                     description_zh: str = Form(""),
                     description_ro: str = Form(""),
                     img: str = Form(""),
                     video: str = Form(""),
                     grp: str = Form("")):
    auth.require_admin(request)
    title = title.strip()
    if not title:
        return _redir("Başlık boş olamaz.", "error")
    kw = dict(title=title, description=description.strip(),
              description_en=description_en.strip(), description_zh=description_zh.strip(),
              description_ro=description_ro.strip(), img=img.strip(),
              video=video.strip(), grp=grp.strip())
    if id:
        fdb.upd_spec_lib(id, **kw)
        return _redir(f"'{title}' güncellendi.")
    fdb.add_spec_lib(**kw)
    return _redir(f"'{title}' kütüphaneye eklendi.")


@router.post("/add-row")
async def add_from_row(request: Request):
    """Model formundaki bir özellik satırını kütüphaneye kaydeder."""
    auth.require_admin(request)
    data = await request.json()
    title = (data.get("title") or "").strip()
    if not title:
        return JSONResponse({"error": "Başlık boş."}, status_code=400)
    # Aynı başlık varsa yenisini açmak yerine mevcudu güncelle
    for e in fdb.get_spec_library():
        if fdb._norm_title(e["title"]) == fdb._norm_title(title):
            fdb.upd_spec_lib(e["id"],
                             description=(data.get("desc") or "").strip(),
                             description_en=(data.get("desc_en") or "").strip(),
                             description_zh=(data.get("desc_zh") or "").strip(),
                             description_ro=(data.get("desc_ro") or "").strip(),
                             img=(data.get("img") or "").strip(),
                             video=(data.get("video") or "").strip())
            return JSONResponse({"ok": True, "id": e["id"], "updated": True, "title": title})
    sid = fdb.add_spec_lib(title=title,
                           description=(data.get("desc") or "").strip(),
                           description_en=(data.get("desc_en") or "").strip(),
                           description_zh=(data.get("desc_zh") or "").strip(),
                           description_ro=(data.get("desc_ro") or "").strip(),
                           img=(data.get("img") or "").strip(),
                           video=(data.get("video") or "").strip(),
                           grp=(data.get("grp") or "").strip())
    return JSONResponse({"ok": True, "id": sid, "updated": False, "title": title})


@router.post("/delete")
async def delete_entry(request: Request, id: int = Form(...)):
    auth.require_admin(request)
    e = fdb.get_spec_lib_entry(id)
    fdb.del_spec_lib(id)
    return _redir(f"'{(e or {}).get('title', 'Kayıt')}' kütüphaneden silindi.")


@router.post("/bulk")
async def bulk(request: Request):
    auth.require_admin(request)
    form = await request.form()
    ids = form.getlist("ids")
    if (form.get("action") or "") != "delete":
        return _redir("Geçersiz işlem.", "error")
    if not ids:
        return _redir("Hiç kayıt seçilmedi.", "warning")
    n = fdb.del_spec_libs(ids)
    return _redir(f"{n} özellik kütüphaneden silindi.")


@router.post("/import")
async def import_from_models(request: Request):
    """Mevcut makinelerdeki özellikleri kütüphaneye aktarır. Modellere dokunmaz."""
    auth.require_admin(request)
    r = fdb.import_specs_to_library()
    if not r["added"]:
        return _redir("Aktarılacak yeni özellik bulunamadı; hepsi zaten kütüphanede.", "info")
    msg = f"{r['added']} özellik makinelerden aktarıldı."
    if r["skipped"]:
        msg += f" ({r['skipped']} tanesi zaten kütüphanedeydi.)"
    return _redir(msg)


@router.post("/apply")
async def apply_to_models(request: Request):
    """Bir özelliği seçilen makinelere topluca ekler."""
    auth.require_admin(request)
    form = await request.form()
    try:
        lib_id = int(form.get("lib_id") or 0)
    except ValueError:
        lib_id = 0
    model_ids = form.getlist("model_ids")
    e = fdb.get_spec_lib_entry(lib_id) if lib_id else None
    if not e:
        return _redir("Özellik bulunamadı.", "error")
    if not model_ids:
        return _redir("Hiç makine seçilmedi.", "warning")
    r = fdb.apply_spec_to_models(lib_id, model_ids)
    msg = f"'{e['title']}' {r['added']} makineye eklendi."
    if r["skipped"]:
        msg += f" ({r['skipped']} makinede zaten vardı.)"
    return _redir(msg, "success" if r["added"] else "warning")
