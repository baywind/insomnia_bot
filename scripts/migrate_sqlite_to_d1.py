import sqlite3
import sys
import os


def main():
    if len(sys.argv) < 2:
        print("Usage: python migrate_sqlite_to_d1.py <path_to_db.sqlite>")
        sys.exit(1)

    db_path = sys.argv[1]
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    output_path = "dump.sql"
    with open(output_path, "w", encoding="utf-8") as f:
        # Migrate registered_bot
        cursor.execute("SELECT * FROM registered_bot")
        for row in cursor.fetchall():
            cols = ", ".join(row.keys())
            vals = ", ".join(
                "NULL" if v is None else (f"'{v}'" if isinstance(v, str) else str(v))
                for v in row
            )
            f.write(f"INSERT INTO registered_bot ({cols}) VALUES ({vals});\n")

        # Migrate message_log
        cursor.execute("SELECT * FROM message_log")
        for row in cursor.fetchall():
            cols = ", ".join(row.keys())
            vals = ", ".join(
                "NULL" if v is None else (f"'{v}'" if isinstance(v, str) else str(v))
                for v in row
            )
            f.write(f"INSERT INTO message_log ({cols}) VALUES ({vals});\n")

        # Migrate blacklist
        cursor.execute("SELECT * FROM blacklist")
        for row in cursor.fetchall():
            cols = ", ".join(row.keys())
            vals = ", ".join(
                "NULL" if v is None else (f"'{v}'" if isinstance(v, str) else str(v))
                for v in row
            )
            f.write(f"INSERT INTO blacklist ({cols}) VALUES ({vals});\n")

    conn.close()
    print(f"Dump written to {output_path}")


if __name__ == "__main__":
    main()