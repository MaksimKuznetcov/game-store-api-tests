from typing import Any
import psycopg
from psycopg.rows import dict_row
from config import settings


class PostgresClient:
    def __init__(self, dsn: str = settings.db_dsn) -> None:
        self.dsn = dsn
        self.conn = psycopg.connect(self.dsn, row_factory=dict_row, autocommit=True)

    def close(self) -> None:
        if not self.conn.closed:
            self.conn.close()

    def fetch_one(self, query: str, params: tuple[Any, ...] | None = None) -> dict[str, Any] | None:
        with self.conn.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchone()

    def fetch_all(self, query: str, params: tuple[Any, ...] | None = None) -> list[dict[str, Any]]:
        with self.conn.cursor() as cur:
            cur.execute(query, params)
            return cur.fetchall()

    def execute(self, query: str, params: tuple[Any, ...] | None = None) -> None:
        with self.conn.cursor() as cur:
            cur.execute(query, params)

    # --- Domain helpers ---

    def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        return self.fetch_one("SELECT * FROM users WHERE username = %s", (username,))

    def get_user_by_id(self, user_id: int) -> dict[str, Any] | None:
        return self.fetch_one("SELECT * FROM users WHERE id = %s", (user_id,))

    def count_users_by_username(self, username: str) -> int:
        row = self.fetch_one("SELECT COUNT(*) AS cnt FROM users WHERE username = %s", (username,))
        return int(row["cnt"]) if row else 0

    def delete_user_cascade(self, username: str) -> None:
        user = self.get_user_by_username(username)
        if not user:
            return
        self.execute("DELETE FROM orders WHERE user_id = %s", (user["id"],))
        self.execute("DELETE FROM users WHERE id = %s", (user["id"],))

    def get_game_by_id(self, game_id: int) -> dict[str, Any] | None:
        return self.fetch_one("SELECT * FROM games WHERE id = %s", (game_id,))

    def get_game_by_title(self, title: str) -> dict[str, Any] | None:
        return self.fetch_one("SELECT * FROM games WHERE title = %s", (title,))

    def get_all_games(self) -> list[dict[str, Any]]:
        return self.fetch_all("SELECT * FROM games ORDER BY id")

    def delete_game_cascade(self, game_id: int) -> None:
        self.execute("DELETE FROM orders WHERE game_id = %s", (game_id,))
        self.execute("DELETE FROM games WHERE id = %s", (game_id,))

    def get_orders_by_user(self, user_id: int) -> list[dict[str, Any]]:
        return self.fetch_all("SELECT * FROM orders WHERE user_id = %s ORDER BY id", (user_id,))
