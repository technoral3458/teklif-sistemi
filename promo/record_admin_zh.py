"""中文管理教程视频 — 从零建立产品目录（真实界面录屏）。

Çince yönetim eğitimi videosu. Sıfırdan ürün kataloğu kurmayı gösterir:
kategori → opsiyon → özellik kütüphanesi → makine modeli.

Kullanım:
    python3 record_admin_zh.py <taban_url> <kullanici> <sifre> <cikti_klasoru>

Kayıt sırasında sistemde GERÇEK kayıtlar oluşur (bir kategori, bir opsiyon,
bir kütüphane özelliği ve bir makine modeli). Tanıtım kurulumunda çalıştırın;
gerçek kurulumda çalıştırırsanız video bittikten sonra bu kayıtları silin.
"""
import asyncio
import glob
import os
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _studio import OVERLAY, Director, FrameRecorder, VW, VH, find_chrome  # noqa: E402

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8899"
USER = sys.argv[2] if len(sys.argv) > 2 else "admin@example.com"
PASS = sys.argv[3] if len(sys.argv) > 3 else "Admin123!"
OUT = sys.argv[4] if len(sys.argv) > 4 else "/tmp/promo_zh"

# Videoda oluşturulacak örnek kayıtlar
CAT_TR, CAT_EN, CAT_ZH = "CNC İşleme Merkezi", "CNC Machining Center", "CNC加工中心"
OPT_TR, OPT_ZH = "Toz Emiş Ünitesi", "除尘装置"
OPT_PRICE = "2400"
FEAT_TR, FEAT_ZH = "Otomatik Yağlama", "自动润滑系统"
MODEL_TR, MODEL_ZH = "Titanium Evo 2136", "钛金 Evo 2136"
MODEL_PRICE = "48500"


async def main():
    os.makedirs(OUT, exist_ok=True)
    chrome = find_chrome()
    async with async_playwright() as pw:
        br = await pw.chromium.launch(executable_path=chrome,
                                      args=["--force-device-scale-factor=1"])
        ctx = await br.new_context(viewport={"width": VW, "height": VH},
                                   locale="zh-CN")
        await ctx.add_init_script(OVERLAY)
        pg = await ctx.new_page()
        d = Director(pg, BASE)
        rec = FrameRecorder(pg, OUT, fps=20)

        # ══════════ 开场 ══════════
        await d.goto("/login")
        await rec.start()
        await d.card("B2B 报价系统", "从零建立产品目录",
                     "分类 · 选项 · 特性库 · 机型",
                     ["① 分类", "② 选项", "③ 特性库", "④ 机型"], ms=4200)

        # ── 登录 ──
        await d.say("首先登录管理后台。", "系统支持土耳其语、英语、中文和罗马尼亚语。", "登录")
        await d.type_in('input[name=email]', USER, delay=38)
        await d.type_in('input[name=password]', PASS, delay=38)
        await d.click('form[action="/auth/login"] button[type=submit]', after=1600)

        # ── 切换到中文 ──
        await d.say("把界面语言切换为中文。", "右上角可随时切换语言。", "语言")
        # Dil düğmelerinde data-lang yok; title="ZH" ile seçiyoruz.
        if not await d.click('button.lang-btn[title="ZH"]', after=1800):
            await d.click('button.lang-btn[onclick*="zh"]', after=1800)
        await d.hold(900)

        # ══════════ ① 分类 ══════════
        await d.card("第一步", "建立分类", "机型按分类归类管理",
                     ["中文名称", "多语言"], ms=3200)
        await d.goto("/categories")
        await d.say("先建立分类，例如“CNC加工中心”。",
                    "分类决定了机型的归属，也用于筛选选项。", "① 分类")
        await d.hold(700)
        if await d.click('button[onclick="openModal(\'catModal\')"]', after=900):
            await d.type_in('#catName', CAT_TR)
            await d.type_in('#cname_en', CAT_EN)
            await d.say("每种语言都可以单独填写。",
                        "报价单会按客户的语言显示对应名称。", "① 分类")
            await d.type_in('#cname_zh', CAT_ZH)
            await d.hold(900)
            await d.click('form[action="/categories/save"] button[type=submit]', after=1700)
        await d.say("分类建立完成。", "", "① 分类", ms=1400)

        # ══════════ ② 选项 ══════════
        await d.card("第二步", "添加选项", "客户可在报价中自由选配",
                     ["价格", "图片", "视频"], ms=3200)
        await d.goto("/options")
        await d.say("选项是可选配件，带有单独价格。",
                    "报价时勾选，总价会自动计算。", "② 选项")
        await d.hold(700)
        await d.click('button[onclick="newOpt()"]', after=1000)
        await d.type_in('#oname', OPT_TR)
        await d.type_in('#oprice', OPT_PRICE)
        await d.say("中文名称填在“翻译”区域。",
                    "中文客户看到的就是这个名称。", "② 选项")
        await d.click('#oname_zh', after=300)
        await d.type_in('#oname_zh', OPT_ZH)
        await d.hold(1000)
        await d.click('form[action="/options/save"] button[type=submit]', after=1800)
        await d.say("选项已添加到系统。", "", "② 选项", ms=1500)

        # ══════════ ③ 特性库 ══════════
        await d.card("第三步", "特性库", "标准特性写一次，多台机型共用",
                     ["图片", "视频", "四种语言"], ms=3600)
        await d.goto("/ozellik-kutuphanesi")
        await d.say("特性库是共享的标准特性池。",
                    "同一特性写一次，可添加到任意多台机型。", "③ 特性库")
        await d.hold(1200)
        await d.click('button[onclick="newEntry()"]', after=1000)
        await d.type_in('#etitle', FEAT_TR)
        await d.type_in('#edesc', "Lineer kızaklar için merkezi otomatik yağlama")
        await d.say("中文说明单独填写。",
                    "添加到机型时，图片、视频和译文会一并带入。", "③ 特性库")
        await d.type_in('#edesc_zh', "直线导轨集中自动润滑")
        await d.type_in('#egrp', CAT_TR)
        await d.hold(900)
        await d.click('form[action="/ozellik-kutuphanesi/save"] button[type=submit]', after=1800)
        await d.say("特性已入库。",
                    "“从机型导入”可把现有机型的特性一次性导入特性库。", "③ 特性库", ms=2600)

        # ══════════ ④ 机型 ══════════
        await d.card("第四步", "建立机型", "选择分类，填写价格，从特性库添加特性",
                     ["分类", "价格", "特性"], ms=3600)
        await d.goto("/models/new")
        await d.say("建立机型，并选择所属分类。", "", "④ 机型")
        await d.type_in('input[name="name"]', MODEL_TR)
        await d.to('select[name="category_id"]')
        try:
            await pg.select_option('select[name="category_id"]', label=CAT_ZH)
        except Exception:
            try:
                await pg.select_option('select[name="category_id"]', index=1)
            except Exception:
                pass
        await d.hold(800)
        await d.type_in('input[name="base_price"]', MODEL_PRICE)
        await d.say("中文名称同样单独填写。", "", "④ 机型")
        await d.type_in('#mname_zh', MODEL_ZH)
        await d.hold(800)

        # 从特性库添加
        await d.say("现在从特性库添加标准特性。",
                    "不必重新输入——勾选即可。", "④ 机型")
        await d.scroll(520)
        await d.click('button[onclick="openSpecLib()"]', after=1700)
        await d.say("支持搜索和分组筛选。",
                    "机型上已有的特性会变灰，无法重复添加。", "③ → ④")
        await d.hold(1300)
        boxes = pg.locator('.sl-chk:not([disabled])')
        n = await boxes.count()
        for i in range(min(n, 3)):
            await d.click(f'.sl-chk:not([disabled]) >> nth={i}', after=420)
        await d.hold(800)
        await d.click('button[onclick="addSelectedFromLib()"]', after=1600)
        await d.say("特性已添加，图片和视频一并带入。",
                    "数值可按本机型单独修改（例如 9 kW / 12 kW）。", "④ 机型")
        await d.scroll(420)
        await d.hold(2200)

        await d.say("保存机型。", "", "④ 机型")
        await d.click('form[action="/models/save"] button[type=submit]', after=2400)

        # ── 结果 ──
        await d.goto("/models")
        await d.say("机型已建立，可用于报价。",
                    "报价单、产品目录和技术文件都会自动使用中文内容。", "完成")
        await d.hold(2600)

        await d.goto("/ozellik-kutuphanesi")
        await d.say("特性库会显示每项特性被多少机型使用。",
                    "“添加到机型”可一次性应用到多台机型。", "特性库")
        await d.hold(2800)

        # ══════════ 结束 ══════════
        await d.quiet()
        await d.card("B2B 报价系统", "目录建立完成",
                     "分类 → 选项 → 特性库 → 机型",
                     ["多语言报价", "PDF 目录", "经销商门户"], ms=4600)

        n = await rec.stop()
        await ctx.close()
        await br.close()

    print(f"yakalanan kare: {n}")
    mp4 = os.path.join(OUT, "admin_tutorial_zh.mp4")
    out = rec.build(mp4)
    if out:
        rec.cleanup()
        import subprocess
        print("mp4:", out, os.path.getsize(out) // 1024, "KB")
    else:
        print("video olusturulamadi (imageio-ffmpeg kurulu mu?)")


if __name__ == "__main__":
    asyncio.run(main())
