"""
Geometry graph builder - constructs semantic building model
"""
import networkx as nx
from shapely.geometry import Polygon, LineString, Point, MultiPolygon
from shapely.ops import unary_union, polygonize
from shapely import affinity
from rtree import index
from typing import List, Dict, Tuple, Optional
import numpy as np

from models.schema import Wall, Opening, Room, Parcel, Building


class GeometryGraphBuilder:
    """
    Builds semantic geometry graph from detected primitives
    """

    def __init__(self):
        self.walls: List[Wall] = []
        self.openings: List[Opening] = []
        self.rooms: List[Room] = []
        self.parcels: List[Parcel] = []
        self.buildings: List[Building] = []

        # Spatial index for fast lookups
        self.wall_index = index.Index()
        self.room_index = index.Index()

    def build_from_walls(
        self,
        walls: List[Wall],
        page_width_mm: float,
        page_height_mm: float
    ) -> List[Room]:
        """
        Build room polygons from wall segments

        Args:
            walls: List of wall segments
            page_width_mm: Page width in mm
            page_height_mm: Page height in mm

        Returns:
            List of detected rooms
        """

        self.walls = walls

        # Create line segments from walls
        lines = []
        for wall in walls:
            line = LineString([wall.start_point, wall.end_point])
            lines.append(line)

        # Use polygonize to find enclosed areas
        polygons = list(polygonize(lines))

        # Filter out very small or very large polygons
        min_area_m2 = 1.0  # Minimum 1 m²
        max_area_m2 = 500.0  # Maximum 500 m²

        rooms = []

        for i, poly in enumerate(polygons):
            if not poly.is_valid:
                continue

            area_mm2 = poly.area
            area_m2 = area_mm2 / (1000 * 1000)

            if min_area_m2 <= area_m2 <= max_area_m2:
                # Create room
                room = Room(
                    id=f"room_{i}",
                    page_id="",
                    bbox=self._polygon_to_bbox(poly),
                    area_m2=area_m2,
                    perimeter_mm=poly.length,
                    polygon_coords=list(poly.exterior.coords),
                    confidence=0.8
                )
                rooms.append(room)

        self.rooms = rooms
        return rooms

    def detect_parcels(
        self,
        parcel_boundaries: List[LineString],
        zone_labels: Dict[str, str]
    ) -> List[Parcel]:
        """
        Detect land parcels from boundary lines and zone labels

        Args:
            parcel_boundaries: Parcel boundary lines
            zone_labels: Map of location -> zone type

        Returns:
            List of parcels
        """

        # Polygonize parcel boundaries
        polygons = list(polygonize(parcel_boundaries))

        parcels = []

        for i, poly in enumerate(polygons):
            if not poly.is_valid:
                continue

            area_mm2 = poly.area
            area_m2 = area_mm2 / (1000 * 1000)

            # Find zone label for this parcel
            centroid = poly.centroid
            zone_type = self._find_zone_at_point(centroid, zone_labels)

            parcel = Parcel(
                id=f"parcel_{i}",
                area_m2=area_m2,
                perimeter_mm=poly.length,
                polygon_coords=list(poly.exterior.coords),
                zone_type=zone_type
            )

            parcels.append(parcel)

        self.parcels = parcels
        return parcels

    def detect_buildings(
        self,
        building_footprints: List[Polygon],
        floor_counts: Optional[List[int]] = None,
        building_heights: Optional[List[float]] = None
    ) -> List[Building]:
        """
        Create building records from footprints

        Args:
            building_footprints: Building outline polygons
            floor_counts: Number of floors per building
            building_heights: Heights in meters

        Returns:
            List of buildings
        """

        buildings = []

        for i, poly in enumerate(building_footprints):
            if not poly.is_valid:
                continue

            area_mm2 = poly.area
            footprint_m2 = area_mm2 / (1000 * 1000)

            floors = floor_counts[i] if floor_counts and i < len(floor_counts) else 1
            height_m = building_heights[i] if building_heights and i < len(building_heights) else 3.0 * floors

            total_area_m2 = footprint_m2 * floors

            # Find which parcel this building is in
            centroid = poly.centroid
            parcel_id = self._find_parcel_at_point(centroid)

            # Compute setbacks (requires parcel boundary)
            setbacks = self._compute_setbacks(poly, parcel_id)

            # Compute building depth
            depth_m = self._compute_building_depth(poly)

            building = Building(
                id=f"building_{i}",
                parcel_id=parcel_id or "",
                footprint_area_m2=footprint_m2,
                total_floor_area_m2=total_area_m2,
                floor_count=floors,
                building_height_m=height_m,
                depth_m=depth_m,
                polygon_coords=list(poly.exterior.coords),
                **setbacks
            )

            buildings.append(building)

        self.buildings = buildings
        return buildings

    def assign_rooms_to_buildings(self):
        """Assign detected rooms to buildings"""

        for room in self.rooms:
            room_poly = Polygon(room.polygon_coords)
            room_centroid = room_poly.centroid

            # Find which building contains this room
            for building in self.buildings:
                building_poly = Polygon(building.polygon_coords)

                if building_poly.contains(room_centroid):
                    building.room_ids.append(room.id)
                    break

    def detect_openings_in_walls(
        self,
        detected_doors: List[Dict],
        detected_windows: List[Dict]
    ) -> List[Opening]:
        """
        Snap detected doors/windows to walls and create openings

        Args:
            detected_doors: Door detections from vision model
            detected_windows: Window detections from vision model

        Returns:
            List of openings
        """

        openings = []

        # Process doors
        for i, door in enumerate(detected_doors):
            bbox = door.get("bbox")  # [x, y, w, h]
            score = door.get("score", 0.0)

            # Find closest wall
            door_center = Point(bbox[0] + bbox[2]/2, bbox[1] + bbox[3]/2)
            closest_wall = self._find_closest_wall(door_center)

            if closest_wall:
                width_mm = bbox[2]

                opening = Opening(
                    id=f"door_{i}",
                    page_id="",
                    bbox=self._list_to_bbox(bbox),
                    opening_type="door",
                    width_mm=width_mm,
                    clear_width_mm=width_mm - 100,  # Estimate frame thickness
                    confidence=score
                )

                openings.append(opening)

        # Process windows
        for i, window in enumerate(detected_windows):
            bbox = window.get("bbox")
            score = window.get("score", 0.0)

            width_mm = bbox[2]

            opening = Opening(
                id=f"window_{i}",
                page_id="",
                bbox=self._list_to_bbox(bbox),
                opening_type="window",
                width_mm=width_mm,
                confidence=score
            )

            openings.append(opening)

        self.openings = openings
        return openings

    def build_egress_graph(self) -> nx.Graph:
        """
        Build egress graph connecting rooms via doors

        Returns:
            NetworkX graph with rooms as nodes, doors as edges
        """

        G = nx.Graph()

        # Add rooms as nodes
        for room in self.rooms:
            G.add_node(room.id, **room.dict())

        # Add doors as edges
        for opening in self.openings:
            if opening.opening_type != "door":
                continue

            # Find which rooms this door connects
            door_poly = self._bbox_to_polygon(opening.bbox)
            door_centroid = door_poly.centroid

            connected_rooms = []

            for room in self.rooms:
                room_poly = Polygon(room.polygon_coords)

                # Check if door is on room boundary
                if room_poly.exterior.distance(door_centroid) < 500:  # 500mm threshold
                    connected_rooms.append(room.id)

            # Connect rooms if door connects exactly 2 rooms
            if len(connected_rooms) == 2:
                G.add_edge(
                    connected_rooms[0],
                    connected_rooms[1],
                    door_id=opening.id,
                    door_width_mm=opening.width_mm
                )

        return G

    # Helper methods

    def _polygon_to_bbox(self, poly: Polygon):
        """Convert shapely polygon to BBox"""
        from models.schema import BBox
        bounds = poly.bounds  # (minx, miny, maxx, maxy)
        return BBox(x_min=bounds[0], y_min=bounds[1], x_max=bounds[2], y_max=bounds[3])

    def _list_to_bbox(self, bbox_list: List[float]):
        """Convert [x, y, w, h] to BBox"""
        from models.schema import BBox
        return BBox(
            x_min=bbox_list[0],
            y_min=bbox_list[1],
            x_max=bbox_list[0] + bbox_list[2],
            y_max=bbox_list[1] + bbox_list[3]
        )

    def _bbox_to_polygon(self, bbox):
        """Convert BBox to polygon"""
        return Polygon([
            (bbox.x_min, bbox.y_min),
            (bbox.x_max, bbox.y_min),
            (bbox.x_max, bbox.y_max),
            (bbox.x_min, bbox.y_max)
        ])

    def _find_zone_at_point(self, point: Point, zone_labels: Dict) -> Optional[str]:
        """Find zone label at point"""
        # Simplified - would use spatial lookup
        return None

    def _find_parcel_at_point(self, point: Point) -> Optional[str]:
        """Find which parcel contains point"""
        for parcel in self.parcels:
            poly = Polygon(parcel.polygon_coords)
            if poly.contains(point):
                return parcel.id
        return None

    def _find_closest_wall(self, point: Point) -> Optional[Wall]:
        """Find closest wall to point"""
        min_dist = float('inf')
        closest = None

        for wall in self.walls:
            wall_line = LineString([wall.start_point, wall.end_point])
            dist = wall_line.distance(point)

            if dist < min_dist:
                min_dist = dist
                closest = wall

        return closest

    def _compute_setbacks(self, building_poly: Polygon, parcel_id: Optional[str]) -> Dict:
        """Compute building setbacks from parcel boundary"""

        setbacks = {
            "front_setback_m": None,
            "rear_setback_m": None,
            "side_setback_left_m": None,
            "side_setback_right_m": None
        }

        if not parcel_id:
            return setbacks

        # Find parcel
        parcel = None
        for p in self.parcels:
            if p.id == parcel_id:
                parcel = p
                break

        if not parcel:
            return setbacks

        parcel_poly = Polygon(parcel.polygon_coords)

        # Compute minimum distance from building to parcel boundary
        min_dist = building_poly.exterior.distance(parcel_poly.exterior)

        # For simplicity, use min distance for all setbacks
        # In production, would compute per-side
        setbacks["front_setback_m"] = min_dist / 1000
        setbacks["rear_setback_m"] = min_dist / 1000
        setbacks["side_setback_left_m"] = min_dist / 1000
        setbacks["side_setback_right_m"] = min_dist / 1000

        return setbacks

    def _compute_building_depth(self, building_poly: Polygon) -> float:
        """
        Compute building depth (perpendicular to street frontage)

        For simplicity, use the minimum bounding rectangle's minor axis
        """

        # Get minimum rotated rectangle
        min_rect = building_poly.minimum_rotated_rectangle

        # Get rectangle dimensions
        coords = list(min_rect.exterior.coords)

        # Compute edge lengths
        edge1 = np.linalg.norm(np.array(coords[0]) - np.array(coords[1]))
        edge2 = np.linalg.norm(np.array(coords[1]) - np.array(coords[2]))

        # Depth is the shorter dimension
        depth_mm = min(edge1, edge2)
        depth_m = depth_mm / 1000

        return depth_m
