from collections import Counter

from schemas.app_schema import AppResearch
from services.json_storage import JSONStorage


class AnalysisAgent:
    def __init__(self):
        self.storage = JSONStorage("data/results.json")

    def load_results(self):
        data = self.storage.load()
        return [AppResearch.model_validate(item) for item in data]

    def auth_distribution(self):
        results = self.load_results()
        counter = Counter()

        for app in results:
            counter[app.auth_method.value] += 1

        return dict(counter)

    def api_distribution(self):
        results = self.load_results()
        counter = Counter()

        for app in results:
            counter[app.api_surface.value] += 1

        return dict(counter)

    def self_serve_distribution(self):
        results = self.load_results()
        counter = Counter()

        for app in results:
            if app.self_serve:
                counter["Self Serve"] += 1
            else:
                counter["Gated"] += 1

        return dict(counter)

    def buildability_distribution(self):
        results = self.load_results()
        counter = Counter()

        for app in results:
            counter[app.buildability.value] += 1

        return dict(counter)

    def common_blockers(self):
        results = self.load_results()
        counter = Counter()

        for app in results:
            if app.blocker:
                counter[app.blocker] += 1

        return dict(counter)

    def average_confidence(self):
        results = self.load_results()
        if not results:
            return 0.0

        return round(sum(r.confidence for r in results) / len(results), 2)

    def generate_report(self):
        return {
            "authentication": self.auth_distribution(),
            "api_surface": self.api_distribution(),
            "self_serve": self.self_serve_distribution(),
            "buildability": self.buildability_distribution(),
            "common_blockers": self.common_blockers(),
            "average_confidence": self.average_confidence(),
        }