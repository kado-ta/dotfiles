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


def reason(cmd):
    decision, text = judge(cmd)
    assert decision == "ask", cmd
    return text


class ReasonTest(unittest.TestCase):
    def test_rest_reasons(self):
        # 承認画面の説明の表（plan.md）を、そのまま期待値にする。
        self.assertEqual(
            reason("gh api repos/o/r/pulls/1 -X PATCH -f title=x"),
            "gh api（書き込み: PATCH）／送り先: github.com／エンドポイント: 「repos/o/r/pulls/1」／送るフィールド: title")
        self.assertEqual(
            reason("gh api repos/o/r/issues -f title=x"),
            "gh api（書き込み: POST。--method がなく -f/-F があるため）／送り先: github.com"
            "／エンドポイント: 「repos/o/r/issues」／送るフィールド: title")
        self.assertEqual(
            reason("gh api repos/o/r/git/refs/heads/x -X DELETE"),
            "gh api（書き込み: DELETE）／送り先: github.com／エンドポイント: 「repos/o/r/git/refs/heads/x」"
            "／目安: 削除の操作（メソッドからの目安）")
        for cmd, part in (
            ("gh api markdown -F text=@a.md", "手元のファイルを送る: 「a.md」"),
            ("gh api --input body.json repos/o/r/issues", "手元のファイルを送る: 「body.json」"),
            ("gh api --hostname h.example user", "送り先: 「h.example」"),
            ("gh api https://example.com/x", "送り先: URL「https://example.com/x」"),
            ('gh api "repos/$R/pulls"', "判定できない: エンドポイントに変数がある。送り先が決まらない"),
            ('echo "$(gh api user)"', "判定できない: コマンド置換や別のシェルの中にある"),
            ("bash -c 'gh api user'", "判定できない: コマンド置換や別のシェルの中にある"),
            ("gh api --verbose user", "読み取り: GET。承認に回す理由: --verbose はリクエストのヘッダーを出す"),
            ("gh api -XPOST repos/o/r/issues", "知らないオプション「-XPOST」がある"),
            ("gh api repos/o/r -H 'X-HTTP-Method-Override: DELETE'", "許していないヘッダー「X-HTTP-Method-Override」を送る"),
            ("GH_HOST=h.example gh api user", "GH_・GITHUB_ の環境変数を設定している"),
        ):
            with self.subTest(cmd=cmd):
                self.assertIn(part, reason(cmd))

    def test_graphql_reasons(self):
        self.assertEqual(
            reason("gh api graphql -f query='mutation { mergePullRequest(input: {pullRequestId: $id}) "
                   "{ clientMutationId } }' -f id=PR_x"),
            "gh api graphql（書き込み: mutation）／送り先: github.com の GraphQL API"
            "／操作: mergePullRequest(input: {pullRequestId: $id})／変数: id=「PR_x」"
            "／目安: merge で始まる名前。元に戻しにくい操作の見込み（名前からの目安）／ID が指すものは確かめていない")
        self.assertEqual(
            reason("gh api graphql -f query='{ viewer { login } }'"),
            "gh api graphql（読み取り: query）／送り先: github.com の GraphQL API／操作: viewer")
        for cmd, parts, absent in (
            ("gh api graphql -F query=@q.graphql",
             ("中身を確かめられない: クエリを「q.graphql」から読む", "書き込みの可能性がある"), ()),
            ('gh api graphql -f query="$Q"', ("中身を確かめられない: クエリが変数か入力ファイルにある",), ()),
            ("gh api graphql --input body.json", ("中身を確かめられない: クエリが変数か入力ファイルにある",), ()),
            ("gh api graphql -f query='mutation {'", ("中身を確かめられない: クエリを解析できない",), ()),
            # 別名で操作を隠せない。
            ("gh api graphql -f query='mutation { safe: deleteRef(input: {refId: $id}) { clientMutationId } }'",
             ("操作: deleteRef(",), ("safe",)),
            # 一番上のフラグメントは展開する。
            ("gh api graphql -f query='mutation { ...F } fragment F on Mutation "
             "{ deleteRef(input: {refId: \"x\"}) { clientMutationId } }'",
             ("書き込み: mutation", "操作: deleteRef("), ()),
            ("gh api graphql -f query='query A { viewer { login } } mutation B "
             "{ deleteRef(input: {refId: \"x\"}) { clientMutationId } }' -f operationName=B",
             ("viewer", 'deleteRef(input: {refId: "x"})（operationName で選択）'), ()),
            ("gh api graphql -f query='subscription { x }'", ("中身を確かめられない",), ()),
        ):
            with self.subTest(cmd=cmd):
                text = reason(cmd)
                for part in parts:
                    self.assertIn(part, text)
                for part in absent:
                    self.assertNotIn(part, text)

    def test_sanitized(self):
        # コマンドの中の値に制御文字やエスケープシーケンスがあっても、説明には残さない。
        rlo = chr(0x202E)  # 文の向きを右から左に変える制御文字。ソースに実物を置かない。
        text = reason("gh api graphql -f query='{ viewer { login } }' -f note='a\x1b[2Jb\nc\td" + rlo + "e'")
        for bad in ("\x1b", "\n", "\t", rlo):
            self.assertNotIn(bad, text)
        self.assertIn("note=「a [2Jb c d e」", text)
        long_value = "v" * 70
        self.assertIn("「" + "v" * 60 + "…」", reason(f"gh api graphql -f query='{{ viewer {{ login }} }}' -f x={long_value}"))
        many = " && ".join(f"gh api -X DELETE repos/o/r/git/refs/heads/branch-{i}" for i in range(20))
        self.assertLessEqual(len(reason(many)), 600)

    def test_long_paths_keep_both_ends(self):
        # 末尾を切ると、違いのある部分（ブランチ名やファイル名）が消える。パスは真ん中を省く（実機の確認の V4）。
        base = "repos/kado-ta/dotfiles/git/refs/heads/kad56-v4-nonexistent-branch-"
        text = reason(f"gh api -X DELETE {base}a && gh api -X DELETE {base}b")
        self.assertIn("「repos/kado-ta/dotfiles/git/ref…kad56-v4-nonexistent-branch-a」", text)
        self.assertIn("「repos/kado-ta/dotfiles/git/ref…kad56-v4-nonexistent-branch-b」", text)
        long_file = "docs/" + "x" * 80 + "/body.json"
        self.assertIn("…" + "x" * 19 + "/body.json」", reason(f"gh api --input {long_file} repos/o/r/issues"))

    def test_multiple_calls(self):
        text = reason("gh api -X DELETE a && gh api -X DELETE b")
        self.assertIn("[1] gh api（書き込み: DELETE）", text)
        self.assertIn("[2] gh api（書き込み: DELETE）", text)


if __name__ == "__main__":
    unittest.main()
