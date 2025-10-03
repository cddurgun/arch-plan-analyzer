"""
Analysis orchestrator - coordinates the entire pipeline
"""
from typing import Dict, Any, Callable, Optional, List
from pathlib import Path
import asyncio

from models.schema import (
    ComplianceReport, Violation, Metric, Building,
    Parcel, Room, Wall, Opening, JobState
)
from core.pdf_ingestion import PDFIngestion, VectorExtractor
from core.geometry_builder import GeometryGraphBuilder
from core.rule_engine import RuleEngine
from core.report_generator import ReportGenerator


class AnalysisOrchestrator:
    """
    Orchestrates the complete analysis pipeline
    """

    def __init__(self, ruleset_path: str):
        """
        Initialize orchestrator

        Args:
            ruleset_path: Path to building codes YAML
        """
        self.pdf_ingestion = PDFIngestion()
        self.vector_extractor = VectorExtractor()
        self.geometry_builder = GeometryGraphBuilder()
        self.rule_engine = RuleEngine(ruleset_path)
        self.report_generator = ReportGenerator()

    async def analyze(
        self,
        job_id: str,
        pdf_path: str,
        config: Dict[str, Any],
        progress_callback: Optional[Callable] = None
    ) -> ComplianceReport:
        """
        Run complete analysis pipeline

        Args:
            job_id: Job ID
            pdf_path: Path to PDF file
            config: Analysis configuration
            progress_callback: Optional callback(stage, progress_pct)

        Returns:
            ComplianceReport
        """

        # Stage 1: Ingest PDF
        if progress_callback:
            progress_callback("Ingesting PDF", 10)

        pdf_doc = self.pdf_ingestion.ingest_pdf(
            pdf_path,
            dpi=config.get("dpi", 800)
        )

        # Stage 2: Extract vectors and text
        if progress_callback:
            progress_callback("Extracting vectors and text", 25)

        all_walls = []
        all_text_boxes = []

        for page in pdf_doc.pages:
            vectors, text_boxes = self.vector_extractor.extract_vectors_and_text(
                pdf_path,
                page.index
            )

            # Detect walls from vectors
            walls = self.vector_extractor.detect_lines_and_walls(
                vectors,
                page.width_mm,
                page.height_mm
            )

            # Convert to Wall objects
            for i, wall_data in enumerate(walls):
                wall = Wall(
                    id=f"{page.id}_wall_{i}",
                    page_id=page.id,
                    bbox=self._compute_bbox(wall_data["start"], wall_data["end"]),
                    thickness_mm=wall_data["thickness_mm"],
                    start_point=wall_data["start"],
                    end_point=wall_data["end"],
                    length_mm=wall_data["length_mm"]
                )
                all_walls.append(wall)

            all_text_boxes.extend(text_boxes)

        # Stage 3: Build geometry graph
        if progress_callback:
            progress_callback("Building geometry graph", 40)

        # Build rooms from walls
        rooms = self.geometry_builder.build_from_walls(
            all_walls,
            pdf_doc.pages[0].width_mm,
            pdf_doc.pages[0].height_mm
        )

        # For demo purposes, create mock parcels and buildings
        # In production, these would be detected from the plan
        parcels = self._create_mock_parcels(pdf_doc.pages[0])
        buildings = self._create_mock_buildings(rooms, parcels)

        # Assign rooms to buildings
        self.geometry_builder.rooms = rooms
        self.geometry_builder.parcels = parcels
        self.geometry_builder.buildings = buildings
        self.geometry_builder.assign_rooms_to_buildings()

        # Stage 4: Vision detection (if enabled)
        openings = []
        if config.get("enable_vision", True):
            if progress_callback:
                progress_callback("Running vision detection", 55)

            # Mock door/window detection
            # In production, would use YOLOv8 or similar
            openings = self._mock_opening_detection()

        # Stage 5: Run compliance rules
        if progress_callback:
            progress_callback("Running compliance checks", 70)

        all_violations = []
        all_metrics = []

        for building in buildings:
            # Find parcel
            parcel = next((p for p in parcels if p.id == building.parcel_id), None)

            if not parcel:
                continue

            # Compute metrics
            metrics = self.rule_engine.compute_building_metrics(
                building,
                parcel
            )

            # Check rules
            violations = self.rule_engine.check_building(
                building,
                parcel,
                metrics,
                page_num=1
            )

            all_violations.extend(violations)

            # Convert metrics to Metric objects
            for metric_name, metric_value in metrics.items():
                metric = Metric(
                    name=metric_name,
                    value=metric_value,
                    unit=self.rule_engine._get_metric_unit(metric_name),
                    entity_id=building.id
                )
                all_metrics.append(metric)

        # Stage 6: Generate report
        if progress_callback:
            progress_callback("Generating report", 90)

        report = self.report_generator.generate_report(
            job_id=job_id,
            pdf_id=pdf_doc.id,
            violations=all_violations,
            metrics=all_metrics,
            buildings=buildings,
            parcels=parcels,
            rooms=rooms,
            page_count=pdf_doc.page_count
        )

        if progress_callback:
            progress_callback("Completed", 100)

        return report

    def _compute_bbox(self, start: List[float], end: List[float]):
        """Compute bounding box from line endpoints"""
        from models.schema import BBox

        return BBox(
            x_min=min(start[0], end[0]),
            y_min=min(start[1], end[1]),
            x_max=max(start[0], end[0]),
            y_max=max(start[1], end[1])
        )

    def _create_mock_parcels(self, page) -> List[Parcel]:
        """Create mock parcels for demo"""
        from models.schema import ZoneType

        # Create a single parcel covering the page
        parcel = Parcel(
            id="parcel_1",
            area_m2=600.0,  # 600 m² parcel
            perimeter_mm=100000.0,
            polygon_coords=[
                [1000, 1000],
                [25000, 1000],
                [25000, 25000],
                [1000, 25000],
                [1000, 1000]
            ],
            zone_type=ZoneType.DEVELOPMENT_RESIDENTIAL
        )

        return [parcel]

    def _create_mock_buildings(self, rooms: List[Room], parcels: List[Parcel]) -> List[Building]:
        """Create mock buildings from rooms"""

        if not rooms:
            # Create a demo building
            building = Building(
                id="building_1",
                parcel_id=parcels[0].id if parcels else "",
                footprint_area_m2=180.0,  # 180 m² footprint
                total_floor_area_m2=360.0,  # 2 floors = 360 m² total
                floor_count=2,
                building_height_m=6.5,  # 6.5 m height
                depth_m=12.0,  # 12 m depth
                polygon_coords=[
                    [5000, 5000],
                    [20000, 5000],
                    [20000, 17000],
                    [5000, 17000],
                    [5000, 5000]
                ],
                front_setback_m=4.0,
                rear_setback_m=3.0,
                side_setback_left_m=2.5,
                side_setback_right_m=2.5
            )

            return [building]

        # Group rooms into buildings (simplified)
        total_area = sum(r.area_m2 for r in rooms)

        building = Building(
            id="building_1",
            parcel_id=parcels[0].id if parcels else "",
            footprint_area_m2=total_area,
            total_floor_area_m2=total_area * 2,  # Assume 2 floors
            floor_count=2,
            building_height_m=6.5,
            depth_m=12.0,
            polygon_coords=rooms[0].polygon_coords if rooms else [],
            front_setback_m=4.0,
            rear_setback_m=3.0,
            side_setback_left_m=2.5,
            side_setback_right_m=2.5,
            room_ids=[r.id for r in rooms]
        )

        return [building]

    def _mock_opening_detection(self) -> List[Opening]:
        """Mock door/window detection"""

        # In production, would use vision model
        openings = [
            Opening(
                id="door_1",
                page_id="",
                bbox=self._compute_bbox([10000, 10000], [11000, 10000]),
                opening_type="door",
                width_mm=900,
                clear_width_mm=800,
                confidence=0.95
            )
        ]

        return openings
