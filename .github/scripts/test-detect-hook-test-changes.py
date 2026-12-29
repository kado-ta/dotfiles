"""ci.yaml の changes ジョブの判定（Compare with the base の run:）の回帰テスト。

ci.yaml から run: を抜き出し、Git の配管コマンドで作った一時的なリポジトリで、shell を指定しない run: と同じ bash -e で
実行する。使い方: python3 -B .github/scripts/test-detect-hook-test-changes.py
"""

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

CI_WORKFLOW = Path(__file__).resolve().parents[2] / ".github/workflows/ci.yaml"
STEP_ID = "diff"
WARNING = "::warning::"
INITIAL_FILES = {
    "claude/hooks/guard.sh": "#!/bin/bash\n",
    "claude/settings.json": "{}\n",
    "docs/notes.md": "# Notes\n",
}
# 判定のパスの一覧（ci.yaml の git diff の pathspec）の、それぞれの下のファイル。一覧を変えたら、ここも直す
# （test_hook_test_inputs_match_the_pathspec が突き合わせる）。
HOOK_TEST_INPUTS = (
    "claude/hooks/guard.sh",
    "claude/bin/cc-tool",
    "claude/scripts/tool.py",
    "claude/mcp/server.json",
    "claude/settings.json",
    ".claude/settings.json",
    "claude/skills/codex-handoff/scripts/codex-handoff",
    "claude/skills/codex-handoff/new-input.json",
    "claude/skills/codex-handoff/.gitattributes",
    "claude/skills/.gitattributes",
    "config/linear/linear-archive.sh",
    "mise/mise_config.toml",
    "mise/.gitattributes",
    ".github/workflows/ci.yaml",
    ".github/scripts/run-tests.sh",
    ".github/scripts/test-run-tests.py",
    ".gitattributes",
    "claude/.gitattributes",
    ".claude/.gitattributes",
    ".github/.gitattributes",
    ".github/scripts/.gitattributes",
    "config/.gitattributes",
)
# 一覧から除くパス。テストが読まないファイルだけにする。
EXCLUDED = (
    "claude/skills/codex-handoff/SKILL.md",
    "claude/bin/cc-managed-settings.json",
    "claude/scripts/language-drift-stats.py",
    "claude/scripts/pitfall-candidates.py",
    "claude/scripts/skill-usage.py",
    "claude/scripts/skills-check.py",
    "claude/scripts/statusline.sh",
    "claude/scripts/trust-audit.py",
    "claude/scripts/test-language-drift-stats.py",
    "claude/scripts/test-pitfall-candidates.py",
    "claude/scripts/test-salesforce-dev-docs.py",
    "claude/scripts/test-skill-usage.py",
    "claude/scripts/test-skills-check.py",
    "claude/scripts/test-trust-audit.py",
)
HOOK_CHANGE = {"claude/hooks/guard.sh": "#!/bin/bash\necho changed\n"}
DOCS_CHANGE = {"docs/notes.md": "# Notes\n\nchanged\n"}


def indent_of(line):
    return len(line) - len(line.lstrip(" "))


def extract_run(text, step_id=STEP_ID):
    """id: <step_id> のステップの run: | の内容を、YAML の block scalar（|、clip）と同じ規則で取り出す。"""
    # 引用符で囲んだキーや、コロンの前に空白のあるキーも、YAML では同じキーなので拒む。
    if re.search(r"""^\s*["']?defaults["']?\s*:""", text, re.MULTILINE):
        raise ValueError("the workflow sets defaults: (the test assumes bash -e at the repository root)")
    lines = text.splitlines()
    ids = [i for i, line in enumerate(lines) if re.fullmatch(rf" +(?:- )?id: {step_id}\s*", line)]
    if len(ids) != 1:
        raise ValueError(f"id: {step_id} must appear exactly once")
    # ステップの "- " の字下げ。ステップのキーは、"- " の直後か、その 2 桁深い字下げに並ぶ。
    dash = indent_of(lines[ids[0]]) - (0 if lines[ids[0]].lstrip().startswith("- ") else 2)
    key = rf" {{{dash}}}(?:- |  )"
    # ステップの範囲は、id の前の "- " の行から、字下げがキーより浅い（次のステップかジョブの）行の手前まで。
    start = next((i for i in range(ids[0], -1, -1) if re.match(rf" {{{dash}}}- ", lines[i])), None)
    if start is None:
        raise ValueError(f"cannot find the step with id: {step_id}")
    end = next((i for i in range(ids[0] + 1, len(lines))
                if lines[i].strip() and not lines[i].lstrip().startswith("#") and indent_of(lines[i]) < dash + 2),
               len(lines))
    step = lines[start:end]
    if any(re.match(rf"""{key}(["']?)(?:shell|working-directory)\1\s*:""", line) for line in step):
        raise ValueError(f"the step with id: {step_id} sets shell: or working-directory: "
                         "(the test assumes bash -e at the repository root)")
    runs = [i for i, line in enumerate(step) if re.fullmatch(rf"{key}run: \|\s*", line)]
    if len(runs) != 1:
        raise ValueError(f"the step with id: {step_id} must have exactly one run: |")
    block = step[runs[0] + 1:]
    first = next((line for line in block if line.strip()), None)
    if first is None or indent_of(first) <= dash + 2:
        raise ValueError(f"the run: | of the step with id: {step_id} is empty")
    # 内容の字下げは最初の空でない行で決まり、それより浅い空でない行で終わる。途中の空行は残し、末尾の空行は落とす。
    content = indent_of(first)
    body = []
    for line in block:
        if line.strip() and indent_of(line) < content:
            break
        body.append(line[content:])
    while body and not body[-1].strip():
        body.pop()
    script = "\n".join(body) + "\n"
    if "${{" in script:
        raise ValueError("the script has ${{ }} expressions (the test does not expand them)")
    return script


def base_env():
    """手元の git の設定と、CI の GITHUB_* に結果を左右させない環境。"""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "GITHUB_"))}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    return env


class Repo:
    """作業ツリーを使わずにコミットを作るリポジトリ。大文字・小文字だけが違うパスも、macOS のファイルシステムで作れる。"""

    def __init__(self, path):
        self.path = path
        self.index = path.parent / "index"
        self.env = {**base_env(), "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
                    "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid"}
        self.count = 0
        path.mkdir()
        self.git("init", "-q")
        # macOS の git init は core.ignorecase を true にする。CI の ubuntu のチェックアウトと同じ false にする。
        self.git("config", "core.ignorecase", "false")

    def git(self, *args, stdin=None, index=False):
        env = {**self.env, "GIT_INDEX_FILE": str(self.index)} if index else self.env
        cp = subprocess.run(["git", *args], cwd=self.path, env=env, input=stdin, capture_output=True, text=True,
                            check=True)
        return cp.stdout.strip()

    def commit(self, files, parents=()):
        """1 つ目の親の木に files（パス → 中身）を当てたコミットを作る。"""
        if parents:
            self.git("read-tree", parents[0], index=True)
        else:
            self.git("read-tree", "--empty", index=True)
        for rel, content in files.items():
            blob = self.git("hash-object", "-w", "--stdin", stdin=content)
            self.git("update-index", "--add", "--cacheinfo", f"100644,{blob},{rel}", index=True)
        tree = self.git("write-tree", index=True)
        self.count += 1
        return self.git("commit-tree", tree, *[a for p in parents for a in ("-p", p)], "-m", f"commit {self.count}")

    def checkout(self, sha):
        """HEAD を切り離して sha に向ける。判定は 2 つのコミットの木だけを比べるので、作業ツリーは要らない。"""
        self.git("update-ref", "--no-deref", "HEAD", sha)


class ExtractRunTests(unittest.TestCase):
    def test_keeps_blank_lines_and_stops_at_the_next_step(self):
        text = (
            "    steps:\n"
            "      - name: Compare\n"
            "        id: diff\n"
            "        env:\n"
            "          A: b\n"
            "        run: |\n"
            "          echo one\n"
            "\n"
            "            echo two\n"
            "          # comment\n"
            "\n"
            "      - name: Next\n"
            "        run: echo next\n"
        )
        self.assertEqual(extract_run(text), "echo one\n\n  echo two\n# comment\n")

    def test_rejects_what_the_test_cannot_reproduce(self):
        step = "      - name: Compare\n        id: diff\n        run: |\n          echo one\n"
        cases = {
            "shell": step.replace("        run: |", "        shell: bash\n        run: |"),
            # git diff のパスが、その場所からの相対として読まれる。テストはリポジトリのルートで動かす。
            "working-directory": step.replace("        run: |", "        working-directory: docs\n        run: |"),
            # 引用符で囲んだキーや、コロンの前に空白のあるキーも、YAML では同じキー。
            "quoted working-directory": step.replace("        run: |", '        "working-directory": docs\n        run: |'),
            "working-directory with a space": step.replace("        run: |",
                                                           "        working-directory : docs\n        run: |"),
            "quoted shell": step.replace("        run: |", "        'shell': bash\n        run: |"),
            "quoted defaults": '"defaults":\n  run:\n    shell: bash\n' + step,
            "defaults": "defaults:\n  run:\n    shell: bash\n" + step,
            "expression": step + "          echo ${{ github.sha }}\n",
            "missing id": step.replace("id: diff", "id: other"),
            "duplicate id": step + step,
            "folded": step.replace("run: |", "run: >"),
            "run in the next step": step.replace("        run: |\n          echo one\n", "")
            + "      - name: Next\n        run: |\n          echo one\n",
        }
        for name, text in cases.items():
            with self.subTest(name), self.assertRaises(ValueError):
                extract_run(text)


class DetectHookTestChangesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shared = Path(tempfile.mkdtemp(prefix="detect-hook-test-changes-"))
        cls.addClassCleanup(shutil.rmtree, cls.shared)
        cls.script = cls.shared / "step.sh"
        cls.script.write_text(extract_run(CI_WORKFLOW.read_text(encoding="utf-8")), encoding="utf-8")

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="detect-hook-test-changes-")
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.repo = Repo(self.tmp / "repo")
        self.root = self.repo.commit(INITIAL_FILES)

    def run_step(self, event, head_sha="", attempt="1", ref=""):
        output = self.tmp / "github_output"
        output.write_text("", encoding="utf-8")
        env = {
            **base_env(),
            # ステップの env と、ランナーが渡す変数。
            "EVENT_NAME": event,
            "HEAD_SHA": head_sha,
            "GITHUB_REF": ref,
            "GITHUB_RUN_ATTEMPT": attempt,
            "GITHUB_OUTPUT": str(output),
        }
        cp = subprocess.run(["bash", "-e", str(self.script)], cwd=self.repo.path, env=env, capture_output=True,
                            text=True, errors="replace", timeout=60)
        self.code, self.stdout, self.output = cp.returncode, cp.stdout, output.read_text(encoding="utf-8")
        self.log = f"exit code {cp.returncode}\nstdout:\n{cp.stdout}\nstderr:\n{cp.stderr}\nGITHUB_OUTPUT:\n{self.output}"

    def pr(self, changes, main_changes=None):
        """PR のテスト用のマージコミットを HEAD にし、(1 つ目の親 = マージ先, 2 つ目の親 = PR の先端) を返す。"""
        tip = self.repo.commit(changes, parents=(self.root,))
        target = self.repo.commit(main_changes, parents=(self.root,)) if main_changes else self.root
        self.repo.checkout(self.repo.commit(changes, parents=(target, tip)))
        return target, tip

    def push(self, changes):
        """self.root の上に changes を当てたコミットを HEAD にする。"""
        self.repo.checkout(self.repo.commit(changes, parents=(self.root,)))

    def assert_decided(self, value, base):
        self.assertEqual(self.code, 0, self.log)
        self.assertEqual(self.output, f"hook_tests={value}\n", self.log)
        self.assertEqual(re.findall(r"^base: (.*)$", self.stdout, re.MULTILINE), [base], self.log)
        self.assertNotIn(WARNING, self.stdout, self.log)

    def assert_undecided(self):
        """判定できないときは、警告を出して hook-tests を動かし、ジョブを成功で終える（KAD-32 の D12）。"""
        self.assertEqual(self.code, 0, self.log)
        self.assertEqual(self.output, "hook_tests=true\n", self.log)
        self.assertIn(WARNING, self.stdout, self.log)

    # HOOK_TEST_INPUTS は ci.yaml の一覧を写したもの。一覧にパスを足して写し忘れると、後でそのパスを消しても T1 が通る。
    def test_hook_test_inputs_match_the_pathspec(self):
        found = re.search(r'diff --quiet "\$base" HEAD --(.*?)\|\| rc=', self.script.read_text(encoding="utf-8"), re.S)
        self.assertIsNotNone(found, "cannot find the git diff pathspec in the step")
        specs = found.group(1).replace("\\\n", " ").split()
        excluded = [s for s in specs if s.startswith("':(exclude)")]
        self.assertEqual(excluded, [f"':(exclude){rel}'" for rel in EXCLUDED])
        specs = [s for s in specs if s not in excluded]
        def under(rel, spec):
            return rel == spec or rel.startswith(spec + "/")
        self.assertEqual([s for s in specs if not any(under(rel, s) for rel in HOOK_TEST_INPUTS)], [])
        self.assertEqual([rel for rel in HOOK_TEST_INPUTS if not any(under(rel, s) for s in specs)], [])

    # T1: 一覧からパスを消すと、そのパスだけを変える PR で hook-tests が飛ぶので、すべてのパスを試す。
    def test_pr_changing_any_hook_test_input_runs(self):
        for rel in HOOK_TEST_INPUTS:
            with self.subTest(rel):
                target, tip = self.pr({rel: "changed\n"})
                self.run_step("pull_request", head_sha=tip)
                self.assert_decided("true", target)

    # T2
    def test_pr_changing_only_docs_skips(self):
        target, tip = self.pr(DOCS_CHANGE)
        self.run_step("pull_request", head_sha=tip)
        self.assert_decided("false", target)

    # T18: 除いたパスだけの変更は飛ばし、実装も一緒に変えたら動かす。
    def test_pr_changing_only_excluded_paths_skips(self):
        for rel in EXCLUDED:
            with self.subTest(rel):
                target, tip = self.pr({rel: "changed\n"})
                self.run_step("pull_request", head_sha=tip)
                self.assert_decided("false", target)
                target, tip = self.pr({rel: "changed\n", "claude/skills/codex-handoff/scripts/codex-handoff": "changed\n"})
                self.run_step("pull_request", head_sha=tip)
                self.assert_decided("true", target)

    # T3: 分岐した点ではなく、マージ先の先端と比べる。
    def test_pr_compares_with_the_merge_target(self):
        target, tip = self.pr(DOCS_CHANGE, main_changes=HOOK_CHANGE)
        self.run_step("pull_request", head_sha=tip)
        self.assert_decided("false", target)

    # T4: macOS のランナーでは、大文字・小文字だけが違うパスもテストの glob に入る（KAD-32 の D15）。
    def test_pr_adding_a_case_variant_path_runs(self):
        rel = "claude/Hooks/tests/test-x.sh"
        target, tip = self.pr({rel: "x\n"})
        self.assertIn(rel, self.repo.git("ls-tree", "-r", "--name-only", "HEAD").splitlines())
        self.run_step("pull_request", head_sha=tip)
        self.assert_decided("true", target)

    # T5
    def test_pr_head_that_is_not_a_test_merge_commit_runs(self):
        _, tip = self.pr(DOCS_CHANGE)
        self.repo.checkout(tip)
        self.run_step("pull_request", head_sha=tip)
        self.assert_undecided()

    # T6
    def test_pr_head_sha_that_does_not_match_the_second_parent_runs(self):
        target, _ = self.pr(DOCS_CHANGE)
        for head_sha in ("", target):
            with self.subTest(head_sha=head_sha):
                self.run_step("pull_request", head_sha=head_sha)
                self.assert_undecided()

    # T14: 再実行は判定し直さない（KAD-32 の D10）。main への push の run でも動かす（KAD-52 の D3）。push は本番と同じ
    # ref で試し、警告がないことも確かめる。空の ref だと、push の分岐を再実行の確かめより前に動かしても、判定できない側の
    # true が返って見逃す（Codex のレビューの指摘）。
    def test_rerun_runs_without_deciding(self):
        for event in ("push", "pull_request"):
            with self.subTest(event):
                head_sha = self.pr(DOCS_CHANGE)[1] if event == "pull_request" else ""
                if event == "push":
                    self.push(DOCS_CHANGE)
                ref = "refs/heads/main" if event == "push" else ""
                self.run_step(event, head_sha=head_sha, attempt="2", ref=ref)
                self.assertEqual(self.code, 0, self.log)
                self.assertEqual(self.output, "hook_tests=true\n", self.log)
                self.assertNotIn("base:", self.stdout, self.log)
                self.assertNotIn(WARNING, self.stdout, self.log)

    # T15: 設定の誤りなので、ジョブを失敗させる（hook-tests は if: で動く）。
    def test_unexpected_event_fails(self):
        self.push(DOCS_CHANGE)
        self.run_step("workflow_dispatch")
        self.assertNotEqual(self.code, 0, self.log)
        self.assertEqual(self.output, "", self.log)

    # T16: main への push の run（最初の試行）は、判定せずに飛ばす（KAD-52 の D1）。基点を探さないので、判定のパスを
    # すべて変えても、比べる親がなくても同じ。
    def test_push_skips_without_deciding(self):
        cases = {
            "every hook test input changed": lambda: self.push({rel: "changed\n" for rel in HOOK_TEST_INPUTS}),
            "a commit without parents": lambda: self.repo.checkout(self.root),
        }
        for name, prepare in cases.items():
            with self.subTest(name):
                prepare()
                self.run_step("push", ref="refs/heads/main")
                self.assertEqual(self.code, 0, self.log)
                self.assertEqual(self.output, "hook_tests=false\n", self.log)
                self.assertNotIn("base:", self.stdout, self.log)
                self.assertNotIn(WARNING, self.stdout, self.log)

    # T17: main 以外への push（on.push を広げた場合）は、PR の先端と同じコミットに skipped（成功扱い）の hook-tests を
    # 付けうるので、飛ばさない（KAD-52 の D9）。
    def test_push_to_another_ref_runs(self):
        self.push(DOCS_CHANGE)
        # 前方一致・後方一致・末尾の名前だけの比較では、どれかが飛ばしてしまう。
        for ref in ("refs/heads/feature", "refs/heads/main-old", "refs/heads/feature/main", "refs/tags/main", ""):
            with self.subTest(ref=ref):
                self.run_step("push", ref=ref)
                self.assert_undecided()


if __name__ == "__main__":
    unittest.main()
