"""
Database configuration and initialization for Jarvis Assistant
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
import tempfile
from typing import Iterator, Optional

from .paths import resolve_db_path


class DatabaseConfig:
    """Manages database initialization and connections"""
    
    def __init__(self, db_path: str = ""):
        # Store database in the project root by default (next to main.py).
        self.db_path = resolve_db_path(db_path if db_path else None)
        self._fallback_db_path: Optional[Path] = None
        self._initialize_database()
    
    def _initialize_database(self) -> None:
        """Initialize the database with required tables"""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        # If an existing DB file is unusable (e.g. 0 bytes from a failed create),
        # don't crash later during queries.
        if self.db_path.exists() and self._is_usable(self.db_path):
            return

        try:
            self._create_tables(self.db_path)
            if self._is_usable(self.db_path):
                return
        except sqlite3.OperationalError as e:
            print(f"Database init failed at {self.db_path}: {e}")
            try:
                if self.db_path.exists() and self.db_path.stat().st_size == 0:
                    self.db_path.unlink()
            except Exception:
                pass

        # Some environments (certain sandboxes / virtual filesystems) can reject
        # SQLite file locking/journaling and raise "disk I/O error". Keep the
        # requested default (project root) for real installs, but fall back to a
        # temp DB so the app can still run.
        fallback = Path(tempfile.gettempdir()) / "jarvis-data.db"
        self._fallback_db_path = fallback
        self._create_tables(fallback)

    def _is_usable(self, path: Path) -> bool:
        try:
            with sqlite3.connect(path) as db:
                db.execute("PRAGMA user_version;").fetchone()
            return True
        except sqlite3.OperationalError:
            return False
    
    def _create_tables(self, path: Path) -> None:
        """Create the required database tables"""
        with sqlite3.connect(path) as db:
            cursor = db.cursor()
            
            # Create reminders table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS reminders (
                    reminder TEXT,
                    date TEXT,
                    time TEXT,
                    interval TEXT
                )
            """)
            
            # Create tasks table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    task TEXT,
                    completed CHAR(3),
                    date CHAR(255)
                )
            """)
            
            # Create contacts table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS contacts (
                    name CHAR(255),
                    phone CHAR(10)
                )
            """)
            
            # Create groups table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS groups (
                    name CHAR(255),
                    id CHAR(22)
                )
            """)
            
            db.commit()
    
    @contextmanager
    def get_connection(self) -> Iterator[sqlite3.Connection]:
        """A connection that commits on success and is always closed."""
        db = sqlite3.connect(self._fallback_db_path or self.db_path, timeout=10)
        try:
            with db:
                yield db
        finally:
            db.close()
    
    def execute_query(self, query: str, params: tuple = ()) -> list:
        """Execute a query and return results"""
        with self.get_connection() as db:
            cursor = db.cursor()
            cursor.execute(query, params)
            return cursor.fetchall()
    
    def execute_update(self, query: str, params: tuple = ()) -> int:
        """Execute an update query and return affected rows"""
        with self.get_connection() as db:
            cursor = db.cursor()
            cursor.execute(query, params)
            db.commit()
            return cursor.rowcount
    
    def insert_reminder(self, reminder: str, date: str, time: str, interval: str) -> None:
        """Insert a new reminder"""
        query = "INSERT INTO reminders VALUES (?, ?, ?, ?)"
        self.execute_update(query, (reminder, date, time, interval))
    
    def get_reminders(self) -> list:
        """Get all reminders"""
        return self.execute_query("SELECT * FROM reminders")
    
    def delete_reminder(self, reminder: str, date: str, time: str, interval: str) -> None:
        """Delete a reminder"""
        query = "DELETE FROM reminders WHERE reminder = ? AND date = ? AND time = ? AND interval = ?"
        self.execute_update(query, (reminder, date, time, interval))
    
    def update_reminder_date(self, reminder: str, old_date: str, time: str, interval: str, new_date: str) -> None:
        """Update reminder date"""
        query = "UPDATE reminders SET date = ? WHERE reminder = ? AND date = ? AND time = ? AND interval = ?"
        self.execute_update(query, (new_date, reminder, old_date, time, interval))
    
    def get_tasks(self, completed: Optional[str] = None) -> list:
        """Get tasks, optionally filtered by completion status"""
        if completed is not None:
            return self.execute_query("SELECT task FROM tasks WHERE completed = ?", (completed,))
        return self.execute_query("SELECT task FROM tasks")
    
    def insert_task(self, task: str, date: str, completed: str = "NO") -> None:
        """Insert a new task"""
        query = "INSERT INTO tasks(task, completed, date) VALUES (?, ?, ?)"
        self.execute_update(query, (task, completed, date))
    
    def update_task_status(self, task: str, date: str, completed: str) -> None:
        """Update task completion status"""
        query = "UPDATE tasks SET completed = ? WHERE task = ? AND date = ?"
        self.execute_update(query, (completed, task, date))
    
    def delete_task(self, task: str, date: str) -> None:
        """Delete a task"""
        query = "DELETE FROM tasks WHERE task = ? AND date = ?"
        self.execute_update(query, (task, date))
    
    @staticmethod
    def _table(table: str) -> str:
        if table not in ("contacts", "groups"):
            raise ValueError(f"Unknown table: {table}")
        return table

    def contact_exists(self, name: str, table: str = "contacts") -> bool:
        query = f"SELECT 1 FROM {self._table(table)} WHERE lower(name) = ?"
        return bool(self.execute_query(query, (name.strip().lower(),)))

    def get_contacts(self, table: str = "contacts") -> list:
        """Get contacts or groups"""
        return self.execute_query(f"SELECT * FROM {self._table(table)} ORDER BY name")
    
    def insert_contact(self, name: str, phone: str, table: str = "contacts") -> None:
        """Insert a new contact or group"""
        query = f"INSERT INTO {self._table(table)} VALUES (?, ?)"
        self.execute_update(query, (name.lower(), phone))
    
    def update_contact(self, name: str, phone: str, old_name: str, table: str = "contacts") -> None:
        """Update a contact or group"""
        if table == "contacts":
            query = "UPDATE contacts SET name = ?, phone = ? WHERE name = ?"
        else:
            query = "UPDATE groups SET name = ?, id = ? WHERE name = ?"
        self.execute_update(query, (name.lower(), phone, old_name))
    
    def delete_contact(self, name: str, table: str = "contacts") -> None:
        """Delete a contact or group"""
        query = f"DELETE FROM {self._table(table)} WHERE lower(name) = ?"
        self.execute_update(query, (name.lower(),))
