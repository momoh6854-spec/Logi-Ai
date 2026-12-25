from sqlalchemy import Column, Integer, String, Boolean, Date, ForeignKey, Numeric
from sqlalchemy.orm import relationship

from app.core.database import Base


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    code = Column(String(50), unique=True, nullable=True)
    email = Column(String(200), nullable=True)
    is_active = Column(Boolean, default=True)

    transports = relationship("Transport", back_populates="customer")


class Transport(Base):
    __tablename__ = "transports"

    id = Column(Integer, primary_key=True, index=True)
    reference = Column(String(100), unique=True, nullable=False)
    transport_date = Column(Date, nullable=False)
    description = Column(String(500), nullable=True)
    category = Column(String(50), nullable=False)

    amount_ht = Column(Numeric(12, 2), nullable=False)

    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    customer = relationship("Customer", back_populates="transports")
