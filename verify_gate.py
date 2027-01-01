#!/usr/bin/env python3
"""Verification gate: a claim may be reported only if its evidence excerpt
is found in its source, under identical normalization on both sides.

Usage:
  verify_gate.py check claims.json
claims.json: [{"claim": "...", "source": "path-or-url", "excerpt": "原文摘录"}]

Exit codes: 0 = all pass; 1 = verification FAIL (incl. empty list/claim,
short excerpt, excerpt not found, source has no usable text);
2 = usage error; 3 = input/environment error (bad JSON, bad structure,
missing claims file, pdftotext not installed).

Normalization (applied to BOTH excerpt and source): Unicode NFKC, then
runs of spaces/tabs collapse to a single space and runs of newlines
collapse to a single newline. Newline semantics are preserved: a newline
is never folded into a space, so an excerpt cannot splice across a line
break in the source -- an excerpt containing a newline, or matching only
by crossing a source newline, FAILs. Excerpts must be at least 12
characters after normalization.
"""
import html
import json
import re
import shutil
import subprocess
import sys
import unicodedata
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

MIN_EXCERPT_LEN = 12


class InputError(Exception):
    """Bad claims file / structure -> exit 3."""


class EnvError(Exception):
    """Missing tool etc. -> exit 3."""


class SourceError(Exception):
    """Source unreadable / no usable text -> FAIL for that claim."""


SUPER = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾", "0123456789+-=()")
SUB = str.maketrans("₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎", "0123456789+-=()")

def norm(s):
    s = s or ""
    s = re.sub(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾]+", lambda m: "^(" + m.group().translate(SUPER) + ")", s)
    s = re.sub(r"[₀₁₂₃₄₅₆₇₈₉₊₋₌₍₎]+", lambda m: "_(" + m.group().translate(SUB) + ")", s)
    s = re.sub(r"[①-⓿㊀-㊉㉑-㉟㊱-㊿]", lambda m: "^(" + m.group() + ")", s)
    s = unicodedata.normalize("NFKC", s)
    s = s.replace("\r\n", "\n")
    s = re.sub(r"[\r\x0b\x0c\x1c-\x1e\x85\u2028\u2029]", "\n", s)
    s = re.sub(r"[^\S\n]+", " ", s)      # spaces/tabs -> one space
    s = re.sub(r" *\n[ \n]*", "\n", s)  # newline runs -> one newline
    return s.strip()


def esc(s):
    """Escape a value for one-line printing (newlines/control chars)."""
    return repr(str(s))


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self._skip = [], 0

    INLINE = {"span", "a", "b", "i", "em", "strong", "small",
              "mark", "u", "code", "font", "ins", "wbr", "kbd", "var", "bdi", "ruby", "rt", "rp", "big", "tt", "samp", "dfn", "bdo", "nobr", "data", "abbr", "cite", "q", "time", "label"}

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "s", "del", "strike", "template", "noscript"):
            self._skip += 1
        elif tag == "sup":
            self.parts.append("^(")
        elif tag == "sub":
            self.parts.append("_(")
        elif tag not in self.INLINE:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "s", "del", "strike", "template", "noscript") and self._skip:
            self._skip -= 1
        elif tag in ("sup", "sub"):
            self.parts.append(")")
        elif tag not in self.INLINE:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self._skip:
            self.parts.append(data)


def html_to_text(markup):
    p = _TextExtractor()
    p.feed(markup)
    p.close()
    return "".join(p.parts)


def decode_bytes(data, declared_charset=None):
    """Decode using declared charset, else <meta charset>, else utf-8/gb18030."""
    candidates = []
    if declared_charset:
        candidates.append(declared_charset)
    m = re.search(rb'charset=["\']?([\w-]+)', data[:4096], re.I)
    if m:
        candidates.append(m.group(1).decode("ascii", "ignore"))
    candidates += ["utf-8-sig", "gb18030"]
    for enc in candidates:
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", "replace")


def pdf_to_text(data, label):
    exe = shutil.which("pdftotext")
    if not exe:
        raise EnvError("pdftotext 未安装，无法抽取 PDF 文本")
    p = subprocess.run([exe, "-", "-"], input=data, capture_output=True)
    if p.returncode != 0:
        err = p.stderr.decode("utf-8", "ignore").strip().splitlines()
        raise SourceError(
            f"来源无可用文本: pdftotext 退出码 {p.returncode}"
            + (f" ({err[-1][:120]})" if err else ""))
    text = p.stdout.decode("utf-8", "ignore")
    if not norm(text):
        raise SourceError("来源无可用文本: PDF 抽取结果为空")
    return text


def bytes_to_text(data, label, content_type="", declared_charset=None):
    if data[:4] == b"%PDF":  # magic bytes, extension-independent
        return pdf_to_text(data, label)
    if label.lower().endswith(".pdf"):
        raise SourceError("来源无可用文本: 扩展名为 .pdf 但文件头不是 %PDF")
    text = decode_bytes(data, declared_charset)
    head = text.lower()
    if "html" in content_type or label.lower().endswith(
            (".html", ".htm", ".xhtml", ".shtml", ".php", ".asp", ".aspx", ".jsp")) \
            or re.search(r"</[a-z][a-z0-9:-]*\s*>|<!--|<(script|style)[\s>/]|<[a-z][a-z0-9:-]*\s+[a-z_:][-a-z0-9_:.]*\s*=|<[a-z][a-z0-9:-]*\s*/>|<(br|hr|img|input|meta|link|div|span|table|tr|td|th|ul|ol|li|h[1-6]|section|article|main|form|pre|blockquote|textarea|template|noscript|details|html|head|body)[\s>/]", head):
        text = html_to_text(text)
    if not norm(text):
        raise SourceError("来源无可用文本: 抽取结果为空")
    return text


def load_source(src, base_dir):
    """Return (normalized_text, final_url_or_None)."""
    if src.startswith(("http://", "https://")):
        req = urllib.request.Request(src, headers={"User-Agent": "verify-gate/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                data, final_url = resp.read(), resp.geturl()
                ctype = resp.headers.get_content_type() or ""
                charset = resp.headers.get_content_charset()
        except Exception as e:
            raise SourceError(f"来源读取失败: {e}")
        return norm(bytes_to_text(data, final_url, ctype, charset)), final_url
    path = Path(src)
    if not path.is_absolute():
        path = base_dir / path  # relative to claims.json, not CWD
    try:
        data = path.read_bytes()
    except OSError as e:
        raise SourceError(f"来源读取失败: {e}")
    return norm(bytes_to_text(data, str(path))), None


def load_claims(claims_path):
    try:
        raw = Path(claims_path).read_text(encoding="utf-8")
    except OSError as e:
        raise InputError(f"claims 文件读不了: {e}")
    try:
        claims = json.loads(raw)
    except json.JSONDecodeError as e:
        raise InputError(f"claims JSON 解析失败: {e}")
    if not isinstance(claims, list):
        raise InputError("claims 顶层必须是数组")
    for i, c in enumerate(claims, 1):
        if not isinstance(c, dict):
            raise InputError(f"#{i} 必须是对象")
        for key in ("claim", "source", "excerpt"):
            if key not in c:
                raise InputError(f"#{i} 缺少字段 {key}")
            if not isinstance(c[key], str):
                raise InputError(f"#{i} 字段 {key} 必须是字符串")
    return claims


def report(ok, i, claim, src, exc, detail, final_url=None):
    line = (f"{'PASS' if ok else 'FAIL'} #{i}: claim={esc(claim)} "
            f"| source={esc(src)} | excerpt={esc(exc)}")
    if final_url and final_url != src:
        line += f" | final_url={esc(final_url)}"
    print(f"{line} | {detail}")


def _main(argv):
    if len(argv) != 3 or argv[1] != "check":
        print(__doc__)
        return 2
    claims_path = Path(argv[2])
    try:
        claims = load_claims(claims_path)
    except InputError as e:
        print(f"ERROR 输入错误: {e}")
        return 3
    if not claims:
        print("FAIL 空清单: 没有任何 claim 可核实")
        print("结果: 0/0 通过")
        return 1
    base_dir = claims_path.resolve().parent
    cache, failed = {}, 0
    for i, c in enumerate(claims, 1):
        claim, src, exc = c["claim"], c["source"], c["excerpt"]
        n_exc = norm(exc)
        reason = None
        if not claim.strip():
            reason = "claim 为空"
        elif not src.strip():
            reason = "source 为空"
        elif not n_exc:
            reason = "无摘录"
        elif "\n" in n_exc:
            reason = "摘录跨换行: 摘录含换行，不允许跨行匹配"
        elif not src.startswith(("http://", "https://")) and \
                (base_dir / src).resolve() == claims_path.resolve():
            reason = "source 指向 claims 文件自身，不算证据"
        elif len(n_exc) < MIN_EXCERPT_LEN:
            reason = f"摘录过短: 归一化后 {len(n_exc)} 字符 < {MIN_EXCERPT_LEN}"
        if reason:
            report(False, i, claim, src, exc, f"reason={reason}")
            failed += 1
            continue
        try:
            if src not in cache:
                cache[src] = load_source(src, base_dir)
            text, final_url = cache[src]
        except EnvError as e:
            print(f"ERROR 环境错误: {e}")
            return 3
        except SourceError as e:
            report(False, i, claim, src, exc, f"reason={e}")
            failed += 1
            continue
        pos = text.find(n_exc)
        if pos < 0:
            report(False, i, claim, src, exc,
                   "reason=未找到摘录", final_url)
            failed += 1
        else:
            line_start = text.rfind("\n", 0, pos) + 1
            line_end = text.find("\n", pos)
            line = text[line_start:line_end if line_end >= 0 else len(text)]
            report(True, i, claim, src, exc,
                   f"hits={text.count(n_exc)} line={esc(line[max(0,pos-line_start-150):pos-line_start+len(n_exc)+150])}", final_url)
    print(f"结果: {len(claims) - failed}/{len(claims)} 通过")
    return 1 if failed else 0




def main(argv):
    """Outermost guard: any unexpected error -> exit 3, never a traceback."""
    try:
        return _main(argv)
    except BrokenPipeError:
        return 3
    except Exception as e:  # bad input / environment, not a verdict
        print(f"ERROR 输入/环境错误: {type(e).__name__}: {e}")
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv))
