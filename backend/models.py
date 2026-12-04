"""Request bodies accepted by the API."""
from typing import Optional

from pydantic import BaseModel


class ProductCreate(BaseModel):
    code: str
    name: str
    category: Optional[str] = None
    unit: str = "ชิ้น"
    unit_cost: float
    ordering_cost: float = 500.0
    holding_cost_percentage: float = 0.2
    lead_time_days: int = 7
    current_stock: int = 0


class ProductUpdate(BaseModel):
    """Every field is optional; fields left out or sent as null are not changed."""
    name: Optional[str] = None
    category: Optional[str] = None
    unit: Optional[str] = None
    unit_cost: Optional[float] = None
    ordering_cost: Optional[float] = None
    holding_cost_percentage: Optional[float] = None
    lead_time_days: Optional[int] = None
    current_stock: Optional[int] = None


class TransactionCreate(BaseModel):
    product_id: int
    transaction_type: str  # 'in' (Stock-in) or 'out' (Stock-out)
    quantity: int
    note: Optional[str] = None


class SaleCreate(BaseModel):
    product_id: int
    sale_date: str  # YYYY-MM-DD
    quantity: int
