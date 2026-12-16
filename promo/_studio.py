"""Tanıtım videosu kaydı için ortak altyapı.

Sayfaya imleç, tıklama efekti, altyazı ve tam ekran kart katmanı enjekte eder;
`Director` bunları sürerek gerçek arayüzün ekran kaydını alır.

Buradaki `OVERLAY` ve `Director`, promo/ altındaki senaryo betikleri
(record_promo.py, record_admin_zh.py ...) tarafından paylaşılır. Yazı tipi
yığınına CJK fontları da eklidir; Çince altyazılar kutu olarak çıkmaz.
"""
import asyncio
import os
import subprocess

VW, VH = 1600, 900

# Oynatıcıların tamamında açılabilmesi için kayıtlar H.264/mp4'e çevrilir.
CHROME_CANDIDATES = [
    "/opt/pw-browsers/chromium-1243/chrome-linux64/chrome",
    "/opt/pw-browsers/chromium-1194/chrome-linux/chrome",
]


def find_chrome():
    for p in CHROME_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


class FrameRecorder:
    """Ekran kaydı — kareleri kendimiz yakalayıp birleştiriyoruz.

    Playwright'ın kendi video kaydı (record_video_dir) bu ortamda sessizce
    boş çıkıyor; ekran görüntüsü almak ise saniyede ~30 kare yapabiliyor.
    Her karenin gerçek zaman damgasını tuttuğumuz için ffmpeg'in concat
    çözücüsüyle hız sapması olmadan birleştirilebiliyor.
    """

    def __init__(self, page, outdir, fps=20, quality=78):
        self.page = page
        self.dir = os.path.join(outdir, "_frames")
        self.interval = 1.0 / fps
        self.quality = quality
        self.frames = []          # (dosya, yakalama anı)
        self._task = None
        self._stop = False
        os.makedirs(self.dir, exist_ok=True)

    async def _loop(self):
        import time
        i = 0
        while not self._stop:
            t0 = time.monotonic()
            f = os.path.join(self.dir, f"f{i:06d}.jpg")
            try:
                await self.page.screenshot(path=f, type="jpeg", quality=self.quality)
                self.frames.append((f, t0))
                i += 1
            except Exception:
                # Sayfa geçişi sırasında kare kaçabilir; kayıt sürsün.
                await asyncio.sleep(0.05)
                continue
            rest = self.interval - (time.monotonic() - t0)
            if rest > 0:
                await asyncio.sleep(rest)

    async def start(self):
        self._task = asyncio.ensure_future(self._loop())
        await asyncio.sleep(0.25)

    async def stop(self):
        self._stop = True
        if self._task:
            try:
                await asyncio.wait_for(self._task, timeout=5)
            except Exception:
                self._task.cancel()
        return len(self.frames)

    def build(self, mp4_path, fps=30, width=1920, height=1080):
        """Kareleri gerçek süreleriyle mp4'e çevirir."""
        try:
            import imageio_ffmpeg
            ff = imageio_ffmpeg.get_ffmpeg_exe()
        except Exception:
            return None
        if len(self.frames) < 2:
            return None
        lst = os.path.join(self.dir, "frames.txt")
        with open(lst, "w") as fh:
            for idx, (f, t) in enumerate(self.frames):
                nxt = self.frames[idx + 1][1] if idx + 1 < len(self.frames) else t + self.interval
                dur = max(0.01, min(2.0, nxt - t))
                fh.write(f"file '{os.path.basename(f)}'\nduration {dur:.4f}\n")
            fh.write(f"file '{os.path.basename(self.frames[-1][0])}'\n")
        cmd = [ff, "-y", "-f", "concat", "-safe", "0", "-i", lst,
               "-vf", f"scale={width}:{height}:flags=lanczos,fps={fps}",
               "-c:v", "libx264", "-preset", "medium", "-crf", "21",
               "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4_path]
        r = subprocess.run(cmd, capture_output=True, cwd=self.dir)
        if r.returncode != 0:
            print(r.stderr.decode()[-900:])
            return None
        return mp4_path

    def cleanup(self):
        import shutil
        shutil.rmtree(self.dir, ignore_errors=True)


def to_mp4(webm_path, mp4_path, fps=30, width=1920, height=1080):
    """Kaydı mp4'e çevirir. imageio-ffmpeg kurulu değilse webm'i bırakır."""
    try:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None
    cmd = [ff, "-y", "-i", webm_path,
           "-vf", f"scale={width}:{height}:flags=lanczos,fps={fps}",
           "-c:v", "libx264", "-preset", "slow", "-crf", "21",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", mp4_path]
    r = subprocess.run(cmd, capture_output=True)
    return mp4_path if r.returncode == 0 else None


# ── Sayfaya enjekte edilen katman: imleç + altyazı + kart ────────────────────
OVERLAY = r"""
(() => {
  let built = false;
  function build() {
    if (built || !document.documentElement) return built;
    built = true;
  const css = document.createElement('style');
  css.textContent = `
    #pz-cur{position:fixed;z-index:2147483647;width:22px;height:22px;margin:-11px 0 0 -11px;
      border-radius:50%;background:rgba(255,255,255,.22);border:2px solid #fff;
      box-shadow:0 0 0 2px rgba(0,0,0,.35),0 3px 14px rgba(0,0,0,.5);
      pointer-events:none;transition:transform .09s ease;left:-99px;top:-99px}
    #pz-cur.dn{transform:scale(.68);background:rgba(255,255,255,.5)}
    .pz-rip{position:fixed;z-index:2147483646;width:14px;height:14px;margin:-7px 0 0 -7px;
      border-radius:50%;border:2.5px solid #4da3ff;pointer-events:none;
      animation:pzr .62s ease-out forwards}
    @keyframes pzr{to{width:88px;height:88px;margin:-44px 0 0 -44px;opacity:0;border-width:1px}}
    #pz-cap{position:fixed;left:0;right:0;bottom:0;z-index:2147483645;pointer-events:none;
      padding:30px 56px 34px;color:#fff;font-family:system-ui,-apple-system,"Segoe UI","Noto Sans CJK SC","WenQuanYi Zen Hei","Microsoft YaHei",sans-serif;
      background:linear-gradient(to top,rgba(5,9,16,.93) 0%,rgba(5,9,16,.80) 55%,rgba(5,9,16,0) 100%);
      opacity:0;transform:translateY(24px);transition:opacity .42s ease,transform .42s ease}
    #pz-cap.on{opacity:1;transform:translateY(0)}
    #pz-cap .n{display:inline-block;background:#2f81f7;color:#fff;font-size:15px;font-weight:800;
      min-width:32px;height:32px;line-height:32px;padding:0 11px;box-sizing:border-box;
      text-align:center;border-radius:9px;margin-right:13px;
      vertical-align:middle;white-space:nowrap}
    #pz-cap .t{display:inline;font-size:33px;font-weight:800;letter-spacing:-.4px;
      vertical-align:middle;text-shadow:0 2px 16px rgba(0,0,0,.8)}
    #pz-cap .s{margin:11px 0 0 0;font-size:19px;font-weight:500;color:#c6d4e4;
      text-shadow:0 2px 12px rgba(0,0,0,.8)}
    #pz-card{position:fixed;inset:0;z-index:2147483647;display:none;color:#fff;
      font-family:system-ui,-apple-system,"Segoe UI","Noto Sans CJK SC","WenQuanYi Zen Hei","Microsoft YaHei",sans-serif;
      background:radial-gradient(1100px 620px at 50% 36%,#15335c 0%,#0a1322 62%,#05080f 100%);
      flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:60px}
    #pz-card.on{display:flex}
    #pz-card .k{font-size:15px;font-weight:700;letter-spacing:4.5px;color:#5fa8ff;
      text-transform:uppercase;opacity:0;animation:pzu .7s .1s ease forwards}
    #pz-card h1{font-size:72px;font-weight:900;letter-spacing:-2.2px;margin:18px 0 0;
      line-height:1.04;opacity:0;animation:pzu .7s .28s ease forwards}
    #pz-card h2{font-size:27px;font-weight:500;color:#aec4dd;margin:22px 0 0;max-width:1000px;
      line-height:1.45;opacity:0;animation:pzu .7s .5s ease forwards}
    #pz-card .row{display:flex;gap:16px;margin-top:46px;flex-wrap:wrap;justify-content:center;
      opacity:0;animation:pzu .7s .72s ease forwards}
    #pz-card .chip{background:rgba(47,129,247,.14);border:1.5px solid rgba(47,129,247,.5);
      border-radius:999px;padding:13px 26px;font-size:19px;font-weight:600;color:#dce9f8}
    @keyframes pzu{from{opacity:0;transform:translateY(22px)}to{opacity:1;transform:none}}
  `;
  document.documentElement.appendChild(css);
  const mk = (id, html) => { const e = document.createElement('div'); e.id = id;
    if (html) e.innerHTML = html; document.documentElement.appendChild(e); return e; };
  const cur = mk('pz-cur'), cap = mk('pz-cap', '<div><span class="n" style="display:none"></span><span class="t"></span></div><p class="s"></p>');
  mk('pz-card', '<div class="k"></div><h1></h1><h2></h2><div class="row"></div>');

  addEventListener('mousemove', e => { cur.style.left = e.clientX + 'px'; cur.style.top = e.clientY + 'px'; }, true);
  addEventListener('mousedown', e => {
    cur.classList.add('dn');
    const r = document.createElement('div'); r.className = 'pz-rip';
    r.style.left = e.clientX + 'px'; r.style.top = e.clientY + 'px';
    document.documentElement.appendChild(r); setTimeout(() => r.remove(), 640);
  }, true);
  addEventListener('mouseup', () => cur.classList.remove('dn'), true);

    return true;
  }

  const ready = () => build() && document.getElementById('pz-cap');
  if (document.readyState === 'loading')
    document.addEventListener('DOMContentLoaded', build);
  else build();

  window.__say = (t, s, n) => {
    if (!ready()) return;
    const c = document.getElementById('pz-cap');
    c.querySelector('.t').textContent = t;
    c.querySelector('.s').textContent = s || '';
    const nn = c.querySelector('.n');
    if (n) { nn.textContent = n; nn.style.display = 'inline-block'; } else { nn.style.display = 'none'; }
    c.classList.add('on');
  };
  window.__quiet = () => { if (ready()) document.getElementById('pz-cap').classList.remove('on'); };
  window.__card = (kicker, h1, h2, chips) => {
    if (!ready()) return;
    const c = document.getElementById('pz-card');
    c.querySelector('.k').textContent = kicker;
    c.querySelector('h1').textContent = h1;
    c.querySelector('h2').textContent = h2 || '';
    c.querySelector('.row').innerHTML = (chips || []).map(x => `<div class="chip">${x}</div>`).join('');
    c.className = ''; void c.offsetWidth; c.className = 'on';
    document.getElementById('pz-cur').style.display = 'none';
  };
  window.__uncard = () => {
    if (!ready()) return;
    document.getElementById('pz-card').className = '';
    document.getElementById('pz-cur').style.display = '';
  };
})();
"""


class Director:
    def __init__(self, page, base=""):
        self.p = page
        self.base = base
        self.x, self.y = VW / 2, VH / 2

    async def hold(self, ms):
        await self.p.wait_for_timeout(ms)

    async def say(self, t, s="", n=None, ms=0):
        await self.p.wait_for_function("()=>!!window.__say")
        await self.p.evaluate("a=>window.__say(a[0],a[1],a[2])", [t, s, n])
        if ms:
            await self.hold(ms)

    async def quiet(self):
        await self.p.evaluate("()=>window.__quiet&&window.__quiet()")

    async def card(self, kicker, h1, h2="", chips=None, ms=3400):
        await self.p.wait_for_function("()=>!!window.__card")
        await self.p.evaluate("a=>window.__card(a[0],a[1],a[2],a[3])",
                              [kicker, h1, h2, chips or []])
        await self.hold(ms)
        await self.p.evaluate("()=>window.__uncard()")

    async def to(self, sel, dur=620):
        """İmleci hedefin ortasına yumuşakça taşı."""
        el = await self.p.query_selector(sel)
        if not el:
            return None
        try:
            await el.scroll_into_view_if_needed()
        except Exception:
            pass
        await self.hold(260)
        b = await el.bounding_box()
        if not b:
            return None
        tx, ty = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
        await self.p.mouse.move(tx, ty, steps=max(14, int(dur / 22)))
        self.x, self.y = tx, ty
        await self.hold(170)
        return el

    async def click(self, sel, after=520):
        el = await self.to(sel)
        if not el:
            return False
        await self.p.mouse.down(); await self.hold(70); await self.p.mouse.up()
        await self.hold(after)
        return True

    async def type_in(self, sel, text, delay=58):
        await self.to(sel)
        await self.p.click(sel)
        await self.p.fill(sel, "")
        await self.p.type(sel, text, delay=delay)
        await self.hold(220)

    async def scroll(self, dy, steps=22, ms=26):
        for _ in range(steps):
            await self.p.mouse.wheel(0, dy / steps)
            await self.hold(ms)

    async def goto(self, path):
        await self.p.goto(self.base + path, wait_until="networkidle")
        await self.hold(420)
