import os

from dotenv import load_dotenv
from sqlalchemy import URL, create_engine, text

load_dotenv()


def get_engine():
    url = URL.create(
        drivername="postgresql+psycopg2",
        username=os.environ["PG_USER"],
        password=os.environ["PG_PASSWORD"],
        host=os.environ["PG_HOST"],
        port=int(os.environ["PG_PORT"]),
        database=os.environ["PG_DATABASE"],
    )
    return create_engine(url)


if __name__ == "__main__":
    engine = get_engine()
    with engine.connect() as conn:
        print("Connected to database:", conn.execute(text("SELECT current_database()")).scalar())