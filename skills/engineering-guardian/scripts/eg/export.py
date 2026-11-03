"""SARIF 2.1.0 (Static Analysis Results Interchange Format) exporter.

Converts Engineering Guardian audit ledgers into standard SARIF 2.1.0 output
for ingestion into GitHub Code Scanning, GitLab Security Dashboard, and IDEs.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List

from .catalog import catalog_index, load_catalog

SARIF_SCHEMA = "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/master/Schemata/sarif-schema-2.1.0.json"

SEVERITY_TO_SARIF_LEVEL = {
    "blocker": "error",
    "major": "error",
    "minor": "warning",
    "info": "note",
}


def to_sarif(ledger: Dict[str, Any], tool_version: str = "0.2.0") -> Dict[str, Any]:
    """Convert an Engineering Guardian ledger to SARIF 2.1.0 JSON format."""
    catalog = catalog_index(load_catalog())
    rules: List[Dict[str, Any]] = []
    results: List[Dict[str, Any]] = []
    seen_rules = set()

    for c in ledger.get("checks", []):
        cid = c["id"]
        cdef = catalog.get(cid, {})
        sev = c.get("catalog_severity") or cdef.get("severity", "info")
        level = SEVERITY_TO_SARIF_LEVEL.get(sev, "note")

        if cid not in seen_rules:
            seen_rules.add(cid)
            rules.append({
                "id": cid,
                "name": c.get("title", cid),
                "shortDescription": {"text": c.get("title", cid)},
                "fullDescription": {"text": cdef.get("description", c.get("title", cid))},
                "defaultConfiguration": {"level": level},
                "help": {
                    "text": f"Acceptance Criterion: {c.get('acceptance', '')}\nReferences: {', '.join(c.get('references', []))}"
                },
                "properties": {
                    "domain": c.get("domain", ""),
                    "category": c.get("category", ""),
                    "severity": sev,
                }
            })

        # Findings from detectors or confirmed issues
        findings = c.get("findings", [])
        final_state = (c.get("final") or {}).get("state") or (c.get("provisional") or {}).get("state")

        # If confirmed issue or open detector finding
        if final_state == "ISSUE FOUND" or findings:
            for f in findings:
                if f.get("dismissed"):
                    continue
                file_path = f.get("file", "")
                if file_path.startswith("("):
                    continue
                line_no = int(f.get("line") or 1)
                finding_sev = f.get("severity") or sev
                finding_level = SEVERITY_TO_SARIF_LEVEL.get(finding_sev, "error")

                result_entry = {
                    "ruleId": cid,
                    "level": finding_level,
                    "message": {"text": f.get("message", f"Issue identified under {cid}: {c.get('title')}")},
                    "locations": [
                        {
                            "physicalLocation": {
                                "artifactLocation": {
                                    "uri": file_path.replace("\\", "/")
                                },
                                "region": {
                                    "startLine": max(1, line_no),
                                    "snippet": {"text": f.get("excerpt", "")}
                                }
                            }
                        }
                    ],
                    "properties": {
                        "confidence": f.get("confidence", "medium"),
                    }
                }
                results.append(result_entry)

    sarif_doc = {
        "$schema": SARIF_SCHEMA,
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "Engineering Guardian",
                        "semanticVersion": tool_version,
                        "informationUri": "https://github.com/abhijith/engineering-guardian",
                        "rules": rules,
                    }
                },
                "results": results,
            }
        ]
    }
    return sarif_doc

