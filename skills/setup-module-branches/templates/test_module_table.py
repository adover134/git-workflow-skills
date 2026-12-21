import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
GUARD = ROOT / "guard.sh"
sys.path.insert(0, str(ROOT / ".claude" / "module"))
from skeleton import TABLE_HEAD, TABLE_RULE, modules_of  # noqa: E402

ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid",
       "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid",
       "HOME": "/tmp", "PATH": "/usr/bin:/bin:/usr/local/bin", "LC_ALL": "C"}
DIRS = ["web", "B", "docs", ".github", "project"]   # 맨 위 폴더. docs와 .github은 모듈이 아니다


def row(name, path, test="true"):
    return f"| `{name}` | [`{path}/`]({path}/) | 하는 일 | 담당 | 없음 | `{test}` |"


def readme(*rows, before="# 시험\n\n## 모듈\n\n", after="\n\n다음 절\n"):
    return before + "\n".join([TABLE_HEAD, TABLE_RULE, *rows]) + after


CASES = {
    "표 없음": "# 시험\n\n모듈 표가 없다\n",
    "하위 모듈": readme(row("web", "web"), row("page1", "web/src/pages/page1"), row("B", "B")),
    "CRLF": readme(row("web", "web"), row("page1", "web/src/pages/page1")).replace("\n", "\r\n"),
    "머리글만 있고 줄 없음": readme(),
    "읽을 수 없는 줄만": readme("| 설명만 있는 줄 |"),
    "칸이 모자란 줄": readme(row("web", "web"), "| `x` | [`x/`](x/) |"),
    "폴더에 backtick 없음": readme(row("web", "web"), "| `y` | y/ | 하는 일 | 담당 | 없음 | `true` |"),
    "이름에 backtick 없음": readme("| web | [`web/`](web/) | 하는 일 | 담당 | 없음 | `true` |"),
    "이름 안의 빈칸": readme(row("my mod", "web")),
    "칸 앞뒤 빈칸이 많음": readme("|   `web`   |   [`web/`](web/)   | 하는 일 | 담당 | 없음 | `true` |"),
    "끝에 /가 없는 폴더": readme("| `web` | [`web`](web) | 하는 일 | 담당 | 없음 | `true` |"),
    "표 뒤에 다른 표": readme(row("web", "web"), after="\n\n| 다른 | 표 |\n|---|---|\n| `z` | [`z/`](z/) |\n"),
    "표 바로 뒤 빈 줄 없이 글": readme(row("web", "web"), after="\n표 설명\n"),
    "끝에 | 없는 줄": readme(row("web", "web")[:-2], row("B", "B")),
    "줄 앞에 빈칸": readme("  " + row("web", "web")),
}


def guard_modules(repo):
    """guard.sh의 modules()만 꺼내 HEAD에서 실행한다."""
    script = ("eval \"$(sed -n '/^COMMON=/p;/^HEAD_ROW=/p;/^modules() {/,/^}/p' \"$1\")\"\n"
              "modules HEAD")
    out = subprocess.run(["bash", "-c", script, "_", str(GUARD)], cwd=repo, env=ENV,
                         capture_output=True, text=True, check=True).stdout
    return [tuple(line.split("\t")) for line in out.splitlines() if line]


def skeleton_modules(repo):
    """skeleton.py matrix가 읽은 모듈을 반환한다."""
    out = subprocess.run([sys.executable, str(ROOT / ".claude/module/skeleton.py"), "matrix"], cwd=repo, env=ENV,
                         capture_output=True, text=True, check=True).stdout
    return [(m["name"], m["path"]) for m in json.loads(out)["include"]]


def commit(repo, files):
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=repo, env=ENV, check=True)
    for d in DIRS:
        (repo / d).mkdir()
        (repo / d / "a.txt").write_text("a\n")
    for rel, text in files.items():
        (repo / rel).write_bytes(text.encode())
    subprocess.run(["git", "add", "-A"], cwd=repo, env=ENV, check=True)
    subprocess.run(["git", "commit", "-qm", "표"], cwd=repo, env=ENV, check=True)


@pytest.mark.parametrize("name", CASES)
def test_guard_and_skeleton_read_the_same_table(tmp_path, name):
    commit(tmp_path, {"project/modules.md": CASES[name]})
    assert guard_modules(tmp_path) == skeleton_modules(tmp_path)
    assert skeleton_modules(tmp_path) == [(m["name"], m["path"]) for m in modules_of(CASES[name], DIRS)]


@pytest.mark.parametrize("files, want", [
    ({"README.md": readme(row("web", "web"))}, [("web", "web")]),   # 0.27.0 이하는 README에 표가 있다
    ({"README.md": readme(row("web", "web")), "project/modules.md": readme(row("B", "B"))}, [("B", "B")]),
    ({"README.md": readme(row("web", "web")), "project/modules.md": "표 없음\n"}, [("web", "web")]),
])
def test_table_file_comes_before_readme(tmp_path, files, want):
    commit(tmp_path, files)
    assert guard_modules(tmp_path) == skeleton_modules(tmp_path) == want
