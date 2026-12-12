import os, re, base64, mimetypes, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SKIP = {"venv", ".venv", "node_modules", ".git", "__pycache__", ".vscode"}
EXT = (".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".avif")
MIME = {".avif": "image/avif", ".svg": "image/svg+xml", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}
HTML = os.path.join(ROOT, "static", "index.html")

if not os.path.exists(HTML):
    sys.exit("static/index.html nahi mili. setlogo.py ko project folder mein app.py ke saath rakho.")

images = []
for d, dirs, files in os.walk(ROOT):
    dirs[:] = [x for x in dirs if x not in SKIP]
    for f in files:
        if f.lower().endswith(EXT):
            images.append(os.path.join(d, f))

if len(sys.argv) > 1:                      # python setlogo.py "C:\path\to\picture.png"
    logo = sys.argv[1].strip('"')
    if not os.path.isfile(logo):
        sys.exit("Yeh file nahi mili: " + logo)
else:
    cands = [p for p in images if "logo" in os.path.basename(p).lower()]
    cands.sort(key=lambda p: (os.path.dirname(p) != ROOT, os.path.dirname(p) != os.path.join(ROOT, "static"), len(p)))
    if not cands:
        print("Is project folder mein 'logo' naam ki koi picture nahi mili.")
        print("Yeh pictures mili hain:" if images else "Is folder mein koi picture hi nahi hai.")
        for p in images[:15]:
            print("  ", os.path.relpath(p, ROOT))
        print("\nLogo ki file project folder mein copy karo (naam logo.png rakho), ya seedha path do:")
        print('  python setlogo.py "C:\\Users\\Muhammad Tariq\\Downloads\\logo.png"')
        sys.exit(1)
    logo = cands[0]

ext = os.path.splitext(logo)[1].lower()
mime = MIME.get(ext) or mimetypes.guess_type(logo)[0] or "image/png"
uri = "data:%s;base64,%s" % (mime, base64.b64encode(open(logo, "rb").read()).decode())
html = open(HTML, encoding="utf-8").read()
new, n = re.subn(r"const LOGO=[^\n]*", lambda m: 'const LOGO="' + uri + '";', html, count=1)
if n == 0:
    sys.exit("index.html mein 'const LOGO=' wali line nahi mili. Naya index.html dobara copy karo.")
open(HTML, "w", encoding="utf-8").write(new)
print("Logo set ho gaya:", logo, "(%d KB)" % (len(uri) // 1024))
if len(uri) > 400 * 1024:
    print("Note: logo bara hai. Behtar hai ke 200x200 pixel ka chhota logo use karo.")