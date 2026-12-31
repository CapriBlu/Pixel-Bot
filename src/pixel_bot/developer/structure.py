"""Local, bounded source index for the Developer Loop. No source execution."""
from collections import Counter
from functools import lru_cache
from pathlib import Path
import re

LANGS = {".css":"css", ".js":"javascript", ".jsx":"javascript",
         ".ts":"typescript", ".tsx":"tsx"}


@lru_cache(maxsize=5)
def language(name):
    from tree_sitter import Language
    if name == "css":
        import tree_sitter_css as css
        return Language(css.language())
    if name == "javascript":
        import tree_sitter_javascript as js
        return Language(js.language())
    import tree_sitter_typescript as ts
    return Language(ts.language_tsx() if name == "tsx" else ts.language_typescript())


def parse(path, content):
    from tree_sitter import Parser
    if len(content)>256_000:
        raise ValueError("source too large")
    tree = Parser(language(LANGS[Path(path).suffix])).parse(content.encode("utf-8"))
    if tree.root_node.has_error:
        raise ValueError("invalid syntax")
    return tree.root_node


def walk(root):
    stack = [root]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(reversed(node.named_children))


def definitions(path, content):
    root = parse(path, content)
    result = []
    for node in walk(root):
        if node.type == "rule_set":
            name = node.named_children[0]
        elif node.type in {"function_declaration","class_declaration","method_definition",
                           "interface_declaration","type_alias_declaration","generator_function_declaration"}:
            name = node.child_by_field_name("name")
        elif node.type == "variable_declarator":
            value = node.child_by_field_name("value")
            if not value or value.type not in {"arrow_function","function_expression"}:
                continue
            name = node.child_by_field_name("name")
        else:
            continue
        if name:
            result.append((name.text.decode(), name.start_point.row+1))
    return result


def css_inventory(content):
    root = parse("source.css", content)
    counts = Counter(n.named_children[0].text.decode() for n in walk(root) if n.type=="rule_set")
    return {n.named_children[0].text.decode() for n in root.named_children
            if n.type=="rule_set" and counts[n.named_children[0].text.decode()]==1}


def tokens(text):
    return set(re.findall(r"[a-z0-9]{2,}",re.sub(r"([a-z])([A-Z])",r"\1 \2",text).lower()))


def rank(goal, index, fallback):
    wanted = tokens(goal)
    def score(path):
        return max((len(tokens(name)&wanted) for name,_ in index.get(path,())),default=0)
    return sorted(fallback,key=score,reverse=True)


def prioritize(root, files, goal, fallback):
    root = root.resolve()
    index = {}
    budget = 4_000_000
    for name in files:
        p = root/name
        if (p.suffix not in LANGS or not name.startswith("src/") or
            any(x.startswith(".") or x in {"vendor","node_modules"} for x in Path(name).parts)):
            continue
        try:
            if p.resolve().relative_to(root).as_posix()!=name or not p.is_file():
                continue
            size = p.stat().st_size
            if size>min(budget,256_000):
                continue
            budget-=size
            index[name]=definitions(name,p.read_text(encoding="utf-8"))
        except (ValueError,OSError):
            continue
    # Retain exact file names even when the file is deliberately not parsed.
    direct = {word.strip(",;:()").casefold() for word in goal.split()}
    ordered = rank(goal,index,fallback)
    return sorted(ordered, key=lambda p: not bool(
        {Path(p).name.casefold(),Path(p).stem.casefold()} & direct))
