"""
Rule engine for building code compliance checking
"""
import yaml
from pathlib import Path
from typing import List, Dict, Any, Optional
from pydantic import BaseModel
import operator as op

from models.schema import (
    Building, Parcel, Room, Violation, Metric,
    Severity, ZoneType, BBox
)


class RuleCheck(BaseModel):
    """Rule check definition"""
    metric: str
    operator: str  # gte, lte, eq, gt, lt
    value: float


class ApplicabilityCondition(BaseModel):
    """Rule applicability conditions"""
    zone_type: Optional[List[str]] = None
    construction_order: Optional[str] = None
    condition: Optional[str] = None


class ComplianceRule(BaseModel):
    """Single compliance rule"""
    rule_code: str
    title: str
    severity: str
    applicability: ApplicabilityCondition
    check: RuleCheck
    evidence: Dict[str, str]


class ZoneDefinition(BaseModel):
    """Zone type definition with parameters"""
    code: str
    name: str
    far: Optional[float] = None
    taks: Optional[float] = None
    kaks: Optional[float] = None
    max_floors: Optional[int] = None
    max_height_m: Optional[float] = None
    min_parcel_m2: Optional[float] = None
    min_parcel_existing_m2: Optional[float] = None
    min_parcel_new_m2: Optional[float] = None
    construction_order: Optional[str] = None
    setbacks: Optional[Dict[str, Any]] = None
    notes: Optional[List[str]] = None


class RuleEngine:
    """
    Rule engine for checking architectural plans against building codes
    """

    OPERATORS = {
        'gte': op.ge,
        'lte': op.le,
        'gt': op.gt,
        'lt': op.lt,
        'eq': op.eq,
    }

    def __init__(self, ruleset_path: str):
        """Initialize rule engine with ruleset YAML"""
        self.ruleset_path = Path(ruleset_path)
        self.rules: List[ComplianceRule] = []
        self.zone_types: Dict[str, ZoneDefinition] = {}
        self.general_requirements: List[Dict[str, Any]] = []

        self._load_ruleset()

    def _load_ruleset(self):
        """Load rules from YAML"""
        with open(self.ruleset_path, 'r', encoding='utf-8') as f:
            data = yaml.safe_load(f)

        # Load zone types
        for zone_name, zone_data in data.get('zone_types', {}).items():
            self.zone_types[zone_name] = ZoneDefinition(**zone_data)

        # Load compliance rules
        for rule_data in data.get('compliance_rules', []):
            self.rules.append(ComplianceRule(**rule_data))

        # Load general requirements
        self.general_requirements = data.get('general_requirements', [])

    def check_building(
        self,
        building: Building,
        parcel: Parcel,
        metrics: Dict[str, float],
        page_num: int = 1
    ) -> List[Violation]:
        """
        Check a building against applicable rules

        Args:
            building: Building geometry and metadata
            parcel: Parcel the building sits on
            metrics: Pre-computed metrics for the building
            page_num: Page number for evidence

        Returns:
            List of violations found
        """
        violations = []

        # Filter applicable rules based on zone type
        applicable_rules = self._filter_applicable_rules(
            parcel.zone_type,
            building,
            metrics
        )

        for rule in applicable_rules:
            violation = self._check_rule(rule, building, parcel, metrics, page_num)
            if violation:
                violations.append(violation)

        return violations

    def _filter_applicable_rules(
        self,
        zone_type: Optional[ZoneType],
        building: Building,
        metrics: Dict[str, float]
    ) -> List[ComplianceRule]:
        """Filter rules applicable to this building"""
        applicable = []

        zone_type_str = zone_type.value if zone_type else None

        for rule in self.rules:
            # Check zone type applicability
            if rule.applicability.zone_type:
                if zone_type_str not in rule.applicability.zone_type:
                    continue

            # Check condition applicability
            if rule.applicability.condition:
                # Implement condition logic
                if not self._evaluate_condition(
                    rule.applicability.condition,
                    building,
                    metrics
                ):
                    continue

            applicable.append(rule)

        return applicable

    def _evaluate_condition(
        self,
        condition: str,
        building: Building,
        metrics: Dict[str, float]
    ) -> bool:
        """Evaluate applicability condition"""
        # Simple condition evaluation
        # In production, use more sophisticated logic

        if condition == "existing_building":
            # Check if this is an existing building (heuristic)
            return True  # Would check against cadastral records

        elif condition == "new_application":
            return True  # Would check permit status

        elif condition == "no_mezzanine":
            return not metrics.get("has_mezzanine", False)

        elif condition == "has_mezzanine":
            return metrics.get("has_mezzanine", False)

        return True

    def _check_rule(
        self,
        rule: ComplianceRule,
        building: Building,
        parcel: Parcel,
        metrics: Dict[str, float],
        page_num: int
    ) -> Optional[Violation]:
        """Check a single rule and return violation if failed"""

        # Get the metric value
        metric_value = self._get_metric_value(
            rule.check.metric,
            building,
            parcel,
            metrics
        )

        if metric_value is None:
            # Metric not available
            return None

        # Apply the operator
        operator_func = self.OPERATORS.get(rule.check.operator)
        if not operator_func:
            return None

        passes = operator_func(metric_value, rule.check.value)

        if not passes:
            # Create violation
            violation = Violation(
                id=f"v_{building.id}_{rule.rule_code}",
                rule_code=rule.rule_code,
                title=rule.title,
                severity=Severity(rule.severity),
                measured_value=metric_value,
                required_value=rule.check.value,
                operator=rule.check.operator,
                unit=self._get_metric_unit(rule.check.metric),
                location_page=page_num,
                location_bbox=self._get_building_bbox(building),
                entity_id=building.id,
                entity_type="building",
                explanation=self._generate_explanation(
                    rule, metric_value, rule.check.value, rule.check.operator
                )
            )

            return violation

        return None

    def _get_metric_value(
        self,
        metric_name: str,
        building: Building,
        parcel: Parcel,
        metrics: Dict[str, float]
    ) -> Optional[float]:
        """Get metric value from building, parcel, or computed metrics"""

        # Check pre-computed metrics first
        if metric_name in metrics:
            return metrics[metric_name]

        # Check building attributes
        if metric_name == "parcel_area_m2":
            return parcel.area_m2

        elif metric_name == "building_height_m":
            return building.building_height_m

        elif metric_name == "floor_count":
            return float(building.floor_count)

        elif metric_name == "front_setback_m":
            return building.front_setback_m

        elif metric_name == "side_setback_m":
            return min(
                building.side_setback_left_m or 999,
                building.side_setback_right_m or 999
            )

        elif metric_name == "rear_setback_m":
            return building.rear_setback_m

        elif metric_name == "building_depth_m":
            return building.depth_m

        elif metric_name == "taks":
            # Building coverage ratio
            return building.footprint_area_m2 / parcel.area_m2

        elif metric_name == "far":
            # Floor area ratio
            return building.total_floor_area_m2 / parcel.area_m2

        elif metric_name == "kaks":
            # Gross floor area ratio (similar to FAR for Turkish codes)
            return building.total_floor_area_m2 / parcel.area_m2

        elif metric_name == "block_length_m":
            # Would need to compute from adjacent buildings
            return metrics.get("block_length_m")

        return None

    def _get_metric_unit(self, metric_name: str) -> str:
        """Get unit for metric"""
        unit_map = {
            "parcel_area_m2": "m²",
            "building_height_m": "m",
            "floor_count": "floors",
            "front_setback_m": "m",
            "side_setback_m": "m",
            "rear_setback_m": "m",
            "building_depth_m": "m",
            "block_length_m": "m",
            "taks": "ratio",
            "far": "ratio",
            "kaks": "ratio",
        }
        return unit_map.get(metric_name, "")

    def _get_building_bbox(self, building: Building) -> BBox:
        """Get bounding box for building"""
        coords = building.polygon_coords
        if not coords:
            return BBox(x_min=0, y_min=0, x_max=0, y_max=0)

        x_coords = [p[0] for p in coords]
        y_coords = [p[1] for p in coords]

        return BBox(
            x_min=min(x_coords),
            y_min=min(y_coords),
            x_max=max(x_coords),
            y_max=max(y_coords)
        )

    def _generate_explanation(
        self,
        rule: ComplianceRule,
        measured: float,
        required: float,
        operator: str
    ) -> str:
        """Generate human-readable explanation of violation"""

        op_text = {
            'gte': 'en az',
            'lte': 'en fazla',
            'gt': 'daha büyük',
            'lt': 'daha küçük',
            'eq': 'eşit',
        }

        op_str = op_text.get(operator, operator)
        unit = self._get_metric_unit(rule.check.metric)

        explanation = (
            f"{rule.title}: Ölçülen değer {measured:.2f} {unit}, "
            f"gerekli değer {op_str} {required:.2f} {unit}"
        )

        return explanation

    def compute_building_metrics(
        self,
        building: Building,
        parcel: Parcel,
        adjacent_buildings: List[Building] = None
    ) -> Dict[str, float]:
        """
        Compute additional metrics for a building

        Returns:
            Dict of metric_name -> value
        """
        metrics = {}

        # TAKS (building coverage ratio)
        metrics['taks'] = building.footprint_area_m2 / parcel.area_m2

        # FAR (floor area ratio)
        metrics['far'] = building.total_floor_area_m2 / parcel.area_m2

        # KAKS (gross floor area ratio)
        metrics['kaks'] = building.total_floor_area_m2 / parcel.area_m2

        # Building depth
        if building.depth_m:
            metrics['building_depth_m'] = building.depth_m

        # Block length (if adjacent buildings provided)
        if adjacent_buildings:
            # Compute total attached building length
            total_length = building.depth_m or 0
            for adj_building in adjacent_buildings:
                if self._is_attached(building, adj_building):
                    total_length += adj_building.depth_m or 0

            metrics['block_length_m'] = total_length

        return metrics

    def _is_attached(self, building1: Building, building2: Building) -> bool:
        """Check if two buildings are attached"""
        # Simplified - would use actual geometry intersection
        # Check if polygons share an edge
        return False  # Placeholder

    def generate_summary(self, violations: List[Violation]) -> Dict[str, Any]:
        """Generate summary statistics from violations"""

        summary = {
            'total_violations': len(violations),
            'by_severity': {},
            'by_category': {},
            'critical_count': 0,
            'high_count': 0,
            'medium_count': 0,
            'low_count': 0,
        }

        for violation in violations:
            # Count by severity
            sev = violation.severity.value
            summary['by_severity'][sev] = summary['by_severity'].get(sev, 0) + 1

            if sev == 'critical':
                summary['critical_count'] += 1
            elif sev == 'high':
                summary['high_count'] += 1
            elif sev == 'medium':
                summary['medium_count'] += 1
            elif sev == 'low':
                summary['low_count'] += 1

            # Count by category (extract from rule code)
            category = violation.rule_code.split('-')[0]
            summary['by_category'][category] = summary['by_category'].get(category, 0) + 1

        summary['pass'] = len(violations) == 0

        return summary
