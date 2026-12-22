"""remind-textlint.sh が起動する、パスの判定（KAD-201）。

標準入力の PostToolUse のフックの入力を最後まで読み、編集したファイルがプロジェクトの文書（プロジェクトの直下の
docs/ の下の .md か、どの階層の README.md）なら 0 で、ほかは 1 で終わる。何も出力しない。判定の条件は
docs/work/20261222_KAD-201_textlint-prh/plan.md の Task 9 のとおり。既定の結果を「文書でない」にし、
すべての条件を確認した後にだけ 0 を返す。
"""

import json
import os
import sys


def is_document(project, data):
    if not project.startswith("/") or project.endswith("/"):
        return False
    if not isinstance(data, dict):
        return False
    tool_input = data.get("tool_input")
    if not isinstance(tool_input, dict):
        return False
    path = tool_input.get("file_path")
    if not isinstance(path, str) or not path.startswith(project + "/"):
        return False
    if any(part in ("", ".", "..") for part in path[1:].split("/")):
        return False
    rel = path[len(project) + 1:]
    return (rel.startswith("docs/") and rel.endswith(".md")) or rel.split("/")[-1] == "README.md"


def main():
    result = 1
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8"))
        if is_document(os.environ.get("CLAUDE_PROJECT_DIR", ""), data):
            result = 0
    except Exception:
        # 読めない入力と想定外の失敗は、すべて「文書でない」にする（案内を出さない側）。
        result = 1
    return result


sys.exit(main())
