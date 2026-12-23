# 开卷考试神器 v1.2.0

小工具研究所 · Codex Skill · exam-helper

把已有讲义、课件和练习卷整理成一份适合翻查的手册。先打开 [两页 A4 样例](examples/output/guide.pdf) 或 [可编辑 Word](examples/output/guide.docx)。首页按题号、关键词及公式跳转，正文保留条件、依据和需核对的答案。纸质版看右侧页码。DOCX 支持内部书签链接，部分编辑器需按住 Ctrl 点击，分页随字体和软件变化。

## v1.2 先体验

打开 [离线冲刺页](examples/compact/study.html)，再对照 [标准版 3 页](examples/advanced/guide.pdf)、[紧凑版 2 页](examples/compact/guide.pdf) 与 [可编辑 Word](examples/compact/guide.docx)。HTML 可离线使用，无需服务器或联网。点题目可展开答案。PDF 用于打印，冲刺页单独交付。

> 用 $exam-helper 整理这三套卷和讲义。扫描页用本机 OCR，疑似误读的数字先标出来。按独立卷数统计考点，把计算题的变量、单位和适用条件写清。最多一张双面 A4，另做 60 分钟冲刺计划。

1. **本地 OCR** 支持 PNG、JPEG、BMP 和扫描 PDF。使用 64 位 Windows、系统 .NET Framework 4.x 的 csc.exe、Windows 元数据和相应 OCR 语言包。首次识别在输出目录旁的临时文件夹编译所附 LocalOcr.cs，当前批次复用，结束后自动清理。普通文字资料不需要此环境。
2. **跨卷频次** 在 [进阶卡片](examples/advanced.json) 中用 paper 标注卷名，用 number 保留卷别和题号。按相同标签在不同已标试卷中出现的套数统计。同卷重复不加分，全半角、空格及大小写差异会合并。无卷别的卡不计入分母，不足两套不展示跨卷排名。先统一同义标签，检查是否漏卷。样例有 7 卡，6 张题卡来自 3 套卷，合格率出现在 2 套。样本频次不是考试概率。
3. **限页** 标准版超限后重新排版，将正文字号由 11 pt 调为 10 pt，合并计算字段、收紧行距，保留全部内容。check.json 中 normal_pages、layout、pages 分别记录标准页数、实际模式与最终页数。
4. **计算专项** 公式卡填写 formula、variables、units、condition 和 why。冲刺页按公式汇总并跳转到卡片查看代入过程。不自动验证数值正确性。
5. **限时冲刺** study.html 与 study.json 同时含 30、60、180 分钟计划。优先看跨卷出现的考点，按时间抽取复述、列式、核疑、重做任务；无可用题的阶段会被省略并重新分配时间。建议用时不代表能学完整门课程。

### 复现进阶例子

按下文创建 Python 环境后，在发布包根目录执行。前两行是 Windows OCR 可选步骤。后两行使用已核文字，其他系统也能独立运行。

```powershell
& $py -m pip install -r exam-helper/requirements-ocr.txt
& $py exam-helper/scripts/extract.py examples/scan.png examples/scan.pdf --ocr auto -o my-ocr.json
& $py exam-helper/scripts/extract.py examples/notes.md examples/quiz.txt examples/checked.txt -o my-source.json
& $py exam-helper/scripts/guide.py my-source.json examples/advanced.json -o my-book --max-pages 2
```

[图片](examples/scan.png)和[扫描 PDF](examples/scan.pdf)是同一道新编题的两种输入。看 [实测原始识别](examples/ocr.json) 可见「114」可能读成「1 14」。核对原图后在 [checked.txt](examples/checked.txt) 保留丙卷第 1 题，来源为 scan.pdf 第 1 页，对应进阶例子的 D3-L1。114 / 120 = 95%。请勿把两个副本算成两份试卷。

默认 --ocr off。auto 只处理单张图片及提取文字不足 12 字符的 PDF 页，带长页眉的扫描页可能漏检。--ocr all 对每个 PDF 页重新识别，优先采用非空识别结果，先保留文本版。英语可指定 --language en-US。识别不同于校对，ocr_blocks 的原始证据只能用于待核或冲突卡。未安装对应语言包、系统禁止运行本地程序或使用非 Windows 环境时，改用已核文字。请不要关闭系统安全设置。

## 快速翻查

- PDF 按甲乙丙和数字顺序列题号。相同关键词或公式一行最多列四个「卡号 / 页码」，每个编号都可点击。橙色星号标出需要回查的卡片，黑白打印也可辨认。点卡片标题返回它首次出现的索引页。Word 中点「返回索引」回到首页。
- 若允许携带两张双面 A4，可在 guide.py 的命令末尾加 `--max-pages 4`。索引也计入上限。紧凑版仍超限时显示实际页数并停止，不会静默删除内容。该上限只控制 PDF。
- 题号「甲卷２」与「甲卷 2」视为重复。引文保持严格比对，m² 与 m2 仍有区别。发现 JSON 同名字段时会报错，避免后面的值悄悄覆盖答案。
- [压力测试说明](benchmark.md) 提供跨版本对照。实际节省页数取决于关键词重复程度。

## 在 Codex 中使用

1. 解压完整包。把包含 SKILL.md 的 exam-helper 文件夹放在项目的 .agents/skills/ 下，路径为 .agents/skills/exam-helper/SKILL.md。不要把整份发布包当成技能目录。已存在时保留原版本再更新。
2. 在项目中打开新会话。让 Codex 选用已装依赖的 Python 3.10+ 环境，或按下方命令安装。PDF 需要允许嵌入且覆盖正文的中文字库。Windows 默认寻找微软雅黑或黑体，其他环境可指定 TrueType 字体。
3. 明确材料、章节、题型和允许携带的页数。例如

> 用 $exam-helper 整理附件中的讲义和两套练习。限第 1 至 3 章，优先计算题和易混概念。保留卷别和题号，列出公式条件和不同版本答案，生成适合双面打印的 A4 PDF、Word 和核对清单。如超过 4 页告诉我省略了什么。

> 用 $exam-helper 把课件做成零基础讲义。按概念、例子、易错点组织，不要虚构题号。看不清的图表列出页码。

> 用 $exam-helper 逐题整理两份试卷。选择题写出选项内容，计算题列代入过程与单位，答案冲突时同时保留两处出处。

材料变动后重新提取并重新核对证据，避免沿用旧页码。使用前确认考试允许携带的材料、页数及形式。

## 独立运行示例

在解压后的根目录运行。以下为 Windows PowerShell 示例，python 应指向已安装的 Python 3.10 或更新版本。

```powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r exam-helper/requirements.txt
& $py exam-helper/scripts/extract.py examples/notes.md examples/quiz.txt -o demo-source.json
& $py exam-helper/scripts/guide.py demo-source.json examples/cards.json -o demo-book
& $py -B -m unittest discover -s tests -v
```

macOS / Linux 使用 python3 -m venv .venv 和 .venv/bin/python 替代上述解释器。若没有默认字体，生成时增加 --font "/path/to/font.ttf"，测试时用 EXAM_FONT 环境变量设置同一字体。输出文件和目录必须是新路径，第二次运行换一个名字。

**换成自己的材料时，先让 Codex 按 [SKILL.md](exam-helper/SKILL.md) 编写新的 cards.json。** 提取脚本只读文字，生成脚本只负责校验和排版。离开 Codex 也可以人工填写 [卡片模板](examples/cards.json)，无需调用在线接口。命令行不会自动总结未知教材。

## 样例与来源

「纸星工坊」是虚构的生产计划小课。所有题目和数据均为本例新编。D1 对应 notes.md，D2 对应 quiz.txt。双面打印样例选 A4、实际大小、长边翻转。

- 两份材料共 12 个文本块。D1-L1 是标题，无需出卡。005 展示两种包装口径，006 缺排序规则，均需回查。这里有意保留分歧来展示处理方法。
- 输入顺序决定 D 编号。P 是 PDF 物理页，S 是幻灯片，B 是 DOCX 正文段或表块，R 是表格行，L 是 UTF-8 文本行。编号从 1 开始。对照 examples/ledger.json 可以查到原文。
- check.json 记录页数、卡数、索引页数、正向链接目标页与纵坐标校验数、返回链接数、待核卡号、提取警告与未引用文本块。未引用的页要复查，已引用的页也可能只覆盖部分内容。不要将引用比例当作知识点覆盖率。
- status 可取原文、归纳、复算、冲突、待核。引用校验只检查连续文字是否存在。结论、选项和计算仍需核验。题号按文本和数字自然排序，关键词按字符顺序排列。

## 输入边界与隐私

支持文字型 PDF、DOCX 正文段落与表格、PPTX 幻灯片文字及表格、UTF-8 TXT 和 Markdown。旧 DOC/PPT 请先转格式。图片、手写内容、公式对象、页眉脚注、备注、复杂分栏及嵌套表格可能遗漏。Office 内嵌图片不做 OCR；空白 PDF 页会报警，图文混排仍需抽查原图。PDF 密码保护、字体缺字或卡片太长时，先处理提示再重试。建议按章节分批处理大文件。

本地脚本不联网。使用 Codex 整理时按所用账号和工作区的数据处理规则选择材料。ledger.json 含原文与文件名，cards.json 含引文，结果也可能带敏感内容。不要把真实工作目录直接公开。本包不含真实课程文件、账号、外部字体安装包或第三方库副本。

## 验证与依赖

Windows / Python 3.12 上运行 47 项测试，包括五种输入、原文校验、上下标、冲突、重复题号、无题库、缺字、禁止覆盖、长索引跳转及私有字段隔离。实测依赖版本为 python-docx 1.2.0、python-pptx 1.0.2、pypdf 6.21.4 和 reportlab 4.4.10。OCR 实测 Pillow 13.0.0、pypdfium2 5.13.0。设置 $env:EXAM_OCR_TEST="1" 后再运行测试可包含 Windows OCR 实测，默认跳过该项。未在其他系统或实体打印机上验证。

OCR 辅助库见 [Pillow](https://github.com/python-pillow/Pillow) 与 [pypdfium2](https://github.com/pypdfium2-team/pypdfium2)。依赖项目与许可见 [python-docx](https://github.com/python-openxml/python-docx)（MIT）、[python-pptx](https://github.com/scanny/python-pptx)（MIT）、[pypdf](https://github.com/py-pdf/pypdf)（BSD-3-Clause）、[ReportLab](https://github.com/MrBitBucket/reportlab-mirror)（BSD-3-Clause）。
