import os, re, io, base64, mimetypes, sys

try:
    from PIL import Image          # pip install pillow  (makes the logo small and sharp)
except Exception:
    Image = None

ROOT = os.path.dirname(os.path.abspath(__file__))
SKIP = {"venv", ".venv", "node_modules", ".git", "__pycache__", ".vscode"}
EXT = (".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif", ".avif")
HTML = os.path.join(ROOT, "static", "index.html")

if not os.path.exists(HTML):
    sys.exit("static/index.html nahi mili. setlogo.py ko project folder mein app.py ke saath rakho.")

def find_logo():
    found = []
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in SKIP]
        for f in files:
            if "logo" in f.lower() and f.lower().endswith(EXT):
                found.append(os.path.join(d, f))
    # newest file first (the one you just replaced), project folder before sub folders
    found.sort(key=lambda p: (os.path.dirname(p) != ROOT, -os.path.getmtime(p)))
    return found

if len(sys.argv) > 1:                      # python setlogo.py "C:\path\to\picture.png"
    logo = sys.argv[1].strip('"')
    if not os.path.isfile(logo):
        sys.exit("Yeh file nahi mili: " + logo)
else:
    found = find_logo()
    if not found:
        print("Is project folder mein 'logo' naam ki koi picture nahi mili.")
        print('Logo ko project folder mein copy karo, ya seedha path do:  python setlogo.py "C:\\...\\logo.png"')
        sys.exit(1)
    logo = found[0]
    if len(found) > 1:
        print("Kai logo files mili, sab se nayi use ho rahi hai:")
        for p in found:
            print("  ", "->" if p == logo else "  ", os.path.relpath(p, ROOT))

def optimized(path):
    """Crop empty margins, shrink to 256 px, keep transparency. Returns (bytes, mime) or None."""
    if Image is None or path.lower().endswith((".svg", ".gif")):
        return None
    try:
        im = Image.open(path)
        im.load()
        im = im.convert("RGBA")
    except Exception:
        return None
    bb = im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    if bb and bb != (0, 0, im.width, im.height):
        w, h = bb[2] - bb[0], bb[3] - bb[1]
        s = max(w, h) + 2 * int(max(w, h) * 0.07)
        sq = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        sq.paste(im.crop(bb), ((s - w) // 2, (s - h) // 2))
        im = sq
    im.thumbnail((256, 256), Image.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "PNG", optimize=True)
    return buf.getvalue(), "image/png"

opt = optimized(logo)
if opt:
    data, mime = opt
else:
    data = open(logo, "rb").read()
    mime = {".svg": "image/svg+xml", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".avif": "image/avif"}.get(
        os.path.splitext(logo)[1].lower()) or mimetypes.guess_type(logo)[0] or "image/png"
uri = "data:%s;base64,%s" % (mime, base64.b64encode(data).decode())

html = open(HTML, encoding="utf-8").read()
pat = r'const LOGO=(?:"[^"]*"|\'[^\']*\')'
new, n = re.subn(pat, lambda m: 'const LOGO="' + uri + '"', html, count=1)
if n == 0:
    sys.exit("index.html mein 'const LOGO=' nahi mila. Sahi (naya) index.html static folder mein rakho.")
open(HTML, "w", encoding="utf-8").write(new)
print("Logo set ho gaya:", os.path.relpath(logo, ROOT), "-> %d KB" % (len(uri) // 1024))
if not opt:
    print("Note: 'pip install pillow' chalao, phir dobara python setlogo.py. Tab logo chhota aur tez ho jayega.")
elif len(uri) > 200 * 1024:
    print("Note: logo abhi bhi bara hai, dobara dekhna.")