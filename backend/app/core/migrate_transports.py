import sqlite3
from pathlib import Path


DB_PATH = Path("logistik_ai.db")


def migrate():
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found: {DB_PATH.resolve()}"
        )

    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row

    try:
        connection.execute("PRAGMA foreign_keys = OFF")

        tables = {
            row["name"]
            for row in connection.execute("""
                SELECT name
                FROM sqlite_master
                WHERE type = 'table'
            """)
        }

        if "transports" not in tables:
            raise RuntimeError("The transports table does not exist.")

        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(transports)"
            )
        }

        if "import_batch_id" in columns:
            print("Migration already applied.")
            return

        if "transports_legacy" in tables:
            raise RuntimeError(
                "transports_legacy already exists. "
                "Stop and inspect the database before continuing."
            )

        old_rows = connection.execute(
            "SELECT * FROM transports ORDER BY id"
        ).fetchall()

        connection.execute("BEGIN IMMEDIATE")

        connection.execute(
            "ALTER TABLE transports RENAME TO transports_legacy"
        )

        connection.execute("""
            CREATE TABLE import_batches (
                id INTEGER PRIMARY KEY,
                import_id VARCHAR(36) NOT NULL UNIQUE,
                original_filename VARCHAR(255) NOT NULL,
                saved_filename VARCHAR(255) NOT NULL,
                imported_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                status VARCHAR(50) NOT NULL DEFAULT 'uploaded'
            )
        """)

        connection.execute("""
            CREATE TABLE transports (
                id INTEGER PRIMARY KEY,
                reference VARCHAR(100) NOT NULL,
                import_batch_id INTEGER,
                transport_date DATE,
                description VARCHAR(500),
                category VARCHAR(50),
                amount_ht NUMERIC(12, 2),
                customer_id INTEGER,
                status VARCHAR(100),
                needs_review BOOLEAN NOT NULL DEFAULT 1,
                validation_errors TEXT,

                CONSTRAINT uq_transport_import_reference
                UNIQUE (import_batch_id, reference),

                FOREIGN KEY (import_batch_id)
                    REFERENCES import_batches(id),

                FOREIGN KEY (customer_id)
                    REFERENCES customers(id)
            )
        """)

        connection.execute("""
            CREATE TABLE transport_stages (
                id INTEGER PRIMARY KEY,
                transport_id INTEGER NOT NULL,
                row_number INTEGER,
                stage_number INTEGER NOT NULL,

                pickup_company VARCHAR(255),
                pickup_address VARCHAR(500),
                pickup_city VARCHAR(150),

                delivery_company VARCHAR(255),
                delivery_address VARCHAR(500),
                delivery_city VARCHAR(150),

                FOREIGN KEY (transport_id)
                    REFERENCES transports(id)
                    ON DELETE CASCADE
            )
        """)

        for row in old_rows:
            connection.execute("""
                INSERT INTO transports (
                    id,
                    reference,
                    import_batch_id,
                    transport_date,
                    description,
                    category,
                    amount_ht,
                    customer_id,
                    status,
                    needs_review,
                    validation_errors
                )
                VALUES (?, ?, NULL, ?, ?, ?, ?, ?, NULL, 0, NULL)
            """, (
                row["id"],
                row["reference"],
                row["transport_date"],
                row["description"],
                row["category"],
                row["amount_ht"],
                row["customer_id"],
            ))

        connection.execute(
            "CREATE INDEX ix_transport_reference "
            "ON transports(reference)"
        )

        connection.execute(
            "CREATE INDEX ix_transport_batch "
            "ON transports(import_batch_id)"
        )

        connection.execute(
            "CREATE INDEX ix_stage_transport "
            "ON transport_stages(transport_id)"
        )

        connection.commit()

        print("Migration completed.")
        print("Legacy transports preserved in transports_legacy.")
        print(f"Transports migrated: {len(old_rows)}")

        migrated_count = connection.execute(
            "SELECT COUNT(*) FROM transports"
        ).fetchone()[0]

        print(f"Transports in new table: {migrated_count}")

        foreign_key_errors = connection.execute(
            "PRAGMA foreign_key_check"
        ).fetchall()

        if foreign_key_errors:
            print("WARNING: foreign key errors:", foreign_key_errors)
        else:
            print("Foreign key check: OK")

        for row in connection.execute("""
            SELECT id, reference, amount_ht, customer_id
            FROM transports
            ORDER BY id
        """):
            print(dict(row))

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    migrate()
