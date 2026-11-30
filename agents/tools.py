"""Allowlisted tools; no model-supplied shell commands are executed."""
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from scripts.verify_production import verify

def inspect_pipeline(arguments):
    required = ["pipeline/pipeline.json", "pipeline/buildspec-build.yml", "pipeline/buildspec-deploy.yml", "pipeline/buildspec-verify.yml"]
    missing = [p for p in required if not Path(p).is_file()]
    return {"missing": missing, "pipeline": json.loads(Path(required[0]).read_text()) if not missing else {},
            "configuration_context": "pipeline.json is a parameterized stage design. pipeline/stack.json resolves its role, bucket and connection placeholders through CloudFormation. Placeholder strings in this design do not establish that deployed resources are missing. This tool checks local files, not live AWS readiness.",
            "site_files": sorted(str(p) for p in Path("site").rglob("*") if p.is_file())}

def run_tests(arguments):
    Path("artifacts").mkdir(exist_ok=True)
    report_path = Path("artifacts/junit.xml")
    report_path.unlink(missing_ok=True)
    result = subprocess.run([sys.executable, "-m", "pytest", "-q", "--junitxml=artifacts/junit.xml"], capture_output=True, text=True, timeout=180)
    report = {"returncode": result.returncode, "output": (result.stdout + result.stderr)[-8000:]}
    if report_path.is_file():
        root = ET.parse(report_path).getroot()
        suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
        report.update({key: sum(int(s.get(key, 0)) for s in suites) for key in ("tests", "failures", "errors", "skipped")})
        report["test_cases"] = [{"name": case.get("name"), "suite": case.get("classname"),
                                 "failed": case.find("failure") is not None or case.find("error") is not None}
                                for case in root.iter("testcase")]
        report["coverage_limit"] = "These are structural and agent contract checks, not automated end-to-end browser interaction tests."
    return report

def verify_production(arguments):
    return verify(os.getenv("SITE_DOMAIN", "csce412aadiujoshi.shop"), arguments.get("sha"),
                  os.getenv("WEBSITE_BUCKET", "csce412aadiujoshi-shop-site"), arguments.get("contains"))

def known_good(arguments):
    bucket = os.getenv("ARTIFACT_BUCKET")
    if not bucket: return {"available": False, "reason": "ARTIFACT_BUCKET is not configured"}
    result = subprocess.run(["aws", "s3", "cp", f"s3://{bucket}/known-good.json", "-"], capture_output=True, text=True, timeout=30)
    if result.returncode: return {"available": False, "error": result.stderr.strip()}
    return json.loads(result.stdout)

TOOLS = {"inspect_pipeline": inspect_pipeline, "run_tests": run_tests,
         "verify_production": verify_production, "known_good": known_good}
