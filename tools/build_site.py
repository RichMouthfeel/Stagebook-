"""Build the stand-alone Stagebook web app from the artifact page.

Usage: python3 -I build_site.py <stagebook.html> <vendor dir> <out dir>
"""
import datetime, hashlib, os, re, shutil, sys
from PIL import Image, ImageDraw, ImageFont

src, vendor, out = sys.argv[1:4]
page = open(src, encoding="utf-8").read()

# Head-only tags at the top of the artifact page move into <head>; the rest is the body.
head_tags, body = [], page
while True:
    m = re.match(r"\s*(<title>.*?</title>|<meta [^>]*>|<link [^>]*>)", body, re.S)
    if not m:
        break
    tag = m.group(1)
    if 'name="claude:' not in tag:
        head_tags.append(tag)
    body = body[m.end():]

os.makedirs(os.path.join(out, "vendor"), exist_ok=True)
if os.path.abspath(vendor) != os.path.abspath(os.path.join(out, "vendor")):
    for f in os.listdir(vendor):
        shutil.copy(os.path.join(vendor, f), os.path.join(out, "vendor", f))

# App icon: tab strings with an orange "S".
def icon(size, path):
    img = Image.new("RGB", (size, size), "#15171c")
    d = ImageDraw.Draw(img)
    for i in range(6):
        y = int(size * (0.24 + i * 0.105))
        d.line([(0, y), (size, y)], fill="#3a404c", width=max(1, size // 96))
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", int(size * 0.62))
    d.text((size / 2, size / 2), "S", font=font, fill="#fb8a3c", anchor="mm")
    img.save(path)

for size, name in ((192, "icon-192.png"), (512, "icon-512.png"), (180, "apple-touch-icon.png")):
    if not os.path.exists(os.path.join(out, name)):
        icon(size, os.path.join(out, name))

open(os.path.join(out, "manifest.webmanifest"), "w").write("""{
  "name": "Stagebook",
  "short_name": "Stagebook",
  "description": "Chord charts, tabs and set lists that work with no internet.",
  "start_url": "./",
  "scope": "./",
  "display": "standalone",
  "orientation": "any",
  "background_color": "#0f1115",
  "theme_color": "#0f1115",
  "icons": [
    { "src": "icon-192.png", "sizes": "192x192", "type": "image/png" },
    { "src": "icon-512.png", "sizes": "512x512", "type": "image/png" },
    { "src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable" }
  ]
}
""")

build = datetime.date.today().isoformat() + "." + hashlib.sha256(page.encode()).hexdigest()[:6]
index = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Stagebook">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="theme-color" content="#0f1115">
<link rel="manifest" href="manifest.webmanifest">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="icon" href="icon-192.png">
%s
<script>window.STAGEBOOK_VERSION = "%s";</script>
<style>:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px);color-scheme:light}body{margin:0}img{max-width:100%%}[hidden]{display:none!important}</style>
</head>
<body>
%s
<script>
if ("serviceWorker" in navigator) {
  const hadController = !!navigator.serviceWorker.controller;
  navigator.serviceWorker.register("sw.js").catch(() => {});
  /* Fetch a fresh copy of the app, skipping every cache. Songs live in IndexedDB and are untouched. */
  window.stagebookForceUpdate = async () => {
    if (!navigator.onLine) { toast("Connect to the internet, then try again."); return; }
    toast("Getting the latest Stagebook…");
    try {
      await Promise.all(["./", "index.html", "sw.js"].map(u => fetch(u, { cache: "reload" })));
      for (const r of await navigator.serviceWorker.getRegistrations()) await r.unregister();
      for (const k of await caches.keys()) if (k.startsWith("core-")) await caches.delete(k);
    } catch (e) { toast("Couldn't reach the Stagebook website. Check the connection and try again."); return; }
    location.reload();
  };
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (hadController && window.toast) toast("A new version of Stagebook is ready.", { label: "Reload", run: () => location.reload() });
  });
}
</script>
</body>
</html>
""" % ("\n".join(head_tags), build, body.strip())
open(os.path.join(out, "index.html"), "w", encoding="utf-8").write(index)

vend = sorted(os.listdir(os.path.join(out, "vendor")))
core = ["index.html", "manifest.webmanifest", "icon-192.png", "icon-512.png", "apple-touch-icon.png"] + ["vendor/" + f for f in vend]
h = hashlib.sha256()
for f in core:
    h.update(open(os.path.join(out, f), "rb").read())
version = h.hexdigest()[:12]

open(os.path.join(out, "sw.js"), "w").write("""/* Stagebook offline cache. Everything the app needs is stored on the device at install, so it
   opens and runs with no internet. A new version downloads in the background when online and
   takes over on the next launch. */
const VERSION = "%s";
const CORE = ["./", %s];
self.addEventListener("install", e => {
  /* cache: "reload" skips the browser's short-term copy (GitHub Pages allows 10 minutes), so an update
     never stores the previous version of a file. */
  e.waitUntil(caches.open("core-" + VERSION).then(c => c.addAll(CORE.map(u => new Request(u, { cache: "reload" })))).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k.startsWith("core-") && k !== "core-" + VERSION).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin === location.origin) {
    if (req.mode === "navigate") { e.respondWith(caches.match("index.html").then(r => r || fetch(req))); return; }
    e.respondWith(caches.match(req, { ignoreSearch: true }).then(r => r || fetch(req)));
    return;
  }
  if (/^fonts\\.(googleapis|gstatic)\\.com$/.test(url.hostname)) {
    e.respondWith(caches.open("fonts").then(async c => {
      const hit = await c.match(req);
      if (hit) return hit;
      try { const res = await fetch(req); c.put(req, res.clone()); return res; } catch (err) { return Response.error(); }
    }));
  }
});
""" % (version, ", ".join('"%s"' % f for f in core)))
print("built", out, "version", version, "build", build)
