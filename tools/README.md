# Building Stagebook

`src/stagebook.html` is the app's source (the same page also runs inside Claude).
`tools/build_site.py` turns it into the offline home-screen app at the top of this repository:

    python3 tools/build_site.py src/stagebook.html vendor .

It needs Python 3 with Pillow, writes `index.html`, `sw.js` and `manifest.webmanifest`,
and keeps the existing icons and `vendor/` libraries.
