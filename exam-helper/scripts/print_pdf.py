"""Two-pass A4 layout. All navigation is derived from the final card positions."""
from pathlib import Path
from io import BytesIO
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor

W,H = A4
X = 39
NAVY,TEAL,GRAY,ORANGE = "#122339","#00695E","#465A6B","#A3410A"


def render(file,title,cards,font,indexes,heading,rows,compact=False):
    if not font:
        font = next((p for p in ["C:/Windows/Fonts/msyh.ttc","C:/Windows/Fonts/simhei.ttf",
                      "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"] if Path(p).is_file()),None)
    if not font:
        raise ValueError("请用 --font 指定含中文且允许嵌入的 TTF 或 TrueType TTC 字体")
    face = TTFont("Guide",str(font))
    pdfmetrics.registerFont(face)

    def width(s,size):
        return pdfmetrics.stringWidth(s,"Guide",size)

    def wrap(s,size,limit):
        line = ""
        for pos,char in enumerate(s):
            if not face.face.charToGlyph.get(ord(char)):
                raise ValueError("字体缺少字符 "+char+"，请换字体或改用纯文本公式")
            if width(line+char,size)>limit:
                cut = len(line) - 3 if len(s) - pos in (1, 2) and len(line)>6 else len(line)
                yield line[:cut]
                line = line[cut:]
            line += char
        if line:
            yield line

    for label in [title] + [c["topic"] for c in cards]:
        if len(list(wrap(label,16,W-2*X)))>1:
            raise ValueError("请缩短标题或主题")
    head_size,body_size,lead,gap,trail,step = (11,10,14,0,3,17) if compact else (12.5,11,16,3,7,20)
    index_size=9.5 if compact else 10.5
    sections = list(indexes(cards))
    positions, first_index = {}, {}
    # Retain every link, but print repeated keywords and formulas only once.
    chunks = []
    for section, items in sections:
        groups = {}
        for label, card in items:
            groups.setdefault(label, []).append(card)
        for label, group in groups.items():
            for offset in range(0,len(group),4):
                chunks.append((section,label,group[offset:offset+4]))
    total = 0
    for final in (False, True):
        pdf = Canvas(str(file) if final else BytesIO(),pagesize=A4)
        pdf.setTitle(title)
        pdf.setAuthor("")
        page = 0
        def text(x,y,s,size=11,color=NAVY,right=False):
            pdf.setFont("Guide",size)
            pdf.setFillColor(HexColor(color))
            (pdf.drawRightString if right else pdf.drawString)(x,y,s)
        def rect(x,y,w,h,color):
            pdf.setFillColor(HexColor(color))
            pdf.rect(x,y,w,h,fill=1,stroke=0)
        def start(label, index=False):
            nonlocal page
            if page:
                pdf.showPage()
            page += 1
            if index:
                pdf.bookmarkPage(f"idx{page}")
            rect(X,H-46,5,15,"#FFB22C")
            text(X+12,H-44,title,12)
            text(W-X,H-44,label if index else "正文速查",10,TEAL,True)
            rect(X,42,W-2*X,0.7,"#AED2CC")
            text(X,25,"来源定位    D 文件   P 页   B 段块   R 表行   S 幻灯片   L 行",8,GRAY)
            text(W-X,24,f"{page:02d}  /  {total:02d}",10,NAVY,True)
            return H-75

        y=start("速查索引",True)
        pdf.addOutlineEntry("速查索引","idx1")
        text(X,y-9,"先找题号，再查关键词" if sections[0][0]=="按题号" else "按关键词查找知识点",19)
        text(X,y-32,"按「卡号 / 页码」查找，点击跳转。橙色 * 表示冲突或待核。点击正文卡片标题返回索引。",10,GRAY)
        y -= 51
        previous=None
        stripe=0
        forward=[]
        for section,label,group in chunks:
            left=list(wrap(label,index_size,203))
            single=len(group)==1
            right=list(wrap(group[0]["title"],index_size,204)) if single else []
            height=(13 if compact else 15)*max(len(left),len(right))+(6 if compact else 8)
            if previous!=section and previous:
                y-=9
            if y-height-(24 if previous!=section else 0)<53:
                y=start("速查索引",True)
                previous=None
            if previous!=section:
                rect(X,y-24,W-2*X,24,NAVY)
                text(X+8,y-16,section,10,"#FFFFFF")
                text(X+222,y-16,"题目 / 同类卡片",10,"#FFFFFF")
                text(W-X-9,y-16,"卡号 / 页码",10,"#FFFFFF",True)
                y-=24
                previous=section
                stripe=0
            if stripe%2==0:
                rect(X,y-height,W-2*X,height,"#EDF6F4")
            stripe+=1
            for dx,lines,color in [(8,left,TEAL),(222,right,NAVY)]:
                for n,line in enumerate(lines):
                    text(X+dx,y-(13+13*n if compact else 15+15*n),line,index_size,color)
            for i,card in enumerate(group):
                key=card["id"]
                first_index.setdefault(key,page)
                forward.append(key)
                flag=card["status"] in ("冲突","待核")
                tag=("*" if flag else "")+key+" / "+str(positions.get(key,(0,0))[0])
                x1=X if single else X+216+i*75
                x2=W-X if single else x1+75
                size=10 if width(tag,10)<=69 else 8
                text(x2-6,y-(13 if compact else 15),tag,size,ORANGE if flag else TEAL,True)
                pdf.linkRect("",key,(x1,y-height,x2,y),relative=0,thickness=0)
            y-=height
        topic=None
        for c in cards:
            new = c["topic"]!=topic
            topic=c["topic"]
            header=list(wrap(heading(c),head_size,W-2*X-22))
            fields=list(rows(c))
            if compact:
                merged=[]
                for k,v in fields:
                    if k in ("单位","条件") and merged and merged[-1][0] in ("变量","单位"):
                        first,value=merged[-1]
                        merged[-1]=(first,value+"   "+k+"  "+v)
                    else:
                        merged.append((k,v))
                fields=merged
            lines=[(k,list(wrap(v,9.5 if k=="出处" else body_size,W-2*X-57))) for k,v in fields]
            height=step*len(header)+10+trail+sum(lead*len(ll)+gap for _,ll in lines)
            if height>H-140:
                raise ValueError("请拆分过长卡片 "+c["id"])
            if c is cards[0] or y-height-(34 if new else 0)<53:
                y=start(topic)
            if new:
                if y-34-height<53:
                    raise ValueError("主题首卡过长，请拆分 "+c["id"])
                text(X,y-16,topic,16,TEAL)
                y-=32
            key=c["id"]
            positions[key]=(page,y+10)
            pdf.linkRect("",f"idx{first_index[key]}",(X,y-step*len(header)-6,W-X,y),relative=0,thickness=0)
            pdf.bookmarkPage(key,fit="FitH",top=y+10)
            pdf.addOutlineEntry(key+" "+c["title"],key)
            color=ORANGE if c["status"] in ("冲突","待核") else NAVY
            rect(X,y-step*len(header)-6,W-2*X,step*len(header)+6,"#FFF1DD" if color==ORANGE else "#EAF3F3")
            for n,line in enumerate(header):
                text(X+8,y-step+2-n*step,line,head_size,color)
            y-=step*len(header)+10
            for label,ll in lines:
                text(X+8,y-13,label,10,TEAL)
                for line in ll:
                    text(X+52,y-13,line,9.5 if label=="出处" else body_size,GRAY if label=="出处" else NAVY)
                    y-=lead
                y-=gap
            y-=trail
        total=page
        pdf.save()
    return positions,forward,first_index
