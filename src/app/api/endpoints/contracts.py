# src/app/api/endpoints/contracts.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.api.dependencies import get_db, get_current_user
from app.db import models, schemas

router = APIRouter()

@router.get("/", response_model=List[schemas.Contract])
def get_all_contracts(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Retrieves a list of all contracts.
    TODO: Add permission checks if necessary.
    """
    contracts = db.query(models.Contract).order_by(models.Contract.effective_date.desc()).offset(skip).limit(limit).all()
    return contracts

@router.get("/{contract_id}", response_model=schemas.Contract)
def get_contract_by_id(
    contract_id: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Retrieves a single contract by its contract_id.
    """
    contract = db.query(models.Contract).filter(models.Contract.contract_id == contract_id).first()
    if not contract:
        raise HTTPException(status_code=404, detail=f"Contract with ID '{contract_id}' not found.")
    
    return contract 