from sqlalchemy import inspect, text

from app.core.database import engine, Base
from app.models import models


def migrate():
    # Crée les nouvelles tables sans supprimer les anciennes.
    Base.metadata.create_all(bind=engine)

    inspector = inspect(engine)
    customer_columns = {
        column["name"]
        for column in inspector.get_columns("customers")
    }

    if "group_id" not in customer_columns:
        with engine.begin() as connection:
            connection.execute(text(
                "ALTER TABLE customers "
                "ADD COLUMN group_id INTEGER "
                "REFERENCES customer_groups(id)"
            ))

        print("Colonne customers.group_id ajoutée.")

    else:
        print("Colonne customers.group_id déjà présente.")

    print("Migration des groupes terminée.")


if __name__ == "__main__":
    migrate()
