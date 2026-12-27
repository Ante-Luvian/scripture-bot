"""Download S. P. Scott's The Civil Law (1932): the Digest, Justinian's Code and the Novels, from Yves Lassard's Roman
Law Library (droitromain.univ-grenoble-alpes.fr), to scripts/.cache/scott/. One request every two seconds; pages
already cached are skipped. Run it before build_cited.py's justinian steps."""
import pathlib, re, sys, time, urllib.request

BASE = "https://droitromain.univ-grenoble-alpes.fr/Anglica/"
CACHE = pathlib.Path(__file__).resolve().parent / ".cache" / "scott"
UA = {"User-Agent": "Mozilla/5.0 (compatible; text-archiver/1.0)"}


def get(name: str) -> str:
    f = CACHE / name
    if f.exists():
        return f.read_bytes().decode("utf-8", "replace") if b"charset=utf-8" in f.read_bytes()[:3000].lower() \
            else f.read_bytes().decode("windows-1252", "replace")
    for attempt in range(3):
        try:
            d = urllib.request.urlopen(urllib.request.Request(BASE + name, headers=UA), timeout=120).read()
            break
        except Exception as e:
            print(name, "retry", e, flush=True)
            time.sleep(10)
    else:
        raise RuntimeError(name)
    CACHE.mkdir(parents=True, exist_ok=True)
    f.write_bytes(d)
    time.sleep(2)
    return get(name)


def pages(index: str, pat: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r'href="(' + pat + r')"', get(index))))


if __name__ == "__main__":
    for index, pat in (("digest_Scott.htm", r"D\d+_Scott[^\"]*"), ("codjust_Scott.htm", r"CJ\d+_Scott[^\"]*"),
                       ("Novellae_Scott.htm", r"N\d+_Scott[^\"]*")):
        ps = pages(index, pat)
        print(index, len(ps), flush=True)
        for p in ps:
            get(p)
    print("done")
