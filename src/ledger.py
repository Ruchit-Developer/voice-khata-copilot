import sqlite3
from decimal import Decimal, ROUND_HALF_UP


def to_paise(amount: str | int | float | Decimal) -> int:
    """Convert rupee amount into exact integer paise to prevent float drift."""
    value = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(value * 100)


def from_paise(paise: int) -> Decimal:
    """Convert integer paise back to a 2-decimal Rupee Decimal."""
    return (Decimal(paise) / Decimal(100)).quantize(Decimal("0.01"))


class KhataLedger:
    """Deterministic, ACID-compliant SQLite ledger for voice-first bookkeeping."""

    def __init__(self, db_path: str = "./khata_ledger.db") -> None:
        self.db_path = db_path
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS customers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE COLLATE NOCASE
                );
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    customer_id INTEGER NOT NULL,
                    tx_type TEXT NOT NULL CHECK (tx_type IN ('UDHAR', 'JAMA')),
                    amount_paise INTEGER NOT NULL CHECK (amount_paise > 0),
                    note TEXT DEFAULT '',
                    is_reverted INTEGER NOT NULL DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (customer_id) REFERENCES customers(id)
                );
                """
            )

    def add_customer(self, name: str) -> int:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("Customer name cannot be empty.")
        with self._connect() as conn:
            cur = conn.execute("INSERT INTO customers (name) VALUES (?);", (clean_name,))
            return int(cur.lastrowid)

    def find_customers(self, query: str) -> list[dict]:
        pattern = f"%{query.strip()}%"
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT id, name FROM customers WHERE name LIKE ? ORDER BY name ASC;",
                (pattern,),
            ).fetchall()
            return [dict(row) for row in rows]

    def record_transaction(
        self, customer_id: int, tx_type: str, amount_rupees: str | int | float | Decimal, note: str = ""
    ) -> int:
        if tx_type not in ("UDHAR", "JAMA"):
            raise ValueError("tx_type must be 'UDHAR' (credit) or 'JAMA' (payment).")
        paise = to_paise(amount_rupees)
        if paise <= 0:
            raise ValueError("Transaction amount must be positive.")
        with self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO transactions (customer_id, tx_type, amount_paise, note) VALUES (?, ?, ?, ?);",
                (customer_id, tx_type, paise, note.strip()),
            )
            return int(cur.lastrowid)

    def get_balance(self, customer_id: int) -> Decimal:
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT COALESCE(SUM(
                    CASE WHEN tx_type = 'UDHAR' THEN amount_paise ELSE -amount_paise END
                ), 0) AS net_paise
                FROM transactions
                WHERE customer_id = ? AND is_reverted = 0;
                """,
                (customer_id,),
            ).fetchone()
            return from_paise(int(row["net_paise"]))

    def get_all_balances(self) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT c.id, c.name,
                    COALESCE(SUM(
                        CASE WHEN t.is_reverted = 0 AND t.tx_type = 'UDHAR' THEN t.amount_paise
                             WHEN t.is_reverted = 0 AND t.tx_type = 'JAMA' THEN -t.amount_paise
                             ELSE 0 END
                    ), 0) AS net_paise
                FROM customers c
                LEFT JOIN transactions t ON c.id = t.customer_id
                GROUP BY c.id, c.name
                ORDER BY c.name ASC;
                """
            ).fetchall()
            return [{"id": r["id"], "name": r["name"], "balance": from_paise(int(r["net_paise"]))} for r in rows]

    def undo_last_transaction(self, customer_id: int | None = None) -> dict | None:
        with self._connect() as conn:
            if customer_id is not None:
                row = conn.execute(
                    "SELECT id, customer_id, tx_type, amount_paise FROM transactions "
                    "WHERE customer_id = ? AND is_reverted = 0 ORDER BY id DESC LIMIT 1;",
                    (customer_id,),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT id, customer_id, tx_type, amount_paise FROM transactions "
                    "WHERE is_reverted = 0 ORDER BY id DESC LIMIT 1;"
                ).fetchone()
            if not row:
                return None
            conn.execute("UPDATE transactions SET is_reverted = 1 WHERE id = ?;", (row["id"],))
            return {
                "id": row["id"],
                "customer_id": row["customer_id"],
                "tx_type": row["tx_type"],
                "amount_rupees": from_paise(row["amount_paise"]),
            }
