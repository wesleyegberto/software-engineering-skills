#!/usr/bin/env python3
"""Run Java tests (Maven or Gradle) and print a compact result instead of the raw log.

The full build output goes to a log file on disk. What reaches stdout is:
  * passing run  -> one summary line;
  * failing run  -> the summary plus, for each failed test, its message, a trimmed
                    stack trace and the tail of its captured output;
  * build broken -> the error lines of the log (compilation, dependency, ...).

Usage:
  test_summary.py [--root DIR] [--no-run] [--max-failures N] [--max-frames N]
                  [--max-output-lines N] [--log-dir DIR] [-- <extra build args>]

  --no-run   do not run the build, only summarize the reports already on disk.
Everything after `--` is appended to the build command (e.g. -Dtest=FooTest, --tests Foo).
Exit code is the build's exit code (0 when --no-run and nothing failed).
"""
import argparse
import os
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime

SKIP_DIRS = {".git", "node_modules", ".idea", ".gradle", "src"}
NOISE_FRAMES = (
    "org.junit.", "org.junit.platform.", "org.junit.jupiter.engine.", "junit.framework.",
    "org.apache.maven.surefire.", "org.apache.maven.plugin.surefire.", "org.gradle.",
    "java.base/", "java.lang.reflect.", "jdk.internal.", "sun.reflect.", "sun.misc.",
    "org.testng.", "worker.org.gradle.", "com.sun.proxy.", "org.mockito.internal.",
    "org.springframework.test.context.", "org.springframework.boot.test.",
)
FRAME_RE = re.compile(r"^\s+at\s+\S+")


def detect_build(root):
    """Return (tool, command list) for the build in root, or (None, None)."""
    is_win = os.name == "nt"
    if os.path.exists(os.path.join(root, "pom.xml")):
        wrapper = os.path.join(root, "mvnw.cmd" if is_win else "mvnw")
        exe = wrapper if os.path.exists(wrapper) else "mvn"
        return "maven", [exe, "-B", "-ntp", "test"]
    if any(os.path.exists(os.path.join(root, f)) for f in ("build.gradle", "build.gradle.kts")):
        wrapper = os.path.join(root, "gradlew.bat" if is_win else "gradlew")
        exe = wrapper if os.path.exists(wrapper) else "gradle"
        return "gradle", [exe, "--console=plain", "test"]
    return None, None


def find_reports(root, since):
    """Find JUnit XML reports newer than `since` (epoch seconds)."""
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        norm = dirpath.replace(os.sep, "/")
        in_report_dir = (
            norm.endswith("/surefire-reports") or norm.endswith("/failsafe-reports")
            or "/build/test-results/" in norm + "/"
        )
        if not in_report_dir:
            continue
        for name in filenames:
            if name.startswith("TEST-") and name.endswith(".xml"):
                path = os.path.join(dirpath, name)
                if os.path.getmtime(path) >= since:
                    found.append(path)
    return sorted(found)


def trim_trace(trace, max_frames):
    """Drop framework frames and cap project frames per exception section."""
    out, kept = [], 0
    for line in trace.splitlines():
        if FRAME_RE.match(line):
            frame = line.strip()[3:]
            if frame.startswith(NOISE_FRAMES):
                continue
            if kept < max_frames:
                out.append(line.rstrip())
            elif kept == max_frames:
                out.append("    ... (more frames omitted)")
            kept += 1
        else:
            kept = 0  # new section: message or "Caused by:"
            out.append(line.rstrip())
    return out


def tail(text, n):
    lines = [l for l in (text or "").splitlines() if l.strip()]
    return lines[-n:] if n > 0 else []


def parse_reports(paths):
    totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0, "time": 0.0}
    failed = []
    for path in paths:
        try:
            suite = ET.parse(path).getroot()
        except ET.ParseError:
            continue
        suites = [suite] if suite.tag == "testsuite" else suite.findall("testsuite")
        for s in suites:
            totals["tests"] += int(s.get("tests", 0))
            totals["failures"] += int(s.get("failures", 0))
            totals["errors"] += int(s.get("errors", 0))
            totals["skipped"] += int(s.get("skipped", 0))
            totals["time"] += float(s.get("time", 0) or 0)
            sys_out = (s.findtext("system-out") or "") + "\n" + (s.findtext("system-err") or "")
            for case in s.findall("testcase"):
                problem = case.find("failure")
                kind = "FAILURE"
                if problem is None:
                    problem = case.find("error")
                    kind = "ERROR"
                if problem is None:
                    continue
                failed.append({
                    "kind": kind,
                    "name": f"{case.get('classname', s.get('name'))}#{case.get('name')}",
                    "message": (problem.get("message") or "").strip(),
                    "trace": problem.text or "",
                    "output": (case.findtext("system-out") or "") + "\n"
                              + (case.findtext("system-err") or "") or sys_out,
                })
    return totals, failed


def build_error_lines(tool, log_path, limit=40):
    """Pick the lines that explain a build failure from the raw log."""
    with open(log_path, errors="replace") as fh:
        lines = fh.read().splitlines()
    if tool == "maven":
        picked = [l for l in lines if l.startswith("[ERROR]") and l[7:].strip()]
    else:
        picked, grab = [], False
        for l in lines:
            if l.startswith("* What went wrong"):
                grab = True
                continue
            if l.startswith("* Try:"):
                grab = False
            if grab and l.strip():
                picked.append(l)
            elif re.search(r"\berror:|FAILED$|Compilation failed", l):
                picked.append(l)
    picked = picked or [l for l in lines if l.strip()][-limit:]
    return picked[:limit]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=".")
    ap.add_argument("--no-run", action="store_true")
    ap.add_argument("--max-failures", type=int, default=10)
    ap.add_argument("--max-frames", type=int, default=6)
    ap.add_argument("--max-output-lines", type=int, default=15)
    ap.add_argument("--log-dir", default=None, help="default: <root>/target (Maven) or <root>/build (Gradle)")
    ap.add_argument("extra", nargs="*", help="extra build args (after --)")
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    tool, cmd = detect_build(root)
    if tool is None:
        print("ERROR: no pom.xml or build.gradle(.kts) in " + root, file=sys.stderr)
        return 2

    started = time.time()
    exit_code, log_path = 0, None
    if args.no_run:
        started = 0
    else:
        log_dir = args.log_dir or os.path.join(root, "target" if tool == "maven" else "build")
        os.makedirs(log_dir, exist_ok=True)
        log_path = os.path.join(log_dir, f"test-run-{datetime.now():%Y%m%d-%H%M%S}.log")
        with open(log_path, "w") as log:
            exit_code = subprocess.run(cmd + args.extra, cwd=root, stdout=log,
                                       stderr=subprocess.STDOUT).returncode

    totals, failed = parse_reports(find_reports(root, started - 1))
    bad = totals["failures"] + totals["errors"]
    log_note = f" | full log: {log_path}" if log_path else ""

    if totals["tests"] == 0 and exit_code != 0 and log_path:
        print(f"BUILD FAILED before tests ran ({tool}, exit {exit_code}){log_note}")
        print("\n".join(build_error_lines(tool, log_path)))
        return exit_code
    if totals["tests"] == 0:
        print(f"NO TESTS found ({tool}, exit {exit_code}){log_note}")
        return exit_code

    status = "FAILED" if (bad or exit_code) else "OK"
    print(f"{status}: {totals['tests']} tests, {totals['failures']} failures, "
          f"{totals['errors']} errors, {totals['skipped']} skipped "
          f"({totals['time']:.1f}s, {tool}){log_note}")

    for i, f in enumerate(failed[:args.max_failures], 1):
        print(f"\n[{i}/{len(failed)}] {f['kind']} {f['name']}")
        if f["message"]:
            print("  message: " + f["message"].replace("\n", " ")[:400])
        for line in trim_trace(f["trace"], args.max_frames):
            print("  " + line)
        out = tail(f["output"], args.max_output_lines)
        if out:
            print("  --- captured output (last lines) ---")
            for line in out:
                print("  | " + line[:300])
    if len(failed) > args.max_failures:
        print(f"\n... {len(failed) - args.max_failures} more failed tests omitted (--max-failures)")

    if exit_code and not bad and log_path:  # tests green but the build still failed
        print("\nBuild failed after tests (plugin/verify step):")
        print("\n".join(build_error_lines(tool, log_path, 20)))
    return exit_code or (1 if bad else 0)


if __name__ == "__main__":
    sys.exit(main())
