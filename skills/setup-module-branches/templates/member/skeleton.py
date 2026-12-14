"""모듈 하나의 뼈대. 팀장 설정(install.py)과 모듈 추가(setup.py add)가 함께 쓴다."""
import re

MODULE_README = """# {name}

{role}

| 항목 | 값 |
|---|---|
| 담당 | {owner} |
| 이 모듈이 부르는 모듈 | {depends} |
| branch | `{name}/<작업>`. 이 폴더 밖은 바꾸지 않는다 |

## 연결 방법

다른 모듈이 부르는 함수마다 이름, 입력, 출력, 오류와 예시 입출력 하나를 적는다.
"""
FIRST_TEST = '''"""{m} 모듈의 첫 test. test.yml은 모듈마다 pytest를 돌리므로 모듈마다 test가 하나는 있어야 한다."""
from pathlib import Path


def test_module_has_its_own_requirements():
    assert (Path(__file__).resolve().parents[1] / "requirements.txt").is_file()
'''
TABLE_HEAD = "| 폴더 | 하는 일 | 담당 | 부르는 모듈 |"


def module_files(name, role="", owner="", depends=()):
    """{경로: 내용}. 내용이 None이면 빈 파일이고, 이미 있으면 그대로 둔다."""
    return {
        f"{name}/README.md": MODULE_README.format(
            name=name, role=role, owner=owner or "정하지 않음",
            depends=", ".join(f"`{d}`" for d in depends) or "없음"),
        f"{name}/requirements.txt": None,
        f"{name}/src/.gitkeep": None,
        f"{name}/tests/test_layout.py": FIRST_TEST.format(m=name),
    }


def readme_row(name, role="", owner="", depends=()):
    return f"| [`{name}/`]({name}/) | {role} | {owner} | {', '.join(depends) or '없음'} |"


def set_matrix(test_yml, mods):
    """test.yml의 `module: [...]`를 모듈 목록으로 바꾼다."""
    new, n = re.subn(r"module: \[[^\]]*\]", "module: [" + ", ".join(mods) + "]", test_yml, count=1)
    if not n:
        raise ValueError("test.yml에서 `module: [...]` 줄을 찾지 못했습니다")
    return new


def matrix_modules(test_yml):
    m = re.search(r"module: \[([^\]]*)\]", test_yml)
    return [x.strip() for x in m.group(1).split(",") if x.strip()] if m else []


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


def readme_depends(readme):
    """README의 모듈 표에서 {모듈: [부르는 모듈]}을 읽는다."""
    lines = readme.splitlines()
    if TABLE_HEAD not in lines:
        return {}
    out = {}
    for line in lines[lines.index(TABLE_HEAD) + 2:]:
        if not line.startswith("|"):
            break
        cells = [c.strip() for c in line.strip("|").split("|")]
        m = re.search(r"`([^`/]+)/`", cells[0]) if cells else None
        if m and len(cells) >= 4:
            out[m.group(1)] = [d.strip() for d in cells[3].split(",") if d.strip() and d.strip() != "없음"]
    return out


def needed_modules(mod, depends):
    """내 모듈과, 내가 직접·간접으로 부르는 모듈."""
    seen, todo = [], [mod]
    while todo:
        m = todo.pop()
        if m not in seen:
            seen.append(m)
            todo += depends.get(m, [])
    return seen
