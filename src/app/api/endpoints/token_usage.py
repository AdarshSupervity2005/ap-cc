# src/app/api/endpoints/token_usage.py
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session
from typing import Optional, Dict, Any

from app.api.dependencies import get_db
from app.db import models
from app.api.dependencies import get_current_user
from app.utils.token_tracker import token_tracker

router = APIRouter()


@router.get("/summary", response_model=Dict[str, Any])
async def get_token_usage_summary(
    current_user: models.User = Depends(get_current_user),
):
    """Get overall token usage summary across all jobs."""
    try:
        summary = token_tracker.get_summary()
        return summary
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving token usage summary: {str(e)}")


@router.get("/job/{job_id}", response_model=Dict[str, Any])
async def get_job_token_usage(
    job_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get detailed token usage for a specific job."""
    try:
        # Verify job exists and user has access
        job = db.query(models.Job).filter_by(id=job_id).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        
        token_usage = token_tracker.get_job_token_usage(job_id)
        if not token_usage:
            return {
                "job_id": job_id,
                "message": "No token usage data found for this job",
                "operations": [],
                "summary": {
                    "total_input_tokens": 0,
                    "total_output_tokens": 0,
                    "total_tokens": 0,
                    "operations_count": 0,
                    "files_processed": []
                }
            }
        
        return token_usage
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving job token usage: {str(e)}")


@router.get("/job/{job_id}/files", response_model=Dict[str, Any])
async def get_job_token_usage_by_files(
    job_id: int,
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get token usage for a specific job, grouped by files."""
    try:
        # Verify job exists and user has access
        job = db.query(models.Job).filter_by(id=job_id).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        
        token_usage = token_tracker.get_job_token_usage(job_id)
        if not token_usage:
            return {
                "job_id": job_id,
                "message": "No token usage data found for this job",
                "files": {}
            }
        
        # Group operations by filename
        files_usage = {}
        for operation in token_usage.get("operations", []):
            filename = operation["filename"]
            if filename not in files_usage:
                files_usage[filename] = {
                    "filename": filename,
                    "total_input_tokens": 0,
                    "total_output_tokens": 0,
                    "total_tokens": 0,
                    "operations": []
                }
            
            files_usage[filename]["total_input_tokens"] += operation["token_usage"]["input_tokens"]
            files_usage[filename]["total_output_tokens"] += operation["token_usage"]["output_tokens"]
            files_usage[filename]["total_tokens"] += operation["token_usage"]["total_tokens"]
            files_usage[filename]["operations"].append(operation)
        
        return {
            "job_id": job_id,
            "files": files_usage,
            "summary": token_usage.get("summary", {})
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving job token usage by files: {str(e)}")


@router.get("/operations/{operation_type}", response_model=Dict[str, Any])
async def get_token_usage_by_operation_type(
    operation_type: str,
    current_user: models.User = Depends(get_current_user),
):
    """Get token usage statistics for a specific operation type across all jobs."""
    try:
        summary = token_tracker.get_summary()
        
        # Filter operations by type from all jobs
        operation_stats = {
            "operation_type": operation_type,
            "total_input_tokens": 0,
            "total_output_tokens": 0,
            "total_tokens": 0,
            "operation_count": 0,
            "jobs": []
        }
        
        for job_id, job_info in summary.get("jobs", {}).items():
            job_token_usage = token_tracker.get_job_token_usage(int(job_id))
            if job_token_usage:
                job_operations = [
                    op for op in job_token_usage.get("operations", [])
                    if op["operation_type"] == operation_type
                ]
                
                if job_operations:
                    job_total_input = sum(op["token_usage"]["input_tokens"] for op in job_operations)
                    job_total_output = sum(op["token_usage"]["output_tokens"] for op in job_operations)
                    job_total_tokens = sum(op["token_usage"]["total_tokens"] for op in job_operations)
                    
                    operation_stats["total_input_tokens"] += job_total_input
                    operation_stats["total_output_tokens"] += job_total_output
                    operation_stats["total_tokens"] += job_total_tokens
                    operation_stats["operation_count"] += len(job_operations)
                    
                    operation_stats["jobs"].append({
                        "job_id": int(job_id),
                        "operations_count": len(job_operations),
                        "total_input_tokens": job_total_input,
                        "total_output_tokens": job_total_output,
                        "total_tokens": job_total_tokens
                    })
        
        return operation_stats
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error retrieving operation token usage: {str(e)}") 