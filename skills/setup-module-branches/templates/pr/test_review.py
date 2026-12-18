"""review.py가 AI에 보낼 파일을 고르는 방식의 test. AI는 부르지 않는다."""
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import review  # noqa: E402


def diff(path, line="x = 1"):
    return f"diff --git a/{path} b/{path}\n--- a/{path}\n+++ b/{path}\n@@ -0,0 +1 @@\n+{line}\n"


def run(monkeypatch, capsys, text, *args):
    sent = []
    monkeypatch.setattr(review, "ask", lambda code: sent.append(code) or "문제를 찾지 못함")
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))
    monkeypatch.setattr(sys, "argv", ["review.py", *args])
    review.main()
    return sent, capsys.readouterr().out


def test_generated_files_and_docs_are_not_sent(monkeypatch, capsys):
    sent, out = run(monkeypatch, capsys, diff("web/package-lock.json") + diff("web/app.js") + diff("web/README.md"))
    assert sent == [diff("web/app.js")]
    assert "`web/package-lock.json`, `web/README.md`" in out      # 보지 않은 파일은 보고서에 적는다


def test_no_code_means_no_call(monkeypatch, capsys):
    assert run(monkeypatch, capsys, diff("docs/a.md"), "--count")[1].strip() == "0"
    sent, out = run(monkeypatch, capsys, diff("docs/a.md"))
    assert sent == [] and "리뷰할 code가 없어" in out


def test_limit_counts_only_what_is_sent(monkeypatch, capsys):
    big = "a" * review.limit
    assert len(run(monkeypatch, capsys, diff("y.lock", big) + diff("a.py"))[0]) == 1
    sent, out = run(monkeypatch, capsys, diff("b.py", big))
    assert sent == [] and "너무 길어" in out


def test_a_line_inside_a_file_is_not_a_new_file():
    text = diff("a.py", "diff --git a/x.md b/x.md")
    assert review.split_files(text) == [("a.py", text)]


def test_korean_path():
    text = r'diff --git "a/\355\225\234.md" "b/\355\225\234.md"' + "\nnew file mode 100644\n"
    assert review.split_files(text)[0][0] == "한.md"
