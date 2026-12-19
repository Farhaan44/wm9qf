from datetime import datetime
import json
import logging
import os


class ConfigLoader:
    """Loads project paths and default settings from config.json."""

    DEFAULT_CONFIG = {
        "raw_csv_path": "data/Supermarket_dataset_PAI.csv",
        "cleaned_csv_path": "data/cleaned_baskets.csv",
        "db_path": "data/basket_analytics.db",
        "schema_path": "schema.sql",
        "log_path": "outputs/activity.log",
        "charts_dir": "outputs/charts",
        "exports_dir": "outputs/exports",
        "date_format": "%d-%m-%Y",
        "duplicate_strategy": "aggregate",
        "default_top_k": 10,
    }

    def __init__(self, config_path="config.json"):
        self.config_path = config_path

    def load(self):
        """Read config.json and merge with safe defaults."""
        config = self.DEFAULT_CONFIG.copy()

        if os.path.exists(self.config_path):
            with open(self.config_path, "r", encoding="utf-8") as file:
                user_config = json.load(file)
            config.update(user_config)

        return config


class ActivityLogger:
    """Writes timestamped user actions, CRUD events, and errors to a log file."""

    def __init__(self, log_path="outputs/activity.log", logger_name="basket_system"):
        self.log_path = log_path

        # Create the outputs/ folder automatically if it doesn't exist yet
        folder = os.path.dirname(self.log_path)
        if folder:
            os.makedirs(folder, exist_ok=True)

        self.logger = logging.getLogger(logger_name)
        self.logger.setLevel(logging.INFO)

        # Prevent duplicate log lines if the app reloads (common in Streamlit)
        if not self.logger.handlers:
            file_handler = logging.FileHandler(self.log_path, encoding="utf-8")
            formatter = logging.Formatter(
                "%(asctime)s | %(levelname)s | %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
            file_handler.setFormatter(formatter)
            self.logger.addHandler(file_handler)

    def log_action(self, message):
        """Record a normal user or system action (e.g., CSV load, CRUD edit)."""
        self.logger.info(message)

    def log_warning(self, message):
        """Record a recoverable issue (e.g., invalid user input)."""
        self.logger.warning(message)

    def log_error(self, message):
        """Record an unexpected error or failure."""
        self.logger.error(message)

    def read_recent_logs(self, max_lines=30):
        """Return the most recent log lines so the UI can display an activity log."""
        if not os.path.exists(self.log_path):
            return []

        with open(self.log_path, "r", encoding="utf-8") as file:
            lines = file.readlines()

        return [line.strip() for line in lines[-max_lines:]]


class InputValidator:
    """Validates user inputs cleanly before passing them to SQLite or analytics."""

    @staticmethod
    def validate_positive_int(value, field_name="Value"):
        """Ensure a value is a whole number greater than 0 (e.g., Member ID, Quantity)."""
        try:
            number = int(str(value).strip())
        except (ValueError, TypeError):
            raise ValueError(f"{field_name} must be a whole number.")

        if number <= 0:
            raise ValueError(f"{field_name} must be greater than 0.")
        return number

    @staticmethod
    def validate_iso_date(date_text, field_name="Date"):
        """Ensure a date string is a real calendar date in YYYY-MM-DD format."""
        if not date_text or not str(date_text).strip():
            raise ValueError(f"{field_name} cannot be empty.")

        clean_text = str(date_text).strip()
        try:
            parsed = datetime.strptime(clean_text, "%Y-%m-%d")
        except ValueError:
            raise ValueError(
                f"{field_name} must be a valid calendar date in YYYY-MM-DD format (e.g., 2015-07-21)."
            )

        return parsed.strftime("%Y-%m-%d")

    @staticmethod
    def validate_date_range(start_date, end_date):
        """Validate both dates and ensure start_date is not after end_date."""
        clean_start = InputValidator.validate_iso_date(start_date, "Start date")
        clean_end = InputValidator.validate_iso_date(end_date, "End date")

        if clean_start > clean_end:
            raise ValueError("Start date cannot be after end date.")
        return clean_start, clean_end

    @staticmethod
    def validate_item_name(item_name):
        """Ensure item name is non-empty and standardised to lowercase."""
        if not item_name or not str(item_name).strip():
            raise ValueError("Item name cannot be empty.")

        clean_name = " ".join(str(item_name).strip().lower().split())
        return clean_name