import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import create_app


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app(Path(self.tmp.name) / "test.db")

    def tearDown(self):
        self.tmp.cleanup()

    def user(self, email):
        client = self.app.test_client()
        r = client.post("/api/register", json={"name": "A", "email": email, "password": "secret1"})
        self.assertEqual(r.status_code, 201)
        return client

    def test_crud_and_isolation(self):
        a, b = self.user("a@x.com"), self.user("b@x.com")
        task = a.post("/api/tasks", json={"title": "One"}).get_json()
        url = f"/api/tasks/{task['id']}"
        self.assertEqual(a.put(url, json={"status": "done"}).get_json()["status"], "done")
        self.assertEqual(b.get("/api/tasks").get_json(), [])
        self.assertEqual(b.put(url, json={"title": "hack"}).status_code, 404)
        self.assertEqual(b.delete(url, json={}).status_code, 404)
        self.assertEqual(a.delete(url, json={}).status_code, 200)

    def test_auth_and_validation(self):
        c = self.app.test_client()
        self.assertEqual(c.get("/api/tasks").status_code, 401)
        a = self.user("a@x.com")
        self.assertEqual(a.post("/api/tasks", json={"title": " "}).status_code, 400)
        self.assertEqual(a.post("/api/tasks", json={"title": "t", "due_date": "bad"}).status_code, 400)
        self.assertEqual(a.post("/api/tasks", data={"title": "t"}).status_code, 415)
        a.post("/api/logout", json={})
        self.assertEqual(a.get("/api/me").status_code, 401)
        r = a.post("/api/login", json={"email": "a@x.com", "password": "wrong!!"})
        self.assertEqual(r.status_code, 401)


if __name__ == "__main__":
    unittest.main()
