from sqlmodel import SQLModel, Session, create_engine

DATABASE_URL = "sqlite:///./verity.db"
# Later for PostgreSQL, just change DATABASE_URL to:
# "postgresql://user:password@localhost:5432/verity"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},  # needed for SQLite
)


def create_db_and_tables():
    SQLModel.metadata.create_all(engine)


def get_session():
    with Session(engine) as session:
        yield session