from datetime import datetime

from sqlalchemy import Column, Date, DateTime, Integer, String, Text

from app.db.session import Base


class Item(Base):
    __tablename__ = "items"
    __table_args__ = {"sqlite_autoincrement": True}

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(120), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String(50), nullable=False, index=True)
    type = Column(String(10), nullable=False, index=True)  # LOST | FOUND
    location = Column(String(120), nullable=False)
    event_date = Column(Date, nullable=False)
    status = Column(String(20), nullable=False, default="OPEN", index=True)
    version = Column(Integer, nullable=False, default=1, server_default="1")
    # Logical reference to User Service. Not a database foreign key.
    reporter_id = Column(Integer, nullable=False, index=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow)
