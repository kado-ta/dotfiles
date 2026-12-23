"""retry-runner.yaml の、取得失敗だけを再実行する判定の回帰テスト。

retry-runner.yaml から run: を抜き出し、偽の gh を使って、shell を指定しない run: と同じ bash -e で実行する。GitHub とは
通信しない。C1〜C7 の条件は docs/work/20261223_macos-runner-retry/design.md にある。
使い方: python3 -B .github/scripts/test-retry-runner.py
"""

import copy
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RETRY_WORKFLOW = ROOT / ".github/workflows/retry-runner.yaml"
CI_WORKFLOW = ROOT / ".github/workflows/ci.yaml"

spec = importlib.util.spec_from_file_location("detect", Path(__file__).with_name("test-detect-hook-test-changes.py"))
detect = importlib.util.module_from_spec(spec)
spec.loader.exec_module(detect)

NOT_ACQUIRED = "The job was not acquired by Runner of type hosted even after multiple attempts"
CAPACITY = "Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times."
ODD_BRANCH = "x&y#$(touch PWNED)"
CONDITION_KINDS = ("run", "jobs", "annotations", "pulls", "runs", "latest")

# コメントを除いた、run: | までのワークフローの全体。workflow_run は main でしか動かず、書き間違いをマージの前に見つける
# 手段がこのテストだけなので、起動の条件・権限・env の値・ジョブの数を、全体の一致で確認する。
WORKFLOW_SHAPE = """\
name: Retry unacquired runners
on:
  workflow_run:
    workflows: [CI]
    types: [completed]
permissions: {}
jobs:
  retry:
    name: Retry unacquired runners
    if: ${{ github.event.workflow_run.conclusion == 'failure' && github.event.workflow_run.event == 'pull_request' }}
    runs-on: ubuntu-latest
    timeout-minutes: 5
    permissions:
      actions: write
      checks: read
      pull-requests: read
    steps:
      - name: Rerun the jobs that never got a runner
        id: retry
        env:
          GH_TOKEN: ${{ github.token }}
          REPO: ${{ github.repository }}
          RUN_ID: ${{ github.event.workflow_run.id }}
          RUN_ATTEMPT: ${{ github.event.workflow_run.run_attempt }}
        run: |
"""

# FAKE_GH_DIR の calls に引数の列を 1 行の JSON で残し、replies.json の同じ引数の列の応答を返す。用意していない呼び出しは
# 99 で終わる。macOS は新しい実行ファイルの初めての起動に時間がかかるので、1 つだけ作って使い回す。
FAKE_GH = """\
#!{python} -IS
import json, os, sys
args = sys.argv[1:]
with open(os.environ["FAKE_GH_DIR"] + "/calls", "a") as f:
    f.write(json.dumps(args) + "\\n")
with open(os.environ["FAKE_GH_DIR"] + "/replies.json") as f:
    replies = json.load(f)
for reply in replies:
    if reply["args"] == args:
        sys.stdout.write(reply["out"])
        sys.stderr.write(reply["err"])
        sys.exit(reply["code"])
sys.exit(99)
"""


def job(job_id, name, conclusion="success", runner_id=1000002028, steps=5):
    if conclusion == "skipped":
        runner_id, steps = None, 0
    return {"id": job_id, "name": name, "conclusion": conclusion, "runner_id": runner_id,
            "steps": [{"name": f"step {i}"} for i in range(steps)]}


def unacquired(job_id, name="Hook regression tests"):
    return job(job_id, name, "cancelled", 0, 0)


def annotation(message, level="failure"):
    return {"path": ".github", "annotation_level": level, "title": "", "message": message}


class Github:
    """偽の GitHub の状態。初めの値は、macOS のジョブだけが取得失敗になった PR の run の 1 回目の試行。"""

    def __init__(self):
        self.attempt = 1
        self.run = {"id": 100, "path": ".github/workflows/ci.yaml", "event": "pull_request", "conclusion": "failure",
                    "run_number": 776, "head_branch": "fix/x", "head_sha": "a" * 40,
                    "head_repository": {"full_name": "o/r"}}
        self.jobs = [job(1, "Document lint"), job(2, "Detect hook test changes"), job(3, "Repository checks"),
                     unacquired(4)]
        self.annotations = {4: [annotation(NOT_ACQUIRED), annotation(CAPACITY, "notice")]}
        self.pulls = [{"number": 7, "head": {"sha": "a" * 40}}]
        self.other_runs = []
        self.listed = True
        self.latest_attempt = None
        self.total_count = None
        # 種類（注記は (annotations, ジョブの ID)）ごとの、応答の差し替え。
        self.overrides = {}

    def add_unacquired(self, job_id, *messages):
        self.jobs.append(unacquired(job_id, f"job {job_id}"))
        self.annotations[job_id] = [annotation(m) for m in messages]

    def calls(self):
        """スクリプトが API を呼ぶ順の、(種類, 引数の列, 応答の本文)。"""
        run = {**self.run, "run_attempt": self.attempt}
        branch = self.run["head_branch"]
        base = "repos/o/r/actions/runs/100"
        listed = self.other_runs + ([run] if self.listed else [])
        yield "run", [f"{base}/attempts/{self.attempt}"], run
        yield "jobs", [f"{base}/attempts/{self.attempt}/jobs?per_page=100"], {
            "total_count": len(self.jobs) if self.total_count is None else self.total_count, "jobs": self.jobs}
        for job_id, annotations in self.annotations.items():
            yield ("annotations", job_id), [f"repos/o/r/check-runs/{job_id}/annotations?per_page=100"], annotations
        yield "pulls", ["--method", "GET", "repos/o/r/pulls", "-f", "state=open", "-f", f"head=o:{branch}"], self.pulls
        yield "runs", ["--method", "GET", "repos/o/r/actions/workflows/ci.yaml/runs", "-f", f"branch={branch}",
                       "-f", "event=pull_request", "-f", "per_page=100"], {
            "total_count": len(listed), "workflow_runs": listed}
        yield "latest", [base], {**run, "run_attempt": self.latest_attempt or self.attempt}
        yield "rerun", ["--method", "POST", f"{base}/rerun-failed-jobs"], {}

    def replies(self):
        for kind, args, body in self.calls():
            reply = {"args": ["api", *args], "out": json.dumps(body), "err": "", "code": 0}
            for key in (kind, kind[0] if isinstance(kind, tuple) else None):
                reply.update(self.overrides.get(key, {}))
            yield kind, reply

    def fail(self, kind, err="gh: Server Error (HTTP 500)\n"):
        # 本物の gh api は、失敗のときも、応答の本文を標準出力に出す。
        self.overrides[kind] = {"out": '{"message": "SECRET-BODY"}', "err": err, "code": 1}


class RetryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.script = detect.extract_run(RETRY_WORKFLOW.read_text(encoding="utf-8"), "retry")
        bin_dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(bin_dir.cleanup)
        cls.bin = Path(bin_dir.name)
        gh = cls.bin / "gh"
        gh.write_text(FAKE_GH.replace("{python}", sys.executable))
        gh.chmod(0o755)

    def execute(self, github):
        """スクリプトを動かし、結果と、gh の呼び出しの引数の列を返す。"""
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            calls, replies, work = tmp / "calls", tmp / "replies.json", tmp / "work"
            work.mkdir()
            (tmp / "tmp").mkdir()
            calls.touch()
            replies.write_text(json.dumps([reply for _, reply in github.replies()]))
            script = tmp / "script.sh"
            script.write_text(self.script)
            env = {"PATH": f"{self.bin}:{os.environ['PATH']}", "FAKE_GH_DIR": str(tmp), "HOME": str(tmp),
                   "RUNNER_TEMP": str(tmp / "tmp"), "GH_TOKEN": "dummy", "REPO": "o/r", "RUN_ID": "100",
                   "RUN_ATTEMPT": str(github.attempt)}
            cp = subprocess.run(["bash", "-e", str(script)], cwd=work, env=env, capture_output=True, text=True,
                                timeout=60)
            self.assertEqual(list(work.iterdir()), [], "the script must not create files in the working directory")
            return cp, [json.loads(line) for line in calls.read_text().splitlines()]

    def check(self, github, stdout, code, last_kind):
        """標準出力の全体・終了コードと、last_kind までの API だけを決めた順と引数で呼ぶことを確認する。"""
        cp, calls = self.execute(github)
        self.assertEqual((cp.stdout, cp.stderr, cp.returncode), (stdout + "\n", "", code))
        expected = []
        for kind, reply in github.replies():
            expected.append(reply["args"])
            if kind == last_kind:
                break
        self.assertEqual(calls, expected)

    def assert_reruns(self, github):
        self.check(github, f"rerun: run 100 attempt {github.attempt}", 0, "rerun")

    def assert_skips(self, github, condition, last_kind):
        self.check(github, f"skip: run 100 attempt {github.attempt} {condition}", 0, last_kind)

    # --- 再実行する ---

    def test_reruns_an_unacquired_job(self):
        self.assert_reruns(Github())

    def test_reruns_later_attempts(self):
        for attempt in (2, 9):
            with self.subTest(attempt=attempt):
                g = Github()
                g.attempt = attempt
                self.assert_reruns(g)

    def test_checks_every_unacquired_job(self):
        g = Github()
        g.add_unacquired(5, CAPACITY, NOT_ACQUIRED)
        self.assert_reruns(g)

    def test_skipped_job_has_no_runner_id(self):
        g = Github()
        g.jobs[0] = job(1, "Document lint", "skipped")
        self.assertIsNone(g.jobs[0]["runner_id"])
        self.assert_reruns(g)

    def test_ignores_a_fork_run(self):
        g = Github()
        g.other_runs = [{**g.run, "id": 101, "run_number": 777, "head_repository": {"full_name": "fork/r"}}]
        self.assert_reruns(g)

    def test_ignores_a_run_without_a_head_repository(self):
        g = Github()
        g.other_runs = [{**g.run, "id": 101, "run_number": 777, "head_repository": None}]
        self.assert_reruns(g)

    def test_ignores_an_older_run(self):
        g = Github()
        g.other_runs = [{**g.run, "id": 99, "run_number": 775}]
        self.assert_reruns(g)

    def test_run_missing_from_the_list(self):
        g = Github()
        g.listed = False
        self.assert_reruns(g)

    def test_branch_name_is_one_argument(self):
        g = Github()
        g.run["head_branch"] = ODD_BRANCH
        self.assert_reruns(g)

    def test_ignores_an_annotation_without_text(self):
        g = Github()
        g.annotations[4].insert(0, annotation(None))
        self.assert_reruns(g)

    # --- 条件を満たさない ---

    def test_run_conditions(self):
        for condition, change in (
            ("C1", {"path": ".github/workflows/other.yaml"}),
            ("C1", {"event": "push"}),
            ("C2", {"head_repository": {"full_name": "fork/r"}}),
            ("C2", {"head_repository": None}),
            ("C3", {"conclusion": "cancelled"}),
            ("C3", {"conclusion": "success"}),
        ):
            with self.subTest(condition=condition, change=change):
                g = Github()
                g.run.update(change)
                self.assert_skips(g, condition, "run")

    def test_tenth_and_later_attempts(self):
        for attempt in (10, 11):
            with self.subTest(attempt=attempt):
                g = Github()
                g.attempt = attempt
                self.assert_skips(g, "C4", "run")

    def test_job_conditions(self):
        failed = job(4, "Hook regression tests", "failure")
        base = Github().jobs
        for name, jobs in (
            ("no failed job", [*base[:3], job(4, "Hook regression tests", "skipped")]),
            ("a test failure too", [*base, job(5, "other", "failure")]),
            ("a test failure and a skipped job", [job(1, "Document lint", "skipped"), *base[1:3], failed]),
            ("conclusion", [*base[:3], {**base[3], "conclusion": "failure"}]),
            ("runner_id", [*base[:3], {**base[3], "runner_id": 5}]),
            ("steps", [*base[:3], {**base[3], "steps": [{"name": "step"}]}]),
        ):
            with self.subTest(name=name):
                g = Github()
                g.jobs = copy.deepcopy(jobs)
                self.assert_skips(g, "C5", "jobs")

    def test_annotation_conditions(self):
        for name, messages in (("canceled by a person", ["The run was canceled by @someone."]), ("none", [])):
            with self.subTest(name=name):
                g = Github()
                g.annotations[4] = [annotation(m) for m in messages]
                self.assert_skips(g, "C5", ("annotations", 4))
        with self.subTest(name="only the second job"):
            g = Github()
            g.add_unacquired(5, "The run was canceled by @someone.")
            self.assert_skips(g, "C5", ("annotations", 5))

    def test_pull_request_conditions(self):
        pull = Github().pulls[0]
        for name, pulls in (("none", []), ("two", [pull, {**pull, "number": 8}]),
                            ("another commit", [{**pull, "head": {"sha": "b" * 40}}])):
            with self.subTest(name=name):
                g = Github()
                g.pulls = pulls
                self.assert_skips(g, "C6", "pulls")

    def test_newer_run(self):
        g = Github()
        g.other_runs = [{**g.run, "id": 101, "run_number": 777}]
        self.assert_skips(g, "C7", "runs")

    def test_already_rerun(self):
        g = Github()
        g.latest_attempt = 2
        self.assert_skips(g, "C7", "latest")

    # --- 失敗で終わる ---

    def last_kind(self, kind):
        return ("annotations", 4) if kind == "annotations" else kind

    def test_api_failure(self):
        for kind in CONDITION_KINDS:
            with self.subTest(kind=kind):
                g = Github()
                g.fail(kind)
                self.check(g, f"::error::{kind} failed (HTTP 500)", 1, self.last_kind(kind))

    def test_api_failure_without_a_status(self):
        g = Github()
        g.fail("run", "error connecting to api.github.com\n")
        self.check(g, "::error::run failed (no HTTP status)", 1, "run")

    def test_one_annotation_failure(self):
        for job_id in (4, 5):
            with self.subTest(job_id=job_id):
                g = Github()
                g.add_unacquired(5, NOT_ACQUIRED)
                g.fail(("annotations", job_id))
                self.check(g, "::error::annotations failed (HTTP 500)", 1, ("annotations", job_id))

    def test_unexpected_response(self):
        for kind in CONDITION_KINDS:
            for out in ("", "{}", "null", "[{}]", "<html>"):
                with self.subTest(kind=kind, out=out):
                    g = Github()
                    g.overrides[kind] = {"out": out}
                    self.check(g, f"::error::{kind} returned an unexpected response", 1, self.last_kind(kind))

    def test_null_field(self):
        # ほかの値が正しくても、1 つの値の型が違えば再実行しない。jq では null が数より小さく、length が 0 になるので、
        # 型を確認しないと C4・C5・C7 を満たしたことになる。
        def run_attempt(g):
            g.attempt = 10
            g.overrides["run"] = {"out": json.dumps({**g.run, "run_attempt": None})}

        def steps(g):
            g.jobs[3]["steps"] = None

        def runner_id(g):
            g.jobs[3]["runner_id"] = None

        def run_number(g):
            g.other_runs = [{**g.run, "id": 101, "run_number": None}]

        for kind, change in (("run", run_attempt), ("jobs", steps), ("jobs", runner_id), ("runs", run_number)):
            with self.subTest(change=change.__name__):
                g = Github()
                change(g)
                self.check(g, f"::error::{kind} returned an unexpected response", 1, kind)

    def test_incomplete_job_list(self):
        g = Github()
        g.total_count = len(g.jobs) + 1
        self.check(g, "::error::jobs returned an unexpected response", 1, "jobs")

    def test_rerun_failure(self):
        g = Github()
        g.fail("rerun", "gh: Resource not accessible by integration (HTTP 403)\n")
        self.check(g, "::error::rerun failed (HTTP 403)", 1, "rerun")

    def test_no_values_in_the_log(self):
        for kind in (*CONDITION_KINDS, "rerun"):
            with self.subTest(kind=kind):
                g = Github()
                g.run["head_branch"] = ODD_BRANCH
                g.fail(kind, "gh: SECRET-STDERR (HTTP 500)\n")
                cp, _ = self.execute(g)
                self.assertEqual(cp.returncode, 1)
                for value in ("SECRET", ODD_BRANCH, "PWNED"):
                    self.assertNotIn(value, cp.stdout + cp.stderr)


class WorkflowTest(unittest.TestCase):
    def test_workflow_shape(self):
        text = RETRY_WORKFLOW.read_text(encoding="utf-8")
        head, marker, tail = text.partition("        run: |\n")
        lines = [re.sub(r"\s+#.*", "", line) for line in head.splitlines()
                 if line.strip() and not line.lstrip().startswith("#")]
        self.assertEqual("\n".join(lines) + "\n" + marker, WORKFLOW_SHAPE)
        # run: の後に、別のステップやジョブがないこと。
        script = "".join(line[10:] if line.strip() else line for line in tail.splitlines(keepends=True))
        self.assertEqual(script, detect.extract_run(text, "retry"))

    def test_ci_name(self):
        # workflow_run は CI を名前で指すので、CI の名前を変えたら retry-runner.yaml も変える。
        names = re.findall(r"^name: (.*)$", CI_WORKFLOW.read_text(encoding="utf-8"), re.MULTILINE)
        self.assertEqual(names, ["CI"])


if __name__ == "__main__":
    unittest.main()
