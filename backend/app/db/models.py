from datetime import datetime
from sqlalchemy import Integer, BigInteger, SmallInteger, Float, String, DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from geoalchemy2 import Geography
from app.db.sessions import Base


class ArgoFloat(Base):
    __tablename__ = "argo_floats"

    wmo_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    platform_type: Mapped[str | None] = mapped_column(String(64))
    project_name: Mapped[str | None] = mapped_column(String(128))
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    profiles: Mapped[list["ArgoProfile"]] = relationship(back_populates="float_info", cascade="all, delete-orphan")


class ArgoProfile(Base):
    __tablename__ = "argo_profiles"
    __table_args__ = (UniqueConstraint("wmo_id", "cycle_number", "profile_timestamp"),)

    profile_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    wmo_id: Mapped[int] = mapped_column(Integer, ForeignKey("argo_floats.wmo_id", ondelete="CASCADE"), nullable=False)
    cycle_number: Mapped[int] = mapped_column(Integer, nullable=False)
    profile_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    location: Mapped[str] = mapped_column(Geography(geometry_type="POINT", srid=4326), nullable=False)
    data_mode: Mapped[str] = mapped_column(String(4), default="R")
    ingested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    float_info: Mapped["ArgoFloat"] = relationship(back_populates="profiles")
    measurements: Mapped[list["ArgoMeasurement"]] = relationship(back_populates="profile", cascade="all, delete-orphan")


class ArgoMeasurement(Base):
    __tablename__ = "argo_measurements"
    __table_args__ = (UniqueConstraint("profile_id", "level_idx"),)

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    profile_id: Mapped[str] = mapped_column(String(128), ForeignKey("argo_profiles.profile_id", ondelete="CASCADE"), nullable=False)
    level_idx: Mapped[int] = mapped_column(Integer, nullable=False)
    pressure_dbar: Mapped[float | None] = mapped_column(Float)
    pres_qc: Mapped[int | None] = mapped_column(SmallInteger)
    depth_m: Mapped[float | None] = mapped_column(Float)
    temp_c: Mapped[float | None] = mapped_column(Float)
    temp_qc: Mapped[int | None] = mapped_column(SmallInteger)
    psal_psu: Mapped[float | None] = mapped_column(Float)
    psal_qc: Mapped[int | None] = mapped_column(SmallInteger)
    doxy: Mapped[float | None] = mapped_column(Float)
    doxy_qc: Mapped[int | None] = mapped_column(SmallInteger)
    cons_temp_c: Mapped[float | None] = mapped_column(Float)
    abs_sal_gkg: Mapped[float | None] = mapped_column(Float)
    sigma0_kgm3: Mapped[float | None] = mapped_column(Float)

    profile: Mapped["ArgoProfile"] = relationship(back_populates="measurements")