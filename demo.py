#!/usr/bin/env python3
"""
Demo script for Architectural Plan Compliance Analyzer

This script demonstrates how to use the analyzer to check a PDF plan
against Turkish building codes.
"""
import asyncio
import sys
from pathlib import Path

from core.rule_engine import RuleEngine
from core.report_generator import ReportGenerator
from models.schema import (
    Building, Parcel, Room, Metric, Violation,
    ZoneType, Severity, BBox
)


async def demo_compliance_check():
    """
    Demonstrate compliance checking with mock data
    """

    print("=" * 80)
    print("Architectural Plan Compliance Analyzer - Demo")
    print("Turkish Building Codes - Gülbahçe Mahallesi & Karapınar Mevkii")
    print("=" * 80)
    print()

    # Initialize rule engine
    print("📋 Loading building codes...")
    rule_engine = RuleEngine("./rules/turkish_building_codes.yaml")
    print(f"✅ Loaded {len(rule_engine.rules)} compliance rules")
    print(f"✅ Loaded {len(rule_engine.zone_types)} zone type definitions")
    print()

    # Create mock parcel
    print("🏞️  Creating test parcel (Gelişme Konut Alanı - Development Residential)...")
    parcel = Parcel(
        id="parcel_demo_1",
        area_m2=550.0,  # 550 m² parcel
        perimeter_mm=100000.0,
        polygon_coords=[
            [0, 0],
            [25000, 0],
            [25000, 22000],
            [0, 22000],
            [0, 0]
        ],
        zone_type=ZoneType.DEVELOPMENT_RESIDENTIAL,
        street_frontage_mm=25000
    )
    print(f"   Parcel area: {parcel.area_m2} m²")
    print(f"   Zone type: {parcel.zone_type.value}")
    print()

    # Create test building - WITH VIOLATIONS
    print("🏗️  Creating test building (intentionally violating some rules)...")
    building = Building(
        id="building_demo_1",
        parcel_id=parcel.id,
        footprint_area_m2=250.0,  # Footprint area
        total_floor_area_m2=500.0,  # 2 floors
        floor_count=2,
        building_height_m=7.5,  # Height
        depth_m=15.0,
        polygon_coords=[
            [5000, 5000],
            [22000, 5000],
            [22000, 20000],
            [5000, 20000],
            [5000, 5000]
        ],
        front_setback_m=4.0,  # VIOLATION: Required 5m
        rear_setback_m=2.5,
        side_setback_left_m=2.0,  # VIOLATION: Required 3m
        side_setback_right_m=2.5   # VIOLATION: Required 3m
    )

    print(f"   Footprint: {building.footprint_area_m2} m²")
    print(f"   Total floor area: {building.total_floor_area_m2} m²")
    print(f"   Floors: {building.floor_count}")
    print(f"   Height: {building.building_height_m} m")
    print(f"   Setbacks: Front={building.front_setback_m}m, Rear={building.rear_setback_m}m, Side={building.side_setback_left_m}m")
    print()

    # Compute metrics
    print("📊 Computing building metrics...")
    metrics = rule_engine.compute_building_metrics(building, parcel)

    print(f"   TAKS (Building Coverage): {metrics.get('taks', 0):.3f}")
    print(f"   FAR (Floor Area Ratio): {metrics.get('far', 0):.3f}")
    print()

    # Check compliance
    print("⚖️  Running compliance checks...")
    violations = rule_engine.check_building(
        building=building,
        parcel=parcel,
        metrics=metrics,
        page_num=1
    )

    print(f"   Found {len(violations)} violations")
    print()

    # Display violations
    if violations:
        print("❌ VIOLATIONS FOUND:")
        print("-" * 80)

        for v in violations:
            severity_emoji = {
                "critical": "🔴",
                "high": "🟠",
                "medium": "🟡",
                "low": "🟢"
            }.get(v.severity.value, "⚪")

            print(f"\n{severity_emoji} [{v.severity.value.upper()}] {v.rule_code}: {v.title}")

            if v.measured_value is not None:
                print(f"   Measured: {v.measured_value:.2f} {v.unit or ''}")
                print(f"   Required: {v.operator or ''} {v.required_value:.2f} {v.unit or ''}")

            if v.explanation:
                print(f"   → {v.explanation}")

        print()
        print("-" * 80)
    else:
        print("✅ NO VIOLATIONS - Building is compliant!")
        print()

    # Generate summary
    summary = rule_engine.generate_summary(violations)

    print("📈 SUMMARY:")
    print(f"   Total violations: {summary['total_violations']}")
    print(f"   Critical: {summary['critical_count']}")
    print(f"   High: {summary['high_count']}")
    print(f"   Medium: {summary['medium_count']}")
    print(f"   Low: {summary['low_count']}")
    print(f"   Overall: {'❌ FAIL' if not summary['pass'] else '✅ PASS'}")
    print()

    # Generate report
    print("📄 Generating compliance report...")
    report_gen = ReportGenerator()

    all_metrics = [
        Metric(
            name=name,
            value=value,
            unit=rule_engine._get_metric_unit(name),
            entity_id=building.id
        )
        for name, value in metrics.items()
    ]

    report = report_gen.generate_report(
        job_id="demo_job",
        pdf_id="demo_pdf",
        violations=violations,
        metrics=all_metrics,
        buildings=[building],
        parcels=[parcel],
        rooms=[],
        page_count=1
    )

    print(f"✅ Report generated:")
    print(f"   JSON: {report.json_report_uri}")
    print(f"   HTML: {report.html_report_uri}")
    print(f"   Hash: {report.report_hash}")
    print()

    # Zone type info
    print("📚 Development Residential Zone Requirements:")
    zone_def = rule_engine.zone_types.get("development_residential")
    if zone_def:
        print(f"   FAR (E): {zone_def.far}")
        print(f"   Max floors: {zone_def.max_floors}")
        print(f"   Min parcel: {zone_def.min_parcel_m2} m²")
        if zone_def.setbacks:
            print(f"   Setbacks: {zone_def.setbacks}")
    print()

    print("=" * 80)
    print("Demo completed successfully!")
    print("=" * 80)

    return report


def print_rule_summary():
    """Print summary of all rules"""

    print("\n" + "=" * 80)
    print("AVAILABLE COMPLIANCE RULES")
    print("=" * 80 + "\n")

    rule_engine = RuleEngine("./rules/turkish_building_codes.yaml")

    categories = {}
    for rule in rule_engine.rules:
        cat = rule.rule_code.split('-')[0]
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(rule)

    for cat, rules in categories.items():
        cat_names = {
            "RES": "Residential (Konut)",
            "TRAD": "Traditional Settlement (Geleneksel Doku)",
            "COM": "Commercial (Ticaret)",
            "HOT": "Hotel (Otel)",
            "PUB": "Public Services (Kamu Hizmetleri)",
            "DAY": "Daily Facilities (Günübirlik Tesisler)"
        }

        print(f"\n📌 {cat_names.get(cat, cat)} - {len(rules)} rules")
        print("-" * 80)

        for rule in rules:
            print(f"   {rule.rule_code}: {rule.title} [{rule.severity}]")

    print("\n" + "=" * 80 + "\n")


if __name__ == "__main__":
    print()

    if len(sys.argv) > 1 and sys.argv[1] == "--rules":
        print_rule_summary()
    else:
        asyncio.run(demo_compliance_check())
