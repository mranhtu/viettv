import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from merge_iptv import merge, read_playlist


class MergeTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.output = self.root / "IPTV_ALL.m3u"
        self.vtv_output = self.root / "vtv.m3u8"
        self.main = self.root / "vmttv.m3u"
        self.vtv = self.root / "khanh71.m3u"
        self.vn = self.root / "vn.m3u"
        self.main.write_text(
            '#EXTM3U url-tvg="https://example.org/epg.xml"\n'
            '#EXTINF:-1 group-title="Radio",Radio\n#EXTVLCOPT:test\nhttps://example.org/radio\n'
            '#EXTINF:-1 tvg-id="vtv1hd" group-title="VTV",VTV1\nhttps://example.org/old\n'
            '#EXTINF:-1 group-title="VTVcab",Other\n#KODIPROP:test\nhttps://example.org/other\n'
            '#EXTINF:-1 group-title="VTV",Vietnam Today\nhttps://example.org/today\n',
            encoding="utf-8",
        )
        self.vtv.write_text(
            '#EXTM3U url-tvg="https://example.org/vtv.xml"\n'
            '#EXTM3U x-tvg-url="another"\n#EXTM3U-SOURCE:another\n'
            '#EXTINF:-1 tvg-id="vtv10hd" group-title="VTV",VTV10\nhttps://example.org/10\n'
            '#EXTINF:-1 tvg-id="vtv1hd" group-title="VTV",VTV1\n#EXTVLCOPT:vtv\nhttps://example.org/1\n'
            '#EXTINF:-1 tvg-id="vtv1hd" group-title="VTV",VTV1\nhttps://example.org/repeat\n'
            '#EXTINF:-1 group-title="VTVcab",Other\nhttps://example.org/cab\n',
            encoding="utf-8",
        )
        self.vn.write_text(
            '#EXTM3U\n#EXTINF:-1 tvg-id="HBOAsia.sg@Vietnam" group-title="Movies",HBO\n'
            '#EXTVLCOPT:test\nhttps://example.org/hbo\n'
            '#EXTINF:-1 tvg-id="BoxHits.vn@HD",Box Hits\nhttps://example.org/hits\n'
            '#EXTINF:-1 tvg-id="VTV2.vn@HD",VTV2\nhttps://example.org/vtv2\n',
            encoding="utf-8",
        )

    def test_groups_order_options_and_duplicates(self):
        merge(self.root, self.output)
        text = self.output.read_text(encoding="utf-8")
        header, channels = read_playlist(self.output)
        self.assertEqual(header, '#EXTM3U url-tvg="https://example.org/epg.xml"')
        self.assertEqual(text.count("#EXTM3U"), 1)
        self.assertNotIn("/radio", text)
        self.assertEqual([ch.url.rsplit("/", 1)[1] for ch in channels],
                         ["1", "10", "hits", "hbo", "today", "other"])
        self.assertEqual([ch.group for ch in channels],
                         ["Kênh VTV", "Kênh VTV", "Kênh Hay", "Kênh Hay", "VTV", "VTVcab"])
        self.assertEqual(channels[3].options, ["#EXTVLCOPT:test"])
        self.assertEqual(channels[-1].options, ["#KODIPROP:test"])
        featured = (self.root / "vtv.m3u").read_text(encoding="utf-8")
        self.assertEqual(featured, "".join(ch.render() for ch in channels[:4]))

    def test_standalone_vtv_uses_only_khanh71_channels_and_epg(self):
        merge(self.root, self.output)
        header, channels = read_playlist(self.vtv_output)
        self.assertEqual(header, '#EXTM3U url-tvg="https://example.org/vtv.xml"')
        self.assertEqual([ch.tvg_id for ch in channels], ["vtv1hd", "vtv10hd"])
        self.assertEqual(channels[0].options, ["#EXTVLCOPT:vtv"])
        self.assertEqual(channels[0].url, "https://example.org/1")
        _, combined = read_playlist(self.output)
        self.assertEqual(channels, combined[:2])
        self.assertEqual(self.vtv_output.read_text(encoding="utf-8").count("#EXTM3U"), 1)

    def test_missing_favorites_do_not_block_vtv(self):
        self.vn.write_text("#EXTM3U\n", encoding="utf-8")
        merge(self.root, self.output)
        _, channels = read_playlist(self.output)
        self.assertEqual([ch.group for ch in channels], ["Kênh VTV", "Kênh VTV", "VTV", "VTVcab"])

    def test_bad_vtv_source_does_not_replace_output(self):
        self.output.write_text("previous", encoding="utf-8")
        self.vtv_output.write_text("previous VTV", encoding="utf-8")
        for text in ("<html>Error</html>", '#EXTM3U\n#EXTINF:-1 group-title="VTV",No URL\n'):
            with self.subTest(text=text):
                self.vtv.write_text(text, encoding="utf-8")
                with self.assertRaises(ValueError):
                    merge(self.root, self.output)
                self.assertEqual(self.output.read_text(encoding="utf-8"), "previous")
                self.assertEqual(self.vtv_output.read_text(encoding="utf-8"), "previous VTV")


if __name__ == "__main__":
    unittest.main()
