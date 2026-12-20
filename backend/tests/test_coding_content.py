"""Executes every coding solution. Python solutions run against `tests`; Java solutions are compiled
and run (skipped automatically if `java` is not installed)."""
import os
import shutil
import subprocess
import tempfile
import unittest

from app.content.coding_data import COMPANY_FOCUS, PROBLEMS, TOPICS


def _run_python(p: dict) -> list[str]:
    ns: dict = {}
    exec(p["python"], ns)  # noqa: S102 - trusted, repo-controlled content
    fn = ns[p["entry"]]
    errors = []

    def build_list(vals):
        head = None
        for v in reversed(vals):
            head = ns["ListNode"](v, head)
        return head

    def list_vals(node):
        out = []
        while node:
            out.append(node.val)
            node = node.next
        return out

    def build_tree(vals):
        if not vals:
            return None
        nodes = [None if v is None else ns["TreeNode"](v) for v in vals]
        kids = iter(nodes[1:])
        for n in nodes:
            if n is not None:
                n.left = next(kids, None)
                n.right = next(kids, None)
        return nodes[0]

    for args, expected in p["tests"]:
        if p.get("adapter") == "linked_list":
            got = list_vals(fn(build_list(args[0])))
        elif p.get("adapter") == "tree":
            got = fn(build_tree(args[0]))
        else:
            got = fn(*args)
        if p.get("compare") == "sorted_nested":
            got, expected = sorted(map(sorted, got)), sorted(map(sorted, expected))
        if got != expected:
            errors.append(f"{p['id']}: args={args} expected={expected} got={got}")
    return errors


JAVA_MAIN = """
import java.util.*;
public class Main {{
    static int fails = 0;
    static String S(Object o) {{
        if (o instanceof int[] a) return Arrays.toString(a);
        if (o instanceof Object[] a) return Arrays.deepToString(a);
        return String.valueOf(o);
    }}
    static void eq(String actual, String expected) {{
        if (!actual.equals(expected)) {{ fails++; System.out.println("FAIL expected " + expected + " got " + actual); }}
    }}
    {helpers}
    public static void main(String[] args) {{
        {checks}
        System.out.println(fails == 0 ? "ALL_OK" : "FAILED");
    }}
}}
"""


class TestCodingContent(unittest.TestCase):
    def test_all_topics_covered(self):
        self.assertEqual(set(TOPICS), {p["topic"] for p in PROBLEMS})

    def test_required_fields(self):
        for p in PROBLEMS:
            for f in ("statement", "difficulty", "examples", "constraints", "hints", "python", "java",
                      "explanation", "time", "space", "similar", "input_format", "output_format"):
                self.assertTrue(p.get(f), f"{p['id']} missing {f}")

    def test_company_focus_topics_exist(self):
        for company, topics in COMPANY_FOCUS.items():
            for t in topics:
                self.assertIn(t, TOPICS, company)

    def test_python_solutions(self):
        for p in PROBLEMS:
            with self.subTest(problem=p["id"]):
                self.assertEqual(_run_python(p), [])

    @unittest.skipUnless(shutil.which("java"), "java not installed")
    def test_java_solutions(self):
        for p in PROBLEMS:
            with self.subTest(problem=p["id"]), tempfile.TemporaryDirectory() as d:
                imports = "import java.util.*;\n"
                body = p["java"].replace("import java.util.*;\n\n", "").replace("import java.util.*;\n", "")
                main = JAVA_MAIN.format(helpers=p.get("java_helpers", ""), checks=p["java_check"])
                # Main.java: Main class first (so `java Main.java` runs it), then solution classes
                with open(os.path.join(d, "Main.java"), "w", encoding="utf-8") as fh:
                    fh.write(imports + main + "\n" + body)
                r = subprocess.run(["java", "Main.java"], check=False, cwd=d, capture_output=True, text=True, timeout=60)
                self.assertIn("ALL_OK", r.stdout, f"{p['id']}\nstdout={r.stdout}\nstderr={r.stderr[:800]}")


if __name__ == "__main__":
    unittest.main()
