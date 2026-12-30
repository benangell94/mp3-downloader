#!/usr/bin/env python3
"""
Download YouTube videos as MP3 files into your Downloads folder,
then add album artwork to them.

Requirements:
    pip install yt-dlp mutagen
    album_art.py saved in the same folder as this script
    ffmpeg must be installed and on your PATH
        - macOS:   brew install ffmpeg
        - Windows: winget install ffmpeg   (or download from ffmpeg.org)
        - Linux:   sudo apt install ffmpeg

Usage:
    python yt_to_mp3.py
"""

import sys
from pathlib import Path

try:
    import yt_dlp
    from album_art import add_artwork
except ImportError as e:
    print(f"Missing dependency: {e.name}")
    print("Run:  py -m pip install yt-dlp mutagen")
    print("and keep album_art.py in the same folder as this script.")
    sys.exit(1)


def get_downloads_folder() -> Path:
    """Return the user's Downloads folder in a cross-platform way."""
    home = Path.home()
    downloads = home / "Downloads"
    downloads.mkdir(parents=True, exist_ok=True)
    return downloads


def download_as_mp3(urls, output_dir: Path, bitrate: str = "192"):
    ydl_opts = {
        "format": "bestaudio/best",
        "outtmpl": str(output_dir / "%(title)s.%(ext)s"),
        "postprocessors": [
            {
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": bitrate,
            }
        ],
        "noplaylist": True,   # set to False if you want playlist support
        "quiet": False,
    }

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        for url in urls:
            print(f"\nDownloading: {url}")
            try:
                info = ydl.extract_info(url, download=True)
            except Exception as e:
                print(f"Failed to download {url}: {e}")
                continue

            # A playlist link gives several entries, a video link just one
            for entry in info.get("entries") or [info]:
                for item in (entry or {}).get("requested_downloads", []):
                    try:
                        add_artwork(item["filepath"])
                    except Exception as e:
                        print(f"Downloaded, but couldn't add artwork: {e}")


def main():
    print("YouTube to MP3 downloader")
    print("Enter a YouTube URL and press Enter.")
    print("To download more than one, enter them one at a time — press Enter with nothing typed when you're done.\n")

    urls = []
    while True:
        prompt = "YouTube URL: " if not urls else "Another URL (or press Enter to start downloading): "
        url = input(prompt).strip()
        if not url:
            break
        urls.append(url)

    if not urls:
        print("No URL entered. Exiting.")
        sys.exit(1)

    output_dir = get_downloads_folder()
    print(f"\nSaving MP3s to: {output_dir}")
    download_as_mp3(urls, output_dir)
    print("\nDone.")


if __name__ == "__main__":
    main()
