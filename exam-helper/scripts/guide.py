"""Check study cards against evidence and render a searchable study guide."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import tempfile
import unicodedata

STATUS = ("原文", "归纳", "复算", "冲突", "待核")
EXTRA = {"paper":32,"variables":140,"units":100,"condition":160}
FIELDS = set(EXTRA) | {"topic","title","tags","answer","status","evidence","number","why","formula"}


def clean(value, limit=800):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError(f"字段应为 1 至 {limit} 字的文本")
    return " ".join(value.split())


def norm(s):
    return " ".join(unicodedata.normalize("NFC", s).split())


def unique_keys(pairs):
    data = {}
    for k, v in pairs:
        if k in data:
            raise ValueError(f"JSON 中存在重复字段 {k}，请合并后再生成")
        data[k] = v
    return data


def check(book, ledger):
    if not isinstance(book,dict) or "title" not in book:
        raise ValueError("缺少手册标题 title")
    clean(book["title"], 28)
    if set(book) != {"title","cards"}:
        raise ValueError("手册仅包含 title 和 cards")
    if not isinstance(book["cards"], list) or not book["cards"]:
        raise ValueError("没有速查卡")
    seen, numbers, groups = set(), set(), defaultdict(list)
    cards = []
    for i, row in enumerate(book["cards"], 1):
        if not isinstance(row,dict):
            raise ValueError(f"第 {i} 卡必须是对象")
        missing = FIELDS - set(EXTRA) - {"number","formula","why"} - set(row)
        if missing:
            raise ValueError(f"第 {i} 卡缺少 {sorted(missing)}")
        if set(row) - FIELDS:
            raise ValueError(f"第 {i} 卡存在未定义字段")
        c = {k: clean(row[k], n) for k,n in
             [("topic",22),("title",54),("answer",720),("status",8)]}
        for field, size in [("number",24),("why",480),("formula",120),*EXTRA.items()]:
            if field in row:
                c[field] = clean(row[field], size)
        if "paper" in c and "number" not in c:
            raise ValueError("卷别必须对应题号")
        if any(k in c for k in ("variables","units","condition")) and "formula" not in c:
            raise ValueError("计算信息必须提供公式")
        if c["status"] not in STATUS:
            raise ValueError(f"第 {i} 卡来源状态不明")
        if c["status"] in ("复算","冲突") and not c.get("why"):
            raise ValueError("复算或冲突须注明依据和差异")
        if not isinstance(row["tags"], list) or not 1 <= len(row["tags"]) <= 8:
            raise ValueError("每卡需 1 至 8 个关键词")
        c["tags"] = list(dict.fromkeys(clean(t,18) for t in row["tags"]))
        ev = row["evidence"]
        if not isinstance(ev, dict) or not ev:
            raise ValueError(f"第 {i} 卡无证据")
        for ref, quote in ev.items():
            if ref not in ledger["blocks"] or not re.fullmatch(r"D\d+-(?:[LPS]\d+|B\d+(?:R\d+)?)",ref):
                raise ValueError(f"第 {i} 卡引用不存在")
            if norm(clean(quote,300)) not in norm(ledger["blocks"][ref]):
                raise ValueError(f"第 {i} 卡引文不匹配 {ref}")
        if c["status"] == "原文" and not any(norm(c["answer"]) in norm(q) for q in ev.values()):
            raise ValueError("原文卡答案必须直接见于引文")
        if c["status"] == "冲突" and len(ev)<2:
            raise ValueError("冲突卡须同时列出至少两处证据")
        if set(ev).intersection(ledger.get("ocr_blocks",[])) and c["status"] not in ("待核","冲突"):
            raise ValueError(f"第 {i} 卡直接引用未核 OCR，请标待核或改引人工核对后的文字稿")
        c["refs"] = list(ev)
        number = "".join(unicodedata.normalize("NFKC", c.get("number","")).casefold().split())
        if number and number in numbers:
            raise ValueError("题号重复，跨卷须加卷别")
        numbers.add(number)
        key = (norm(c["title"]),norm(c["answer"]),number)
        if key in seen:
            raise ValueError("请合并重复卡和证据")
        seen.add(key)
        groups[key[0]].append(c)
        cards.append(c)
    for group in groups.values():
        if len({norm(c["answer"]) for c in group}) > 1:
            raise ValueError("同题异答，请合并为冲突卡或补充题目条件")
    topics = {t:i for i,t in enumerate(dict.fromkeys(c["topic"] for c in cards))}
    cards.sort(key=lambda c:topics[c["topic"]])
    for i,c in enumerate(cards,1):
        c["id"] = f"{i:03d}"
    return clean(book["title"],28), cards


def indexes(cards):
    tags = defaultdict(list)
    nums, formulas = [], []
    for c in cards:
        for t in c["tags"]:
            tags[t].append(c)
        if "number" in c:
            nums.append((c["number"], c))
        if "formula" in c:
            formulas.append((c["formula"],c))
    def natural(pair):
        label = unicodedata.normalize("NFKC",pair[0]).casefold()
        stems = "甲乙丙丁戊己庚辛壬癸"
        order = stems.find(label[0]) if label else -1
        return (order if order>=0 else len(stems),
                [int(x) if i%2 else x for i,x in enumerate(re.split(r"(\d+)",label))])
    if nums:
        yield "按题号", sorted(nums,key=natural)
    yield "按关键词", [(k,c) for k in sorted(tags) for c in tags[k]]
    if formulas:
        yield "公式与条件", formulas


def rows(c):
    yield "答案", c["answer"]
    if "formula" in c:
        yield "公式", c["formula"]
        for key,label in (("variables","变量"),("units","单位"),("condition","条件")):
            if key in c:
                yield label,c[key]
    if "why" in c:
        yield "说明", c["why"]
    yield "出处", " / ".join(c["refs"])


def heading(c):
    return "  ".join(filter(None,[c["id"],"["+c["status"]+"]",c.get("number"),c["title"]]))


def word(file,title,cards):
    from docx import Document
    from docx.shared import Mm,Pt,RGBColor
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
    d = Document()
    def bookmark(p, name, uid):
        start=OxmlElement("w:bookmarkStart")
        end=OxmlElement("w:bookmarkEnd")
        start.set(qn("w:name"),name)
        for element in (start,end):
            element.set(qn("w:id"),str(uid))
        p._p.insert(1 if p._p.pPr is not None else 0,start)
        p._p.append(end)
    def link(p, anchor, label):
        elem=OxmlElement("w:hyperlink")
        elem.set(qn("w:anchor"),anchor)
        run=p.add_run(label)
        run.font.color.rgb=RGBColor.from_string("00695E")
        run.underline=True
        elem.append(run._r)
        p._p.append(elem)
    section = d.sections[0]
    section.page_width,section.page_height = Mm(210),Mm(297)
    section.left_margin = section.right_margin = Mm(18)
    for style in ("Normal","Heading 1","Heading 2","Title"):
        s = d.styles[style]
        s.font.name = "Calibri"
        s.element.rPr.rFonts.set(qn("w:eastAsia"),"Microsoft YaHei")
        s.font.color.rgb = RGBColor.from_string("122339")
    d.styles["Normal"].font.size = Pt(11)
    d.core_properties.author = ""
    bookmark(d.add_heading(title,0),"IndexTop",0)
    d.add_paragraph("点击索引跳转，正文末尾可返回索引。冲突与待核条目请回查原材料。")
    for name, items in indexes(cards):
        d.add_heading(name,1)
        for label,c in items:
            p=d.add_paragraph()
            p.paragraph_format.space_after=Pt(2)
            link(p,"Card"+c["id"],f'{label}    /    {c["id"]}   {c["title"]}')
    d.add_page_break()
    topic = None
    for c in cards:
        if topic != c["topic"]:
            topic = c["topic"]
            d.add_heading(topic,1)
        bookmark(d.add_heading(heading(c),2),"Card"+c["id"],int(c["id"]))
        for label, value in rows(c):
            p = d.add_paragraph()
            p.add_run(label+"   ").bold = True
            p.add_run(value)
            if label=="出处":
                link(p,"IndexTop","    返回索引")
    d.save(file)


def build(source, plan, out, font=None, max_pages=None):
    from print_pdf import render
    from pypdf import PdfReader
    ledger, book = [json.loads(p.read_text(encoding="utf-8-sig"),object_pairs_hook=unique_keys) for p in (source,plan)]
    title,cards = check(book,ledger)
    if max_pages is not None and max_pages<1:
        raise ValueError("页数上限必须为正整数")
    if out.exists():
        raise ValueError("请指定全新的输出目录")
    out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp)/"book"
        stage.mkdir()
        pdf = stage/"guide.pdf"
        for compact in (False,True):
            positions,forward,back = render(pdf,title,cards,font,indexes,heading,rows,compact)
            reader = PdfReader(pdf)
            count = len(reader.pages)
            if not compact:
                normal_pages=count
            if max_pages is None or count<=max_pages:
                break
        if max_pages is not None and count>max_pages:
            raise ValueError(f"标准版 {normal_pages} 页，紧凑版 {count} 页，超过上限 {max_pages} 页。请缩短内容或拆分范围，未删减任何卡片")
        dest = {k:p for k,(p,_) in positions.items()}
        index_pages = min(dest.values())-1
        targets, returns = [], []
        for i,page in enumerate(reader.pages,1):
            for a in page.get("/Annots",[]):
                target = a.get_object()["/Dest"]
                target_page = reader.get_page_number(target[0].get_object())+1
                if i<=index_pages:
                    targets.append((target_page,float(target[2])))
                else:
                    returns.append(target_page)
        if (len(targets)!=len(forward) or len(forward)!=sum(len(v) for _,v in indexes(cards))
                or any(p!=positions[k][0] or abs(y-positions[k][1])>0.01
                       for (p,y),k in zip(targets,forward))
                or returns!=[back[c["id"]] for c in cards] or len(reader.outline)!=len(cards)+1):
            raise ValueError("索引跳转校验失败")
        word(stage/"guide.docx",title,cards)
        from study import write_study
        write_study(stage,title,cards,dest)
        used = {r for c in cards for r in c["refs"]}
        report = dict(layout="compact" if compact else "normal",normal_pages=normal_pages,cards=len(cards), pages=len(reader.pages), verified_links=len(targets),
                      index_pages=index_pages, return_links=len(returns),
                      card_pages=dest, review=[c["id"] for c in cards if c["status"] in ("冲突","待核")],
                      warnings=ledger["warnings"], unused_blocks=sorted(set(ledger["blocks"])-used))
        (stage/"check.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
        stage.rename(out)
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("plan",type=Path)
    p.add_argument("-o",required=True,type=Path)
    p.add_argument("--font",help="TrueType font path")
    p.add_argument("--max-pages",type=int,help="PDF 总页数上限，包含索引")
    a=p.parse_args()
    try:
        report=build(a.source,a.plan,a.o,a.font,a.max_pages)
        print({k:report[k] for k in ("cards","pages","verified_links","review")})
    except Exception as e:
        p.error(str(e))
