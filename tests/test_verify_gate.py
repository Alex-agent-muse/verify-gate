import json, subprocess, sys, pathlib
root = pathlib.Path(__file__).parent.parent
def run(claims, tmp_path):
    f = tmp_path / "claims.json"; f.write_text(json.dumps(claims))
    return subprocess.run([sys.executable, str(root/"verify_gate.py"), "check", str(f)],
                          capture_output=True, text=True)
def test_pass(tmp_path):
    src = tmp_path/"s.txt"; src.write_text("医疗 补偿 40万元")
    r = run([{"claim":"x","source":str(src),"excerpt":"医疗补偿40万元"}], tmp_path)
    assert r.returncode == 0
def test_fail_missing(tmp_path):
    src = tmp_path/"s.txt"; src.write_text("行李延误赔400")
    r = run([{"claim":"免赔400","source":str(src),"excerpt":"扣除400元免赔额"}], tmp_path)
    assert r.returncode == 1
def test_fail_no_excerpt(tmp_path):
    r = run([{"claim":"x","source":"s.txt","excerpt":""}], tmp_path)
    assert r.returncode == 1
