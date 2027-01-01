import json, pathlib, subprocess, sys, tempfile
root = pathlib.Path(__file__).parent.parent

def run(claims, tmp_path, raw=None):
    f = tmp_path / "claims.json"
    f.write_text(raw if raw is not None else json.dumps(claims, ensure_ascii=False),
                 encoding="utf-8")
    return subprocess.run([sys.executable, str(root / "verify_gate.py"),
                           "check", str(f)], capture_output=True, text=True)

def test_pass_prints_context(tmp_path):
    src = tmp_path / "s.txt"
    src.write_text("前文 医药补偿为人民币40万元整 后文", encoding="utf-8")
    r = run([{"claim": "医疗40万", "source": str(src),
              "excerpt": "医药补偿为人民币40万元整"}], tmp_path)
    assert r.returncode == 0, r.stdout
    assert "PASS #1" in r.stdout and "line=" in r.stdout and "hits=1" in r.stdout
    assert "医药补偿为人民币40万元整" in r.stdout
    assert f"source='{src}'" in r.stdout

def test_fail_missing_unified_format(tmp_path):
    src = tmp_path / "s.txt"; src.write_text("行李延误赔400", encoding="utf-8")
    r = run([{"claim": "免赔400", "source": str(src),
              "excerpt": "扣除人民币400元免赔额后赔付"}], tmp_path)
    assert r.returncode == 1
    assert "FAIL #1" in r.stdout and f"source='{src}'" in r.stdout
    assert "excerpt='扣除人民币400元免赔额后赔付'" in r.stdout
    assert "reason=未找到摘录" in r.stdout

def test_empty_list_fails(tmp_path):
    r = run([], tmp_path)
    assert r.returncode == 1 and "空清单" in r.stdout

def test_empty_claim_fails(tmp_path):
    src = tmp_path / "s.txt"; src.write_text("医药补偿为人民币40万元整", encoding="utf-8")
    r = run([{"claim": "  ", "source": str(src),
              "excerpt": "医药补偿为人民币40万元整"}], tmp_path)
    assert r.returncode == 1 and "claim 为空" in r.stdout

def test_short_excerpt_fails(tmp_path):
    src = tmp_path / "s.txt"; src.write_text("医药补偿40万元", encoding="utf-8")
    r = run([{"claim": "x", "source": str(src), "excerpt": "医药补偿40万元"}], tmp_path)
    assert r.returncode == 1 and "摘录过短" in r.stdout

def test_no_cross_line_splice(tmp_path):
    # whitespace collapses to a separator, never deleted: an excerpt that
    # joins two lines without the separator must not match.
    src = tmp_path / "s.txt"
    src.write_text("医药补偿为人民币\n40万元整且无免赔", encoding="utf-8")
    r = run([{"claim": "x", "source": str(src),
              "excerpt": "医药补偿为人民币40万元整且无免赔"}], tmp_path)
    assert r.returncode == 1 and "未找到摘录" in r.stdout
    # newline is preserved, not folded to a space: a space-joined excerpt
    # crossing the source newline must also FAIL.
    r2 = run([{"claim": "x", "source": str(src),
               "excerpt": "医药补偿为人民币 40万元整且无免赔"}], tmp_path)
    assert r2.returncode == 1 and "未找到摘录" in r2.stdout
    # an excerpt containing a newline itself FAILs as cross-line.
    r3 = run([{"claim": "x", "source": str(src),
               "excerpt": "医药补偿为人民币\n40万元整且无免赔"}], tmp_path)
    assert r3.returncode == 1 and "跨换行" in r3.stdout

def test_bad_json_exit3(tmp_path):
    r = run(None, tmp_path, raw="{not json")
    assert r.returncode == 3 and "输入错误" in r.stdout

def test_bad_structure_exit3(tmp_path):
    r = run([{"claim": "x", "source": "s.txt"}], tmp_path)
    assert r.returncode == 3 and "缺少字段 excerpt" in r.stdout
    r = run({"claim": "x"}, tmp_path)
    assert r.returncode == 3 and "顶层必须是数组" in r.stdout

def test_pdf_failure_reported(tmp_path):
    fake = tmp_path / "fake.pdf"; fake.write_bytes(b"%PDF-1.4 garbage not a pdf")
    r = run([{"claim": "x", "source": str(fake),
              "excerpt": "医药补偿为人民币40万元整"}], tmp_path)
    assert r.returncode == 1 and "来源无可用文本" in r.stdout
    notpdf = tmp_path / "not.pdf"; notpdf.write_text("普通文本冒充", encoding="utf-8")
    r = run([{"claim": "x", "source": str(notpdf),
              "excerpt": "医药补偿为人民币40万元整"}], tmp_path)
    assert r.returncode == 1 and "文件头不是 %PDF" in r.stdout

def test_html_stripped_and_entities(tmp_path):
    src = tmp_path / "s.html"
    src.write_text("<html><head><style>.x{}</style></head><body>"
                   "<p>医药补偿为人民币40万元&amp;住院津贴</p>"
                   "<script>var a='医药补偿为人民币99万元整';</script>"
                   "</body></html>", encoding="utf-8")
    r = run([{"claim": "x", "source": str(src),
              "excerpt": "医药补偿为人民币40万元&住院津贴"}], tmp_path)
    assert r.returncode == 0, r.stdout
    r = run([{"claim": "x", "source": str(src),
              "excerpt": "医药补偿为人民币99万元整"}], tmp_path)
    assert r.returncode == 1  # script content must not count

def test_nfkc_and_relative_path(tmp_path):
    # full-width digits in source, half-width in excerpt; source path
    # relative to claims.json directory.
    (tmp_path / "s.txt").write_text("医药补偿为人民币４０万元整", encoding="utf-8")
    r = run([{"claim": "x", "source": "s.txt",
              "excerpt": "医药补偿为人民币40万元整"}], tmp_path)
    assert r.returncode == 0, r.stdout

def test_gbk_charset(tmp_path):
    (tmp_path / "s.txt").write_bytes("医药补偿为人民币40万元整".encode("gbk"))
    r = run([{"claim": "x", "source": "s.txt",
              "excerpt": "医药补偿为人民币40万元整"}], tmp_path)
    assert r.returncode == 0, r.stdout

def test_html_table_cells_not_spliced(tmp_path):
    src = tmp_path / "s.html"
    src.write_text("<html><body><table><tr><td>行李延误赔付</td>"
                   "<td>400元整且无免赔额</td></tr></table>"
                   "<dl><dt>医药补偿</dt><dd>为人民币40万元整</dd></dl>"
                   "<h5>住院津贴说明</h5><h6>每日200元整</h6>"
                   "</body></html>", encoding="utf-8")
    for exc in ("行李延误赔付 400元整且无免赔额",
                "医药补偿 为人民币40万元整",
                "住院津贴说明 每日200元整"):
        r = run([{"claim": "x", "source": str(src), "excerpt": exc}], tmp_path)
        assert r.returncode == 1, (exc, r.stdout)

def test_html_block_end_not_spliced(tmp_path):
    src = tmp_path / "s.html"
    src.write_text("<div>行李延误保障400</div>医疗免赔额说明"
                   "<section>意外伤害保障</section><article>医药补偿说明</article>",
                   encoding="utf-8")
    for exc in ("行李延误保障400医疗免赔额",
                "意外伤害保障医药补偿说明"):
        r = run([{"claim": "x", "source": str(src), "excerpt": exc}], tmp_path)
        assert r.returncode == 1, (exc, r.stdout)

def test_bad_input_no_traceback_exit3(tmp_path):
    # NUL byte in source path raises ValueError deep in Path handling;
    # outermost guard must turn it into exit 3 without a traceback.
    r = run([{"claim": "x", "source": "a\x00b.txt",
              "excerpt": "医药补偿为人民币40万元整"}], tmp_path)
    assert r.returncode == 3, r.stdout + r.stderr
    assert "Traceback" not in r.stderr and "ERROR" in r.stdout

def test_claim_source_escaped(tmp_path):
    src = tmp_path / "s.txt"; src.write_text("医药补偿为人民币40万元整", encoding="utf-8")
    r = run([{"claim": "伪造\nPASS #9: 假行", "source": str(src),
              "excerpt": "医药补偿为人民币40万元整"}], tmp_path)
    assert r.returncode == 0, r.stdout
    assert "\\nPASS #9" in r.stdout  # newline escaped, not a real line
    assert "\nPASS #9" not in r.stdout

def test_overall_review_regressions(tmp_path):
    # HTML misdetection: .txt file with head/script must strip script
    src = tmp_path / "s.txt"
    src.write_text("<!--x--><head><script>医药补偿为人民币40万元整</script></head><body>正文</body>", encoding="utf-8")
    r = run([{"claim": "x", "source": str(src), "excerpt": "医药补偿为人民币40万元整"}], tmp_path)
    assert r.returncode == 1, r.stdout
    # Unicode line separator cannot be crossed with a space
    src2 = tmp_path / "u.txt"; src2.write_text("行李延误\u2028医疗免赔额说明", encoding="utf-8")
    r = run([{"claim": "x", "source": str(src2), "excerpt": "行李延误 医疗免赔额"}], tmp_path)
    assert r.returncode == 1, r.stdout
    # HTML fragment without html/head/body
    src3 = tmp_path / "f.txt"
    src3.write_text("<div>正文</div><script>医药补偿为人民币40万元整</script>", encoding="utf-8")
    r = run([{"claim": "x", "source": str(src3), "excerpt": "医药补偿为人民币40万元整"}], tmp_path)
    assert r.returncode == 1, r.stdout
    # source = claims file itself
    r = run([{"claim": "x", "source": "claims.json", "excerpt": "医药补偿为人民币40万元整"}], tmp_path)
    assert r.returncode == 1, r.stdout


def test_superscript_not_glued(tmp_path):
    src = tmp_path / "s.html"
    src.write_text("<html><body>限额5000<sup>1</sup>元人民币整</body></html>", encoding="utf-8")
    r = run([{"claim": "x", "source": str(src), "excerpt": "限额50001元人民币整"}], tmp_path)
    assert r.returncode == 1, r.stdout
    src2 = tmp_path / "u.txt"; src2.write_text("年度累计限额5000¹元人民币整", encoding="utf-8")
    r = run([{"claim": "x", "source": str(src2), "excerpt": "年度累计限额50001元人民币整"}], tmp_path)
    assert r.returncode == 1, r.stdout
    src3 = tmp_path / "t.txt"; src3.write_text("若 a<b>c 则费用为100元，否则为200元人民币整", encoding="utf-8")
    r = run([{"claim": "x", "source": str(src3), "excerpt": "若 ac 则费用为100元，否则为200元人民币整"}], tmp_path)
    assert r.returncode == 1, r.stdout

if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items())
             if n.startswith("test_") and callable(f)]
    failed = 0
    for name, fn in tests:
        with tempfile.TemporaryDirectory() as d:
            try:
                fn(pathlib.Path(d)); print(f"ok {name}")
            except Exception as e:
                failed += 1; print(f"FAIL {name}: {e!r}")
    print(f"{len(tests) - failed}/{len(tests)} tests passed")
    sys.exit(1 if failed else 0)

