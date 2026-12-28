from backend.loaders.text_loader import load_text
from backend.preprocess.clause_splitter import split_into_clauses
from backend.risk.risk_engine import build_alert
from backend.services.detector import detect, detector_status


def analyze_clauses(items: list[dict]) -> dict:
    """
    Find the risks in each {"clause": ..., **details}. The details, such as
    the page or source, are copied to the results.
    """

    results = []
    summary = {"high": 0, "medium": 0, "low": 0}

    for item, findings in zip(items, detect([item["clause"] for item in items])):

        labels = [finding["label"] for finding in findings]
        alerts = build_alert(labels, evidence=item["clause"])

        for alert, finding in zip(alerts, findings, strict=True):
            alert.update(finding)

            if "page" in item:
                alert["page"] = item["page"]

            summary[alert["level"].lower()] += 1

        results.append({**item, "labels": labels, "alerts": alerts})

    return {
        "total_clauses": len(results),
        "results": results,
        "summary": summary,
        "detector": detector_status(),
    }


def analyze_text(text: str, source=None) -> dict:
    """
    Analyze plain text and return detected permissions and risks.
    """

    return analyze_clauses([
        {"clause": clause, "source": source} for clause in split_into_clauses(text)
    ])


def analyze_txt(file_path: str) -> dict:
    """
    Analyze a text file.
    """

    return analyze_text(load_text(file_path))


def analyze_pdf_clauses(clauses_with_pages: list[dict]) -> dict:
    """
    Analyze clauses that come with a page number.
    """

    return analyze_clauses([
        {"clause": item["clause"], "page": item["page"]}
        for item in clauses_with_pages
    ])
