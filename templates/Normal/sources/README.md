---
id: guide_sources
rdfs:label: 来源与原件
rdfs:comment: 按披露主体、文件类别和年份找原件、摘录及页行定位。
---
# 来源与原件

以发布者归档。供应商披露的合同按供应商查，发行人提交的合同附件按发行人查。连续披露按报告年度或申报年分层，并注明采用的日期含义。

- 原件示例为 `sources/originals/<主体>/filings/<年份>/annual-report.pdf`。保留原始字节、来源网址、采集日期和文件哈希。已被证据固定的原件路径保持不变。
- 对应摘录用 `sources/excerpts/<主体>/filings/<年份>/annual-report.md`，记录页码、表名、行号或段落。网页只有在线原址时，记录访问日期与定位。
- 同一文件支持多个主题时，在同一摘录中分段定位。更正公告单独归档，如 `annual-report-amendment.md`。沿用旧披露的事实继续引用原修订。
