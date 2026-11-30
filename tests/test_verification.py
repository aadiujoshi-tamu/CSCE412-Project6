"""Verify the text a browser decodes, including non-ASCII classroom changes."""
from scripts.verify_production import verify


def test_requested_unicode_text_uses_site_utf8_not_http_latin1(monkeypatch):
    class Response:
        status_code = 200
        headers = {"Location": "https://demo.example/"}
        content = "FIVE AI AGENTS · VERIFIED RELEASES · HTTPS".encode("utf-8")
        text = content.decode("latin-1")  # requests' default for charset-less text/html
        def json(self): return {"commit_sha": "abc"}

    def get(url, **kwargs):
        response = Response()
        if url.startswith("http://"): response.status_code = 301
        if ".s3." in url: response.status_code = 403
        if "__missing_project6_page__" in url:
            response.status_code = 404
            response.text = "404 - Page not found"
        return response

    monkeypatch.setattr("scripts.verify_production.requests.get", get)
    result = verify("demo.example", "abc", "private-origin", "AI AGENTS · VERIFIED")
    assert all(result["checks"].values()), result
