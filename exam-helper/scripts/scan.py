"""Local OCR of a single image or PDF page, in a temporary folder next to output."""
from pathlib import Path
import os
import subprocess
import re


def recognize(path, page, folder, language):
    if os.name != "nt":
        raise ValueError("内置 OCR 需要 Windows，请改用已校对的文字稿")
    from PIL import Image, ImageOps
    png=Path(folder).resolve()/"page.png"
    if page is None:
        with Image.open(path) as img:
            if img.width*img.height>48_000_000:
                raise ValueError("图片超过 4800 万像素，请缩小后再试")
            frame=ImageOps.exif_transpose(img)
            frame.thumbnail((4096,4096))
            rgba=frame.convert("RGBA")
            white=Image.new("RGB",rgba.size,"white")
            white.paste(rgba,mask=rgba.getchannel("A"))
            white.save(png)
    else:
        import pypdfium2 as pdfium
        with pdfium.PdfDocument(str(path)) as doc:
            pdf_page=doc[page]
            scale=min(3,4096/max(pdf_page.get_size()))
            pdf_page.render(scale=scale).to_pil().save(png)
    win=Path(os.environ["SystemRoot"])
    net=win/"Microsoft.NET/Framework64/v4.0.30319"
    meta=win/"System32/WinMetadata"
    refs=[net/"System.Runtime.dll",net/"System.Runtime.WindowsRuntime.dll"]
    refs.extend(meta/("Windows."+x+".winmd") for x in
                ("Foundation","Globalization","Storage","Graphics","Media"))
    exe=png.with_name("LocalOcr.exe")
    env=dict(os.environ,TMP=str(png.parent),TEMP=str(png.parent))
    if not exe.exists():
        compiler=subprocess.run([str(net/"csc.exe"),"/nologo","/utf8output","/out:"+str(exe),
            *["/r:"+str(x) for x in refs],str(Path(__file__).with_name("LocalOcr.cs"))],
            capture_output=True,timeout=45,env=env)
        if compiler.returncode:
            raise ValueError("本机 OCR 接口构建失败 "+(compiler.stdout+compiler.stderr).decode("utf8","replace")[:500])
    proc=subprocess.run([str(exe),str(png),language],env=env,
        stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=75)
    if proc.returncode:
        raise ValueError("Windows OCR 失败，请检查本地 OCR 语言包。"+proc.stderr.decode("utf8","replace")[:300])
    result=proc.stdout.decode("utf-8-sig").strip()
    return re.sub(r"(?<=[\u3400-\u9fff]) +(?=[\u3400-\u9fff])","",result)
