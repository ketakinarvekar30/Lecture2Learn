import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, make_url
from sqlalchemy.engine import URL
from sqlalchemy.orm import declarative_base, sessionmaker

BACKEND_DIR = Path(__file__).resolve().parents[1]
load_dotenv(BACKEND_DIR / ".env")

configured_database_url = os.getenv("DATABASE_URL")
if configured_database_url:
    database_url = make_url(configured_database_url)
    if (
        database_url.get_backend_name() == "sqlite"
        and database_url.database
        and database_url.database != ":memory:"
    ):
        sqlite_path = Path(database_url.database)
        if not sqlite_path.is_absolute():
            database_url = database_url.set(
                database=str((BACKEND_DIR / sqlite_path).resolve())
            )
else:
    database_url = URL.create(
        "sqlite",
        database=str(BACKEND_DIR / "lecture2learn.db"),
    )

engine = create_engine(
    database_url,
    connect_args=(
        {"check_same_thread": False}
        if database_url.get_backend_name() == "sqlite"
        else {}
    ),
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()


def init_db():
    Base.metadata.create_all(bind=engine)

    if engine.dialect.name != "sqlite":
        return

    inspector = inspect(engine)
    table_names = set(inspector.get_table_names())
    with engine.begin() as connection:
        if "lectures" in table_names:
            lecture_columns = {
                column["name"] for column in inspector.get_columns("lectures")
            }
            if "source_type" not in lecture_columns:
                connection.exec_driver_sql(
                    "ALTER TABLE lectures "
                    "ADD COLUMN source_type VARCHAR(32) NOT NULL DEFAULT 'pdf'"
                )
            if "source_url" not in lecture_columns:
                connection.exec_driver_sql(
                    "ALTER TABLE lectures ADD COLUMN source_url VARCHAR(2048)"
                )

        if "student_memories" in table_names:
            memory_columns = {
                column["name"]
                for column in inspector.get_columns("student_memories")
            }
            if "confidence" not in memory_columns:
                connection.exec_driver_sql(
                    "ALTER TABLE student_memories "
                    "ADD COLUMN confidence FLOAT NOT NULL DEFAULT 0.5"
                )
            if "reason" not in memory_columns:
                connection.exec_driver_sql(
                    "ALTER TABLE student_memories "
                    "ADD COLUMN reason TEXT NOT NULL DEFAULT ''"
                )
            connection.exec_driver_sql(
                "UPDATE student_memories "
                "SET memory_type = 'learning_preference' "
                "WHERE memory_type = 'preference'"
            )
            connection.exec_driver_sql(
                "UPDATE student_memories "
                "SET memory_type = 'weak_concept' "
                "WHERE memory_type = 'weak_topic'"
            )
            connection.exec_driver_sql(
                "UPDATE student_memories "
                "SET memory_key = 'topic:' || substr(memory_key, 12) "
                "WHERE memory_key LIKE 'weak-topic:%'"
            )
            connection.exec_driver_sql(
                "UPDATE student_memories "
                "SET confidence = 1.0 "
                "WHERE memory_type = 'learning_preference'"
            )
            connection.exec_driver_sql(
                "UPDATE student_memories "
                "SET reason = 'Imported from existing learning history.' "
                "WHERE reason IS NULL OR reason = ''"
            )


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()