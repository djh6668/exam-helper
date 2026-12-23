import json
import os
import sys
import re
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
EX=ROOT/"examples"
sys.path.insert(0,str(Path(os.environ.get("EXAM_SKILL",ROOT/"exam-helper"))/"scripts"))
from extract import extract
from guide import check,build
from study import frequency,plans,write_study
from pypdf import PdfReader


class Upgrade(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name)
        self.ledger=extract([EX/f for f in ["notes.md","quiz.txt","checked.txt"]])
        self.book=json.loads((EX/"advanced.json").read_text(encoding="utf8"))
        self.cards=check(self.book,self.ledger)[1]

    def make(self,n=None):
        return build(EX/"sources.json",EX/"advanced.json",self.p/"out",os.getenv("EXAM_FONT"),n)

    def test_multi_paper(self):
        stats=frequency(self.cards)
        self.assertEqual(len(stats["papers"]),3)
        self.assertEqual(stats["counted"],6)
        self.assertEqual({x["tag"] for x in stats["tags"] if x["count"]==2},{"分母","合格率"})

    def test_same_paper_not_inflated(self):
        a=self.cards[0]
        stats=frequency([dict(a,paper="Ａ 卷"),dict(a,paper="a卷",id="999")])
        self.assertTrue(all(x["count"]==1 and len(x["cards"])==2 for x in stats["tags"]))

    def test_no_guessed_paper(self):
        self.assertEqual(frequency([self.cards[3]])["papers"],[])

    def test_unlabelled_card(self):
        self.book["cards"][3]["paper"]="甲卷"
        with self.assertRaisesRegex(ValueError,"题号"):
            check(self.book,self.ledger)

    def test_calculation_requires_formula(self):
        self.book["cards"][0].pop("formula")
        with self.assertRaisesRegex(ValueError,"公式"):
            check(self.book,self.ledger)

    def test_compact(self):
        r=self.make(2)
        self.assertLessEqual(r["pages"],2)
        self.assertEqual(r["verified_links"],27)
        self.assertEqual(r["return_links"],7)
        self.assertEqual(r["layout"],"compact" if r["normal_pages"]>2 else "normal")
        text="".join(p.extract_text() for p in PdfReader(self.p/"out/guide.pdf").pages)
        content="".join(text.split())
        for c in self.cards:
            for k in ("variables","units","condition","formula","answer","why"):
                if k in c:
                    self.assertIn("".join(c[k].split()),content)

    def test_standard(self):
        r=self.make()
        self.assertEqual(r["layout"],"normal")
        self.assertEqual(r["pages"],r["normal_pages"])

    def test_unreachable_budget(self):
        with self.assertRaisesRegex(ValueError,"紧凑版"):
            self.make(1)
        self.assertFalse((self.p/"out").exists())

    def test_plans(self):
        all_plans=plans(self.cards,frequency(self.cards))
        self.assertEqual(set(all_plans),{"30","60","180"})
        for duration,steps in all_plans.items():
            cursor=0
            for step in steps:
                self.assertEqual(step["start"],cursor)
                self.assertTrue(step["cards"])
                self.assertGreater(step["end"],cursor)
                cursor=step["end"]
            self.assertEqual(cursor,int(duration))
            self.assertEqual(steps[0]["cards"][:2],["002","003"])

    def test_unresolved_only(self):
        c=self.cards[-1:]
        for d,t in plans(c,frequency(c)).items():
            self.assertEqual(len(t),1)
            self.assertEqual(t[0]["end"],int(d))
            self.assertIn("核查",t[0]["task"])

    def test_html_targets(self):
        write_study(self.p,"<img src=x>",self.cards,{c["id"]:2 for c in self.cards})
        html=(self.p/"study.html").read_text(encoding="utf8")
        self.assertNotIn("<img",html)
        self.assertNotIn("<script",html)
        self.assertEqual(html.count("<details "),7)
        self.assertTrue(set(re.findall('href="#([^"]+)"',html))<=set(re.findall('id="([^"]+)"',html)))
        self.assertIn("114 / 120",html)

    def test_unchecked_ocr(self):
        self.ledger["ocr_blocks"]=["D3-L1"]
        with self.assertRaisesRegex(ValueError,"未核 OCR"):
            check(self.book,self.ledger)
        self.book["cards"][2]["status"]="待核"
        self.assertEqual(check(self.book,self.ledger)[1][2]["status"],"待核")

    def test_image_opt_in(self):
        with self.assertRaisesRegex(ValueError,"--ocr"):
            extract([EX/"scan.png"])

    def test_text_pdf_kept(self):
        src=EX/"advanced/guide.pdf"
        self.assertEqual(extract([src]),extract([src],"auto",folder=self.p))

    @unittest.skipUnless(os.getenv("EXAM_OCR_TEST")=="1","Set EXAM_OCR_TEST=1 on Windows with zh-Hans-CN")
    def test_windows_ocr(self):
        result=extract([EX/"scan.png",EX/"scan.pdf"],"auto",folder=self.p)
        self.assertEqual(result["ocr_blocks"],["D1-P1","D2-P1"])
        for text in result["blocks"].values():
            self.assertIn("合格",text)
            self.assertIn("120","".join(text.split()))
        self.assertFalse(list(self.p.iterdir()))

