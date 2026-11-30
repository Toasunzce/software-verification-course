import random

import requests
from locust import HttpUser, between, events, task

DOCS, CHUNKS_PER_DOC = 10, 100
TEXT = "\n\n".join(
    f"Paragraph {i}. " + "Python is a programming language used for software. " * 8
    for i in range(CHUNKS_PER_DOC)
)
DOC_IDS = []


@events.test_start.add_listener
def seed(environment, **kwargs):
    for _ in range(DOCS):
        r = requests.post(f"{environment.host}/documents", files={"file": ("seed.txt", TEXT)})
        doc_id = r.json()["id"]
        r = requests.post(f"{environment.host}/documents/{doc_id}/index")
        assert r.json()["status"] == "indexed", r.text
        DOC_IDS.append(doc_id)


@events.test_stop.add_listener
def cleanup(environment, **kwargs):
    while DOC_IDS:
        requests.delete(f"{environment.host}/documents/{DOC_IDS.pop()}")


class DocMindUser(HttpUser):
    wait_time = between(5, 10)

    def call(self, method, url, name, **kwargs):
        return self.client.request(method, url, name=name, timeout=30, **kwargs)

    def doc_id(self):
        return random.choice(DOC_IDS)

    @task(5)
    def search(self):
        self.call("POST", "/search", "/search", json={"query": "programming language"})

    @task(3)
    def list_documents(self):
        self.call("GET", "/documents", "/documents")

    @task(2)
    def get_document(self):
        self.call("GET", f"/documents/{self.doc_id()}", "/documents/{id}")

    @task(2)
    def ask(self):
        self.call("POST", "/ask", "/ask", json={"question": "What is Python?"})

    @task(1)
    def summary(self):
        self.call("GET", f"/documents/{self.doc_id()}/summary", "/documents/{id}/summary")

    @task(1)
    def classify(self):
        self.call("POST", "/classify", "/classify", json={"text": "bank loan and investment"})

    @task(1)
    def upload_index_archive_delete(self):
        r = self.call(
            "POST", "/documents", "upload", files={"file": ("a.txt", "Python is a language.")}
        )
        if r.status_code != 201:
            return
        url = f"/documents/{r.json()['id']}"
        self.call("POST", url + "/index", "index")
        self.call("POST", url + "/archive", "archive")
        self.call("DELETE", url, "delete")