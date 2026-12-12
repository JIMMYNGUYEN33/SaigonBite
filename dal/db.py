# Author: Nguyen Gia Phuc - 524K0011
import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.getenv("SAIGONBITE_DB_PATH", os.path.join(BASE_DIR, "database", "saigonbite.db"))
SQL_PATH = os.path.join(BASE_DIR, "database", "SaigonBite_DB.sql")

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def _ensure_column(conn, table: str, column: str, definition: str) -> None:
    columns = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
    if column not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

def _migrate_existing_schema(conn) -> None:
    _ensure_column(conn, "Hub", "MaxDeliveryDistanceKm", "REAL NOT NULL DEFAULT 15")
    _ensure_column(conn, "MenuItem", "HubID", "INTEGER REFERENCES Hub(HubID)")
    _ensure_column(conn, "MenuItem", "IsActive", "INTEGER NOT NULL DEFAULT 1")
    _ensure_column(conn, "Orders", "AddressID", "INTEGER REFERENCES Address(AddressID)")
    _ensure_column(conn, "Orders", "PaymentOption", "TEXT")
    _ensure_column(conn, "KitchenTicket", "RejectReason", "TEXT")
    _ensure_column(conn, "DeliveryTask", "PickedUpAt", "DATETIME")
    _ensure_column(conn, "DeliveryTask", "FailureReason", "TEXT")
    _ensure_column(conn, "DeliveryTask", "PhotoProofUrl", "TEXT")

    conn.execute("""
        UPDATE MenuItem
        SET HubID = (SELECT MIN(HubID) FROM Hub)
        WHERE HubID IS NULL
    """)
    conn.execute("""
        UPDATE Orders
        SET AddressID = (
            SELECT a.AddressID
            FROM Address a
            WHERE a.CustomerID = Orders.CustomerID
              AND a.StreetAddress = Orders.DeliveryAddress
            ORDER BY a.AddressID
            LIMIT 1
        )
        WHERE AddressID IS NULL
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS ShipperCODLedger (
            LedgerID INTEGER PRIMARY KEY AUTOINCREMENT,
            TaskID INTEGER NOT NULL UNIQUE,
            ShipperName TEXT NOT NULL,
            Amount REAL NOT NULL CHECK (Amount >= 0),
            CollectedAt DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (TaskID) REFERENCES DeliveryTask(TaskID)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS OfficeAlert (
            AlertID INTEGER PRIMARY KEY AUTOINCREMENT,
            TaskID INTEGER NOT NULL,
            AlertType TEXT NOT NULL,
            Message TEXT NOT NULL,
            CreatedAt DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            IsRead INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (TaskID) REFERENCES DeliveryTask(TaskID)
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS IX_Orders_CreatedAt ON Orders(CreatedAt)")
    conn.execute("CREATE INDEX IF NOT EXISTS IX_Orders_HubID ON Orders(HubID)")
    conn.execute("CREATE INDEX IF NOT EXISTS IX_Orders_CustomerID ON Orders(CustomerID)")
    conn.execute("CREATE INDEX IF NOT EXISTS IX_MenuItem_HubID ON MenuItem(HubID)")
    conn.execute("CREATE INDEX IF NOT EXISTS IX_DeliveryTask_Status ON DeliveryTask(DeliveryStatus)")
    conn.execute("CREATE INDEX IF NOT EXISTS IX_OfficeAlert_CreatedAt ON OfficeAlert(CreatedAt)")

def init_db():
    conn = get_connection()
    try:
        with open(SQL_PATH, "r", encoding="utf-8") as f:
            conn.executescript(f.read())
        _migrate_existing_schema(conn)
        conn.commit()
    finally:
        conn.close()
    print("Da khoi tao thanh cong database (saigonbite.db)!")