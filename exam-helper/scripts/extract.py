"""Read approved local sources into a private evidence ledger."""
import argparse
import tempfile
from contextlib import nullcontext
import json
import re
from pathlib import Path
from zipfile import ZipFile


def blocks(path):
    ext = path.suffix.lower()
    if ext in {".txt", ".md"}:
        for i, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            if line.strip():
                yield f"L{i}", line
    elif ext in {".png",".jpg",".jpeg",".bmp"}:
        yield "P1", ""
    elif ext == ".pdf":
        from pypdf import PdfReader
        reader = PdfReader(path)
        if reader.is_encrypted and not reader.decrypt(""):
            raise ValueError("加密 PDF，需先提供可读取的副本")
        for i, page in enumerate(reader.pages, 1):
            yield f"P{i}", page.extract_text() or ""
    elif ext in {".docx", ".pptx"}:
        with ZipFile(path) as archive:
            if sum(x.file_size for x in archive.infolist()) > 256 * 1024**2:
                raise ValueError("请拆分过大的 Office 文档")
        if ext == ".docx":
            from docx import Document
            from docx.table import Table
            for i, item in enumerate(Document(path).iter_inner_content(), 1):
                if isinstance(item, Table):
                    for j, row in enumerate(item.rows, 1):
                        yield f"B{i}R{j}", " | ".join(c.text for c in row.cells)
                elif item.text.strip():
                    yield f"B{i}", item.text
        else:
            from pptx import Presentation
            def read_shapes(shapes):
                for shape in shapes:
                    if hasattr(shape, "shapes"):
                        yield from read_shapes(shape.shapes)
                    elif shape.has_text_frame:
                        yield shape.text
                    elif shape.has_table:
                        for row in shape.table.rows:
                            yield " | ".join(c.text for c in row.cells)
            for i, slide in enumerate(Presentation(path).slides, 1):
                yield f"S{i}", "\n".join(read_shapes(slide.shapes))
    else:
        raise ValueError(f"不支持 {ext}，请转换为 PDF、DOCX、PPTX、TXT 或 MD")


def extract(paths,ocr="off",language="zh-Hans-CN",folder=None):
    if ocr not in ("off","auto","all"):
        raise ValueError("OCR 模式无效")
    ctx = tempfile.TemporaryDirectory(dir=folder or paths[0].parent) if ocr!="off" else nullcontext()
    with ctx as work:
        return _extract(paths,ocr,language,work)


def _extract(paths,ocr,language,work):
    result = {"files": {}, "blocks": {}, "warnings": []}
    for i, path in enumerate(paths, 1):
        key = f"D{i}"
        result["files"][key] = path.name
        found = False
        image = path.suffix.lower() in {".png",".jpg",".jpeg",".bmp"}
        if image and ocr=="off":
            raise ValueError("图片输入需要 --ocr auto 或 --ocr all")
        for loc, raw in blocks(path):
            ref = f"{key}-{loc}"
            if loc.startswith("P") and (ocr=="all" or (ocr=="auto" and len(raw.strip())<12)):
                from scan import recognize
                scanned = recognize(path,None if image else int(loc[1:])-1,work,language)
                if scanned.strip():
                    raw = scanned
                    result.setdefault("ocr_blocks",[]).append(ref)
                    result["warnings"].append(f"{ref} OCR 需逐项对照原图，尤其数字、符号和单位")
                    if re.search(r"\d[ \t]+\d",raw):
                        result["warnings"].append(f"{ref} 数字间有空格，可能误拆，禁止盲目拼接")
                else:
                    result["warnings"].append(f"{ref} OCR 未识别文字")
            text = re.sub(r"[\x00-\x08\x0b-\x1f]", " ", raw).strip()
            if not text.strip(" |"):
                result["warnings"].append(f"{ref} 无可提取文字，需看原图或 OCR")
                continue
            if "\ufffd" in text or (loc.startswith(("P", "S")) and len(text) < 12):
                result["warnings"].append(f"{ref} 文字少或乱码，人工核对")
            found = True
            result["blocks"][ref] = text
        if not found:
            result["warnings"].append(f"{key} 整份未读到正文")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="+", type=Path)
    parser.add_argument("-o", required=True, type=Path)
    parser.add_argument("--ocr",choices=("off","auto","all"),default="off")
    parser.add_argument("--language",default="zh-Hans-CN")
    args = parser.parse_args()
    try:
        if args.o.exists():
            raise ValueError("输出文件已存在")
        data = extract(args.sources,args.ocr,args.language,args.o.parent)
        with args.o.open("x", encoding="utf-8") as out:
            json.dump(data, out, ensure_ascii=False, indent=2)
        print(len(data["blocks"]), "blocks", *data["warnings"], sep="\n")
        if not data["blocks"]:
            raise SystemExit(2)
    except Exception as e:
        parser.error(str(e))
