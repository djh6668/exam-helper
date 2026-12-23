import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

from docx import Document
from pptx import Presentation
from pptx.util import Inches
from pypdf import PdfReader, PdfWriter

ROOT=Path(__file__).resolve().parents[1]
SKILL=Path(os.environ.get("EXAM_SKILL",ROOT/"exam-helper"))
sys.path.insert(0,str(SKILL/"scripts"))
from extract import extract
from guide import check,build,indexes,heading

class Exam(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name)
        self.ledger=extract([ROOT/"examples"/f for f in ["notes.md","quiz.txt"]])
        self.book=json.loads((ROOT/"examples/cards.json").read_text(encoding="utf-8"))
        self.c=self.book["cards"][0]

    def make(self,limit=None):
        src,plan=self.p/"source.json", self.p/"plan.json"
        for obj,path in [(self.ledger,src),(self.book,plan)]:
            path.write_text(json.dumps(obj),encoding="utf-8")
        return build(src,plan,self.p/"result",os.environ.get("EXAM_FONT"),limit)

    def reject(self):
        with self.assertRaises(ValueError):
            check(self.book,self.ledger)

    def test_exact_line_numbers(self):
        f=self.p/"含 空格.md"
        f.write_text("\n第一段\n\n第二段",encoding="utf-8-sig")
        self.assertEqual(extract([f])["blocks"],{"D1-L2":"第一段","D1-L4":"第二段"})

    def test_docx_table_order(self):
        f=self.p/"a.docx"
        d=Document()
        d.add_paragraph("intro")
        t=d.add_table(1,2)
        t.cell(0,0).text="A"
        t.cell(0,1).text="B"
        d.add_paragraph("end")
        d.save(f)
        self.assertEqual(extract([f])["blocks"],{"D1-B1":"intro","D1-B2R1":"A | B","D1-B3":"end"})

    def test_slides(self):
        f=self.p/"slides.pptx"
        d=Presentation()
        for i in range(2):
            slide=d.slides.add_slide(d.slide_layouts[6])
            slide.shapes.add_textbox(0,0,Inches(2),Inches(1)).text="slide "+str(i)
            slide.shapes.add_table(1,1,0,0,Inches(1),Inches(1)).table.cell(0,0).text="data"
        d.save(f)
        self.assertIn("slide 1\ndata",extract([f])["blocks"]["D1-S2"])

    def test_empty_pdf(self):
        f=self.p/"blank.pdf"
        w=PdfWriter()
        w.add_blank_page(100,100)
        w.write(f)
        r=extract([f])
        self.assertFalse(r["blocks"])
        self.assertIn("D1-P1",r["warnings"][0])

    def test_wrong_type(self):
        with self.assertRaises(ValueError):
            extract([self.p/"x.doc"])

    def test_missing_ref(self):
        self.c["evidence"]={"D2-L999":"none"}
        self.reject()

    def test_wrong_quote(self):
        self.c["evidence"]={"D1-L2":"每张彩纸能裁出 20 枚"}
        self.reject()

    def test_false_direct_answer(self):
        self.c["status"]="原文"
        self.reject()

    def test_conflict_needs_sources(self):
        self.book["cards"][4]["evidence"].pop("D1-L6")
        self.reject()

    def test_calc_needs_reason(self):
        self.c.pop("why")
        self.reject()

    def test_duplicate_number(self):
        self.c["number"]="甲卷 2"
        self.reject()

    def test_different_answers(self):
        self.book["cards"].append(dict(self.c,answer="8",number="丙卷 3"))
        self.reject()

    def test_superscript(self):
        self.ledger["blocks"]["D1-L2"]="5 m²"
        self.c["evidence"]={"D1-L2":"5 m2"}
        self.reject()

    def test_single_notes_only(self):
        self.book["cards"]=[self.book["cards"][2]]
        r=self.make()
        self.assertEqual(r["verified_links"],2)
        self.assertNotIn("题号",PdfReader(self.p/"result/guide.pdf").pages[0].extract_text())

    def test_unchanged_source(self):
        before=json.dumps(self.book)
        check(self.book,self.ledger)
        self.assertEqual(before,json.dumps(self.book))

    def test_duplicate_card(self):
        self.book["cards"].append(self.book["cards"][2].copy())
        self.reject()

    def test_wrong_tag_type(self):
        self.c["tags"]="单一字符串"
        self.reject()

    def test_no_question_evidence(self):
        self.c["evidence"]={}
        self.reject()

    def test_empty(self):
        self.book["cards"]=[]
        self.reject()

    def test_no_overwrite(self):
        (self.p/"result").mkdir()
        with self.assertRaises(ValueError):
            self.make()

    def test_unknown_glyph(self):
        self.c["title"]="缺字"+chr(0x10ffff)
        with self.assertRaises(ValueError):
            self.make()
        self.assertFalse((self.p/"result").exists())

    def test_guide(self):
        self.ledger["files"]["D1"]="PRIVATE_NAME"
        self.ledger["blocks"]["D1-L999"]="PRIVATE_SENTENCE"
        r=self.make()
        self.assertEqual(r["review"],["005","006"])
        self.assertEqual(r["verified_links"],23)
        self.assertEqual(r["unused_blocks"],["D1-L1","D1-L999"])
        folder=self.p/"result"
        pdf=extract([folder/"guide.pdf"])
        doc=extract([folder/"guide.docx"])
        for result in (doc,pdf):
            text="".join(result["blocks"].values())
            self.assertIn("95%",text)
            self.assertNotIn("PRIVATE",text)
            self.assertIn("乙卷 2",text)
        self.assertIn("关键词",pdf["blocks"]["D1-P1"])

    def test_word_bookmarks(self):
        from zipfile import ZipFile
        from xml.etree import ElementTree as ET
        self.make()
        with ZipFile(self.p/"result/guide.docx") as archive:
            doc=ET.fromstring(archive.read("word/document.xml"))
        w="{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        names=[a.get(w+"name") for a in doc.iter(w+"bookmarkStart")]
        links=[a.get(w+"anchor") for a in doc.iter(w+"hyperlink")]
        self.assertEqual(len(names),7)
        self.assertEqual(set(links),set(names))
        self.assertEqual(links.count("IndexTop"),6)
        self.assertEqual(len(links),29)

    def test_over_budget(self):
        with self.assertRaisesRegex(ValueError,"超过上限"):
            self.make(1)
        self.assertFalse((self.p/"result").exists())

    def test_exact_budget(self):
        self.assertEqual(self.make(2)["pages"],2)

    def test_bad_budget(self):
        with self.assertRaisesRegex(ValueError,"正整数"):
            self.make(0)

    def test_duplicate_key(self):
        from guide import unique_keys
        with self.assertRaisesRegex(ValueError,"重复字段"):
            json.loads('{"answer":"1","answer":"2"}',object_pairs_hook=unique_keys)

    def test_fullwidth_number(self):
        self.c["number"]="甲卷２"
        self.reject()

    def test_missing_field(self):
        self.c.pop("tags")
        with self.assertRaisesRegex(ValueError,"第 1 卡缺少"):
            check(self.book,self.ledger)

    def test_paper_sort(self):
        cards=check(self.book,self.ledger)[1]
        papers=[n for n,_ in next(indexes(cards))[1]]
        self.assertEqual(papers,["甲卷 1","甲卷 2","甲卷 3","乙卷 1","乙卷 2"])

    def test_same_page_different_cards(self):
        self.make()
        doc=PdfReader(self.p/"result/guide.pdf")
        targets=[a.get_object()["/Dest"] for a in doc.pages[0]["/Annots"]]
        self.assertEqual(len(set(float(dest[2]) for dest in targets)),6)
        self.assertEqual(len(doc.pages[1]["/Annots"]),6)

    def test_long_index_destinations(self):
        self.book["cards"]=[dict(self.c,number=f"A{i}",title=f"Test {i} 受力分析",why="用于版面压力测试。"*25) for i in range(36,0,-1)]
        r=self.make()
        self.assertGreater(r["pages"],10)
        d=PdfReader(self.p/"result/guide.pdf")
        pages=[p.extract_text() for p in d.pages]
        self.assertLess(pages[0].splitlines().index("A2"),pages[0].splitlines().index("A10"))
        cards=check(self.book,self.ledger)[1]
        expected=[c for _,items in indexes(cards) for _,c in items]
        links=[a.get_object()["/Dest"] for p in list(d.pages)[:r["index_pages"]] for a in p.get("/Annots",[])]
        self.assertEqual(len(expected),len(links))
        self.assertEqual(180,len(links))
        reverse=[a.get_object()["/Dest"] for p in list(d.pages)[r["index_pages"]:] for a in p.get("/Annots",[])]
        self.assertEqual(len(reverse),36)
        for card,target in zip(cards,reverse):
            page=d.get_page_number(target[0].get_object())
            self.assertIn(card["number"],pages[page].splitlines())
        anchors={entry.title.split()[0]:(d.get_destination_page_number(entry),float(entry.top))
                 for entry in d.outline[1:]}
        for dest,c in zip(links,expected):
            page=d.get_page_number(dest[0].get_object())
            self.assertIn(c["title"],pages[page])
            self.assertEqual((page,float(dest[2])),anchors[c["id"]])
            self.assertGreater(float(dest[2]),55)
            self.assertLess(float(dest[2]),842)

if __name__=="__main__":
    unittest.main()
