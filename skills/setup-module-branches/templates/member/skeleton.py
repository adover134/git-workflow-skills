import json
import os
import re
import sys

TABLE_HEAD = "| 모듈 | 담당 | test |"
TABLE_RULE = "|---|---|---|"
TABLE_FILE = "project/modules.md"   # 모듈 표
# tests를 빼면 하위 모듈의 test까지 모아, 이름이 같은 test_layout.py끼리 충돌한다
PY_TEST = "pip install -r requirements.txt pytest && python -m pytest tests"
NOT_MODULES = {".github", ".claude", ".githooks", "tests", "shared", "restore", "backup", "docs", "data", "models"}
SEGMENT = r"[A-Za-z0-9][A-Za-z0-9.-]*"   # 폴더 이름. _는 모듈 이름에서 경로의 /를 나타내므로 쓰지 않는다
NAME = rf"{SEGMENT}(?:_{SEGMENT})*"
DEPENDS_ROW = "| 이 모듈이 부르는 모듈 |"   # 모듈 README에서 부르는 모듈을 적는 줄

MODULE_README = """# {name}

{role}

| 항목 | 값 |
|---|---|
| 폴더 | `{path}/` |
| 담당 | `project/modules.md`의 모듈 표에 적는다 |
| 이 모듈이 부르는 모듈 | {depends} |
| test | `{test}` (이 폴더에서 실행) |
| branch | `{name}`. 이 폴더 밖과, 이 폴더 안의 하위 모듈 폴더는 바꾸지 않는다 |

부르는 모듈은 이 모듈의 code가 import하는 모듈이다.

## 연결 방법

다른 모듈이 부르는 함수마다 이름, 입력, 출력, 오류와 예시 입출력 하나를 적는다.
"""
FIRST_TEST = '''"""{m} 모듈의 첫 test. test.yml은 모듈마다 test를 돌리므로 모듈마다 test가 하나는 있어야 한다."""
from pathlib import Path


def test_module_has_its_own_requirements():
    assert (Path(__file__).resolve().parents[1] / "requirements.txt").is_file()
'''


def folder_of(name):
    """모듈 이름에서 폴더를 반환한다."""
    return name.replace("_", "/")


def module(name, owner="", test="", role="", depends=(), path=""):
    # path는 모듈 표가 없을 때 맨 위 폴더를 그대로 모듈로 쓰는 경우에만 준다
    return {"name": name, "path": (path or folder_of(name)).strip("/"), "role": role, "owner": owner,
            "depends": list(depends), "test": test or PY_TEST}


def readme_depends(text):
    """모듈 README에서 그 모듈이 부르는 모듈의 이름을 반환한다."""
    for line in (text or "").splitlines():
        if line.startswith(DEPENDS_ROW):
            return re.findall(r"`([^`]+)`", line[len(DEPENDS_ROW):])
    return []


def folder_clash(mods, dirs):
    """이름에 _가 든 기존 폴더가 모듈 자리와 겹치는 문장 목록을 반환한다."""
    # my_utils/는 모듈 my_utils의 폴더(my/utils/)가 아니다. 이름으로 폴더를 구할 수 없으므로 폴더 이름을 바꾸게 한다
    return [f"{d}/: 폴더 이름에 _가 있어 모듈 {m['name']}의 폴더가 될 수 없습니다(모듈 {m['name']}의 폴더는 {m['path']}/). "
            "폴더 이름에서 _를 빼고 다시 합니다"
            for m in mods for d in sorted(dirs) if "_" in d and d != m["path"] and d.replace("/", "_") == m["name"]]


def name_problems(m):
    """모듈 이름을 branch 이름으로 쓸 수 없는 이유를 반환한다."""
    n, want, out = m["name"], m["path"].replace("/", "_"), []
    if re.match(r"(restore|release)_", n) or re.search(r"_release_v?\d", n) or n in ("main", "update-git-workflow"):
        out.append(f"모듈 이름 {n!r}: restore_, release_로 시작하거나 _release_<버전>이 들어가거나 main, update-git-workflow이면 다른 branch와 구별할 수 없다")
    if n != want:
        out.append(f"모듈 이름은 폴더 경로의 /를 _로 바꾼 것이다: {m['path']}/ -> {want} (지금 {n})")
    return out


def problems(mods):
    """모듈 목록의 잘못을 문장 목록으로 반환한다."""
    out, names, paths = [], [m["name"] for m in mods], [m["path"] for m in mods]
    for m in mods:
        n, p = m["name"], m["path"]
        if not re.fullmatch(NAME, n) or n in NOT_MODULES:
            out.append(f"모듈 이름 {n!r}: 영문, 숫자, _ . -만 쓰고 {sorted(NOT_MODULES)}는 쓸 수 없다")
        parts = p.split("/")
        if not all(re.fullmatch(SEGMENT, s) for s in parts) or parts[0] in NOT_MODULES:
            out.append(f"{n}의 폴더 {p!r}: 폴더 이름은 영문, 숫자, . -만 쓰고(_는 하위 폴더를 나타낸다) 공통 폴더나 점으로 시작하는 폴더 안이 아니어야 한다")
        cells = [m["name"], m["path"], m["role"], m["owner"], m["test"], *m["depends"]]
        if any(c in x for x in cells for c in "|`\n\r"):
            out.append(f"{n}: 모듈 표에 적는 값에는 | ` 줄바꿈을 쓸 수 없다(모듈 표가 깨진다). 여러 명령은 && 로 잇는다")
        unknown = [d for d in m["depends"] if d not in names or d == n]
        if unknown:
            out.append(f"{n}이 부르는 모듈 중 없는 것: {unknown}")
    out += [f"모듈 이름이 겹친다: {n}" for n in sorted({n for n in names if names.count(n) > 1})]
    out += [f"폴더가 겹친다: {p}" for p in sorted({p for p in paths if paths.count(p) > 1})]
    return out


def module_files(m):
    """모듈 하나의 뼈대를 {경로: 내용}으로 반환한다. 내용이 None이면 빈 파일이다."""
    # test가 pytest가 아니면 README만 만든다. 언어에 맞는 뼈대는 담당자가 만든다
    p = m["path"]
    files = {f"{p}/README.md": MODULE_README.format(
        name=m["name"], path=p, role=m["role"], test=m["test"],
        depends=", ".join(f"`{d}`" for d in m["depends"]) or "없음")}
    if m["test"] == PY_TEST:
        files.update({f"{p}/requirements.txt": None, f"{p}/src/.gitkeep": None,
                      f"{p}/tests/test_layout.py": FIRST_TEST.format(m=m["name"])})
    return files


def readme_row(m):
    return f"| `{m['name']}` | {m['owner']} | `{m['test']}` |"


def table_section(mods):
    return "\n".join([TABLE_HEAD, TABLE_RULE] + [readme_row(m) for m in mods])


def read_table(readme):
    """모듈 표를 읽는다. 읽을 모듈 표가 없으면 None을 반환한다."""
    lines = (readme or "").splitlines()
    if TABLE_HEAD not in lines:
        return None
    out = []
    for line in lines[lines.index(TABLE_HEAD) + 2:]:
        if not line.startswith("|"):
            break
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        name = cells[0].strip(" `") if len(cells) >= 3 else ""
        if name:
            out.append(module(name, cells[1], cells[2].strip(" `")))
    return out or None


def modules_of(readme, top_dirs):
    """모듈 목록을 반환한다. 모듈 표가 없으면 맨 위 폴더 하나를 모듈 하나로 본다."""
    table = read_table(readme)
    if table is not None:
        return table
    return [module(d, path=d) for d in sorted(top_dirs) if d not in NOT_MODULES and not d.startswith(".")]


def add_readme_row(readme, row):
    """모듈 표 끝에 한 줄을 더한다. 모듈 표가 없으면 None을 반환한다."""
    lines = readme.splitlines()
    if TABLE_HEAD not in lines:
        return None
    i = lines.index(TABLE_HEAD) + 2
    while i < len(lines) and lines[i].startswith("|"):
        i += 1
    lines.insert(i, row)
    return "\n".join(lines) + "\n"


def remove_row(readme, name):
    """모듈 표에서 그 모듈의 줄을 지운다."""
    lines = readme.splitlines()
    start = lines.index(TABLE_HEAD) + 2
    end = start
    while end < len(lines) and lines[end].startswith("|"):
        end += 1
    keep = [x for x in lines[start:end] if x.split("|")[1].strip().strip("`") != name]
    return "\n".join(lines[:start] + keep + lines[end:]) + "\n"


def set_owner(readme, name, who):
    """모듈 표에서 담당 칸을 바꾼다."""
    lines = readme.splitlines()
    for i in range(lines.index(TABLE_HEAD) + 2, len(lines)):
        if not lines[i].startswith("|"):
            break
        cells = lines[i].split("|")
        if cells[1].strip().strip("`") == name:
            cells[2] = f" {who} "
            lines[i] = "|".join(cells)
    return "\n".join(lines) + "\n"


def inside(path, folder):
    return path == folder or path.startswith(folder + "/")


def owner(path, mods):
    """경로가 속한 가장 안쪽 모듈을 반환한다. 공통 파일이면 None을 반환한다."""
    hits = [m for m in mods if inside(path, m["path"])]
    return max(hits, key=lambda m: len(m["path"]), default=None)


def needed_modules(names, mods):
    """내 모듈을 빌드하는 데 필요한 모듈의 이름을 반환한다."""
    # 직접·간접으로 부르는 모듈과, 그 모듈들을 담은 상위 모듈까지 모은다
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
        sys.exit("사용: python3 .claude/module/skeleton.py matrix")
    readme = open(TABLE_FILE).read() if os.path.exists(TABLE_FILE) else ""
    print(json.dumps(matrix(readme, [d for d in os.listdir(".") if os.path.isdir(d)]), ensure_ascii=False))
