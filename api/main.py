"""
FastAPI Gateway for Architectural Plan Analyzer
"""
from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
import uuid
import shutil
from pathlib import Path

from models.schema import Job, JobState, ComplianceReport
from workers.orchestrator import AnalysisOrchestrator


app = FastAPI(
    title="Architectural Plan Compliance Analyzer",
    description="Turkish Building Code Compliance Analysis Engine",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory job storage (in production: use Redis/database)
jobs: Dict[str, Job] = {}
reports: Dict[str, ComplianceReport] = {}

# Storage paths
UPLOAD_DIR = Path("./storage/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Orchestrator
orchestrator = AnalysisOrchestrator(
    ruleset_path="./rules/turkish_building_codes.yaml"
)


# Request/Response models
class AnalyzeRequest(BaseModel):
    """Analysis request configuration"""
    dpi: int = 800
    enable_vision: bool = True
    enable_vector: bool = True
    enable_ocr: bool = True
    ruleset_id: str = "turkish_building_codes"


class JobResponse(BaseModel):
    """Job status response"""
    job_id: str
    pdf_id: str
    state: JobState
    current_stage: Optional[str] = None
    progress_pct: float = 0.0
    errors: List[str] = []
    report_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# Endpoints

@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "service": "Architectural Plan Compliance Analyzer",
        "version": "1.0.0",
        "status": "operational",
        "building_codes": "Turkish Building Codes - Gülbahçe Mahallesi & Karapınar Mevkii"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "jobs_in_queue": len([j for j in jobs.values() if j.state in [JobState.PENDING, JobState.INGESTING]])
    }


@app.post("/analyze")
async def analyze_pdf(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    dpi: int = 800,
    enable_vision: bool = True,
    enable_vector: bool = True,
    enable_ocr: bool = True
):
    """
    Upload PDF and start compliance analysis

    Args:
        file: PDF file to analyze
        dpi: Rendering DPI (default 800)
        enable_vision: Enable vision-based detection
        enable_vector: Enable vector extraction
        enable_ocr: Enable OCR for text

    Returns:
        Job ID and status
    """

    # Validate file
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="File must be a PDF")

    # Generate IDs
    job_id = f"job_{uuid.uuid4().hex[:12]}"
    pdf_id = f"pdf_{uuid.uuid4().hex[:12]}"

    # Save uploaded file
    upload_path = UPLOAD_DIR / f"{pdf_id}.pdf"
    with open(upload_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Create job
    job = Job(
        id=job_id,
        pdf_id=pdf_id,
        state=JobState.PENDING,
        created_at=datetime.now(),
        updated_at=datetime.now(),
        dpi=dpi,
        enable_vision=enable_vision,
        enable_vector=enable_vector,
        enable_ocr=enable_ocr
    )

    jobs[job_id] = job

    # Start analysis in background
    background_tasks.add_task(
        run_analysis,
        job_id=job_id,
        pdf_path=str(upload_path),
        config={
            "dpi": dpi,
            "enable_vision": enable_vision,
            "enable_vector": enable_vector,
            "enable_ocr": enable_ocr
        }
    )

    return {
        "job_id": job_id,
        "pdf_id": pdf_id,
        "status": "queued",
        "message": "Analysis started. Use GET /jobs/{job_id} to check status."
    }


@app.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job_status(job_id: str):
    """
    Get analysis job status

    Args:
        job_id: Job ID

    Returns:
        Job status and progress
    """

    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = jobs[job_id]

    return JobResponse(
        job_id=job.id,
        pdf_id=job.pdf_id,
        state=job.state,
        current_stage=job.current_stage,
        progress_pct=job.progress_pct,
        errors=job.errors,
        report_id=job.report_id,
        created_at=job.created_at,
        updated_at=job.updated_at
    )


@app.get("/reports/{job_id}")
async def get_report(job_id: str, format: str = "json"):
    """
    Get compliance report

    Args:
        job_id: Job ID
        format: Report format (json, html, pdf)

    Returns:
        Compliance report
    """

    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = jobs[job_id]

    if job.state != JobState.COMPLETED:
        raise HTTPException(status_code=400, detail=f"Job not completed. Current state: {job.state}")

    if not job.report_id or job.report_id not in reports:
        raise HTTPException(status_code=404, detail="Report not found")

    report = reports[job.report_id]

    if format == "json":
        # Return JSON
        if report.json_report_uri:
            return FileResponse(
                report.json_report_uri,
                media_type="application/json",
                filename=f"report_{job_id}.json"
            )
        else:
            return report.dict()

    elif format == "html":
        # Return HTML
        if report.html_report_uri:
            return FileResponse(
                report.html_report_uri,
                media_type="text/html",
                filename=f"report_{job_id}.html"
            )
        else:
            raise HTTPException(status_code=404, detail="HTML report not available")

    elif format == "pdf":
        # Return PDF report
        if report.pdf_report_uri:
            return FileResponse(
                report.pdf_report_uri,
                media_type="application/pdf",
                filename=f"report_{job_id}.pdf"
            )
        else:
            raise HTTPException(status_code=404, detail="PDF report not available")

    else:
        raise HTTPException(status_code=400, detail="Invalid format. Use: json, html, or pdf")


@app.get("/reports/{job_id}/violations")
async def get_violations(job_id: str):
    """
    Get violations for a job

    Args:
        job_id: Job ID

    Returns:
        List of violations
    """

    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = jobs[job_id]

    if not job.report_id or job.report_id not in reports:
        raise HTTPException(status_code=404, detail="Report not found")

    report = reports[job.report_id]

    return {
        "job_id": job_id,
        "total_violations": len(report.violations),
        "by_severity": report.violation_count_by_severity,
        "violations": [v.dict() for v in report.violations]
    }


@app.get("/reports/{job_id}/summary")
async def get_summary(job_id: str):
    """
    Get summary for a job

    Args:
        job_id: Job ID

    Returns:
        Summary statistics
    """

    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = jobs[job_id]

    if not job.report_id or job.report_id not in reports:
        raise HTTPException(status_code=404, detail="Report not found")

    report = reports[job.report_id]

    return {
        "job_id": job_id,
        "timestamp": report.timestamp.isoformat(),
        "total_pages": report.total_pages,
        "total_parcels": report.total_parcels,
        "total_buildings": report.total_buildings,
        "total_rooms": report.total_rooms,
        "total_violations": len(report.violations),
        "violation_count_by_severity": report.violation_count_by_severity,
        "compliance_by_category": report.compliance_by_category,
        "pass": len(report.violations) == 0
    }


@app.delete("/jobs/{job_id}")
async def delete_job(job_id: str):
    """
    Delete a job and its artifacts

    Args:
        job_id: Job ID

    Returns:
        Success message
    """

    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    job = jobs[job_id]

    # Delete report if exists
    if job.report_id and job.report_id in reports:
        del reports[job.report_id]

    # Delete job
    del jobs[job_id]

    return {"message": f"Job {job_id} deleted successfully"}


# Background task

async def run_analysis(job_id: str, pdf_path: str, config: Dict[str, Any]):
    """
    Run analysis pipeline in background

    Args:
        job_id: Job ID
        pdf_path: Path to PDF file
        config: Analysis configuration
    """

    job = jobs[job_id]

    try:
        # Update state
        job.state = JobState.INGESTING
        job.current_stage = "Ingesting PDF"
        job.updated_at = datetime.now()

        # Run orchestrator
        report = await orchestrator.analyze(
            job_id=job_id,
            pdf_path=pdf_path,
            config=config,
            progress_callback=lambda stage, pct: update_job_progress(job_id, stage, pct)
        )

        # Store report
        report_id = f"report_{job_id}"
        reports[report_id] = report

        # Update job
        job.report_id = report_id
        job.state = JobState.COMPLETED
        job.progress_pct = 100.0
        job.updated_at = datetime.now()

    except Exception as e:
        # Handle error
        job.state = JobState.FAILED
        job.errors.append(str(e))
        job.updated_at = datetime.now()


def update_job_progress(job_id: str, stage: str, progress_pct: float):
    """Update job progress"""
    if job_id in jobs:
        job = jobs[job_id]
        job.current_stage = stage
        job.progress_pct = progress_pct
        job.updated_at = datetime.now()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
