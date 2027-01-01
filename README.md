# verify-gate 核实闸门

汇报前核实：每条结论登记 claim + source（文件/URL）+ excerpt（原文摘录），
脚本去源文件里搜摘录（忽略空白差异），搜不到即 FAIL、退出码 1，不许汇报该条。

```bash
verify-gate check claims.json
# claims.json: [{"claim":"...","source":"https://.../terms.pdf","excerpt":"原文"}]
```

支持 PDF（pdftotext）、文本文件、http(s) URL。无摘录直接 FAIL。
