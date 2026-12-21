# 8. test와 체크리스트

[매뉴얼 목차](../코드_리뷰_매뉴얼.md)

## test 돌리기

test는 두 묶음이다. 둘 다 plugin 저장소의 맨 위에서 시작한다.

**설치 프로그램의 test**(95개, 약 20초)

```bash
python3 -m pytest tests -q
```

처음 설치, 실패한 설치의 재시도, 업데이트, 망가진 파일의 복구, 등록한 내 설정의 유지, 버전이 다를 때의 알림을 본다. 이전 버전에서 올리는 상황은 plugin을 임시 폴더에 복사하고 template을 바꿔서 만든다.

**저장소에 복사되는 파일의 test**(256개, 약 16초)

`templates/` 안에서 바로 돌리면 파일 위치가 달라 실패한다. 아래는 임시 저장소에 모두 설치하고 test를 돌린다.

```bash
P="$PWD/skills"; cd "$(mktemp -d)"; git init -q -b main
git config user.name reviewer; git config user.email reviewer@example.invalid
echo '# trial' > README.md; git add README.md; git commit -qm "[문서] 시작"
python3 "$P/setup-release/scripts/install.py" . main release_ "README를 고친다"
python3 "$P/setup-commit-rules/scripts/install.py" . "결과,기능,오류,문서,설정,버전" --work=main
python3 "$P/setup-module-branches/scripts/install.py" lead . - --with-pr <<'JSON'
{"modules": [{"name": "core", "role": "계산"}, {"name": "web", "role": "화면", "depends": ["core"], "test": "true"}]}
JSON
python3 -m pytest tests -q
```

| test 파일 | 개수 | 지키는 것 |
|---|---|---|
| `test_git_guard.py` | 104 | 물어야 할 명령과 묻지 않아야 할 명령, 복구 지점 |
| `test_guard.py` | 64 | 막아야 할 변경과 통과해야 할 변경 |
| `test_commit_msg.py` | 20 | 맞는 이름과 틀린 이름 |
| `test_commit_reminder.py` | 15 | 알릴 때와 조용할 때, 누가 고쳤는지 |
| `test_module_table.py` | 15 | `guard.sh`와 `skeleton.py`가 표를 같게 읽음 |
| `test_release.py` | 13 | 버전 자리 찾기, CHANGELOG |
| `test_review.py` | 5 | AI에 보낼 파일 고르기 |
| 합계 | 236 | |

**자동 test가 일부만 있는 부분**: `setup.py`는 `branch`와 `add`만, ruleset JSON은 merge 방법과 release 보호만 시험한다(`tests/test_module_setup.py`).

**자동 test가 없는 부분**: `session.py`, workflow의 YAML, `SKILL.md`의 절차. 이 파일을 바꾼 PR은 임시 저장소에서 직접 실행한 결과를 요구한다.

## 리뷰 체크리스트

**모든 변경**
- [ ] 위의 두 묶음이 모두 통과한다.
- [ ] 동작이 바뀌었으면 그것을 확인하는 test가 함께 들어 있다. 고치기 전 code에서는 그 test가 실패한다.
- [ ] 새 `import`가 표준 라이브러리다.
- [ ] `plugin.json`의 버전을 올렸다. main에 올린 뒤 그 commit에 tag `v<버전>`을 붙여 push한다.
- [ ] 함수, 메소드, class의 docstring은 하는 일을 한 줄로 적었다(`~한다.`, class는 명사). 이유는 그 code 옆의 주석에, 사용법은 [11](11_명령_사용법.md)에 적는다. 파일 맨 위에는 docstring을 쓰지 않는다.
- [ ] 동작이 바뀌었으면 `SKILL.md`, `README.md`의 설명도 바꿨다.
- [ ] 비밀값이나 개인 이메일이 없다. plugin 저장소는 public이다.

**hook을 바꿨다면**(`git_guard.py`, `commit_reminder.py`, `session.py`, `version_notice.py`)
- [ ] 입력이 비었거나 git 저장소가 아니어도 사용자의 작업을 멈추지 않는다.
- [ ] 명령마다 도는 hook이 눈에 띄게 느려지지 않았다.
- [ ] 한글 파일 이름과 빈칸이 든 이름에서 동작한다.

**검사를 바꿨다면**(`guard.sh`, `commit-msg`, workflow)
- [ ] 검사 파일과 모듈 표를 PR이 아니라 main에서 읽는다.
- [ ] 막아야 할 것을 막는지와, **통과해야 할 것을 통과시키는지**를 모두 시험했다.
- [ ] branch 이름, commit 이름, 파일 이름을 shell에 바로 끼워 넣지 않고 환경 변수로 넘긴다. 이름에 `$(명령)`을 넣어 실행시키는 공격을 막는다.
- [ ] 필수 검사의 이름(`guard`, `test`, `report`, `commit-names`)이 바뀌지 않았다. 바뀌면 그 버전으로 업데이트한 저장소의 PR이 영원히 기다린다. 업데이트는 파일만 맞추고, GitHub의 ruleset은 이전 이름을 계속 요구하기 때문이다.
- [ ] 필수 검사가 있는 workflow에 `paths` 조건(특정 파일이 바뀔 때만 돌리는 설정)을 넣지 않았다. 검사가 돌지 않은 PR은 결과를 영원히 기다린다.

**모듈 표를 바꿨다면**
- [ ] `skeleton.py`와 `guard.sh`를 함께 고쳤다.
- [ ] 이미 설치한 저장소의 이전 형식 표도 읽는다. 0.27.0 이하는 표가 `README.md`에 있다. 업데이트는 `README.md`의 표를 고치지 않고 `project/modules.md`로 복사한다.

**`installer.py`나 `install.py`를 바꿨다면**
- [ ] [installer.py의 일곱 약속](07_설치_프로그램_읽는_법.md)을 지킨다.
- [ ] 설치 인자를 더하거나 바꿨으면, `setup-project/update.md`의 인자 표도 고쳤고, 이전 설치 기록의 `args`에 그 값이 없어도 `--update`가 돈다. 예: 새 인자 `model`을 더했다면 `a["model"]`이 아니라 `a.get("model", 기본값)`으로 읽는다.
- [ ] `templates/`에 새 파일을 넣었으면 설치 목록에도 넣었다.
