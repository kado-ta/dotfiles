"""gh api の呼び出しが、読み取り（GET）だと確かに言えるかを判定する。

ask-gh-pr-write.sh が、gh api を含むコマンドのときだけ /usr/bin/python3 -I -B で呼ぶ。標準入力はフックの JSON。
終了コードは 0: 自動（何も出さない）、3: 承認に回す（承認画面の説明を 1 行出す）、2: 入力を読めない。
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

# 承認画面の説明に、ターミナルの表示を崩したり文の向きを変えたりする文字を残さない。
# 見えない文字は、ソースに実物を置かないよう chr() で組み立てる（幅のない空白、文の向きの制御、BOM）。
INVISIBLE = ((0x200B, 0x200F), (0x202A, 0x202E), (0x2066, 0x2069), (0xFEFF, 0xFEFF))
UNSAFE_CHARS = re.compile("[\x00-\x1f\x7f-\x9f" + "".join(chr(a) + "-" + chr(b) for a, b in INVISIBLE) + "]")
VALUE_LIMIT, REASON_LIMIT = 60, 600
RISKY_PREFIXES = ("delete", "remove", "merge", "close", "archive", "transfer", "revoke", "dismiss", "disable",
                  "cancel", "abort")
NOTES = {
    "hostname": "送り先が github.com ではない",
    "url": "送り先が URL で指定されている",
    "input": "手元のファイルを送る",
    "file-field": "手元のファイルを送る",
    "variable": "値に変数がある（送る中身が決まらない）",
    "expansion": "シェルの展開（波括弧・グロブ）がある",
    "missing-value": "オプションの値がない",
    "--verbose": "--verbose はリクエストのヘッダーを出す",
    "--allow-escape-sequences": "--allow-escape-sequences はターミナルの制御文字を出す",
    "no-endpoint": "エンドポイントがない",
}


class Unparsable(Exception):
    """コマンドを分けられない（引用符が閉じていない、ヒアドキュメント、引用符の中のコマンド置換など）。"""


class Word:
    __slots__ = ("value", "dynamic", "brace", "glob_start", "start", "end")

    def __init__(self, value, dynamic, brace, glob_start, start, end):
        self.value, self.dynamic, self.brace, self.glob_start = value, dynamic, brace, glob_start
        self.start, self.end = start, end


def sanitize(text):
    return UNSAFE_CHARS.sub(" ", text)


def clip(text, limit=VALUE_LIMIT):
    text = sanitize(text)
    return text if len(text) <= limit else text[:limit] + "…"


def quote(value, limit=VALUE_LIMIT):
    return f"「{clip(value, limit)}」"


def quote_path(value, limit=VALUE_LIMIT):
    """パスとエンドポイントは、違いの出やすい末尾を残すため、真ん中を省いて先頭と末尾を出す。"""
    text = sanitize(value)
    if len(text) > limit:
        head = limit // 2
        text = text[:head] + "…" + text[-(limit - head - 1):]
    return f"「{text}」"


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
                    raise Unparsable("コマンド置換や別のシェルの中にある")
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
            raise Unparsable("コマンド置換や別のシェルの中にある")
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
    """コマンドを ("word", Word, 位置) と ("op", 演算子, 位置) の並びにする。改行は ("op", "\\n", 位置)。"""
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
    """gh api の後ろの語を読み、判定と説明に使う内容を返す。problems が空なら自動。"""
    info = {"endpoint": None, "method": None, "fields": [], "headers": [], "hostname": None,
            "inputs": [], "problems": []}
    problems = info["problems"]

    def check(word):
        if word.dynamic:
            problems.append(("variable", word.value))
        if word.brace or word.glob_start:
            problems.append(("expansion", word.value))

    i = 0
    while i < len(args):
        word = args[i]
        v = word.value
        check(word)
        name, eq, inline = v.partition("=") if v.startswith("--") else (v, "", "")
        if not eq:
            name = v

        def value():
            nonlocal i
            if eq:
                return inline, word.dynamic
            i += 1
            if i >= len(args):
                problems.append(("missing-value", name))
                return None, False
            check(args[i])
            return args[i].value, args[i].dynamic

        if name in NO_VALUE and not eq:
            pass
        elif name in WITH_VALUE:
            value()
        elif name in METHOD:
            info["method"] = value()[0]
        elif name in FIELDS:
            field, dynamic = value()
            if field is not None:
                info["fields"].append((name, field, dynamic))
        elif name in HEADERS:
            header = value()[0]
            if header is not None:
                info["headers"].append(header)
        elif name == "--hostname":
            info["hostname"] = value()[0]
            problems.append(("hostname", info["hostname"]))
        elif name == "--input":
            path = value()[0]
            info["inputs"].append(path)
            problems.append(("input", path))
        elif name in ("--verbose", "--allow-escape-sequences") and not eq:
            problems.append((name, name))
        elif v.startswith("-"):
            problems.append(("unknown-option", v))
        elif info["endpoint"] is None:
            info["endpoint"] = word
        else:
            problems.append(("extra-positional", v))
        i += 1

    endpoint = info["endpoint"]
    if endpoint is None:
        problems.append(("no-endpoint", ""))
    elif endpoint.value == "graphql":
        problems.append(("graphql", ""))
    elif "://" in endpoint.value:
        problems.append(("url", endpoint.value))
    method = info["method"]
    if method is not None and method.upper() != "GET":
        problems.append(("write-method", method))
    if info["fields"] and method is None:
        problems.append(("implicit-post", ""))
    for flag, field, _ in info["fields"]:
        if flag in ("-F", "--field") and field.partition("=")[2].startswith("@"):
            problems.append(("file-field", field.partition("=")[2][1:]))
    for header in info["headers"]:
        header_name = header.partition(":")[0].strip()
        if header_name.lower() not in SAFE_HEADERS:
            problems.append(("header", header_name))
    return info


def note(code, detail):
    if code == "unknown-option":
        return f"知らないオプション{quote(detail)}がある"
    if code == "extra-positional":
        return f"位置引数が 2 つ以上ある（{quote(detail)}）"
    if code == "header":
        return f"許していないヘッダー{quote(detail)}を送る"
    return NOTES.get(code, code)


def unique(items):
    seen, out = set(), []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def sent_files(info):
    files = [path for path in info["inputs"] if path is not None]
    files += [detail for code, detail in info["problems"] if code == "file-field"]
    return [f"手元のファイルを送る: {quote_path(path)}" for path in files]


def explain_rest(info):
    endpoint, method = info["endpoint"], (info["method"] or "").upper()
    codes = {code for code, _ in info["problems"]}
    shown = {"write-method", "implicit-post", "hostname", "url", "input", "file-field"}
    if endpoint is not None and endpoint.dynamic:
        shown.add("variable")
    notes = unique(note(code, detail) for code, detail in info["problems"] if code not in shown)
    segments = []
    if "write-method" in codes:
        kind = f"書き込み: {clip(method, 20)}"
    elif "implicit-post" in codes:
        kind = "書き込み: POST。--method がなく -f/-F があるため"
    elif endpoint is not None and endpoint.dynamic:
        kind = "判定できない: エンドポイントに変数がある。送り先が決まらない"
    else:
        reasons = unique([note(code, detail) for code, detail in info["problems"] if code in ("hostname", "url")]
                         + (["手元のファイルを送る"] if codes & {"input", "file-field"} else []) + notes)
        kind = "読み取り: GET" + (f"。承認に回す理由: {'、'.join(reasons)}" if reasons else "")
        notes = []
    if not (endpoint is not None and endpoint.dynamic):
        if info["hostname"] is not None:
            segments.append(f"送り先: {quote(info['hostname'])}")
        elif "url" in codes:
            segments.append(f"送り先: URL{quote_path(endpoint.value)}")
        else:
            segments.append("送り先: github.com")
    if endpoint is not None and "url" not in codes:
        segments.append(f"エンドポイント: {quote_path(endpoint.value)}")
    if info["fields"]:
        keys = unique(clip(field.partition("=")[0], 30) for _, field, _ in info["fields"])
        segments.append(f"送るフィールド: {', '.join(keys)}")
    segments += sent_files(info)
    if method == "DELETE":
        segments.append("目安: 削除の操作（メソッドからの目安）")
    segments += notes
    return "gh api（" + kind + "）" + "".join("／" + segment for segment in segments)


GQL_TOKEN = re.compile(r'''
    (?P<ignored>[\s,]+|\#[^\n\r]*)
  | (?P<block>"""(?:\\"""|[^"]|"(?!""))*""")
  | (?P<string>"(?:\\.|[^"\\\n])*")
  | (?P<spread>\.\.\.)
  | (?P<punct>[!$&():=@\[\]{|}])
  | (?P<name>[_A-Za-z][_0-9A-Za-z]*)
  | (?P<number>-?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?)
''', re.X)


class GraphQLParser:
    """GraphQL の文を、操作ごとの一番上のフィールドまで読む。解析できなければ ValueError。"""

    def __init__(self, source):
        self.source, self.tokens, self.i = source, [], 0
        pos = 0
        while pos < len(source):
            m = GQL_TOKEN.match(source, pos)
            if m is None:
                raise ValueError(f"unexpected character at {pos}")
            if m.lastgroup != "ignored":
                self.tokens.append((m.lastgroup, m.group(), m.start(), m.end()))
            pos = m.end()

    def peek(self):
        return self.tokens[self.i][1] if self.i < len(self.tokens) else None

    def peek_kind(self):
        return self.tokens[self.i][0] if self.i < len(self.tokens) else None

    def take(self, expected=None):
        if self.i >= len(self.tokens):
            raise ValueError("unexpected end")
        token = self.tokens[self.i]
        if expected is not None and token[1] != expected:
            raise ValueError(f"expected {expected}")
        self.i += 1
        return token

    def name(self):
        token = self.take()
        if token[0] != "name":
            raise ValueError("expected a name")
        return token[1]

    def balanced(self):
        """( から対応する ) までを読み、元の文の範囲を返す。"""
        start, depth = self.take("(")[2], 1
        while depth:
            token = self.take()
            depth += {"(": 1, ")": -1}.get(token[1], 0) if token[0] == "punct" else 0
        return self.source[start:token[3]]

    def directives(self):
        while self.peek() == "@":
            self.take()
            self.name()
            if self.peek() == "(":
                self.balanced()

    def selection_set(self):
        self.take("{")
        items = []
        while self.peek() != "}":
            if self.peek() == "...":
                self.take()
                if self.peek_kind() == "name" and self.peek() != "on":
                    items.append(("spread", self.name()))
                    self.directives()
                else:
                    if self.peek() == "on":
                        self.take()
                        self.name()
                    self.directives()
                    items.append(("inline", self.selection_set()))
            else:
                field = self.name()
                if self.peek() == ":":
                    self.take()
                    field = self.name()
                args = self.balanced() if self.peek() == "(" else ""
                self.directives()
                if self.peek() == "{":
                    self.selection_set()
                items.append(("field", field, args))
        self.take("}")
        return items

    def document(self):
        operations, fragments = [], {}
        while self.peek() is not None:
            word = self.peek() if self.peek_kind() in ("name", "punct") else None
            if word == "{":
                operations.append(("query", None, self.selection_set()))
            elif word in ("query", "mutation", "subscription"):
                self.take()
                op_name = self.name() if self.peek_kind() == "name" else None
                if self.peek() == "(":
                    self.balanced()
                self.directives()
                operations.append((word, op_name, self.selection_set()))
            elif word == "fragment":
                self.take()
                fragment = self.name()
                self.take("on")
                self.name()
                self.directives()
                fragments[fragment] = self.selection_set()
            else:
                raise ValueError("unexpected definition")
        if not operations:
            raise ValueError("no operation")
        return operations, fragments


def expand(items, fragments, seen):
    fields = []
    for item in items:
        if item[0] == "field":
            fields.append((item[1], item[1] + clip(item[2])))
        elif item[0] == "spread":
            if item[1] in seen:
                continue
            if item[1] not in fragments:
                raise ValueError("unknown fragment")
            fields += expand(fragments[item[1]], fragments, seen | {item[1]})
        else:
            fields += expand(item[1], fragments, seen)
    return fields


def parse_graphql(query, operation_name=None):
    """操作ごとに (種類, [(フィールド名, 引数を含む文)], operationName で選ばれたか) を返す。"""
    operations, fragments = GraphQLParser(query).document()
    return [(kind, expand(items, fragments, set()), operation_name is not None and op_name == operation_name)
            for kind, op_name, items in operations]


def explain_graphql(info):
    host = quote(info["hostname"]) if info["hostname"] is not None else "github.com"
    queries, variables, operation_name = [], [], None
    for flag, field, dynamic in info["fields"]:
        key, _, val = field.partition("=")
        if key == "query":
            queries.append((flag, val, dynamic))
        elif key == "operationName":
            operation_name = val
        else:
            variables.append((flag, key, val))

    def unknown(why):
        return f"gh api graphql（中身を確かめられない: {why}）／書き込みの可能性がある"

    if info["inputs"] or any(dynamic for _, _, dynamic in queries):
        return unknown("クエリが変数か入力ファイルにある")
    files = [val[1:] for flag, val, _ in queries if flag in ("-F", "--field") and val.startswith("@")]
    if files:
        return unknown(f"クエリを{quote_path(files[0])}から読む")
    if not queries:
        return unknown("クエリがない")
    try:
        operations = [op for _, val, _ in queries for op in parse_graphql(val, operation_name)]
    except ValueError:
        return unknown("クエリを解析できない")
    if any(kind == "subscription" for kind, _, _ in operations):
        return unknown("subscription の操作がある")
    mutation = any(kind == "mutation" for kind, _, _ in operations)
    parts = ["、".join(text for _, text in fields) + ("（operationName で選択）" if selected else "")
             for _, fields, selected in operations]
    segments = [f"送り先: {host} の GraphQL API", "操作: " + "；".join(parts)]
    if variables:
        shown = []
        for flag, key, val in variables:
            if flag in ("-F", "--field") and val.startswith("@"):
                shown.append(f"{clip(key, 30)}=ファイル{quote_path(val[1:])}")
            else:
                shown.append(f"{clip(key, 30)}={quote(val)}")
        segments.append("変数: " + "、".join(shown))
    if mutation:
        names = [name for kind, fields, _ in operations if kind == "mutation" for name, _ in fields]
        prefixes = unique(prefix for name in names for prefix in RISKY_PREFIXES if name.startswith(prefix))
        if prefixes:
            segments.append(f"目安: {'・'.join(prefixes)} で始まる名前。元に戻しにくい操作の見込み（名前からの目安）")
        segments.append("ID が指すものは確かめていない")
    ignored = {"graphql", "implicit-post", "variable", "file-field", "input", "hostname"}
    segments += unique(note(code, detail) for code, detail in info["problems"] if code not in ignored)
    kind = "書き込み: mutation" if mutation else "読み取り: query"
    return "gh api graphql（" + kind + "）" + "".join("／" + segment for segment in segments)


def explain(info):
    endpoint = info["endpoint"]
    if endpoint is not None and endpoint.value == "graphql":
        return explain_graphql(info)
    return explain_rest(info)


def undecidable(why):
    return f"gh api（判定できない: {why}）。どこに対して何をするかは、コマンドを読んで確かめる"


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
    """コマンドを判定し、("auto", "") か ("ask", 承認画面の説明) を返す。"""
    text = command.replace("\\\n", "")
    hits = len(DETECT.findall(text.replace('"', "").replace("'", "")))
    try:
        commands = split_commands(text)
    except Unparsable as e:
        return ASK, undecidable(str(e))
    calls = find_calls(commands)
    if len(calls) < hits:
        return ASK, undecidable("コマンド置換や別のシェルの中にある")
    if sets_gh_env(commands):
        return ASK, undecidable("GH_・GITHUB_ の環境変数を設定している。送り先や認証が変わりうる")
    explanations, automatic = [], True
    for kind, args in calls:
        if kind != "call":
            explanations.append("gh api（判定できない: gh と api の間にオプションがある）")
            automatic = False
            continue
        info = parse_call(args)
        automatic = automatic and not info["problems"]
        explanations.append(explain(info))
    if automatic:
        return AUTO, ""
    if len(explanations) > 1:
        explanations = [f"[{n}] {text}" for n, text in enumerate(explanations, 1)]
    reason = " ".join(explanations)
    return ASK, reason if len(reason) <= REASON_LIMIT else reason[:REASON_LIMIT - 1] + "…"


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
