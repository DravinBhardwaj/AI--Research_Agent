import json
from pathlib import Path


class JSONStorage:

    def __init__(self, filepath: str):

        self.filepath = Path(filepath)
        self.filepath.parent.mkdir(parents=True, exist_ok=True)

        if not self.filepath.exists():
            self.filepath.write_text("[]", encoding="utf-8")


    def save(self, data):

        with open(self.filepath, "w", encoding="utf-8") as f:

            json.dump(data, f, indent=4, ensure_ascii=False)


    def load(self):

        with open(self.filepath, "r", encoding="utf-8") as f:

            return json.load(f)


    def append(self, item):

        data = self.load()

        data.append(item)

        self.save(data)

    def has_company(self, app_name: str) -> bool:
        """Check if a company already exists in the results."""

        if not app_name:
            return False

        data = self.load()
        app_name_lower = app_name.lower().strip()

        for entry in data:
            stored_name = str(
                entry.get("app_name", "")
            ).lower().strip()
            if stored_name == app_name_lower:
                return True

        return False