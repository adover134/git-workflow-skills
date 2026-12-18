"""모듈 표와 모듈 하나의 뼈대. 팀장 설정(install.py), 팀원 설정(setup.py), test.yml이 함께 쓴다.

모듈 목록은 README의 모듈 표 하나에만 있다. 표가 없으면 맨 위 폴더 하나가 모듈 하나다.
  python3 .claude/module/skeleton.py matrix    test.yml의 matrix(JSON)를 출력한다(저장소 맨 위에서)
"""
import json
import os
import re
import sys

TABLE_HEAD = "| 모듈 | 폴더 | 하는 일 | 담당 | 부르는 모듈 | test |"
TABLE_RULE = "|---|---|---|---|---|---|"
PY_TEST = "pip install -r requirements.txt pytest && python -m pytest"
NOT_MODULES = {".github", ".claude", ".githooks", "tests", "shared", "restore", "backup", "docs", "data", "models"}
NAME = r"[A-Za-z0-9][A-Za-z0-9_.-]*"

MODULE_README = """# {name}

{role}

| 항목 | 값 |
|---|---|
| 폴더 | `{path}/` |
| 담당 | 저장소 맨 위 `README.md`의 모듈 표에 적는다 |
| 이 모듈이 부르는 모듈 | {depends} |
| test | `{test}` (이 폴더에서 실행) |
| branch | `{name}/<작업>`. 이 폴더 밖과, 이 폴더 안의 하위 모듈 폴더는 바꾸지 않는다 |

## 연결 방법

다른 모듈이 부르는 함수마다 이름, 입력, 출력, 오류와 예시 입출력 하나를 적는다.
"""
FIRST_TEST = '''"""{m} 모듈의 첫 test. test.yml은 모듈마다 test를 돌리므로 모듈마다 test가 하나는 있어야 한다."""
from pathlib import Path


def test_module_has_its_own_requirements():
    assert (Path(__file__).resolve().parents[1] / "requirements.txt").is_file()
'''


def module(name, path="", role="", owner="", depends=(), test=""):
    return {"name": name, "path": (path or name).strip("/"), "role": role, "owner": owner,
            "depends": list(depends), "test": test or PY_TEST}


def problems(mods):
    """모듈 목록의 잘못을 문장 목록으로 돌려준다. 비면 문제없음."""
    out, names, paths = [], [m["name"] for m in mods], [m["path"] for m in mods]
    for m in mods:
        n, p = m["name"], m["path"]
        if not re.fullmatch(NAME, n) or n in NOT_MODULES:
            out.append(f"모듈 이름 {n!r}: 영문, 숫자, _ . -만 쓰고 {sorted(NOT_MODULES)}는 쓸 수 없다")
        parts = p.split("/")
        if not all(re.fullmatch(NAME, s) for s in parts) or parts[0] in NOT_MODULES:
            out.append(f"{n}의 폴더 {p!r}: 영문, 숫자, _ . -로 된 경로이고 공통 폴더나 점으로 시작하는 폴더 안이 아니어야 한다")
        cells = [m["name"], m["path"], m["role"], m["owner"], m["test"], *m["depends"]]
        if any(c in x for x in cells for c in "|`\n\r"):
            out.append(f"{n}: 표에 적는 값에는 | ` 줄바꿈을 쓸 수 없다(README 표가 깨진다). 여러 명령은 && 로 잇는다")
        unknown = [d for d in m["depends"] if d not in names or d == n]
        if unknown:
            out.append(f"{n}이 부르는 모듈 중 없는 것: {unknown}")
    out += [f"모듈 이름이 겹친다: {n}" for n in sorted({n for n in names if names.count(n) > 1})]
    out += [f"폴더가 겹친다: {p}" for p in sorted({p for p in paths if paths.count(p) > 1})]
    return out


def module_files(m):
    """{경로: 내용}. 내용이 None이면 빈 파일이고, 이미 있으면 그대로 둔다.
    test가 기본(pytest)이면 Python 뼈대를, 아니면 README만 만든다(언어에 맞는 뼈대는 담당자가 만든다)."""
    p = m["path"]
    files = {f"{p}/README.md": MODULE_README.format(
        name=m["name"], path=p, role=m["role"], test=m["test"],
        depends=", ".join(f"`{d}`" for d in m["depends"]) or "없음")}
    if m["test"] == PY_TEST:
        files.update({f"{p}/requirements.txt": None, f"{p}/src/.gitkeep": None,
                      f"{p}/tests/test_layout.py": FIRST_TEST.format(m=m["name"])})
    return files


def readme_row(m):
    p = m["path"]
    return (f"| `{m['name']}` | [`{p}/`]({p}/) | {m['role']} | {m['owner']} | "
            f"{', '.join(m['depends']) or '없음'} | `{m['test']}` |")


def table_section(mods):
    return "\n".join([TABLE_HEAD, TABLE_RULE] + [readme_row(m) for m in mods])


def read_table(readme):
    """README의 모듈 표. 표가 없거나 읽을 줄이 없으면 None(guard.sh와 같다)."""
    lines = (readme or "").splitlines()
    if TABLE_HEAD not in lines:
        return None
    out = []
    for line in lines[lines.index(TABLE_HEAD) + 2:]:
        if not line.startswith("|"):
            break
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        path = re.search(r"`([^`]+)`", cells[1]) if len(cells) >= 6 else None
        if not path:
            continue
        deps = [d.strip() for d in cells[4].split(",") if d.strip() and d.strip() != "없음"]
        out.append(module(cells[0].strip("`"), path.group(1), cells[2], cells[3], deps, cells[5].strip("`")))
    return out or None


def modules_of(readme, top_dirs):
    """README의 모듈 표. 표가 없으면 맨 위 폴더 하나가 모듈 하나다."""
    table = read_table(readme)
    if table is not None:
        return table
    return [module(d) for d in sorted(top_dirs) if d not in NOT_MODULES and not d.startswith(".")]


def add_readme_row(readme, row):
    """README의 모듈 표 끝에 한 줄을 더한다. 표가 없으면 None."""
    lines = readme.splitlines()
    if TABLE_HEAD not in lines:
        return None
    i = lines.index(TABLE_HEAD) + 2
    while i < len(lines) and lines[i].startswith("|"):
        i += 1
    lines.insert(i, row)
    return "\n".join(lines) + "\n"


def set_owner(readme, name, who):
    """README의 모듈 표에서 그 모듈의 담당 칸만 바꾼다."""
    lines = readme.splitlines()
    for i in range(lines.index(TABLE_HEAD) + 2, len(lines)):
        if not lines[i].startswith("|"):
            break
        cells = lines[i].split("|")
        if cells[1].strip().strip("`") == name:
            cells[4] = f" {who} "
            lines[i] = "|".join(cells)
    return "\n".join(lines) + "\n"


def inside(path, folder):
    return path == folder or path.startswith(folder + "/")


def owner(path, mods):
    """그 경로를 가진 가장 깊은 모듈. 없으면 None(공통 파일)."""
    hits = [m for m in mods if inside(path, m["path"])]
    return max(hits, key=lambda m: len(m["path"]), default=None)


def needed_modules(names, mods):
    """내 모듈, 내가 직접·간접으로 부르는 모듈, 그리고 그 모듈들을 담은 상위 모듈(빌드에 필요)."""
    by = {m["name"]: m for m in mods}
    seen, todo = [], [n for n in names if n in by]
    while todo:
        n = todo.pop()
        if n in seen:
            continue
        seen.append(n)
        todo += [d for d in by[n]["depends"] if d in by]
        todo += [m["name"] for m in mods if m["name"] != n and inside(by[n]["path"], m["path"])]
    return seen


def matrix(readme, top_dirs):
    return {"include": [{"name": m["name"], "path": m["path"], "test": m["test"]} for m in modules_of(readme, top_dirs)]}


if __name__ == "__main__":
    if sys.argv[1:] != ["matrix"]:
        sys.exit(__doc__)
    readme = open("README.md").read() if os.path.exists("README.md") else ""
    print(json.dumps(matrix(readme, [d for d in os.listdir(".") if os.path.isdir(d)]), ensure_ascii=False))
