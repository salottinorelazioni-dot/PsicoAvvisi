import unittest
from unittest.mock import patch,Mock
from io import BytesIO
from pypdf import PdfWriter
from multi_pdf import extract_pdf,Page,choose_page,split_pages,printed_totals

def pdf(n):
    w=PdfWriter()
    for _ in range(n):
        w.add_blank_page(width=595,height=842)
    out=BytesIO()
    w.write(out)
    return out.getvalue()

LONG="Avviso pubblico per selezione di professionista esterno con requisiti obbligatori."

class MultiPDFTests(unittest.TestCase):
    def test_views_are_not_concatenated(self):
        with patch("multi_pdf.poppler",side_effect=[[LONG+"   2400"],["2400 "+LONG]]):
            result=extract_pdf(pdf(1))
        self.assertIn("possible_table_or_columns",result.pages[0].flags)
        self.assertIn("text_order_or_content_disagreement",result.pages[0].flags)
        self.assertEqual(result.text,LONG+"   2400")
        self.assertEqual(result.pages[0].views["raw"],"2400 "+LONG)

    def test_targeted_ocr_for_late_page(self):
        callback=Mock(return_value={5:"Scadenza definitiva 15 febbraio 2027 per la domanda."})
        with patch("multi_pdf.poppler",side_effect=[[LONG]*4+[""],[LONG]*4+[""]]):
            result=extract_pdf(pdf(5),ocr_pages=callback)
        self.assertEqual(callback.call_args.args[1],[5])
        self.assertEqual(result.pages[4].selected,"ocr")
        self.assertIn("ocr_recovered",result.pages[4].flags)
        self.assertEqual(result.pages[0].text,LONG)
        self.assertNotIn("unresolved_pages",result.flags)

    def test_ocr_budget_and_no_false_completeness(self):
        callback=Mock(return_value={})
        with patch("multi_pdf.poppler",side_effect=[[""]*5,[""]*5]):
            result=extract_pdf(pdf(5),ocr_pages=callback)
        self.assertEqual(callback.call_args.args[1],[1,2,3])
        self.assertIn("unresolved_pages",result.flags)
        self.assertFalse(result.metadata()["complete_verified"])

    def test_raw_recovers_short_layout(self):
        with patch("multi_pdf.poppler",side_effect=[["x"],[LONG]]):
            result=extract_pdf(pdf(1))
        self.assertEqual(result.pages[0].selected,"raw")

    def test_count_and_printed_total(self):
        text=LONG+"\nPagina 1 di 3"
        with patch("multi_pdf.poppler",side_effect=[[text],[text,""]]):
            result=extract_pdf(pdf(2))
        self.assertIn("page_count_mismatch",result.flags)
        self.assertIn("printed_page_count_mismatch",result.flags)
        self.assertNotIn("Pagina",str(result.metadata()))
        self.assertEqual(printed_totals("Data 01/02/2027"),[])

    def test_split_preserves_blank_pages(self):
        self.assertEqual(split_pages("a\f\f"),["a",""])
        self.assertEqual(split_pages("\f"),[""])

    def test_invalid_header(self):
        self.assertIn("invalid_pdf_header",extract_pdf(b"html").flags)

    def test_legacy_ocr_not_mapped_to_late_page(self):
        callback=Mock(return_value=LONG)
        with patch("multi_pdf.poppler",side_effect=[[LONG]*4+[""],[LONG]*4+[""]]):
            result=extract_pdf(pdf(5),callback)
        callback.assert_not_called()
        self.assertIn("unresolved_pages",result.flags)

    def test_scanner_keeps_alternative_views_separate_and_bounded(self):
        from scanner import Crawler
        from multi_pdf import Extraction
        crawler=Crawler()
        self.addCleanup(crawler.session.close)
        page=Page(1,{"layout":LONG,"raw":"different order "+LONG},"layout",[])
        result=Extraction([page],[],1)
        crawler.remember_pdf_extraction("fingerprint",result)
        views=crawler.pdf_alternatives["fingerprint"][0]
        self.assertEqual(views,[{"page":1,"engine":"raw","text":"different order "+LONG}])
        self.assertNotIn(LONG,str(crawler.pdf_quality))
        crawler.pdf_alternative_chars=2_000_000
        crawler.remember_pdf_extraction("other",result)
        self.assertEqual(crawler.pdf_alternatives["other"],[[]])
        self.assertTrue(crawler.pdf_quality["other"][0]["alternative_cache_truncated"])


    def test_sparse_raster_header_is_not_a_complete_text_layer(self):
        header="Prot. 0012345/U del 13/11/2026 Istituto comprensivo"
        body=(LONG+" ") * 10
        callback=Mock(return_value={1:body})
        with patch("multi_pdf.poppler",side_effect=[[header],[header]]),patch("multi_pdf.sparse_raster_page",return_value=True):
            result=extract_pdf(pdf(1),ocr_pages=callback)
        self.assertEqual(callback.call_args.args[1],[1])
        self.assertEqual(result.pages[0].selected,"ocr")
        self.assertNotIn("unresolved_pages",result.flags)
        with patch("multi_pdf.poppler",side_effect=[[header],[header]]),patch("multi_pdf.sparse_raster_page",return_value=True):
            result=extract_pdf(pdf(1),ocr_pages=lambda *_:{})
        self.assertIn("sparse_raster_unresolved",result.pages[0].flags)
        self.assertIn("unresolved_pages",result.flags)
