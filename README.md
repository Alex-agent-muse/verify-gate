# verify-gate 核实闸门

汇报前核实：每条结论登记 claim + source（文件/URL）+ excerpt（原文摘录），
脚本去源文件里搜摘录，搜不到即 FAIL、不许汇报该条。

```bash
python3 verify_gate.py check claims.json
# claims.json: [{"claim":"...","source":"https://.../terms.pdf","excerpt":"原文"}]
```

规则：
- 摘录与来源同法归一化：Unicode NFKC + 空格/制表折叠为单个空格、换行折叠为
  单个换行。换行语义保留、不折叠成空格：摘录含换行、或只能靠跨越源文件
  换行才匹配的，一律 FAIL（禁止跨行/跨单元格拼接造句；HTML 表格 td/th、
  table、dt/dd、h5/h6 等分隔标签都产生换行分隔）。
- claim/source/excerpt 打印时转义（repr），其中的换行不会伪造输出行。
- 任何未预期异常由最外层兜底：退出码 3、不打印 traceback。
- 摘录归一化后至少 12 字符；空清单、空 claim 一律 FAIL。
- 支持 PDF（按 %PDF 魔数识别，pdftotext 抽取）、HTML（去标签/解实体，
  script/style 不计）、文本（utf-8/GB18030 charset 处理）、http(s) URL
  （打印重定向后最终 URL）。相对路径按 claims.json 所在目录解析。
- PASS 打印摘录上下文；FAIL 统一格式带 source、excerpt 与原因。
- 退出码：0 全过；1 核实 FAIL；2 用法错误；3 输入/环境错误
  （坏 JSON、结构错误、claims 文件缺失、pdftotext 未安装）。

测试（无 pytest 也可直接跑）：`python3 tests/test_verify_gate.py`

## 配套使用：存档 + 审计

闸门本身无法强制被调用，配套两个脚本让「用没用」可查：

- `run_and_archive.sh claims.json [label]`：跑闸门并把 claims 清单与输出按时间存档（默认 `~/workspace/verify-gate-log/`，可用 `VERIFY_GATE_LOG` 改目录）。汇报带来源数字前先跑它，没存档记录不汇报。
- `audit.sh`：列出全部存档记录及结果，列出存档并标出非0退出记录，供人工比对汇报（缺记录需有汇报清单才能比对）。存档是留痕，不是防篡改。
