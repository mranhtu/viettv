"""Build IPTV_ALL.m3u and a standalone vtv.m3u8 from the downloaded playlists."""

import re
import sys
from dataclasses import dataclass
from pathlib import Path


VTV_ORDER = (
    "vtv1hd", "vtv2hd", "vtv3hd", "vtv4hd", "vtv5hd",
    "vtv5hdtnb", "vtv5hdtn", "vtv6hd", "vtv7hd", "vtv8hd", "vtv9hd", "vtv10hd",
)
FAVORITES = (
    "BoxHits.vn", "CartoonNetworkAsia.sg", "CinemaWorld.my",
    "CinemaxAsia.sg", "HBOAsia.sg", "MusicBox.vn",
)
EXCLUDED_GROUPS = {
    "🇷🇺 Nga và khối SNG", "🇺🇦 UKRAINA", "Trung Quốc", "Hong Kong và Macao",
    "Đài Loan", "🇯🇵 Nhật Bản", "🇰🇵 Triều Tiên", "Radio", "🇻🇳 Vietnam Radio",
    "🇬🇧 UK Radio", "🇨🇳| Trung Quốc", "🇹🇭| Thái Lan", "🇰🇭| Campuchia",
    "🇰🇷 Hàn Quốc", "🛒| Mua sắm",
}
GROUP = re.compile(r'(?<=\s)group-title="([^"]*)"')
TVG_ID = re.compile(r'(?<=\s)tvg-id="([^"]*)"')


@dataclass
class Channel:
    info: str
    options: list[str]
    url: str

    @property
    def tvg_id(self):
        match = TVG_ID.search(self.info)
        return match[1].partition("@")[0] if match else ""

    @property
    def group(self):
        match = GROUP.search(self.info)
        return match[1] if match else ""

    def render(self, group=None):
        info = self.info
        if group:
            tag = f'group-title="{group}"'
            info, replaced = GROUP.subn(tag, info, count=1)
            if not replaced:
                info = re.sub(r"^#EXTINF:[^,\s]+", rf"\g<0> {tag}", info, count=1)
        return "\n".join([info, *self.options, self.url]) + "\n"


def read_playlist(path):
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    if not lines or not lines[0].startswith("#EXTM3U"):
        raise ValueError(f"{path.name}: invalid M3U header")

    channels = []
    info = None
    for line in lines[1:]:
        line = line.strip()
        if line.startswith("#EXTINF:"):
            info, options = line, []
        elif info and line.startswith(("http://", "https://")):
            channels.append(Channel(info, options, line))
            info = None
        elif info and line.startswith("#") and not line.startswith("#EXTM3U"):
            options.append(line)
    return lines[0], channels


def select_vtv(channels):
    # Keep only the exact VTV group, not VTVcab or VTVPrime.
    selected = {}
    for channel in channels:
        if channel.group == "VTV":
            key = channel.tvg_id.lower() or channel.url
            selected.setdefault(key, channel)
    if not selected:
        raise ValueError("No VTV channels in khanh71.m3u")
    rank = {key: position for position, key in enumerate(VTV_ORDER)}
    return [selected[key] for key in sorted(selected, key=lambda k: rank.get(k, len(rank)))]


def select_favorites(channels):
    favorites = []
    for key in FAVORITES:
        matches = [ch for ch in channels if ch.tvg_id == key]
        if not matches:
            print(f"Skipping missing channel: {key}")
        favorites.extend(matches)
    return favorites


def merge(directory, output):
    header, main = read_playlist(directory / "vmttv.m3u")
    if not main:
        raise ValueError("No playable entries in vmttv.m3u")
    vtv_header, source = read_playlist(directory / "khanh71.m3u")
    _, vn = read_playlist(directory / "vn.m3u")
    vtv = select_vtv(source)
    favorites = select_favorites(vn)
    vtv_ids = {ch.tvg_id.lower() for ch in vtv if ch.tvg_id}
    featured_urls = {ch.url for ch in vtv + favorites}

    remaining = []
    for ch in main:
        if ch.group in EXCLUDED_GROUPS or 'radio="true"' in ch.info or "Đối ngoại" in ch.info:
            continue
        if ch.url in featured_urls or ch.tvg_id.lower() in vtv_ids:
            continue
        remaining.append(ch)
    # Preserve the original VTV-only extras (e.g. Vietnam Today) ahead of other groups.
    remaining.sort(key=lambda ch: ch.group != "VTV")
    vtv_body = "".join(ch.render("Kênh VTV") for ch in vtv)
    output.with_name("vtv.m3u8").write_text(vtv_header + "\n" + vtv_body, encoding="utf-8")

    featured = vtv_body + "".join(ch.render("Kênh Hay") for ch in favorites)
    (directory / "vtv.m3u").write_text(featured, encoding="utf-8")
    output.write_text(
        header + "\n" + featured + "".join(ch.render() for ch in remaining),
        encoding="utf-8",
    )
    print(f"Kênh VTV: {len(vtv)}, Kênh Hay: {len(favorites)}, vmttv: {len(remaining)}")


if __name__ == "__main__":
    merge(Path(sys.argv[1]), Path("IPTV_ALL.m3u"))
