import importlib.machinery
import importlib.util
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

HOOKS = Path(__file__).resolve().parents[1]
loader = importlib.machinery.SourceFileLoader("judge_gh_api", str(HOOKS / "judge-gh-api.py"))
spec = importlib.util.spec_from_loader(loader.name, loader)
judge_gh_api = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = judge_gh_api
loader.exec_module(judge_gh_api)
judge = judge_gh_api.judge


def run_main(stdin_text):
    out = io.StringIO()
    with mock.patch.object(sys, "stdin", io.StringIO(stdin_text)), mock.patch.object(sys, "stdout", out):
        code = judge_gh_api.main()
    return code, out.getvalue()


class RestJudgeTest(unittest.TestCase):
    def test_auto(self):
        # 記録で多かった GET の形。承認が出ると使い勝手が後退する。
        for cmd in (
            "gh api user",
            "gh api repos/o/r/actions/runs?branch=main --jq '.workflow_runs[0].status'",
            "gh api 'repos/{owner}/{repo}/git/ref/heads/main' --jq .object.sha",
            "gh api repos/o/r/contents/a.rb -H 'Accept: application/vnd.github.raw'",
            "gh api -X get search/issues -f q=repo:o/r",
            "gh api --method=GET search/issues -F per_page=5",
            "gh api repos/o/r/pulls --paginate --slurp",
            "cd sub && gh api user 2>&1 | head -5",
            'gh api user > "$TMPDIR/u.json"',
            "/opt/homebrew/bin/gh api user",
            "echo a\ngh api user",
            # 引用符の中の波括弧・[・; は展開も区切りもされない。
            "gh api user --jq '{a: .login, b: .id}'",
            "gh api repos/o/r/pulls --jq '[.[] | .number]'",
            "gh api user --jq '.login; .id'",
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd), ("auto", ""))

    def test_ask_shell_expansion(self):
        # 引用符の外の展開と区切りは、bash が別の引数にする。gh に書き込みのオプションが渡りうる。
        for cmd in (
            "gh api {user,-XDELETE}",
            "gh api user --jq {.a,-XDELETE}",
            "gh api user --jq ';' -X DELETE",
            "gh api *",
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd)[0], "ask")

    def test_ask(self):
        # 自動の条件を 1 つずつ破った形と、分け方の限界に当たる形。どれも承認に回す。
        for cmd in (
            "gh api repos/o/r/pulls/1 -X PATCH -f title=x",
            "gh api repos/o/r/issues -f title=x",
            "gh api markdown -F text=@a.md",
            "gh api --input body.json repos/o/r/issues",
            "gh api --hostname h.example user",
            "gh api https://example.com/x",
            'gh api "repos/$R/pulls"',
            "gh api --verbose user",
            "gh api --allow-escape-sequences user",
            "gh api -XPOST repos/o/r/issues",
            'gh api -X GET search/issues -f q="$Q"',
            "gh -R o/r api user",
            "GH_HOST=h.example gh api user",
            "export GH_HOST=h.example; gh api user",
            'echo "$(gh api user)"',
            "bash -c 'gh api user'",
            "gh api user <<EOF\nx\nEOF",
            "gh api 'user",
            "gh api repos/o/r -H 'X-HTTP-Method-Override: DELETE'",
            "gh api user extra",
            "gh api graphql -f query='{ viewer { login } }'",
            "gh api user\ngh api -X DELETE repos/o/r/git/refs/heads/x",
        ):
            with self.subTest(cmd=cmd):
                self.assertEqual(judge(cmd)[0], "ask")

    def test_main_exit_codes(self):
        # フックとの受け渡し: 0 は自動（出力なし）、3 は承認（説明を 1 行）、2 は読めない入力。
        code, out = run_main(json.dumps({"tool_input": {"command": "gh api user"}}))
        self.assertEqual((code, out), (0, ""))
        code, out = run_main(json.dumps({"tool_input": {"command": "gh api -X DELETE x"}}))
        self.assertEqual(code, 3)
        self.assertEqual(out.count("\n"), 1)
        code, _ = run_main(json.dumps({"tool_input": {"command": 1}}))
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
