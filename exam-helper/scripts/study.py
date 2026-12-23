"""Evidence-aware revision aids. No scoring from unlabelled sources."""
from collections import defaultdict
from html import escape
import json
import unicodedata


def paper_key(value):
    return "".join(unicodedata.normalize("NFKC",value).casefold().split())


def frequency(cards):
    papers = {}
    hits = defaultdict(set)
    seen = set()
    per_tag = defaultdict(list)
    for c in cards:
        if not c.get("paper"):
            continue
        paper = paper_key(c["paper"])
        papers.setdefault(paper,c["paper"])
        for tag in c["tags"]:
            hits[tag].add(paper)
            per_tag[tag].append(c["id"])
            seen.add(c["id"])
    return {"papers":list(papers.values()),"counted":len(seen),
            "tags":[{"tag":k,"papers":sorted(papers[p] for p in hits[k]),
                     "count":len(hits[k]),"cards":per_tag[k]}
                    for k in sorted(hits,key=lambda t:(-len(hits[t]),t))]}


def plans(cards, stats):
    weights = {item["tag"]:item["count"] for item in stats["tags"]}
    usable = [c for c in cards if c["status"] not in ("待核","冲突")]
    def rank(c):
        return -max(weights.get(t,0) for t in c["tags"])
    priority = sorted(usable,key=rank)
    tasks = [
        ("先遮住答案，按关键词复述条件和结论",priority),
        ("在纸上列式，检查单位，再看代入过程",[c for c in priority if "formula" in c]),
        ("对照出处核查分歧，缺证据的题保留待核",[c for c in cards if c["status"] in ("待核","冲突")]),
        ("合上讲义重做，记录错因并再试一次",priority)]
    result = {}
    for minutes,durations in ((30,[10,10,5,5]),(60,[20,20,10,10]),(180,[55,65,25,35])):
        active = [(task,items,d) for (task,items),d in zip(tasks,durations) if items]
        spare=minutes-sum(d for _,_,d in active)
        start=0
        steps=[]
        for i,(task,items,d) in enumerate(active):
            d+=spare if i==0 else 0
            steps.append({"start":start,"end":start+d,"task":task,
                          "cards":[c["id"] for c in items[:max(1,d//3)]]})
            start+=d
        result[str(minutes)]=steps
    return result


def write_study(folder,title,cards,pages):
    stats=frequency(cards)
    schedules=plans(cards,stats)
    count=len(stats["papers"])
    math=[c for c in cards if "formula" in c]
    data={"frequency":stats,"plans":schedules,"formulas":[c["id"] for c in math]}
    (folder/"study.json").write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
    h=escape
    by_id={c["id"]:c for c in cards}
    def refs(keys):
        return " ".join(f'<a class="chip" href="#c{k}">{k} {h(by_id[k]["title"])}</a>' for k in keys)
    html=['''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
*{box-sizing:border-box}body{max-width:880px;margin:auto;padding:22px;color:#122339;background:#f4f7f7;font:16px/1.65 system-ui,sans-serif;overflow-wrap:anywhere}
header,section,details{background:white;border-radius:15px;padding:18px 22px;margin:14px 0}
header{background:#122339;color:white;border-top:6px solid #ffb22c}h1,h2,h3,p{margin:7px 0}
header a{color:#78ecd7;margin-right:14px}a{color:#00695e}summary{cursor:pointer;font-weight:700}
.chip{display:inline-block;border-radius:6px;background:#e3f6f1;padding:3px 9px;margin:3px 0;font-size:14px;text-decoration:none}
small{color:#506476}b{color:#00695e}.warn{border-left:5px solid #da680c}article{padding:10px 0;border-top:1px solid #dde5e7}
:target{outline:3px solid #ffb22c}details[open] summary{margin-bottom:10px}
@media print{body{padding:0;background:white}section,article,details{break-inside:avoid}header,header a{color:#122339}}
</style>''',f'<title>{h(title)} · 考前冲刺</title><header id="top"><small style="color:#ffcb66">小工具研究所　 /　考前冲刺</small><h1>{h(title)}</h1>',
    '<nav><a href="#freq">跨卷考点</a><a href="#calc">计算专项</a>'+
    ''.join(f'<a href="#m{m}">{m} 分钟</a>' for m in schedules)+
    '<a href="#recall">遮答案自测</a></nav></header>',
    f'<section id="freq"><h2>跨卷考点</h2><p>已标卷别 {count} 套，纳入 {stats["counted"]} 张卡，共 {len(cards)} 张。一个标签在一套卷中最多计一次。仅描述样本，不预测考试。</p>']
    if count<2:
        html.append('<p>不足两套已标注试卷，无法比较跨卷频次。</p>')
    else:
        for item in stats["tags"]:
            html.append(f'<article><b>{h(item["tag"])}　{item["count"]} / {count} 套</b>　{h("、".join(item["papers"]))}<br>{refs(item["cards"])}</article>')
    html.append('</section><section id="calc"><h2>计算专项</h2>')
    if not math:
        html.append('<p>未提供公式卡。</p>')
    for c in math:
        html.append(f'<article><b>{h(c["title"])} · {h(c["status"])}</b><h3>{h(c["formula"])}</h3>')
        for key,label in (("variables","变量"),("units","单位"),("condition","条件")):
            html.append(f'<p>{label}　{h(c.get(key,"未提供，请回查"))}</p>')
        html.append(refs([c["id"]])+"</article>")
    html.append('</section>')
    for m,steps in schedules.items():
        html.append(f'<section id="m{m}"><h2>{m} 分钟冲刺</h2>')
        for s in steps:
            html.append(f'<article><b>{s["start"]}–{s["end"]} 分钟</b>　{s["task"]}<br>{refs(s["cards"])}</article>')
        html.append('</section>')
    html.append('<h2 id="recall">遮答案自测</h2><p>点击题目展开答案。页码对应旁边的 guide.pdf。</p>')
    for c in cards:
        k=c["id"]
        style="warn" if c["status"] in ("冲突","待核") else ""
        html.append(f'<details id="c{k}" class="{style}"><summary>{k}　{h(c.get("number",""))}　{h(c["title"])} · {h(c["status"])}</summary>')
        for key in ("answer","formula","why"):
            if key in c:
                html.append(f'<p>{h(c[key])}</p>')
        html.append(f'<small>第 {pages[k]} 页　{h(" / ".join(c["refs"]))}</small>　<a href="#top">回到顶部</a></details>')
    (folder/"study.html").write_text("\n".join(html)+"</html>",encoding="utf8")
