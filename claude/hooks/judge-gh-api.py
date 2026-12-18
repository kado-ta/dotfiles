"""gh api の呼び出しが、読み取り（GET）だと確かに言えるかを判定する。

ask-gh-pr-write.sh が、gh api を含むコマンドのときだけ /usr/bin/python3 -I -B で呼ぶ。標準入力はフックの JSON。
終了コードは 0: 自動（AUTO_MARK の 1 行を出す）、3: 承認に回す（承認画面の説明を 1 行出す）、2: 入力を読めない。
自動でも 1 行を出すのは、何も出さずに 0 で終わる場合（ファイルが空のときなど）を、フックが自動と取り違えないため。
TIME_LIMIT 秒を超えると SIGALRM で終わり、フックは「判定できなかった」として承認に回す。
自動にするのは、自動の条件をすべて満たすと分かったときだけ。判定できないものは承認に回す。
"""
import json
import re
import signal
import sys

AUTO, ASK = "auto", "ask"
AUTO_MARK = "judge-gh-api: auto"
# フックの timeout（settings.json で 30 秒。check-repo.py の GH_WRITE_MIN_TIMEOUT が下限の 20 秒）より短くする。
TIME_LIMIT = 10
MAX_COMMAND = 500_000
OPS = set(";&|()<>")
BLANKS = " \t"
# 区切りとリダイレクトとして読む演算子。括弧、< を含むもの（入力のリダイレクトと zsh の <a-b> のグロブ）と、
# ほかの並び（;> や ;; など）は承認に回す。
SEPARATORS = {";", "&", "&&", "|", "||", "|&"}
REDIRECTS = {">", ">>", ">&", "&>", "&>>", ">|"}
# 自動にしてよいのは、コマンド全体がこの単純な形に完全に一致するときだけ（plan.md の D13）。zsh の構文の細部
# （グロブ・展開・代入・行継続など）を解析で止めきるのは難しいので、許す形を構文で決める。解析はこの後に重ねて当てる。
# 語は、英数字と ./_=:,@+- だけの語、- で始まるオプション、単一引用符、$・`・\・! のない二重引用符のどれか。
GATE_BARE = r"[A-Za-z0-9_./][A-Za-z0-9_./=:,@+-]*"
GATE_FLAG = r"--?[A-Za-z0-9][A-Za-z0-9-]*(?:=[A-Za-z0-9_./=:,@+-]*)?"
GATE_SQ = r"'[^'\x00-\x1f\x7f]*'"
GATE_DQ = r'"[^"$`\\!\x00-\x1f\x7f]*"'
GATE_WORD = rf"(?:{GATE_FLAG}|{GATE_BARE}|{GATE_SQ}|{GATE_DQ})"
GATE_GH = r"(?:gh|/opt/homebrew/bin/gh|/usr/local/bin/gh|/usr/bin/gh)"
GATE_FILTER = r"(?:jq|head|tail|wc|sort|uniq|grep|cut|tr|cat)"
GATE = re.compile(rf"(?:cd {GATE_WORD} && )?{GATE_GH} api(?: {GATE_WORD})+(?: 2>(?:&1|/dev/null))?"
                  rf"(?: \| {GATE_FILTER}(?: {GATE_WORD})*)* *")
# 大文字 1〜2 文字の語は、zsh のグローバルエイリアス（zsh/alias.zsh の G・L など）に展開されうる。
SHORT_CAPS = re.compile(r"(?<![^ ])[A-Z]{1,2}(?![^ ])")
# タブと改行以外の制御文字。zsh と bash はこれらで語を区切らないので、分け方がずれる。
CONTROL = re.compile("[\x00-\x08\x0b-\x1f\x7f]")
# フックの grep と同じ意味の正規表現。引用符とバックスラッシュを除いた文（改行はつながない）に当てて、gh api の数を数える。
# 境目は先読みと後読みで見て、続けて書いた呼び出しも数え落とさない。
DETECT = re.compile(r"(?<![0-9A-Za-z_.-])gh(?:\s+-\S+(?:\s+[^-\s]\S*)?)*\s+api(?![0-9A-Za-z-])")
ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*\+?=")
GH_ENV = re.compile(r"^(?:GH|GITHUB)_[A-Za-z0-9_]*(?:\+?=|$)")
# ${NAME:=value} のような、展開のときに変数へ代入する形。次の ${ の手前で止めて、閉じない ${ が多い文でも
# 線形の時間で終わらせる（後ろの ${ から当てても同じ = に届くので、一致するかどうかは変わらない）。
ASSIGNING_EXPANSION = re.compile(r"\$\{(?:[^}$]|\$(?!\{))*=")
# gh が今のディレクトリのリポジトリの値で埋めるプレースホルダー（gh 2.106.0 の placeholderRE と同じ。\b は ASCII）。
PLACEHOLDER = re.compile(r":(?:owner|repo|branch)\b|\{[a-z]+\}", re.ASCII)
PLACEHOLDER_SEGMENTS = {"{owner}", "{repo}", ":owner", ":repo"}
# シェルの状態（環境変数・エイリアス・関数・オプション）を変えうるコマンド。gh api と同じコマンドの行にあれば承認に回す。
SHELL_STATE = {"export", "declare", "typeset", "local", "readonly", "integer", "float", "set", "setopt", "unsetopt",
               "read", "vared", "builtin", "alias", "unalias", "unset", "eval", "source", ".", "hash", "function",
               "emulate", "enable", "disable", "autoload", "zmodload", "trap", "exec", "command", "noglob"}
# 自動にしてよい gh の実行ファイル。ほかの場所（./gh、$TMPDIR/gh など）は、何が動くか分からないので承認に回す。
TRUSTED_GH = {"gh", "/opt/homebrew/bin/gh", "/usr/local/bin/gh", "/usr/bin/gh"}
# 引用符の外の波括弧の展開（{a,b}・{1..3}）。引用符の中の文字は x に置き換えてから当てる。
# 前半が最初の , や .. を飲み込まない形にして、閉じない { の長い語でも線形の時間で終わらせる。
BRACE = re.compile(r"\{(?:[^{},.]|\.(?!\.))*(?:,|\.\.)[^{}]*\}")
# 語の先頭にあると、- で始まるファイル名にも展開されうる文字（グロブ、zsh の ^・~・=）。
GLOB_START = set("*?[^~=!")
# gojq の env と $ENV は環境変数を読み、読み取り用のトークン（GH_TOKEN）を出力できる。
JQ_ENV = re.compile(r"\benv\b|\$ENV")

NO_VALUE = {"--paginate", "--slurp", "-i", "--include", "--silent"}
WITH_VALUE = {"-q", "--jq", "-t", "--template", "-p", "--preview", "--cache"}
METHOD = {"-X", "--method"}
FIELDS = {"-f", "--raw-field", "-F", "--field"}
HEADERS = {"-H", "--header"}
SAFE_HEADERS = {"accept", "x-github-api-version"}

# 承認画面の説明に、ターミナルの表示を崩したり文の向きを変えたりする文字を残さない。
# 見えない文字は、ソースに実物を置かないよう chr() で組み立てる（幅のない空白、行と段落の区切り、文の向きの制御、BOM など）。
INVISIBLE = ((0x061C, 0x061C), (0x180E, 0x180E), (0x200B, 0x200F), (0x2028, 0x202E), (0x2060, 0x2064),
             (0x2066, 0x206F), (0xFEFF, 0xFEFF))
UNSAFE_CHARS = re.compile("[\x00-\x1f\x7f-\x9f" + "".join(chr(a) + "-" + chr(b) for a, b in INVISIBLE) + "]")
# 説明の区切り（／）と引用の括弧（「」）は、コマンドの中の値に現れたら別の文字にして、偽の段や引用の終わりを作らせない。
LOOKALIKES = str.maketrans({"／": "/", "「": chr(0xFF62), "」": chr(0xFF63)})
VALUE_LIMIT, REASON_LIMIT = 60, 600
MAX_FIELDS, MAX_VISITS = 50, 1000
RISKY_PREFIXES = ("delete", "remove", "merge", "close", "archive", "transfer", "revoke", "dismiss", "disable",
                  "cancel", "abort")
NOTES = {
    "hostname": "--hostname で送り先を指定している",
    "url": "送り先が URL で指定されている",
    "input": "手元のファイルを送る",
    "variable": "値に変数がある（送る中身が決まらない）",
    "expansion": "シェルの展開（波括弧・グロブ）がある",
    "missing-value": "オプションの値がない",
    "--verbose": "--verbose はリクエストのヘッダーを出す",
    "--allow-escape-sequences": "--allow-escape-sequences はターミナルの制御文字を出す",
    "no-endpoint": "エンドポイントがない",
    "graphql-path": "GraphQL のエンドポイントに送る形で、中身を確かめられない",
    "unusual-path": "エンドポイントに #・%・. や .. の区切りがある（送り先のパスが変わりうる）",
    "jq-env": "--jq が環境変数を読む（トークンが出うる）",
    "placeholder": "プレースホルダー（{owner} など）を埋めた後の送り先を確かめられない",
}
# gh は --input - と -F x=@- で標準入力を読む。送る中身は、パイプの前のコマンドの出力になる。
STDIN_NOTE = "標準入力から送る（パイプの前のコマンドの出力）"
HEAD_NOTE = "GET 以外のメソッドは承認に回す"
# これがあると、メソッドや送り先が説明のとおりだと言えない。説明の種類を「判定できない」にする。
UNCERTAIN = {"unknown-option", "extra-positional", "expansion", "missing-value", "no-endpoint", "variable", "header",
             "graphql-path", "unusual-path", "placeholder"}
# --hostname がないとき、gh は認証の設定や GH_HOST の既定のホストに送る。判定の処理からは確かめられない。
DEFAULT_HOST = "gh の既定のホスト（通常は github.com）"
# 説明の重さ。承認画面では重い順に並べ、件数もこの値で数える（説明の文はコマンドの値を含むので読まない）。
WRITE, UNKNOWN, READ = 0, 1, 2
COUNT_MESSAGE = "gh api が引数の文字列や、別のシェル・コマンド置換の中にあり、呼び出しを確かめられない"
GATE_MESSAGE = "（コマンドの形が、自動にする単純な形（cd … && gh api … と jq などへのパイプ）に当たらないので承認に回す） "


class Unparsable(Exception):
    """コマンドを分けられない（引用符が閉じていない、ヒアドキュメント、括弧、コマンド置換など）。"""


class Word:
    __slots__ = ("value", "dynamic", "brace", "glob_start", "start", "end")

    def __init__(self, value, dynamic, brace, glob_start, start, end):
        self.value, self.dynamic, self.brace, self.glob_start = value, dynamic, brace, glob_start
        self.start, self.end = start, end


def sanitize(text):
    return UNSAFE_CHARS.sub(" ", text).translate(LOOKALIKES)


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
                if text.startswith("\\\n", i):
                    i += 2  # 二重引用符の中の行継続
                    continue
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
            if text.startswith("\\\n", i):
                i += 2  # 引用符の外の行継続
                continue
            if i + 1 < n:
                value.append(text[i + 1])
                skeleton.append("x")
            i += 2
        elif c == "`":
            raise Unparsable("コマンド置換や別のシェルの中にある")
        else:
            if c == "$":
                if text.startswith("$'", i):
                    raise Unparsable("$'…' の引用符がある")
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
        elif text.startswith("\\\n", i):
            i += 2  # 語のあいだの行継続
        elif c == "\n":
            tokens.append(("op", "\n", i))
            i += 1
        elif c in OPS:
            j = i
            while j < n and text[j] in OPS:
                j += 1
            op = text[i:j]
            if "<<" in op:
                raise Unparsable("ヒアドキュメントがある")
            if "<" in op:
                raise Unparsable("入力のリダイレクトか、zsh の数の範囲のグロブ（<…>）がある")
            if "(" in op or ")" in op:
                raise Unparsable("引用符の外に括弧がある（サブシェル、コマンド置換、zsh のグロブなど）")
            if op not in SEPARATORS and op not in REDIRECTS:
                raise Unparsable(f"演算子の並び{quote(op)}を確かめられない")
            tokens.append(("op", op, i))
            i = j
        elif c == "#":
            # 語の先頭の # から行末まではコメント。コメントは行末の \ で続かない。
            while i < n and text[i] != "\n":
                i += 1
        else:
            word, i = read_word(text, i)
            tokens.append(("word", word, word.start))
    return tokens


def split_commands(text):
    """語を、区切り（; & | 改行など）ごとのコマンドに分ける。リダイレクトとその先は除く。"""
    commands, skip_target = [[]], False
    for kind, item, pos in tokenize(text):
        if kind == "word":
            if skip_target:
                skip_target = False
            else:
                commands[-1].append(item)
            continue
        if item in REDIRECTS:
            # 2>&1 の 2 のように、演算子にくっついた引用符のない 1 桁の数字はファイル記述子なので、引数に数えない。
            # "1"・\1・10・ほかの文字の数字は、zsh では普通の引数になる。どちらか確かめられないので承認に回す。
            last = commands[-1][-1] if commands[-1] else None
            if last is not None and last.end == pos:
                if re.fullmatch("[0-9]", text[last.start:last.end]):
                    commands[-1].pop()
                elif last.value.isdigit():
                    raise Unparsable("リダイレクトの前の数字の語が、ファイル記述子か引数か確かめられない")
            skip_target = True
            continue
        skip_target = False
        commands.append([])
    return [command for command in commands if command]


def parse_call(args):
    """gh api の後ろの語を読み、判定と説明に使う内容を返す。

    problems が空であることは、自動にする条件の 1 つ。コマンド全体が単純な形（GATE）に一致することも要る（judge）。
    """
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
            val = value()[0]
            if name in ("-q", "--jq") and val is not None and JQ_ENV.search(val):
                problems.append(("jq-env", ""))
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
    else:
        # gh が graphql として扱うのは完全に一致するときだけ。/graphql や graphql?… は、GraphQL のエンドポイントへの GET になる。
        # #（送らない）・%（エンコード）・. や ..（サーバーが解決しうる）を含む形は、行き先のパスを確かめられない。
        value = endpoint.value
        path = value.split("#", 1)[0].split("?", 1)[0]
        if "#" in value or "%" in value or any(segment in (".", "..") for segment in path.split("/")):
            problems.append(("unusual-path", value))
        elif path.strip("/").lower() == "graphql":
            problems.append(("graphql-path", value))
        if "://" in value:
            problems.append(("url", value))
        # gh は {owner} などを埋めた後の文字列で送り先を決める（graphql と一致すれば GraphQL、:// を含めば URL）。
        # 最初の区切りが固定の文字なら、埋めてもどちらにもならない。2 番目以降の区切りに単独で置いた
        # {owner}・{repo}（:owner・:repo）だけを許し、ほかの場所や {branch} などは承認に回す（plan.md の D14）。
        allowed = sum(segment in PLACEHOLDER_SEGMENTS for segment in path.lstrip("/").split("/")[1:])
        if sum(1 for _ in PLACEHOLDER.finditer(value)) != allowed:
            problems.append(("placeholder", value))
    method = info["method"]
    if method is not None and method.upper() != "GET":
        problems.append(("write-method", method))
    # gh は --method がなく、-f/-F か --input があると POST にする。
    if method is None and info["fields"]:
        problems.append(("implicit-post", "-f/-F"))
    elif method is None and info["inputs"]:
        problems.append(("implicit-post", "--input"))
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
    return NOTES.get(code, "確かめられない指定がある")


def unique(items):
    return list(dict.fromkeys(items))


def files_sent(info):
    files = [path for path in info["inputs"] if path is not None]
    return files + [detail for code, detail in info["problems"] if code == "file-field"]


def sent_files(info):
    return unique(STDIN_NOTE if path == "-" else f"{NOTES['input']}: {quote_path(path)}" for path in files_sent(info))


def explain_rest(info):
    """(重さ, 承認画面の説明) を返す。"""
    endpoint, method = info["endpoint"], (info["method"] or "").upper()
    problems = info["problems"]
    codes = {code for code, _ in problems}
    dynamic_endpoint = endpoint is not None and endpoint.dynamic
    is_url = "url" in codes
    shown = {"write-method", "implicit-post", "hostname", "url", "input", "file-field"}
    if dynamic_endpoint:
        shown.add("variable")
    notes = unique(note(code, detail) for code, detail in problems if code not in shown)
    uncertain = unique(note(code, detail) for code, detail in problems if code in UNCERTAIN and code not in shown)
    if "write-method" in codes and method != "HEAD":
        weight, kind = WRITE, f"書き込み: {clip(method, 20)}"
    elif "implicit-post" in codes and "unknown-option" not in codes:
        # 知らないオプション（-iX GET など）はメソッドを変えうるので、そのときは POST と言い切らない。
        source = next(detail for code, detail in problems if code == "implicit-post")
        weight, kind = WRITE, f"書き込み: POST。--method がなく {source} があるため"
    elif dynamic_endpoint:
        weight, kind = UNKNOWN, "判定できない: エンドポイントに変数がある。送り先が決まらない"
    elif uncertain:
        weight, kind = UNKNOWN, "判定できない: " + "、".join(uncertain)
        notes = [text for text in notes if text not in uncertain]
    else:
        # HEAD はレスポンスのヘッダーだけを取る読み取り。GET ではないので承認には回す。
        files = files_sent(info)
        sending = [STDIN_NOTE if all(path == "-" for path in files) else NOTES["input"]] if files else []
        reasons = unique(([HEAD_NOTE] if method == "HEAD" else [])
                         + [note(code, detail) for code, detail in problems if code in ("hostname", "url")]
                         + sending + notes)
        verb = "HEAD" if method == "HEAD" else "GET"
        weight, kind = READ, f"読み取り: {verb}" + (f"。承認に回す理由: {'、'.join(reasons)}" if reasons else "")
        notes = []
    segments = []
    # gh は URL のエンドポイントを --hostname より優先して送る。
    if is_url:
        segments.append(f"送り先: URL{quote_path(endpoint.value)}")
    elif info["hostname"] is not None:
        segments.append(f"送り先: {quote(info['hostname'])}")
    elif not dynamic_endpoint:
        segments.append(f"送り先: {DEFAULT_HOST}")
    if endpoint is not None and not is_url:
        segments.append(f"エンドポイント: {quote_path(endpoint.value)}")
    if info["fields"]:
        keys = unique(clip(field.partition("=")[0], 30) for _, field, _ in info["fields"])
        segments.append(f"送るフィールド: {', '.join(keys)}")
    segments += sent_files(info)
    if method == "DELETE":
        segments.append("目安: 削除の操作（メソッドからの目安）")
    segments += notes
    return weight, "gh api（" + kind + "）" + "".join("／" + segment for segment in segments)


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


def expand(items, fragments):
    """一番上のフィールドを、フラグメントを展開して並べる。数が上限を超えたら ValueError（解析できない扱い）。"""
    fields, visits = [], [0]

    def walk(items, seen):
        for item in items:
            visits[0] += 1
            if visits[0] > MAX_VISITS or len(fields) > MAX_FIELDS:
                raise ValueError("too many selections")
            if item[0] == "field":
                fields.append((item[1], item[1] + clip(item[2])))
            elif item[0] == "spread":
                if item[1] in seen:
                    continue
                if item[1] not in fragments:
                    raise ValueError("unknown fragment")
                walk(fragments[item[1]], seen | {item[1]})
            else:
                walk(item[1], seen)

    walk(items, frozenset())
    return fields


def parse_graphql(query, operation_name=None):
    """操作ごとに (種類, [(フィールド名, 引数を含む文)], operationName で選ばれたか) を返す。"""
    operations, fragments = GraphQLParser(query).document()
    return [(kind, expand(items, fragments), operation_name is not None and op_name == operation_name)
            for kind, op_name, items in operations]


def explain_graphql(info):
    """(重さ, 承認画面の説明) を返す。"""
    host = quote(info["hostname"]) if info["hostname"] is not None else DEFAULT_HOST
    destination = f"送り先: {host}の GraphQL API"
    queries, variables, operation_name, operation_unsure = [], [], None, False
    # -F の値は、@ で始まればファイルの中身になり、ほかはプレースホルダーが埋まる（gh 2.106.0 の fields.go）。
    # そうして gh が書き換える値は、ここで読んだ文字列とは別のものになる。
    for flag, field, dynamic in info["fields"]:
        key, _, val = field.partition("=")
        changed = flag in ("-F", "--field") and (val.startswith("@") or PLACEHOLDER.search(val) is not None)
        if key == "query":
            queries.append((flag, val, dynamic, changed))
        elif key == "operationName":
            operation_name, operation_unsure = val, dynamic or changed
        else:
            variables.append((flag, key, val))

    def unknown(why):
        # 中身を確かめられなくても、分かっている送り先と送るファイルは出す（ファイルの中身は読まない）。
        segments = [destination] + sent_files(info)
        return UNKNOWN, (f"gh api graphql（中身を確かめられない: {why}）／書き込みの可能性がある"
                         + "".join("／" + segment for segment in segments))

    if info["inputs"]:
        return unknown("クエリを --input から読む")
    if any(dynamic for _, _, dynamic, _ in queries):
        return unknown("クエリが変数にある")
    files = [val for flag, val, _, _ in queries if flag in ("-F", "--field") and val.startswith("@")]
    if files:
        return unknown("クエリを標準入力から読む" if files[0] == "@-" else "クエリをファイルから読む")
    if any(changed for _, _, _, changed in queries):
        return unknown("クエリにプレースホルダーがあり、gh が埋めた後の中身を確かめられない")
    if operation_unsure:
        return unknown("実行する操作の名前（operationName）を、ファイル・変数・プレースホルダーから決める")
    if not queries:
        return unknown("クエリがない")
    try:
        operations = [op for _, val, _, _ in queries for op in parse_graphql(val, operation_name)]
    except (ValueError, RecursionError):
        # RecursionError は、入れ子が深すぎるクエリ。
        return unknown("クエリを解析できない")
    if any(kind == "subscription" for kind, _, _ in operations):
        return unknown("subscription の操作がある")
    # GitHub は operationName で選んだ操作だけを実行する。1 つに決まれば、区分はその操作で決め、先頭に出す
    # （長くて切れても、実行する操作の説明が残るように）。
    chosen = [operation for operation in operations if operation[2]]
    if len(chosen) == 1:
        operations = chosen + [operation for operation in operations if not operation[2]]
    mutation = (chosen[0][0] == "mutation") if len(chosen) == 1 else any(kind == "mutation" for kind, _, _ in operations)
    parts = ["、".join(text for _, text in fields) + ("（operationName で選択）" if selected else "")
             for _, fields, selected in operations]
    segments = [destination, "操作: " + "；".join(parts)]
    if variables:
        shown = []
        for flag, key, val in variables:
            if flag in ("-F", "--field") and val == "@-":
                shown.append(f"{clip(key, 30)}=標準入力")
            elif flag in ("-F", "--field") and val.startswith("@"):
                shown.append(f"{clip(key, 30)}=ファイル{quote_path(val[1:])}")
            else:
                shown.append(f"{clip(key, 30)}={quote(val)}")
        segments.append("変数: " + "、".join(shown))
    if mutation:
        names = [name for kind, fields, _ in (chosen if len(chosen) == 1 else operations) if kind == "mutation"
                 for name, _ in fields]
        prefixes = unique(prefix for name in names for prefix in RISKY_PREFIXES if name.startswith(prefix))
        if prefixes:
            segments.append(f"目安: {'・'.join(prefixes)} で始まる名前。元に戻しにくい操作の見込み（名前からの目安）")
        segments.append("ID が指すものは確かめていない")
    ignored = {"graphql", "implicit-post", "write-method", "variable", "file-field", "input", "hostname"}
    segments += unique(note(code, detail) for code, detail in info["problems"] if code not in ignored)
    weight, kind = (WRITE, "書き込み: mutation") if mutation else (READ, "読み取り: query")
    return weight, "gh api graphql（" + kind + "）" + "".join("／" + segment for segment in segments)


def explain(info):
    endpoint = info["endpoint"]
    if endpoint is not None and endpoint.value == "graphql":
        return explain_graphql(info)
    return explain_rest(info)


def undecidable(why):
    return f"gh api（判定できない: {why}）。どこに対して何をするかは、コマンドを読んで確かめる"


def find_calls(commands):
    """各コマンドのうち gh api の呼び出しを (種類, 後ろの語, gh の語) で返す。

    種類は call（自動にできうる）、options-before-api、assignment-before-gh、untrusted-gh。
    """
    calls = []
    for command in commands:
        j = 0
        while j < len(command) and ASSIGN.match(command[j].value):
            j += 1
        if j + 1 >= len(command):
            continue
        gh = command[j]
        if not (gh.value == "gh" or gh.value.endswith("/gh")):
            continue
        rest = command[j + 1:]
        is_api = rest[0].value == "api"
        if not is_api and not (rest[0].value.startswith("-") and any(word.value == "api" for word in rest)):
            continue
        if j > 0:
            kind = "assignment-before-gh"
        elif gh.dynamic or gh.value not in TRUSTED_GH:
            kind = "untrusted-gh"
        elif not is_api:
            kind = "options-before-api"
        else:
            kind = "call"
        calls.append((kind, rest[1:] if is_api else rest, gh))
    return calls


def kind_note(kind, gh):
    if kind == "assignment-before-gh":
        return "gh の前に環境変数の代入がある（送り先や動く実行ファイルが変わりうる）"
    if kind == "untrusted-gh":
        return f"gh の実行ファイルの場所{quote_path(gh.value)}を確かめられない"
    return "gh と api の間にオプションがある"


def shell_state_change(commands, text):
    """シェルの状態（環境変数・エイリアス・関数・オプション）を変えうる形があれば、その説明を返す。"""
    if ASSIGNING_EXPANSION.search(text):
        return "展開のときに変数へ代入する形（${NAME:=…} など）がある"
    for command in commands:
        if any(GH_ENV.match(word.value) and "=" in word.value for word in command):
            return "GH_・GITHUB_ の環境変数を設定している。送り先や認証が変わりうる"
        first = command[0].value
        if first in SHELL_STATE:
            if any(GH_ENV.match(word.value) for word in command[1:]):
                return "GH_・GITHUB_ の環境変数を設定している。送り先や認証が変わりうる"
            return f"シェルの状態を変えるコマンド{quote(first)}がある"
        if first == "printf" and any(word.value.startswith("-v") for word in command[1:]):
            return "printf -v で変数に代入している"
        if all(ASSIGN.match(word.value) for word in command):
            return "環境変数を代入するコマンドがある"
    return None


def judge(command):
    """コマンドを判定し、("auto", "") か ("ask", 承認画面の説明) を返す。"""
    if len(command) > MAX_COMMAND:
        return ASK, undecidable("コマンドが長すぎて確かめられない")
    if CONTROL.search(command):
        return ASK, undecidable("タブと改行以外の制御文字がある")
    hits = len(DETECT.findall(command.replace('"', "").replace("'", "").replace("\\", "")))
    try:
        commands = split_commands(command)
    except Unparsable as e:
        return ASK, undecidable(str(e))
    calls = find_calls(commands)
    # フックは gh api を見つけたときだけ判定の処理を呼ぶので、呼び出しが 0 件なら、分けた結果に見えないところにある。
    if not calls or len(calls) != hits:
        return ASK, undecidable(COUNT_MESSAGE)
    state = shell_state_change(commands, command)
    if state:
        return ASK, undecidable(state)
    results = []  # (自動にできる, 重さ, 番号, 説明)
    for n, (kind, args, gh) in enumerate(calls, 1):
        if kind != "call":
            results.append((False, UNKNOWN, n, f"gh api（判定できない: {kind_note(kind, gh)}）"))
            continue
        info = parse_call(args)
        weight, text = explain(info)
        results.append((not info["problems"], weight, n, text))
    prefix = ""
    if all(result[0] for result in results):
        if is_simple_form(command):
            return AUTO, ""
        prefix = GATE_MESSAGE
    # 重い順（書き込み、判定できない、読み取り）に並べ、長くて切れても書き込みの説明が残るようにする。
    ordered = sorted(results, key=lambda result: (result[0], result[1]))
    if len(ordered) > 1:
        weights = [result[1] for result in results]
        summary = (f"呼び出し {len(results)} 件（書き込み {weights.count(WRITE)}・判定できない {weights.count(UNKNOWN)}"
                   f"・読み取り {weights.count(READ)}）: ")
        body = " ".join(f"[{n}] {text}" for _, _, n, text in ordered)
    else:
        summary, body = "", ordered[0][3]
    reason = prefix + summary + body
    return ASK, reason if len(reason) <= REASON_LIMIT else reason[:REASON_LIMIT - 1] + "…"


def is_simple_form(command):
    return GATE.fullmatch(command) is not None and not SHORT_CAPS.search(command)


def main():
    signal.alarm(TIME_LIMIT)
    try:
        data = json.load(sys.stdin)
        command = data["tool_input"]["command"]
    except (ValueError, KeyError, TypeError):
        return 2
    if not isinstance(command, str):
        return 2
    decision, reason = judge(command)
    if decision == AUTO:
        print(AUTO_MARK)
        return 0
    print(reason)
    return 3


if __name__ == "__main__":
    sys.exit(main())
