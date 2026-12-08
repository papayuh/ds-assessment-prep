"""Regenerate notebooks 01-05 from the question registry.

    python -m prep.build_notebooks

Expected-output tables are computed from the reference solutions, so they
always match what check() compares against. Notebooks are written with no
outputs.
"""

import inspect
import textwrap
from pathlib import Path

import nbformat as nbf

from . import REGISTRY, reference
from .core import SCHEMA, _key, _norm_value, _rows
from .intros import INTROS

ROOT = Path(__file__).resolve().parent.parent


def md_table(df, n=5):
    head = df.head(n)
    cols = list(head.columns)

    def fmt(v):
        v = _norm_value(v)
        return "NULL" if v is None else str(v).replace("|", "\\|")

    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for row in head.itertuples(index=False, name=None):
        lines.append("| " + " | ".join(fmt(v) for v in row) + " |")
    more = f"{len(df)} row{'s' if len(df) != 1 else ''} in total"
    return "\n".join(lines) + f"\n\n*{more}{', first ' + str(n) + ' shown' if len(df) > n else ''}.*"


def schema_md(tables):
    out = ["| table | columns |", "|---|---|"]
    for t in tables:
        out.append(f"| `{t}` | " + ", ".join(f"{c} ({ty.split('(')[0].lower()})" for c, ty in SCHEMA[t].items()) + " |")
    return "\n".join(out)


def mc_cells(q):
    num = q["id"][2:].lstrip("0")
    opts = "\n".join(f"- **{k}.** {v}" for k, v in q["options"].items())
    head = f"### Q{num}: {q['title']}\n\n{q['prompt']}\n\n{opts}"
    stub = f'{q["id"]} = ""  # one letter\ncheck("{q["id"]}", {q["id"]})'
    details = (f"<details>\n<summary>Answer and why</summary>\n\n**{q['solution']}.** {q['explanation']}\n\n</details>")
    return [nbf.v4.new_markdown_cell(head), nbf.v4.new_code_cell(stub), nbf.v4.new_markdown_cell(details)]


def question_cells(q):
    if q["kind"] == "mc":
        return mc_cells(q)
    ref = reference(q["id"])
    if not q.get("ordered"):  # stable display order for unordered results
        order = sorted(range(len(ref)), key=lambda i: _key(_rows(ref.iloc[[i]])[0]))
        ref = ref.iloc[order].reset_index(drop=True)
    if q.get("columns"):
        assert list(ref.columns) == q["columns"], (q["id"], list(ref.columns), q["columns"])
    order_note = "Row order matters: sort exactly as asked." if q.get("ordered") else "Row order does not matter."
    head = (f"### {q['id'].upper()} ({q['level']}, ~{q['minutes']} min): {q['title']}\n\n"
            f"{q['prompt'].strip()}\n\n"
            f"**Output columns:** " + ", ".join(f"`{c}`" for c in ref.columns) + f". {order_note}\n\n"
            f"**Expected output (first rows):**\n\n{md_table(ref)}")
    if q["kind"] == "sql":
        stub = f'{q["id"]} = """\n-- your query here\n"""\n\ncheck("{q["id"]}", {q["id"]})\n# sql({q["id"]}).head()  # preview your result'
        sol = f"```sql\n{textwrap.dedent(q['solution']).strip()}\n```"
    else:
        params = ", ".join(inspect.signature(q["solution"]).parameters)
        stub = (f"def {q['id']}({params}):\n    # return a DataFrame\n    ...\n\n\ncheck(\"{q['id']}\", {q['id']})")
        src = textwrap.dedent(inspect.getsource(q["solution"]))
        sol = f"```python\n{src.strip()}\n```"
    details = (f"<details>\n<summary>Solution and the trap</summary>\n\n{sol}\n\n"
               f"**The trap:** {q['trap'].strip()}\n\n</details>")
    return [nbf.v4.new_markdown_cell(head), nbf.v4.new_code_cell(stub), nbf.v4.new_markdown_cell(details)]


def write_solutions_md(nb_name, qs):
    out = [f"# Solutions: {nb_name}", "",
           "Worked solutions for the timed SQL mock. Read after your timed attempt.", ""]
    for q in qs:
        out += [f"## {q['id'].upper()} ({q['level']}): {q['title']}", "",
                f"```sql\n{textwrap.dedent(q['solution']).strip()}\n```", "",
                f"**The trap:** {q['trap'].strip()}", ""]
    (ROOT / "solutions" / f"{nb_name.replace('_timed', '')}_solutions.md").write_text("\n".join(out))


def build(nb_name):
    intro = INTROS[nb_name]
    qs = sorted((q for q in REGISTRY.values() if q.get("nb") == nb_name), key=lambda q: q["id"])
    nb = nbf.v4.new_notebook()
    nb.metadata = {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                   "language_info": {"name": "python"}}
    cells = [nbf.v4.new_markdown_cell(intro["header"].strip() + ("\n\n" + schema_md(intro["tables"]) if intro.get("tables") else "")),
             nbf.v4.new_code_cell(intro["setup"].strip())]
    for q in qs:
        qc = question_cells(q)
        cells += qc if intro.get("inline_solutions", True) else qc[:2]
    if not intro.get("inline_solutions", True):
        write_solutions_md(nb_name, qs)
    if intro.get("footer"):
        cells.append(nbf.v4.new_markdown_cell(intro["footer"].strip()))
    nb.cells = cells
    for i, c in enumerate(nb.cells):
        c["id"] = f"{nb_name[:2]}-{i:03d}"
    path = ROOT / f"{nb_name}.ipynb"
    nbf.write(nb, path)
    print(f"wrote {path.name}: {len(qs)} questions")


if __name__ == "__main__":
    for name in INTROS:
        build(name)
