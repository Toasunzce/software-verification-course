from locust import LoadTestShape
from locustfile import DocMindUser  # noqa: F401

STEPS = [10, 25, 50, 100, 150, 200, 300, 400]
STEP_SEC = 60
RECOVERY_SEC = 180


class Steps(LoadTestShape):
    def tick(self):
        t = self.get_run_time()
        step = int(t // STEP_SEC)
        if step < len(STEPS):
            return STEPS[step], 20
        if t < len(STEPS) * STEP_SEC + RECOVERY_SEC:
            return 10, 50
        return None
