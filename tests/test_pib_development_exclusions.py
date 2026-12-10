"""Synthetic tests for the metadata-only post-0.4 exclusion index."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from pib.development_exclusions import development_metadata, public_literal
from pib.independent import canonical, known_index, KNOWN

class DevelopmentExclusionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        (self.root/"pib").mkdir()
        for name in KNOWN:
            p=self.root/name
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_text("[]",encoding="utf-8")

    def write(self,name,data):
        (self.root/"pib"/name).write_text(json.dumps(data),encoding="utf-8")

    def test_scoped_development_metadata(self):
        sha="a"*64
        self.write("smartvalidator-development-register-01.json",
                   {"cases":[{"page":"https://school.edu.it/notice/","document":"https://school.edu.it/?id=12","sha256":sha}]})
        self.write("result-smartvalidator-bilingual-final-2026-12-10.json",
                   {"cases":[{"document_sha256":sha,"text_sha256":"b"*64}]})
        self.write("holdout-candidates-01.json",{"cases":[{"source":"https://other.edu.it/private.pdf","sha256":"c"*64}]})
        records,paths=development_metadata(self.root)
        values={(x["kind"],x["value"]) for x in records}
        self.assertEqual(values,{("url","https://school.edu.it/notice/"),
                                 ("url","https://school.edu.it/?id=12"),("hash",sha)})
        self.assertEqual(len(paths),2)
        index=known_index(self.root)
        self.assertTrue(any(canonical("https://school.edu.it/?id=12") in x["urls"] for x in index))
        self.assertTrue(any(x["hash"]==sha for x in index))

    def test_ast_literals_not_execution(self):
        path=self.root/"pib"/"smartvalidator_catalog_c04.py"
        path.write_text('BASE = "https://school.edu.it/docs/"\nDOCS = (BASE+"notice.pdf",)\nraise RuntimeError("never execute")\n',encoding="utf-8")
        records,_=development_metadata(self.root)
        self.assertIn("https://school.edu.it/docs/notice.pdf",{x["value"] for x in records})

    def test_url_filter(self):
        self.assertFalse(public_literal("https://example.test/a.pdf"))
        self.assertFalse(public_literal("https://school.edu.it/"))
        self.assertTrue(public_literal("https://school.edu.it/?id=1"))
        self.assertTrue(public_literal("https://school.edu.it/avviso/"))

if __name__=="__main__":
    unittest.main()
