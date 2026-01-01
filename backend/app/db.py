import os

DATABASE_URL = os.environ.get('DATABASE_URL', 'sqlite:///./xo.db')

# Lazy import of SQLAlchemy to avoid failures in environments where it's unsupported
engine = None
SessionLocal = None
Base = None
try:
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker, declarative_base
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False} if DATABASE_URL.startswith('sqlite') else {})
    SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    Base = declarative_base()
except Exception:
    # SQLAlchemy not available or incompatible; persistence disabled.
    engine = None
    SessionLocal = None
    Base = None


def get_db():
    if SessionLocal is None:
        raise RuntimeError('Database not configured')
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
