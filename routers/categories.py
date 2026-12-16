from fastapi import APIRouter, Request, Form
from fastapi.responses import RedirectResponse
import db.factory as fdb
import auth

router = APIRouter(prefix="/categories")
from tmpl import templates


@router.get("")
async def categories_list(request: Request):
    user = auth.require_user(request)
    cats = fdb.get_cats()
    return templates.TemplateResponse(request, "categories.html", {
        "user": user,
        "categories": cats,
        "active_page": "categories",
    })


@router.post("/save")
async def save_category(request: Request,
                        id: int = Form(0),
                        name: str = Form(...),
                        description: str = Form(""),
                        name_en: str = Form(""),
                        name_zh: str = Form(""),
                        name_ro: str = Form(""),
                        is_line_capable: int = Form(0)):
    auth.require_user(request)
    if id:
        fdb.upd_cat(id, name, description, name_en=name_en, name_zh=name_zh,
                    is_line_capable=is_line_capable, name_ro=name_ro)
    else:
        fdb.add_cat(name, description, name_en=name_en, name_zh=name_zh,
                    is_line_capable=is_line_capable, name_ro=name_ro)
    return RedirectResponse("/categories", 303)


@router.post("/delete")
async def delete_category(request: Request, id: int = Form(...)):
    auth.require_user(request)
    fdb.del_cat(id)
    return RedirectResponse("/categories", 303)
