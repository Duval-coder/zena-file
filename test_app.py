import unittest

import requests

import app as app_module


class TutorLanguageTests(unittest.TestCase):
    def test_mistral_prompt_uses_selected_language(self):
        app_module.os.environ["MISTRAL_API_KEY"] = "test-key"
        captured = {}

        class FakeResponse:
            ok = True

            @staticmethod
            def json():
                return {"choices": [{"message": {"content": "Réponse en français"}}]}

        def fake_post(url, headers=None, json=None, timeout=None):
            captured["url"] = url
            captured["json"] = json
            return FakeResponse()

        requests.post = fake_post
        client = app_module.app.test_client()

        response = client.post("/api/tutor", json={"question": "Résous 2x = 10", "language": "fr"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["answer"], "Réponse en français")
        self.assertIn("français", captured["json"]["messages"][0]["content"].lower())


if __name__ == "__main__":
    unittest.main()
