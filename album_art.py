"""Find album artwork for MP3s and embed it in the files.

Setup:  py -m pip install mutagen
Use:    py album_art.py "C:\\path\\to\\music"      (folder or single MP3)
        add --replace to overwrite existing artwork
"""
import argparse
import json
import re
import time
import urllib.parse
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path

from mutagen.id3 import APIC, ID3, ID3NoHeaderError

COUNTRY = "GB"
DELAY = 3.1  # seconds between searches; Apple limits to about 20 a minute

# Bracketed YouTube clutter such as "(Official Video)" or "[HD]"
JUNK = re.compile(
    r"[\(\[][^\)\]]*\b(official|video|audio|lyrics?|visuali[sz]er|hd|hq|4k|remaster(ed)?)\b[^\)\]]*[\)\]]",
    re.IGNORECASE,
)


def clean(text):
    text = JUNK.sub("", text)
    text = re.sub(r"\b(ft|feat)\b\.?.*", "", text, flags=re.IGNORECASE)
    return " ".join(text.split()).strip(" -_|")


def guess_song(path, tags):
    """Return (artist, title) from the tags, falling back to the filename."""
    artist = str(tags.get("TPE1", ""))
    title = str(tags.get("TIT2", ""))
    if not (artist and title):
        name = title or path.stem
        parts = re.split(r"\s+[-–—]\s+", name, maxsplit=1)
        if len(parts) == 2:
            artist, title = artist or parts[0], parts[1]
        else:
            title = name
    return clean(artist), clean(title)


def similarity(a, b):
    def simple(s):
        return re.sub(r"[^\w]", "", clean(s).lower())

    a, b = simple(a), simple(b)
    if not a or not b:
        return 0.0
    if a in b or b in a:
        return 0.9
    return SequenceMatcher(None, a, b).ratio()


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "album-art/1.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read()


def find_artwork(artist, title):
    """Return (image_bytes, description), or None if there is no good match."""
    query = urllib.parse.urlencode({
        "term": f"{artist} {title}".strip(),
        "media": "music",
        "entity": "song",
        "limit": 10,
        "country": COUNTRY,
    })
    results = json.loads(fetch(f"https://itunes.apple.com/search?{query}"))["results"]

    best, best_score = None, 0.0
    for item in results:
        title_score = similarity(title, item.get("trackName", ""))
        artist_score = similarity(artist, item.get("artistName", "")) if artist else title_score
        if title_score < 0.6 or artist_score < 0.6 or "artworkUrl100" not in item:
            continue
        if title_score + artist_score > best_score:
            best, best_score = item, title_score + artist_score

    if best is None:
        return None
    url = best["artworkUrl100"].replace("100x100bb", "600x600bb")
    label = f'{best["artistName"]} / {best.get("collectionName", best["trackName"])}'
    return fetch(url), label


def add_artwork(path, replace=False, log=print):
    """Find and embed artwork for one MP3. Returns True if the file changed."""
    path = Path(path)
    try:
        tags = ID3(path)
    except ID3NoHeaderError:
        tags = ID3()

    if tags.getall("APIC") and not replace:
        log(f"Skipped (has artwork): {path.name}")
        return False

    artist, title = guess_song(path, tags)
    try:
        found = find_artwork(artist, title)
    finally:
        time.sleep(DELAY)

    if found is None:
        log(f"No match: {path.name}")
        return False

    image, label = found
    mime = "image/png" if image.startswith(b"\x89PNG") else "image/jpeg"
    tags.delall("APIC")
    tags.add(APIC(encoding=3, mime=mime, type=3, desc="Cover", data=image))
    tags.save(path, v2_version=3)  # ID3 v2.3 works best with iTunes and Windows
    log(f"Added: {path.name}  <-  {label}")
    return True


def main():
    parser = argparse.ArgumentParser(description="Embed album artwork in MP3s")
    parser.add_argument("target", type=Path, help="MP3 file or folder")
    parser.add_argument("--replace", action="store_true", help="overwrite existing artwork")
    args = parser.parse_args()

    if args.target.is_file():
        files = [args.target]
    else:
        files = sorted(p for p in args.target.rglob("*") if p.suffix.lower() == ".mp3")
    if not files:
        print("No MP3 files found.")
        return

    added = 0
    for path in files:
        try:
            added += add_artwork(path, replace=args.replace)
        except Exception as error:  # one bad file or lookup shouldn't stop the run
            print(f"Failed: {path.name}: {error}")
    print(f"Done. Added artwork to {added} of {len(files)} files.")


if __name__ == "__main__":
    main()
