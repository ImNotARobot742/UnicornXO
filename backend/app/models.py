try:
    from sqlalchemy import Column, String, Integer, DateTime, JSON, Text
    from sqlalchemy.sql import func
    from .db import Base

    class GameModel(Base):
        __tablename__ = 'games'
        id = Column(String, primary_key=True, index=True)
        variant = Column(String, default='classic')
        creator = Column(String, nullable=True)
        payload = Column(JSON, nullable=True)  # store game state dict
        result = Column(String, nullable=True)
        created_at = Column(DateTime(timezone=True), server_default=func.now())
except Exception:
    # SQLAlchemy not available; define a placeholder to avoid import errors
    GameModel = None
