"""vsync.py - dong bo & dong lai goi cho kho tien ich vBook.

  python vsync.py build           dong lai moi goi tu ban goc da ghim (gan author = nhan kho)
  python vsync.py check           quet kho goc, bao cao ban cap nhat (khong sua gi)
  python vsync.py apply "<ten>"   lay ban goc moi cua mot tien ich, dong lai, cap nhat lock + plugin.json

Quy tac: goi khong tai duoc / zip loi / link hong -> BO QUA va ghi ly do. Khong tu gop khi chua duyet.
Token GitHub (chi doc cong khai) lay tu file DPAPI qua PowerShell; khong in ra.
"""
import sys, os, re, io, json, hashlib, zipfile, subprocess, urllib.parse, unicodedata, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAG = "Yellowduckcircle"
OWN = "https://raw.githubusercontent.com/%s/extension/main" % TAG
MAN = os.path.join(ROOT, "plugin.json")
LOCK = os.path.join(ROOT, "lock.json")
SKIP_BUILD = {"Bing TTS (retry)", "iSach", "sinodan", "Truyện Full", "Xbanxia", "Wattpad - Tiếng Việt"}   # ban sua tay, khong dong lai tu goc


def curl(args, tries=3):
    for _ in range(tries):
        r = subprocess.run(["curl.exe", "-sS", "-L", "--max-time", "40"] + args, capture_output=True)
        if r.returncode == 0:
            return r.stdout
        time.sleep(1.2)
    return None


def token():
    ps = ('$f="$env:USERPROFILE\\.claude\\secrets\\github-vbook.dpapi";'
          '[Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR((Get-Content $f|ConvertTo-SecureString))).Trim()')
    return subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout.strip()


def api(path, tok):
    out = curl(["-H", "Authorization: Bearer " + tok, "-H", "User-Agent: vsync", "-H", "Accept: application/vnd.github+json",
                "https://api.github.com" + path])
    try:
        return json.loads(out.decode("utf-8")) if out else None
    except Exception:
        return None


def slug(s, used):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "ext"
    b, i = s, 2
    while s in used:
        s = "%s-%d" % (b, i); i += 1
    used.add(s)
    return s


def fetch_zip(url):
    data = curl([url])
    if not data or data[:2] != b"PK":
        return None, "khong tai duoc / khong phai zip"
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
        if "plugin.json" not in z.namelist():
            return None, "thieu plugin.json"
        return data, None
    except Exception as e:
        return None, "zip loi: %s" % e


def retag(data):
    """doi author trong metadata thanh nhan kho; BO QUA goi encrypt:true (doi author lam hong giai ma trong app)."""
    zin = zipfile.ZipFile(io.BytesIO(data))
    if "plugin.json" in zin.namelist():
        pj_raw = zin.read("plugin.json").decode("utf-8", "replace")
        if re.search(r'"encrypt"\s*:\s*true', pj_raw, re.I):
            return data, zin
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zo:
        for n in zin.namelist():
            b = zin.read(n)
            if n == "plugin.json":
                s = b.decode("utf-8", "replace")
                s2, k = re.subn(r'("author"\s*:\s*)"[^"]*"', r'\1"%s"' % TAG, s, count=1)
                if k == 0:
                    s2 = re.sub(r'("metadata"\s*:\s*\{)', r'\1"author":"%s",' % TAG, s, count=1)
                b = s2.encode("utf-8")
            zo.writestr(n, b)
    return out.getvalue(), zin


def load():
    return json.load(open(MAN, encoding="utf-8")), json.load(open(LOCK, encoding="utf-8"))


def save(man, lock):
    json.dump(man, open(MAN, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(lock, open(LOCK, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def pack(e, lk, data, used_dirs):
    new, zin = retag(data)
    d = lk.get("dir") or slug(e["name"], used_dirs)
    os.makedirs(os.path.join(ROOT, "ext", d), exist_ok=True)
    open(os.path.join(ROOT, "ext", d, "plugin.zip"), "wb").write(new)
    ic = [n for n in zin.namelist() if n.lower() == "icon.png"]
    if ic:
        open(os.path.join(ROOT, "ext", d, "icon.png"), "wb").write(zin.read(ic[0]))
        e["icon"] = "%s/ext/%s/icon.png" % (OWN, d)
    e["path"] = "%s/ext/%s/plugin.zip" % (OWN, d)
    lk["dir"] = d
    lk["upstream_sha256"] = hashlib.sha256(data).hexdigest()


def build():
    man, lock = load(); used = set(v.get("dir") for v in lock.values() if v.get("dir")); ok = bad = 0
    for e in man["data"]:
        if e["name"] in SKIP_BUILD or e["name"] not in lock:
            continue
        lk = lock[e["name"]]
        up = lk.get("upstream_path") or e["path"]
        lk["upstream_path"] = up
        data, err = fetch_zip(up)
        if err:
            print("BO QUA", e["name"], "-", err); bad += 1; continue
        pack(e, lk, data, used); ok += 1
    save(man, lock); print("dong lai:", ok, "| bo qua:", bad)


def file_hosts(z):
    hs = set()
    for n in z.namelist():
        if n.endswith(".js"):
            hs |= set(re.findall(r"https?://[A-Za-z0-9._-]+", z.read(n).decode("utf-8", "replace")))
    return hs


def newest_path(lk, tok):
    """duong dan goc cua ban moi nhat tren nhanh: thay commit trong upstream_path bang HEAD cua nhanh."""
    m = re.match(r"https://raw\.githubusercontent\.com/([^/]+)/([^/]+)/([0-9a-f]{40})/(.+)", lk["upstream_path"])
    if not m: return None, None
    o, r, old, rest = m.groups()
    info = api("/repos/%s/%s" % (o, r), tok)
    br = (info or {}).get("default_branch")
    if not br: return None, "khong doc duoc kho (da xoa/an?)"
    c = api("/repos/%s/%s/commits/%s" % (o, r, urllib.parse.quote(br)), tok)
    sha = (c or {}).get("sha")
    if not sha: return None, "khong doc duoc commit moi"
    return "https://raw.githubusercontent.com/%s/%s/%s/%s" % (o, r, sha, rest), sha


def check():
    man, lock = load(); tok = token(); rep = []
    by = {e["name"]: e for e in man["data"]}
    for name, lk in lock.items():
        if name in SKIP_BUILD or "upstream_path" not in lk: continue
        url, sha = newest_path(lk, tok)
        if url is None:
            rep.append((name, "BO QUA", sha)); continue
        if sha == lk.get("commit"):
            continue
        data, err = fetch_zip(url)
        if err:
            rep.append((name, "BO QUA", "ban moi: " + err)); continue
        if hashlib.sha256(data).hexdigest() == lk.get("upstream_sha256"):
            continue  # commit moi nhung goi nay khong doi
        old, _ = fetch_zip(lk["upstream_path"])
        note = ""
        if old:
            zo, zn = zipfile.ZipFile(io.BytesIO(old)), zipfile.ZipFile(io.BytesIO(data))
            on, nn = set(zo.namelist()), set(zn.namelist())
            chg = [n for n in nn & on if zo.read(n) != zn.read(n)]
            newh = sorted(file_hosts(zn) - file_hosts(zo))
            flags = []
            if any(b"eval(" in zn.read(n) for n in nn if n.endswith(".js")): flags.append("co eval()")
            note = "doi %d file%s | them %d file, bo %d | host moi: %s %s" % (
                len(chg), (": " + ", ".join(chg[:6])) if chg else "", len(nn - on), len(on - nn), newh[:4] or "khong", " ".join(flags))
        rep.append((name, "CO CAP NHAT", "commit %s | %s" % (sha[:7], note)))
    print("== BAO CAO (%d muc)" % len(rep))
    for n, s, d in rep: print("-", s, "|", n, "|", d)
    if not rep: print("khong co gi moi")


def apply(name):
    man, lock = load(); tok = token()
    e = next((x for x in man["data"] if x["name"] == name), None); lk = lock.get(name)
    if not e or not lk: print("khong co:", name); return
    url, sha = newest_path(lk, tok)
    if url is None: print("BO QUA:", sha); return
    data, err = fetch_zip(url)
    if err: print("BO QUA:", err); return
    pack(e, lk, data, set(v.get("dir") for v in lock.values() if v.get("dir")))
    lk["upstream_path"] = url; lk["commit"] = sha
    m = re.search(rb'"version"\s*:\s*(\d+)', zipfile.ZipFile(io.BytesIO(data)).read("plugin.json"))
    if m: e["version"] = max(int(m.group(1)), int(e.get("version") or 0))
    save(man, lock); print("da cap nhat", name, "->", sha[:7], "version", e["version"])


if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else ""
    if c == "build": build()
    elif c == "check": check()
    elif c == "apply" and len(sys.argv) > 2: apply(sys.argv[2])
    else: print(__doc__)
