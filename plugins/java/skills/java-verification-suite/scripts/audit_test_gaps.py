#!/usr/bin/env python3
"""Framework-agnostic deterministic static auditor for Java test quality and gaps."""

from __future__ import annotations

import argparse
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Set

ENTITY_OR_DTO_NAME = re.compile(r"(DTO|Dto|Request|Response|Entity|VO|Vo)$")
MOCK_CALL_RE = re.compile(r"\b(?:Mockito\.)?mock\(\s*([A-Za-z0-9_]+)\.class")
MOCK_FIELD_RE = re.compile(r"@(?:Mock|MockBean|MockitoBean|InjectMock)\s+(?:private|protected|public)?\s*([A-Za-z0-9_]+)\s+\w+")
CLASS_DECL_RE = re.compile(r"\b(class|record|interface)\s+([A-Za-z0-9_]+)\b")

SPRING_MUTATING_RE = re.compile(r"@(PostMapping|PutMapping|PatchMapping)\b")
JAXRS_MUTATING_RE = re.compile(r"@(POST|PUT|PATCH)\b")
REQUEST_BODY_RE = re.compile(r"@RequestBody\b")
VALID_RE = re.compile(r"@Valid(ated)?\b")
JAXRS_BODY_PARAM_EXCLUDE = re.compile(r"@(PathParam|QueryParam|HeaderParam|CookieParam|Context|BeanParam)\b")

INTEGRATION_ANNOTATION_RE = re.compile(
    r"@(SpringBootTest|DataJpaTest|WebMvcTest|QuarkusTest|QuarkusIntegrationTest|ExtendWith\(ArquillianExtension|MicroShedTest|Testcontainers)\b"
)


def collect_main_types(main_dir: Path) -> Dict[str, Set[str]]:
    info: Dict[str, Set[str]] = {
        "entities": set(),
        "records": set(),
        "endpoints": set(),
        "services": set(),
        "repositories": set(),
    }
    if not main_dir.exists():
        return info

    for path in main_dir.rglob("*.java"):
        text = path.read_text(encoding="utf-8", errors="ignore")
        m = CLASS_DECL_RE.search(text)
        if not m:
            continue
        kind, name = m.group(1), m.group(2)
        if "@Entity" in text or "@Embeddable" in text:
            info["entities"].add(name)
        if kind == "record":
            info["records"].add(name)
        if "@RestController" in text or "@Controller" in text or "@Path(" in text:
            info["endpoints"].add(name)
        if any(ann in text for ann in ("@Service", "@Stateless", "@ApplicationScoped")) or name.endswith(("Service", "UseCase")):
            info["services"].add(name)
        if "@Repository" in text or name.endswith(("Repository", "DAO", "Dao")):
            info["repositories"].add(name)
    return info


def scan_missing_valid(main_dir: Path) -> List[Dict[str, str]]:
    findings: List[Dict[str, str]] = []
    if not main_dir.exists():
        return findings

    for path in main_dir.rglob("*.java"):
        text = path.read_text(encoding="utf-8", errors="ignore")
        is_spring = "@RestController" in text or "@Controller" in text
        is_jaxrs = "@Path(" in text
        if not (is_spring or is_jaxrs):
            continue

        lines = text.splitlines()
        for idx, line in enumerate(lines):
            window = "\n".join(lines[idx : min(idx + 10, len(lines))])
            if is_spring and SPRING_MUTATING_RE.search(line):
                if REQUEST_BODY_RE.search(window) and not VALID_RE.search(window):
                    findings.append(
                        {
                            "file": str(path),
                            "line": str(idx + 1),
                            "framework": "spring-boot",
                            "issue": "Mutating Spring endpoint with @RequestBody is missing @Valid/@Validated",
                        }
                    )
            elif is_jaxrs and JAXRS_MUTATING_RE.search(line):
                sig_match = re.search(r"\(([^)]*)\)", window, flags=re.DOTALL)
                if not sig_match:
                    continue
                params = [p.strip() for p in sig_match.group(1).split(",") if p.strip()]
                has_body_param = any(not JAXRS_BODY_PARAM_EXCLUDE.search(p) for p in params)
                if has_body_param and not VALID_RE.search(sig_match.group(1)):
                    findings.append(
                        {
                            "file": str(path),
                            "line": str(idx + 1),
                            "framework": "jax-rs",
                            "issue": "Mutating JAX-RS endpoint with body parameter is missing @Valid",
                        }
                    )
    return findings


def scan_test_anti_patterns(test_dir: Path, main_types: Dict[str, Set[str]]) -> Dict[str, List[Dict[str, str]]]:
    forbidden_mocks: List[Dict[str, str]] = []
    integration_repo_mocks: List[Dict[str, str]] = []
    test_names: Set[str] = set()

    if not test_dir.exists():
        return {
            "forbidden_mocks": forbidden_mocks,
            "integration_repo_mocks": integration_repo_mocks,
            "test_files": [],
        }

    protected = main_types["entities"] | main_types["records"]
    for path in test_dir.rglob("*.java"):
        test_names.add(path.stem)
        text = path.read_text(encoding="utf-8", errors="ignore")
        is_integration = (
            "IntegrationTest" in path.stem
            or path.stem.endswith("IT")
            or bool(INTEGRATION_ANNOTATION_RE.search(text))
        )

        for idx, line in enumerate(text.splitlines(), start=1):
            for match in MOCK_CALL_RE.findall(line) + MOCK_FIELD_RE.findall(line):
                if match in protected or ENTITY_OR_DTO_NAME.search(match):
                    forbidden_mocks.append(
                        {
                            "file": str(path),
                            "line": str(idx),
                            "type": match,
                            "issue": f"Forbidden mock of entity/DTO/record '{match}'; build a real object instead",
                        }
                    )
                if is_integration and match.endswith(("Repository", "DAO", "Dao")):
                    integration_repo_mocks.append(
                        {
                            "file": str(path),
                            "line": str(idx),
                            "type": match,
                            "issue": f"Repository/DAO '{match}' mocked inside integration test; use a real DB",
                        }
                    )

    return {
        "forbidden_mocks": forbidden_mocks,
        "integration_repo_mocks": integration_repo_mocks,
        "test_files": sorted(test_names),
    }


def find_untested_components(main_types: Dict[str, Set[str]], test_files: List[str]) -> Dict[str, List[str]]:
    untested: Dict[str, List[str]] = {}
    for category in ("endpoints", "services", "repositories"):
        missing = []
        for cls in sorted(main_types[category]):
            has_match = any(cls in tf for tf in test_files)
            if not has_match:
                missing.append(cls)
        if missing:
            untested[category] = missing
    return untested


def parse_jacoco(jacoco_path: Path, threshold: float = 0.7) -> List[Dict[str, object]]:
    if not jacoco_path.exists():
        return []
    tree = ET.parse(jacoco_path)
    root = tree.getroot()
    low_coverage: List[Dict[str, object]] = []
    for cls in root.findall(".//class"):
        name = cls.attrib.get("name", "").replace("/", ".")
        line_counter = next((c for c in cls.findall("counter") if c.attrib.get("type") == "LINE"), None)
        if line_counter is None:
            continue
        covered = int(line_counter.attrib.get("covered", 0))
        missed = int(line_counter.attrib.get("missed", 0))
        total = covered + missed
        if total == 0:
            continue
        ratio = covered / total
        if ratio < threshold:
            low_coverage.append(
                {
                    "class": name,
                    "line_coverage": round(ratio * 100, 1),
                    "missed_lines": missed,
                    "covered_lines": covered,
                }
            )
    return sorted(low_coverage, key=lambda x: float(x["line_coverage"]))


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit Java test gaps deterministically.")
    parser.add_argument("project_root", help="Path to Java project root")
    parser.add_argument("--jacoco", help="Optional path to jacoco.xml report", default=None)
    parser.add_argument("--coverage-threshold", type=float, default=0.7, help="Minimum line coverage ratio (0-1)")
    args = parser.parse_args()

    root = Path(args.project_root)
    main_dir = root / "src" / "main" / "java"
    test_dir = root / "src" / "test" / "java"

    main_types = collect_main_types(main_dir)
    missing_valid = scan_missing_valid(main_dir)
    test_scan = scan_test_anti_patterns(test_dir, main_types)
    untested = find_untested_components(main_types, test_scan["test_files"])

    report: Dict[str, object] = {
        "project_root": str(root),
        "forbidden_entity_or_dto_mocks": test_scan["forbidden_mocks"],
        "integration_repository_mocks": test_scan["integration_repo_mocks"],
        "endpoints_missing_valid": missing_valid,
        "potentially_untested_components": untested,
    }

    if args.jacoco:
        report["low_coverage_classes"] = parse_jacoco(Path(args.jacoco), args.coverage_threshold)

    print(json.dumps(report, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
