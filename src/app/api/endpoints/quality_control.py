# src/app/api/endpoints/quality_control.py
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date

from app.api.dependencies import get_db, get_current_user
from app.db import models, schemas

router = APIRouter()

@router.post("/", response_model=schemas.QualityControlReport, status_code=201)
def create_quality_control_report(
    report: schemas.QualityControlReportCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Creates a new Quality Control report.
    """
    db_report = models.QualityControlReport(
        rr_number=report.rr_number,
        actual_gcv=report.actual_gcv,
        analysis_data=report.analysis_data
    )
    db.add(db_report)
    db.commit()
    db.refresh(db_report)
    return db_report

@router.get("/", response_model=List[schemas.QualityControlReport])
def get_all_quality_control_reports(
    start_date: Optional[date] = Query(None, description="Filter for reports on or after this date"),
    end_date: Optional[date] = Query(None, description="Filter for reports on or before this date"),
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Retrieves a list of Quality Control reports with optional filtering.
    """
    query = db.query(models.QualityControlReport)
        
    if start_date:
        query = query.filter(models.QualityControlReport.created_at >= start_date)
        
    if end_date:
        query = query.filter(models.QualityControlReport.created_at <= end_date)
        
    reports = query.order_by(models.QualityControlReport.created_at.desc()).offset(skip).limit(limit).all()
    
    return reports

@router.get("/{report_id}", response_model=schemas.QualityControlReport)
def get_quality_control_report_by_id(
    report_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Retrieves a single Quality Control report by its unique RR number.
    """
    report = db.query(models.QualityControlReport).filter(models.QualityControlReport.rr_number == report_id).first()
    
    if not report:
        raise HTTPException(status_code=404, detail=f"Quality Control Report with RR number '{report_id}' not found.")
        
    return report 