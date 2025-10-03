"""
AI Agent using OpenAI GPT for intelligent orchestration and analysis
"""
import os
import json
from typing import List, Dict, Any, Optional, Callable
from openai import OpenAI
from pydantic import BaseModel

from models.schema import (
    Building, Parcel, Room, Violation,
    JobState, ZoneType
)


class ToolCall(BaseModel):
    """Tool call from AI agent"""
    tool_name: str
    arguments: Dict[str, Any]


class AgentResponse(BaseModel):
    """Response from AI agent"""
    message: str
    tool_calls: List[ToolCall] = []
    needs_review: bool = False
    confidence: float = 1.0


class ArchitecturalPlanAgent:
    """
    AI Agent for orchestrating architectural plan analysis
    Uses OpenAI GPT-5 Nano for intelligent decision making
    """

    SYSTEM_PROMPT = """You are an expert architectural plan analysis orchestrator for Turkish building codes.

Your role:
1. Coordinate the analysis pipeline: PDF ingestion → extraction → geometry detection → compliance checking
2. NEVER infer or guess geometry - always obtain it via tools
3. Normalize all measurements to millimeters (mm)
4. Attach evidence URIs for every claim
5. Prefer vector extraction when available; use raster/vision only when needed
6. Flag uncertain findings with needs_review=true

Available tools:
- INGEST_PDF: Process PDF and create page tiles
- EXTRACT_VECTOR: Extract vector paths and text from PDF
- DETECT_GEOMETRY: Detect walls, rooms, parcels, buildings
- COMPUTE_METRICS: Calculate FAR, TAKS, setbacks, etc.
- CHECK_COMPLIANCE: Run building code rules
- GENERATE_REPORT: Create final compliance report

Guidelines for Turkish Building Codes (Gülbahçe Mahallesi & Karapınar):
- Development Residential (GKA): FAR≤0.40, 2 floors, setbacks 5m/3m/h÷2
- Settled Residential (MKA): TAKS≤0.40, H≤7m, min parcel 300-500m²
- Traditional (GDKY): B-2 attached, depth 7-22m, block≤70m
- Commercial (TİC): FAR≤0.60, 2 floors
- Hotel (OTEL): TAKS≤0.45, KAKS≤0.90, 3 floors

Always provide:
- Clear stage descriptions for user visibility
- Evidence references for violations
- Turkish language explanations for violations
- Confidence scores for uncertain measurements
"""

    def __init__(self, api_key: Optional[str] = None):
        """Initialize AI agent with OpenAI API"""
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = os.getenv("OPENAI_MODEL", "gpt-4-turbo-preview")

        if not self.api_key:
            raise ValueError("OpenAI API key not provided")

        self.client = OpenAI(api_key=self.api_key)
        self.conversation_history: List[Dict[str, str]] = []

    def reset(self):
        """Reset conversation history"""
        self.conversation_history = []

    def plan_analysis(
        self,
        pdf_filename: str,
        page_count: int,
        config: Dict[str, Any]
    ) -> List[str]:
        """
        Ask AI agent to plan the analysis steps

        Args:
            pdf_filename: Name of PDF file
            page_count: Number of pages
            config: Analysis configuration

        Returns:
            List of planned steps
        """

        user_message = f"""Plan analysis for architectural PDF:
- Filename: {pdf_filename}
- Pages: {page_count}
- Config: {json.dumps(config, indent=2)}

Provide a step-by-step analysis plan. Be specific about:
1. Which tools to use in what order
2. What to extract from the PDF
3. How to handle multi-page plans
4. What compliance checks to run
"""

        response = self._call_gpt(user_message)

        # Extract steps from response
        steps = self._parse_steps_from_response(response)

        return steps

    def analyze_stage(
        self,
        stage: str,
        data: Dict[str, Any]
    ) -> AgentResponse:
        """
        Get AI guidance for a specific analysis stage

        Args:
            stage: Current stage (e.g., "vector_extraction", "geometry_detection")
            data: Stage data and context

        Returns:
            Agent response with guidance and tool calls
        """

        user_message = f"""Current analysis stage: {stage}

Context:
{json.dumps(data, indent=2, default=str)}

Provide guidance for this stage:
1. What should we do next?
2. Are there any issues or concerns?
3. What tool calls are needed?
4. Any recommendations?
"""

        response = self._call_gpt(user_message)

        return AgentResponse(
            message=response,
            needs_review=self._check_needs_review(response)
        )

    def explain_violation(
        self,
        violation: Violation,
        building: Building,
        parcel: Parcel,
        zone_rules: Dict[str, Any]
    ) -> str:
        """
        Generate natural language explanation for a violation

        Args:
            violation: Detected violation
            building: Building with violation
            parcel: Parcel containing building
            zone_rules: Zone type rules

        Returns:
            Turkish language explanation
        """

        user_message = f"""Explain this building code violation in Turkish:

Violation:
- Code: {violation.rule_code}
- Title: {violation.title}
- Measured: {violation.measured_value} {violation.unit}
- Required: {violation.operator} {violation.required_value} {violation.unit}

Building:
- Footprint: {building.footprint_area_m2} m²
- Total area: {building.total_floor_area_m2} m²
- Floors: {building.floor_count}
- Height: {building.building_height_m} m
- Setbacks: Front={building.front_setback_m}m, Side={building.side_setback_left_m}m

Parcel:
- Area: {parcel.area_m2} m²
- Zone: {parcel.zone_type}

Zone Rules:
{json.dumps(zone_rules, indent=2)}

Provide:
1. Clear explanation in Turkish (2-3 sentences)
2. Why this is a violation
3. What needs to change to comply
4. Severity justification
"""

        explanation = self._call_gpt(user_message)
        return explanation

    def resolve_ambiguity(
        self,
        context: str,
        options: List[str],
        evidence: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Ask AI to resolve ambiguous cases

        Args:
            context: Description of ambiguity
            options: Possible resolutions
            evidence: Additional evidence

        Returns:
            Resolution with confidence score
        """

        user_message = f"""Resolve this ambiguity:

Context: {context}

Options:
{chr(10).join(f"{i+1}. {opt}" for i, opt in enumerate(options))}

Evidence: {evidence or 'None available'}

Choose the best option and explain why. If uncertain, flag for human review.
Provide confidence score (0-1).
"""

        response = self._call_gpt(user_message)

        return {
            "resolution": response,
            "needs_review": self._check_needs_review(response),
            "confidence": self._extract_confidence(response)
        }

    def generate_recommendations(
        self,
        violations: List[Violation],
        building: Building,
        parcel: Parcel
    ) -> List[str]:
        """
        Generate remediation recommendations

        Args:
            violations: List of violations
            building: Building with violations
            parcel: Parcel info

        Returns:
            List of recommendations in Turkish
        """

        violations_summary = [
            {
                "code": v.rule_code,
                "title": v.title,
                "measured": v.measured_value,
                "required": f"{v.operator} {v.required_value}",
                "severity": v.severity.value
            }
            for v in violations
        ]

        user_message = f"""Generate remediation recommendations in Turkish.

Building violations:
{json.dumps(violations_summary, indent=2)}

Building info:
- Footprint: {building.footprint_area_m2} m²
- Total area: {building.total_floor_area_m2} m²
- Floors: {building.floor_count}

Parcel: {parcel.area_m2} m²

Provide specific, actionable recommendations:
1. How to fix each violation
2. Design alternatives
3. Priority order (critical first)
4. Estimated impact

Output as numbered list in Turkish.
"""

        response = self._call_gpt(user_message)

        # Parse recommendations
        recommendations = self._parse_recommendations(response)

        return recommendations

    def _call_gpt(self, user_message: str) -> str:
        """Call OpenAI GPT API"""

        self.conversation_history.append({
            "role": "user",
            "content": user_message
        })

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    *self.conversation_history
                ],
                temperature=0.3,  # Lower temperature for consistency
                max_tokens=2000
            )

            assistant_message = response.choices[0].message.content

            self.conversation_history.append({
                "role": "assistant",
                "content": assistant_message
            })

            return assistant_message

        except Exception as e:
            return f"Error calling OpenAI API: {str(e)}"

    def _parse_steps_from_response(self, response: str) -> List[str]:
        """Parse analysis steps from GPT response"""
        steps = []

        lines = response.split('\n')
        for line in lines:
            line = line.strip()
            # Look for numbered steps
            if line and (line[0].isdigit() or line.startswith('-') or line.startswith('•')):
                # Clean up the step
                step = line.lstrip('0123456789.-•) ').strip()
                if step:
                    steps.append(step)

        return steps if steps else ["Analyze PDF", "Extract geometry", "Check compliance", "Generate report"]

    def _check_needs_review(self, response: str) -> bool:
        """Check if response indicates need for human review"""
        review_keywords = [
            "uncertain", "unclear", "ambiguous", "needs review",
            "manual review", "human review", "not sure", "unclear",
            "belirsiz", "inceleme gerekli", "emin değil"
        ]

        response_lower = response.lower()
        return any(keyword in response_lower for keyword in review_keywords)

    def _extract_confidence(self, response: str) -> float:
        """Extract confidence score from response"""
        # Look for patterns like "confidence: 0.8" or "güven: 0.8"
        import re

        patterns = [
            r'confidence[:\s]+([0-9.]+)',
            r'güven[:\s]+([0-9.]+)',
            r'certainty[:\s]+([0-9.]+)'
        ]

        for pattern in patterns:
            match = re.search(pattern, response.lower())
            if match:
                try:
                    return float(match.group(1))
                except:
                    pass

        # Default confidence
        return 0.8

    def _parse_recommendations(self, response: str) -> List[str]:
        """Parse recommendations from response"""
        recommendations = []

        lines = response.split('\n')
        for line in lines:
            line = line.strip()
            if line and (line[0].isdigit() or line.startswith('-') or line.startswith('•')):
                rec = line.lstrip('0123456789.-•) ').strip()
                if rec:
                    recommendations.append(rec)

        return recommendations
