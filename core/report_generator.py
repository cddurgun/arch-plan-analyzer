"""
Report generator - produces compliance reports with evidence
"""
import json
import hashlib
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any
from PIL import Image, ImageDraw, ImageFont
import io

from models.schema import (
    ComplianceReport, Violation, Metric, Building,
    Parcel, Room, Severity
)


class ReportGenerator:
    """
    Generates compliance reports in multiple formats
    """

    def __init__(self, storage_path: str = "./storage/reports"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)

    def generate_report(
        self,
        job_id: str,
        pdf_id: str,
        violations: List[Violation],
        metrics: List[Metric],
        buildings: List[Building],
        parcels: List[Parcel],
        rooms: List[Room],
        page_count: int
    ) -> ComplianceReport:
        """
        Generate comprehensive compliance report

        Args:
            job_id: Analysis job ID
            pdf_id: PDF document ID
            violations: All violations found
            metrics: All computed metrics
            buildings: Detected buildings
            parcels: Detected parcels
            rooms: Detected rooms
            page_count: Number of pages

        Returns:
            ComplianceReport with file URIs
        """

        # Count violations by severity
        violation_counts = {
            "critical": 0,
            "high": 0,
            "medium": 0,
            "low": 0,
            "info": 0
        }

        for v in violations:
            violation_counts[v.severity.value] = violation_counts.get(v.severity.value, 0) + 1

        # Categorize violations
        compliance_by_category = self._categorize_violations(violations)

        # Create report
        report = ComplianceReport(
            job_id=job_id,
            pdf_id=pdf_id,
            timestamp=datetime.now(),
            total_pages=page_count,
            total_parcels=len(parcels),
            total_buildings=len(buildings),
            total_rooms=len(rooms),
            violations=violations,
            violation_count_by_severity=violation_counts,
            metrics=metrics,
            compliance_by_category=compliance_by_category
        )

        # Generate JSON report
        json_uri = self._generate_json_report(report)
        report.json_report_uri = json_uri

        # Generate HTML report
        html_uri = self._generate_html_report(report)
        report.html_report_uri = html_uri

        # Generate PDF report (simplified - in production use reportlab)
        # pdf_uri = self._generate_pdf_report(report)
        # report.pdf_report_uri = pdf_uri

        # Sign report
        report_hash = self._compute_report_hash(report)
        report.report_hash = report_hash
        report.signed = True

        return report

    def _categorize_violations(self, violations: List[Violation]) -> Dict[str, Dict]:
        """Categorize violations by type"""

        categories = {
            "RES": {"name": "Konut (Residential)", "violations": [], "pass": True},
            "TRAD": {"name": "Geleneksel Doku (Traditional)", "violations": [], "pass": True},
            "COM": {"name": "Ticaret (Commercial)", "violations": [], "pass": True},
            "HOT": {"name": "Otel (Hotel)", "violations": [], "pass": True},
            "PUB": {"name": "Kamu Hizmetleri (Public Services)", "violations": [], "pass": True},
            "DAY": {"name": "Günübirlik Tesisler (Daily Facilities)", "violations": [], "pass": True},
            "GEN": {"name": "Genel (General)", "violations": [], "pass": True}
        }

        for violation in violations:
            category_code = violation.rule_code.split('-')[0]

            if category_code in categories:
                categories[category_code]["violations"].append(violation)
                categories[category_code]["pass"] = False

        return categories

    def _generate_json_report(self, report: ComplianceReport) -> str:
        """Generate JSON report file"""

        filename = f"report_{report.job_id}.json"
        filepath = self.storage_path / filename

        # Convert to dict
        report_dict = report.dict()

        # Convert datetime to ISO format
        report_dict["timestamp"] = report_dict["timestamp"].isoformat()

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(report_dict, f, indent=2, ensure_ascii=False)

        return str(filepath)

    def _generate_html_report(self, report: ComplianceReport) -> str:
        """Generate HTML report with embedded evidence"""

        filename = f"report_{report.job_id}.html"
        filepath = self.storage_path / filename

        # Generate HTML content
        html = self._build_html(report)

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(html)

        return str(filepath)

    def _build_html(self, report: ComplianceReport) -> str:
        """Build HTML report content"""

        # Executive summary
        total_violations = len(report.violations)
        pass_fail = "BAŞARISIZ ❌" if total_violations > 0 else "BAŞARILI ✅"

        html = f"""<!DOCTYPE html>
<html lang="tr">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>İmar Planı Uygunluk Raporu - {report.job_id}</title>
    <style>
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            margin: 40px;
            background: #f5f5f5;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            padding: 40px;
            box-shadow: 0 0 20px rgba(0,0,0,0.1);
        }}
        h1 {{
            color: #2c3e50;
            border-bottom: 3px solid #3498db;
            padding-bottom: 15px;
        }}
        h2 {{
            color: #34495e;
            margin-top: 30px;
        }}
        .summary {{
            background: #ecf0f1;
            padding: 20px;
            border-radius: 8px;
            margin: 20px 0;
        }}
        .pass {{ color: #27ae60; font-weight: bold; font-size: 24px; }}
        .fail {{ color: #e74c3c; font-weight: bold; font-size: 24px; }}
        .violation {{
            background: #fff5f5;
            border-left: 4px solid #e74c3c;
            padding: 15px;
            margin: 10px 0;
            border-radius: 4px;
        }}
        .violation.high {{ border-left-color: #e74c3c; }}
        .violation.medium {{ border-left-color: #f39c12; background: #fff9f0; }}
        .violation.low {{ border-left-color: #95a5a6; background: #f8f9fa; }}
        .metric {{
            display: inline-block;
            background: #3498db;
            color: white;
            padding: 10px 20px;
            border-radius: 5px;
            margin: 5px;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            margin: 20px 0;
        }}
        th, td {{
            text-align: left;
            padding: 12px;
            border-bottom: 1px solid #ddd;
        }}
        th {{
            background: #34495e;
            color: white;
        }}
        .category {{
            margin: 30px 0;
            padding: 20px;
            border: 1px solid #ddd;
            border-radius: 8px;
        }}
        .category.pass {{
            background: #d5f4e6;
            border-color: #27ae60;
        }}
        .category.fail {{
            background: #fadbd8;
            border-color: #e74c3c;
        }}
    </style>
</head>
<body>
    <div class="container">
        <h1>İMAR PLANI UYGUNLUK RAPORU</h1>

        <div class="summary">
            <h2>Özet</h2>
            <p><strong>Durum:</strong> <span class="{'pass' if total_violations == 0 else 'fail'}">{pass_fail}</span></p>
            <p><strong>Tarih:</strong> {report.timestamp.strftime('%d.%m.%Y %H:%M')}</p>
            <p><strong>Rapor ID:</strong> {report.job_id}</p>
            <p><strong>Toplam Sayfa:</strong> {report.total_pages}</p>
            <p><strong>Toplam Parsel:</strong> {report.total_parcels}</p>
            <p><strong>Toplam Bina:</strong> {report.total_buildings}</p>
            <p><strong>Toplam Oda:</strong> {report.total_rooms}</p>
            <p><strong>Toplam İhlal:</strong> {total_violations}</p>

            <div style="margin-top: 20px;">
"""

        # Severity counts
        for severity, count in report.violation_count_by_severity.items():
            if count > 0:
                html += f'                <span class="metric" style="background: {self._severity_color(severity)};">{severity.upper()}: {count}</span>\n'

        html += """            </div>
        </div>

        <h2>Kategori Bazlı Uyumluluk</h2>
"""

        # Categories
        for cat_code, cat_data in report.compliance_by_category.items():
            pass_class = "pass" if cat_data["pass"] else "fail"
            status = "✅ UYGUN" if cat_data["pass"] else "❌ UYGUN DEĞİL"

            html += f"""
        <div class="category {pass_class}">
            <h3>{cat_data["name"]} - {status}</h3>
            <p>İhlal Sayısı: {len(cat_data["violations"])}</p>
        </div>
"""

        # Violations
        if report.violations:
            html += """
        <h2>İhlaller</h2>
"""

            for violation in report.violations:
                html += f"""
        <div class="violation {violation.severity.value}">
            <h4>{violation.rule_code}: {violation.title}</h4>
            <p><strong>Şiddet:</strong> {violation.severity.value.upper()}</p>
"""

                if violation.measured_value is not None:
                    html += f"""
            <p><strong>Ölçülen Değer:</strong> {violation.measured_value:.2f} {violation.unit or ''}</p>
            <p><strong>Gerekli Değer:</strong> {violation.operator or ''} {violation.required_value:.2f} {violation.unit or ''}</p>
"""

                if violation.explanation:
                    html += f"""
            <p><strong>Açıklama:</strong> {violation.explanation}</p>
"""

                html += f"""
            <p><strong>Konum:</strong> Sayfa {violation.location_page}, {violation.entity_type.upper()} #{violation.entity_id}</p>
        </div>
"""

        # Footer
        html += f"""
        <div style="margin-top: 50px; padding-top: 20px; border-top: 1px solid #ddd; color: #7f8c8d;">
            <p><strong>Rapor Hash:</strong> {report.report_hash or 'N/A'}</p>
            <p>🤖 Generated with Architectural Plan Analyzer Engine</p>
            <p>Co-Authored-By: Claude <noreply@anthropic.com></p>
        </div>
    </div>
</body>
</html>
"""

        return html

    def _severity_color(self, severity: str) -> str:
        """Get color for severity level"""
        colors = {
            "critical": "#c0392b",
            "high": "#e74c3c",
            "medium": "#f39c12",
            "low": "#95a5a6",
            "info": "#3498db"
        }
        return colors.get(severity, "#95a5a6")

    def _compute_report_hash(self, report: ComplianceReport) -> str:
        """Compute hash of report for signing"""

        # Create canonical JSON representation
        report_dict = report.dict()

        # Remove dynamic fields
        report_dict.pop("report_hash", None)
        report_dict.pop("signed", None)

        # Convert datetime to ISO format
        if "timestamp" in report_dict:
            report_dict["timestamp"] = report_dict["timestamp"].isoformat()

        # Convert to JSON string
        json_str = json.dumps(report_dict, sort_keys=True, ensure_ascii=False, default=str)

        # Compute SHA-256
        sha256 = hashlib.sha256()
        sha256.update(json_str.encode('utf-8'))

        return sha256.hexdigest()

    def create_evidence_crop(
        self,
        page_image_path: str,
        bbox: Dict[str, float],
        output_id: str,
        annotations: List[Dict] = None
    ) -> str:
        """
        Create evidence image crop with annotations

        Args:
            page_image_path: Path to full page image
            bbox: Bounding box {x_min, y_min, x_max, y_max}
            output_id: Unique ID for output file
            annotations: Optional annotations to overlay

        Returns:
            Path to evidence crop
        """

        img = Image.open(page_image_path)

        # Add margin around bbox
        margin = 50
        x1 = max(0, int(bbox["x_min"]) - margin)
        y1 = max(0, int(bbox["y_min"]) - margin)
        x2 = min(img.width, int(bbox["x_max"]) + margin)
        y2 = min(img.height, int(bbox["y_max"]) + margin)

        # Crop
        crop = img.crop((x1, y1, x2, y2))

        # Draw annotations
        if annotations:
            draw = ImageDraw.Draw(crop)

            for annot in annotations:
                if annot["type"] == "box":
                    box = annot["coords"]
                    draw.rectangle(box, outline="red", width=3)

                elif annot["type"] == "text":
                    pos = annot["position"]
                    text = annot["text"]
                    draw.text(pos, text, fill="red")

        # Save
        filename = f"evidence_{output_id}.png"
        filepath = self.storage_path / filename
        crop.save(filepath)

        return str(filepath)
