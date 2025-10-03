"""
Data models for architectural plan analysis
"""
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from shapely.geometry import Polygon, LineString, Point


class ZoneType(str, Enum):
    """Zone type classifications"""
    TRADITIONAL_SETTLEMENT = "traditional_settlement"
    SETTLED_RESIDENTIAL = "settled_residential"
    DEVELOPMENT_RESIDENTIAL = "development_residential"
    COMMERCIAL = "commercial"
    COMMERCIAL_RESIDENTIAL = "commercial_residential"
    HOTEL = "hotel"
    DAILY_FACILITY = "daily_facility"
    MUNICIPALITY_SERVICE = "municipality_service"
    OFFICIAL_INSTITUTION = "official_institution"
    RELIGIOUS = "religious"
    SOCIAL_FACILITY = "social_facility"
    CULTURAL_FACILITY = "cultural_facility"
    EDUCATION = "education"
    HEALTH = "health"


class ConstructionOrder(str, Enum):
    """Construction order types"""
    A2 = "A-2"  # Ayrık Nizam (Detached)
    B2 = "B-2"  # Bitişik Nizam (Attached)


class Severity(str, Enum):
    """Violation severity levels"""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


# Geometry Models
class BBox(BaseModel):
    """Bounding box in mm"""
    x_min: float
    y_min: float
    x_max: float
    y_max: float

    @property
    def width(self) -> float:
        return self.x_max - self.x_min

    @property
    def height(self) -> float:
        return self.y_max - self.y_min


class GeometryBase(BaseModel):
    """Base geometry model"""
    id: str
    page_id: str
    bbox: BBox
    confidence: float = 1.0
    layer: Optional[str] = None
    evidence_uri: Optional[str] = None


class TextBox(GeometryBase):
    """Detected text with location"""
    text: str
    font: Optional[str] = None
    font_size: Optional[float] = None


class VectorPath(GeometryBase):
    """Vector path (line, arc, polygon)"""
    path_type: str  # line, arc, polygon, polyline
    coordinates: List[List[float]]
    width_mm: Optional[float] = None
    color: Optional[str] = None


class Detection(GeometryBase):
    """Vision model detection"""
    class_name: str
    score: float


class Wall(GeometryBase):
    """Wall segment"""
    thickness_mm: float
    start_point: List[float]
    end_point: List[float]
    length_mm: float


class Opening(GeometryBase):
    """Door or window"""
    opening_type: str  # door, window
    width_mm: float
    height_mm: Optional[float] = None
    swing_direction: Optional[float] = None  # degrees
    clear_width_mm: Optional[float] = None


class Room(GeometryBase):
    """Room polygon"""
    name: Optional[str] = None
    room_type: Optional[str] = None
    area_m2: float
    perimeter_mm: float
    door_ids: List[str] = []
    window_ids: List[str] = []
    polygon_coords: List[List[float]]


class Parcel(BaseModel):
    """Land parcel"""
    id: str
    area_m2: float
    perimeter_mm: float
    polygon_coords: List[List[float]]
    zone_type: Optional[ZoneType] = None
    street_frontage_mm: Optional[float] = None


class Building(BaseModel):
    """Building footprint and metadata"""
    id: str
    parcel_id: str
    footprint_area_m2: float
    total_floor_area_m2: float
    floor_count: int
    building_height_m: float
    depth_m: Optional[float] = None  # Building depth
    polygon_coords: List[List[float]]

    # Setbacks
    front_setback_m: Optional[float] = None
    rear_setback_m: Optional[float] = None
    side_setback_left_m: Optional[float] = None
    side_setback_right_m: Optional[float] = None

    # Rooms
    room_ids: List[str] = []


# Page and Document Models
class Page(BaseModel):
    """PDF page metadata"""
    id: str
    pdf_id: str
    index: int
    dpi: int
    width_mm: float
    height_mm: float
    raster_uri: Optional[str] = None
    tile_uris: List[str] = []


class PDFDocument(BaseModel):
    """PDF document metadata"""
    id: str
    filename: str
    hash: str
    page_count: int
    upload_timestamp: datetime
    file_uri: str
    pages: List[Page] = []


# Analysis Results
class Metric(BaseModel):
    """Measured metric"""
    name: str
    value: float
    unit: str
    entity_id: str  # Building, parcel, room, etc.
    evidence_uri: Optional[str] = None


class Violation(BaseModel):
    """Code violation"""
    id: str
    rule_code: str
    title: str
    severity: Severity
    measured_value: Optional[float] = None
    required_value: Optional[float] = None
    operator: Optional[str] = None  # gte, lte, eq
    unit: Optional[str] = None
    location_page: int
    location_bbox: Optional[BBox] = None
    entity_id: str
    entity_type: str  # building, parcel, room, etc.
    evidence_uri: Optional[str] = None
    details: Dict[str, Any] = {}
    explanation: Optional[str] = None


class ComplianceReport(BaseModel):
    """Final compliance analysis report"""
    job_id: str
    pdf_id: str
    timestamp: datetime

    # Summary stats
    total_pages: int
    total_parcels: int
    total_buildings: int
    total_rooms: int

    # Violations
    violations: List[Violation] = []
    violation_count_by_severity: Dict[str, int] = {}

    # Metrics
    metrics: List[Metric] = []

    # Pass/fail by category
    compliance_by_category: Dict[str, Dict[str, Any]] = {}

    # File references
    json_report_uri: Optional[str] = None
    pdf_report_uri: Optional[str] = None
    html_report_uri: Optional[str] = None

    # Signature
    report_hash: Optional[str] = None
    signed: bool = False


# Job State
class JobState(str, Enum):
    """Job processing state"""
    PENDING = "pending"
    INGESTING = "ingesting"
    EXTRACTING_VECTOR = "extracting_vector"
    EXTRACTING_TEXT = "extracting_text"
    DETECTING_VISION = "detecting_vision"
    FUSING_LAYERS = "fusing_layers"
    BUILDING_GEOMETRY = "building_geometry"
    RUNNING_RULES = "running_rules"
    GENERATING_REPORT = "generating_report"
    COMPLETED = "completed"
    FAILED = "failed"


class Job(BaseModel):
    """Analysis job"""
    id: str
    pdf_id: str
    state: JobState = JobState.PENDING
    current_stage: Optional[str] = None
    progress_pct: float = 0.0

    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None

    # Configuration
    ruleset_id: str = "turkish_building_codes"
    dpi: int = 800
    enable_vision: bool = True
    enable_vector: bool = True
    enable_ocr: bool = True

    # Errors
    errors: List[str] = []

    # Results
    report_id: Optional[str] = None


# Tool schemas for Agent
class ToolResult(BaseModel):
    """Tool execution result"""
    tool_name: str
    success: bool
    data: Dict[str, Any] = {}
    error: Optional[str] = None
    evidence_uri: Optional[str] = None


class AgentMessage(BaseModel):
    """Agent communication message"""
    job_id: str
    timestamp: datetime
    message_type: str  # tool_call, tool_result, state_change
    content: Dict[str, Any]
