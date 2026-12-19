"""Check visible and white labels, links and numbering in the delivered sample."""
from pathlib import Path
import unittest

try:
    from pypdf import PdfReader
    from pypdf.generic import ContentStream
except ModuleNotFoundError as exc:
    raise unittest.SkipTest("Install the reports or test extra to inspect PDF footers") from exc


class ReportFooterTests(unittest.TestCase):
    def test_all_pages(self):
        root = Path(__file__).resolve().parents[1]
        pdf = PdfReader(root / "docs/dsp_sim/BCM87803_HFSS_Models.pdf")
        self.assertEqual(len(pdf.pages), 6)
        profile = "https://github.com/Aphranda"
        for i, page in enumerate(pdf.pages, 1):
            with self.subTest(page=i):
                links = {a.get_object()["/A"]["/URI"] for a in page["/Annots"]}
                self.assertEqual(links, {profile, profile + "/ADS_AUTO_SIM"})
                gray = (180, 185, 190)
                expected = [("ADS_AUTO_SIM", gray), (profile, gray),
                            (f"{i:02d}   /   {len(pdf.pages):02d}", gray), ("Aphranda", (255, 255, 255))]
                found = []
                color = None
                for args, op in ContentStream(page.get_contents(), pdf).operations:
                    if op == b"rg":
                        color = tuple(round(float(v) * 255) for v in args)
                    if op == b"Tj" and str(args[0]) in dict(expected):
                        found.append((str(args[0]), color))
                self.assertEqual(found, expected)
