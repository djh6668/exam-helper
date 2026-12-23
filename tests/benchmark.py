from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(sys.argv[1])/"scripts"))
from guide import build
base=json.loads(Path("examples/cards.json").read_text(encoding="utf8"))
base["cards"]=[dict(base["cards"][0],number=f"A{i}",title=f"库存与用纸量 · 练习 {i}") for i in range(1,61)]
import tempfile
tmp=tempfile.TemporaryDirectory(dir=".")
plan=Path(tmp.name)/"cards.json"
plan.write_text(json.dumps(base),encoding="utf8")
r=build(Path("examples/ledger.json"),plan,Path(sys.argv[2]),max_pages=int(sys.argv[3]) if len(sys.argv)>3 else None)
tmp.cleanup()
print(r["pages"], min(r["card_pages"].values())-1, r["verified_links"])
