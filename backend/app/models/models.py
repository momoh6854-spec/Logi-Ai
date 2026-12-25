from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class CustomerGroup(Base):
    __tablename__ = "customer_groups"

    id = Column(Integer, primary_key=True)
    name = Column(String(200), unique=True, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    customers = relationship("Customer", back_populates="group")


class Customer(Base):
    __tablename__ = "customers"

    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    code = Column(String(50), unique=True, nullable=True)
    email = Column(String(200), nullable=True)
    is_active = Column(Boolean, default=True)

    group_id = Column(
        Integer,
        ForeignKey("customer_groups.id"),
        nullable=True,
    )

    group = relationship("CustomerGroup", back_populates="customers")
    transports = relationship("Transport", back_populates="customer")


class ImportBatch(Base):
    __tablename__ = "import_batches"

    id = Column(Integer, primary_key=True)
    import_id = Column(String(36), unique=True, nullable=False)
    original_filename = Column(String(255), nullable=False)
    saved_filename = Column(String(255), nullable=False)
    imported_at = Column(DateTime, server_default=func.now())
    status = Column(String(50), default="uploaded", nullable=False)

    transports = relationship("Transport", back_populates="import_batch")


class Transport(Base):
    __tablename__ = "transports"

    __table_args__ = (
        UniqueConstraint(
            "import_batch_id",
            "reference",
            name="uq_transport_import_reference",
        ),
    )

    id = Column(Integer, primary_key=True)

    reference = Column(String(100), nullable=False)

    import_batch_id = Column(
        Integer,
        ForeignKey("import_batches.id"),
        nullable=True,
    )

    transport_date = Column(Date, nullable=True)
    description = Column(String(500), nullable=True)
    category = Column(String(50), nullable=True)

    # Seul le Prix facturé Dashdoc alimente cette colonne.
    # NULL signifie prix absent ou non vérifié.
    amount_ht = Column(Numeric(12, 2), nullable=True)

    customer_id = Column(
        Integer,
        ForeignKey("customers.id"),
        nullable=True,
    )

    status = Column(String(100), nullable=True)
    needs_review = Column(Boolean, default=True, nullable=False)
    validation_errors = Column(Text, nullable=True)

    customer = relationship("Customer", back_populates="transports")
    import_batch = relationship("ImportBatch", back_populates="transports")

    stages = relationship(
        "TransportStage",
        back_populates="transport",
        cascade="all, delete-orphan",
        order_by="TransportStage.stage_number",
    )


class TransportStage(Base):
    __tablename__ = "transport_stages"

    id = Column(Integer, primary_key=True)

    transport_id = Column(
        Integer,
        ForeignKey("transports.id", ondelete="CASCADE"),
        nullable=False,
    )

    row_number = Column(Integer, nullable=True)
    stage_number = Column(Integer, nullable=False)

    pickup_company = Column(String(255), nullable=True)
    pickup_address = Column(String(500), nullable=True)
    pickup_city = Column(String(150), nullable=True)

    delivery_company = Column(String(255), nullable=True)
    delivery_address = Column(String(500), nullable=True)
    delivery_city = Column(String(150), nullable=True)

    transport = relationship("Transport", back_populates="stages")
