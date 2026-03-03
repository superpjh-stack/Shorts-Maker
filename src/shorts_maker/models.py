"""SQLAlchemy ORM models for all 5 tables."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _gen_id() -> str:
    return uuid.uuid4().hex


class Base(DeclarativeBase):
    pass


class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(Text, primary_key=True, default=_gen_id)
    keyword: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending")
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    videos: Mapped[list["Video"]] = relationship(back_populates="job", cascade="all, delete-orphan")
    summaries: Mapped[list["Summary"]] = relationship(
        back_populates="job", cascade="all, delete-orphan"
    )
    script: Mapped["Script | None"] = relationship(
        back_populates="job", cascade="all, delete-orphan", uselist=False
    )
    upload: Mapped["Upload | None"] = relationship(
        back_populates="job", cascade="all, delete-orphan", uselist=False
    )


class Video(Base):
    __tablename__ = "videos"
    __table_args__ = (
        Index("idx_videos_job_id", "job_id"),
        Index("idx_videos_local_path", "local_path"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True)  # YouTube video ID
    job_id: Mapped[str] = mapped_column(Text, ForeignKey("jobs.id"), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    channel_name: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str] = mapped_column(Text, nullable=False)
    view_count: Mapped[int | None] = mapped_column(Integer)
    like_count: Mapped[int | None] = mapped_column(Integer)
    duration_sec: Mapped[int | None] = mapped_column(Integer)
    local_path: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[str | None] = mapped_column(Text)  # JSON array of keyword tags
    downloaded_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    job: Mapped["Job"] = relationship(back_populates="videos")
    summary: Mapped["Summary | None"] = relationship(
        back_populates="video", cascade="all, delete-orphan", uselist=False
    )


class Summary(Base):
    __tablename__ = "summaries"
    __table_args__ = (
        Index("idx_summaries_job_id", "job_id"),
        Index("idx_summaries_video_id", "video_id"),
    )

    id: Mapped[str] = mapped_column(Text, primary_key=True, default=_gen_id)
    video_id: Mapped[str] = mapped_column(Text, ForeignKey("videos.id"), nullable=False)
    job_id: Mapped[str] = mapped_column(Text, ForeignKey("jobs.id"), nullable=False)
    transcript: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    video: Mapped["Video"] = relationship(back_populates="summary")
    job: Mapped["Job"] = relationship(back_populates="summaries")


class Script(Base):
    __tablename__ = "scripts"

    id: Mapped[str] = mapped_column(Text, primary_key=True, default=_gen_id)
    job_id: Mapped[str] = mapped_column(Text, ForeignKey("jobs.id"), nullable=False, unique=True)
    narration: Mapped[str] = mapped_column(Text, nullable=False)
    timeline: Mapped[str] = mapped_column(Text, nullable=False)  # JSON string
    title: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[str | None] = mapped_column(Text)  # JSON array string
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    job: Mapped["Job"] = relationship(back_populates="script")


class Upload(Base):
    __tablename__ = "uploads"
    __table_args__ = (Index("idx_uploads_job_id", "job_id"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True, default=_gen_id)
    job_id: Mapped[str] = mapped_column(Text, ForeignKey("jobs.id"), nullable=False, unique=True)
    youtube_id: Mapped[str | None] = mapped_column(Text)
    youtube_url: Mapped[str | None] = mapped_column(Text)
    output_path: Mapped[str] = mapped_column(Text, nullable=False)
    thumbnail_path: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending")
    privacy_status: Mapped[str] = mapped_column(Text, default="private")
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    job: Mapped["Job"] = relationship(back_populates="upload")
