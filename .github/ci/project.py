import json
import sys

ARTIFACT = "noraflow.tar.gz"
MAIN_CHECKS = frozenset({"syntax-and-privacy", "policy", "behavior", "package"})


def verify(job, root, out, here):
    paths = job.report["paths"]
    full = job.report["stage"] == "main"
    selected = {"syntax-and-privacy": [sys.executable, "-B", here / "validate.py"]}
    reasons = {}
    suites = {"intake", "proof", "hook", "delivery", "policy", "release"}

    def select(path, *names):
        for name in names:
            reasons.setdefault(name, []).append(path)

    for p in paths:
        if p.startswith(".github/"):
            select(p, "policy", "delivery", "release")
        elif p.startswith(("templates/githooks/", "scripts/init-project", "scripts/install-links", "scripts/manage-invar-init", "integrations/invar-init/", "scripts/finish-code-map", "scripts/verify-delivery", "scripts/install-delivery", ".noraflow/", "openspec/")):
            select(p, "hook", "delivery", "intake")
        elif p == "tests/__init__.py":
            select(p, *sorted(suites - {"policy"}))
        elif p.startswith("tests/test_") and p.endswith(".py"):
            name = p[len("tests/test_") : -3]
            if name not in suites:
                raise ValueError("unknown test suite: " + name)
            select(p, name)
        elif p.startswith(("skills/", "templates/", "docs/evals/")):
            select(p, "intake")
            if p.startswith(
                (
                    "templates/",
                    "docs/evals/",
                    "skills/noraflow/",
                    "skills/noraflow-verify/",
                    "skills/noraflow-debug/",
                    "skills/noraflow-build/",
                    "skills/noraflow-ship/",
                    "skills/noraflow-spec/",
                )
            ):
                select(p, "proof")
        elif not p.startswith(("docs/", "rules/", "scripts/")) and p not in (
            "README.md",
            ".gitignore",
        ):
            raise ValueError("unmapped input: " + p)
    if full or "policy" in reasons:
        selected["policy"] = [sys.executable, "-B", ".github/ci/test_policy.py"]
    if full:
        selected["behavior"] = [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"]
        selected["package"] = ["git", "archive", "--format=tar.gz", "-o", out / ARTIFACT, "HEAD"]
    else:
        for name in sorted(suites - {"policy"}):
            if name in reasons:
                # Import a named module so a deleted suite cannot pass as zero discovered tests.
                selected[name] = [sys.executable, "-B", "-m", "unittest", "-v", f"tests/test_{name}.py"]
        for name in suites - reasons.keys():
            job.report["skipped"][name] = "no affected input"
    job.report["reasons"] = reasons
    job.require(*selected)
    for name, cmd in selected.items():
        job.run(name, cmd, data=json.dumps(paths).encode() if name == "syntax-and-privacy" else None)
