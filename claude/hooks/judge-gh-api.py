"""gh api の呼び出しが、読み取り（GET）だと確かに言えるかを判定する。

ask-gh-pr-write.sh が、gh api を含むコマンドのときだけ /usr/bin/python3 -I -B で呼ぶ。標準入力はフックの JSON。
終了コードは 0: 自動（何も出さない）、3: 承認に回す（説明を 1 行出す）、2: 入力を読めない。
自動にするのは、自動の条件をすべて満たすと分かったときだけ。判定できないものは承認に回す。
"""
import json
import re
import sys

AUTO, ASK = "auto", "ask"
OPS = set(";&|()<>")
BLANKS = " \t\r"
# フックの grep と同じ意味の正規表現。引用符と行継続を除いた文に当てて、gh api の数を数える。
DETECT = re.compile(r"(?:^|[^0-9A-Za-z_.-])gh(?:\s+-\S+(?:\s+[^-\s]\S*)?)*\s+api(?:[^0-9A-Za-z-]|$)")
ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
GH_ENV = re.compile(r"^(?:GH|GITHUB)_[A-Za-z0-9_]*(?:=|$)")
DECLARE = {"export", "declare", "typeset", "local", "readonly"}
# 引用符の外の波括弧の展開（{a,b}・{1..3}）。引用符の中の文字は x に置き換えてから当てる。
BRACE = re.compile(r"\{[^{}]*(?:,|\.\.)[^{}]*\}")
# 語の先頭にあると、- で始まるファイル名にも展開されうる文字（グロブ、zsh の ^・~・=）。
GLOB_START = set("*?[^~=!")

NO_VALUE = {"--paginate", "--slurp", "-i", "--include", "--silent"}
WITH_VALUE = {"-q", "--jq", "-t", "--template", "-p", "--preview", "--cache"}
METHOD = {"-X", "--method"}
FIELDS = {"-f", "--raw-field", "-F", "--field"}
HEADERS = {"-H", "--header"}
SAFE_HEADERS = {"accept", "x-github-api-version"}


class Unparsable(Exception):
    """コマンドを分けられない（引用符が閉じていない、ヒアドキュメント、引用符の中のコマンド置換など）。"""


class Word:
    __slots__ = ("value", "dynamic", "brace", "glob_start", "start", "end")

    def __init__(self, value, dynamic, brace, glob_start, start, end):
        self.value, self.dynamic, self.brace, self.glob_start = value, dynamic, brace, glob_start
        self.start, self.end = start, end


def read_word(text, i):
    """i から 1 語を読み、(Word, 次の位置) を返す。"""
    n, start = len(text), i
    value, skeleton = [], []  # skeleton は、引用符の中の文字を x にした語（展開の検出に使う）
    dynamic = False
    while i < n and text[i] not in BLANKS and text[i] != "\n" and text[i] not in OPS:
        c = text[i]
        if c == "'":
            j = text.find("'", i + 1)
            if j < 0:
                raise Unparsable("引用符が閉じていない")
            value.append(text[i + 1:j])
            skeleton.append("x" * (j - i - 1))
            i = j + 1
        elif c == '"':
            i += 1
            while True:
                if i >= n:
                    raise Unparsable("引用符が閉じていない")
                c = text[i]
                if c == '"':
                    i += 1
                    break
                if c == "\\" and i + 1 < n and text[i + 1] in '$`"\\':
                    value.append(text[i + 1])
                    skeleton.append("x")
                    i += 2
                    continue
                if c == "`" or text.startswith("$(", i):
                    raise Unparsable("引用符の中にコマンド置換がある")
                if c == "$":
                    dynamic = True
                value.append(c)
                skeleton.append("x")
                i += 1
        elif c == "\\":
            if i + 1 < n:
                value.append(text[i + 1])
                skeleton.append("x")
            i += 2
        elif c == "`":
            raise Unparsable("コマンド置換（`）がある")
        else:
            if c == "$":
                dynamic = True
            value.append(c)
            skeleton.append(c)
            i += 1
    shape = "".join(skeleton)
    word = Word("".join(value), dynamic, bool(BRACE.search(shape)), shape[:1] in GLOB_START, start, i)
    return word, i


def tokenize(text):
    """コマンドを ("word", Word) と ("op", 演算子) の並びにする。改行は ("op", "\\n")。"""
    tokens, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c in BLANKS:
            i += 1
        elif c == "\n":
            tokens.append(("op", "\n", i))
            i += 1
        elif c in OPS:
            j = i
            while j < n and text[j] in OPS:
                j += 1
            tokens.append(("op", text[i:j], i))
            i = j
        elif c == "#":
            # 語の先頭の # から行末まではコメント。
            while i < n and text[i] != "\n":
                i += 1
        else:
            word, i = read_word(text, i)
            tokens.append(("word", word, word.start))
    return tokens


def split_commands(text):
    """語を、区切り（; & | ( ) 改行）ごとのコマンドに分ける。リダイレクトとその先は除く。"""
    commands, skip_target = [[]], False
    for kind, item, pos in tokenize(text):
        if kind == "word":
            if skip_target:
                skip_target = False
            else:
                commands[-1].append(item)
            continue
        if "<<" in item:
            raise Unparsable("ヒアドキュメントがある")
        if "<" in item or ">" in item:
            # 2>&1 の 2 のように、演算子にくっついた数字はファイル記述子なので、引数に数えない。
            last = commands[-1][-1] if commands[-1] else None
            if last is not None and last.end == pos and last.value.isdigit():
                commands[-1].pop()
            skip_target = True
            continue
        skip_target = False
        commands.append([])
    return [command for command in commands if command]


def is_gh(word):
    return word.value == "gh" or word.value.endswith("/gh")


def parse_call(args):
    """gh api の後ろの語を読み、判定に使う内容を返す。problems が空で、メソッドが GET なら自動。"""
    info = {"endpoint": None, "method": None, "fields": [], "headers": [], "hostname": None,
            "inputs": [], "problems": []}
    problems = info["problems"]
    i = 0
    while i < len(args):
        word = args[i]
        v = word.value
        if word.dynamic:
            problems.append("variable")
        if word.brace or word.glob_start:
            problems.append("expansion")
        name, eq, inline = v.partition("=") if v.startswith("--") else (v, "", "")
        if not eq:
            name = v

        def value():
            nonlocal i
            if eq:
                return inline
            i += 1
            if i >= len(args):
                problems.append("missing-value")
                return None
            if args[i].dynamic:
                problems.append("variable")
            if args[i].brace or args[i].glob_start:
                problems.append("expansion")
            return args[i].value

        if name in NO_VALUE and not eq:
            pass
        elif name in WITH_VALUE:
            value()
        elif name in METHOD:
            info["method"] = value()
        elif name in FIELDS:
            field = value()
            if field is not None:
                info["fields"].append((name, field))
        elif name in HEADERS:
            header = value()
            if header is not None:
                info["headers"].append(header)
        elif name == "--hostname":
            info["hostname"] = value()
            problems.append("hostname")
        elif name == "--input":
            info["inputs"].append(value())
            problems.append("input")
        elif name in ("--verbose", "--allow-escape-sequences") and not eq:
            problems.append(name)
        elif v.startswith("-"):
            problems.append("unknown-option")
        elif info["endpoint"] is None:
            info["endpoint"] = word
        else:
            problems.append("extra-positional")
        i += 1

    endpoint = info["endpoint"]
    if endpoint is None:
        problems.append("no-endpoint")
    elif endpoint.value == "graphql":
        problems.append("graphql")
    elif "://" in endpoint.value:
        problems.append("url")
    method = info["method"]
    if method is not None and method.upper() != "GET":
        problems.append("write-method")
    if info["fields"] and method is None:
        problems.append("implicit-post")
    for flag, field in info["fields"]:
        if flag in ("-F", "--field") and field.partition("=")[2].startswith("@"):
            problems.append("file-field")
    for header in info["headers"]:
        if header.partition(":")[0].strip().lower() not in SAFE_HEADERS:
            problems.append("header")
    return info


def find_calls(commands):
    """各コマンドのうち gh api の呼び出しを (種類, 後ろの語) で返す。種類は call か options-before-api。"""
    calls = []
    for command in commands:
        j = 0
        while j < len(command) and ASSIGN.match(command[j].value):
            j += 1
        if j + 1 >= len(command) or not is_gh(command[j]):
            continue
        rest = command[j + 1:]
        if rest[0].value == "api":
            calls.append(("call", rest[1:]))
        elif rest[0].value.startswith("-") and any(word.value == "api" for word in rest):
            calls.append(("options-before-api", rest))
    return calls


def sets_gh_env(commands):
    for command in commands:
        if any(GH_ENV.match(word.value) and "=" in word.value for word in command):
            return True
        if command[0].value in DECLARE and any(GH_ENV.match(word.value) for word in command[1:]):
            return True
    return False


def judge(command):
    """コマンドを判定し、("auto", "") か ("ask", 説明) を返す。"""
    text = command.replace("\\\n", "")
    hits = len(DETECT.findall(text.replace('"', "").replace("'", "")))
    try:
        commands = split_commands(text)
    except Unparsable:
        return ASK, ""
    calls = find_calls(commands)
    if len(calls) < hits or sets_gh_env(commands):
        return ASK, ""
    for kind, args in calls:
        if kind != "call" or parse_call(args)["problems"]:
            return ASK, ""
    return AUTO, ""


def main():
    try:
        data = json.load(sys.stdin)
        command = data["tool_input"]["command"]
    except (ValueError, KeyError, TypeError):
        return 2
    if not isinstance(command, str):
        return 2
    decision, reason = judge(command)
    if decision == AUTO:
        return 0
    print(reason)
    return 3


if __name__ == "__main__":
    sys.exit(main())
