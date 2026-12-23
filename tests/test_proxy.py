import json

import pytest

from conftest import PLAIN_TEXT


def fetch(client, url):
    response = client.get("/api/proxy", query_string={"url": url})
    return response.status_code, response.json


@pytest.mark.parametrize("page, status, text", [
    ("text", 200, PLAIN_TEXT),
    ("no-charset", 200, PLAIN_TEXT),
    ("brotli", 200, PLAIN_TEXT),
    ("moved", 200, PLAIN_TEXT),
    ("late", 200, "late"),
    ("error-page", 503, "out of order"),
])
def test_page_of_another_site(client, remote_site, page, status, text):
    assert fetch(client, f"{remote_site}/{page}") == (200, {"data": text, "status": status})


def test_offers_the_same_encodings(client, remote_site):
    status, answer = fetch(client, f"{remote_site}/headers")
    assert status == 200
    assert json.loads(answer["data"])["Accept-Encoding"] == "gzip, deflate, br"


@pytest.mark.parametrize("page, message", [
    ("broken-brotli", "failed to decode it"),
    ("loop", "Exceeded 30 redirects"),
    ("no-http", "BadStatusLine"),
])
def test_bad_answer_is_reported(client, remote_site, page, message):
    status, answer = fetch(client, f"{remote_site}/{page}")
    assert status == 500
    assert message in answer["error"]


def test_answer_that_is_cut_off_is_reported(client, remote_site):
    status, answer = fetch(client, f"{remote_site}/cut-off")
    assert status == 500
    assert "IncompleteRead" in answer["error"]


# urllib3 2 opens at most five layers of compression.
def test_answer_with_too_many_encodings_is_reported(client, remote_site):
    assert fetch(client, f"{remote_site}/five-times") == (200, {"data": PLAIN_TEXT, "status": 200})
    status, answer = fetch(client, f"{remote_site}/six-times")
    assert status == 500
    assert "Too many content encodings" in answer["error"]
    assert fetch(client, f"{remote_site}/text") == (200, {"data": PLAIN_TEXT, "status": 200})


@pytest.mark.parametrize("url, message", [
    ("", "Invalid URL"),
    ("no-address", "Invalid URL"),
    ("ftp://127.0.0.1/a", "No connection adapters"),
    ("http://127.0.0.1:9/", "Connection refused"),
])
def test_bad_address_is_refused(client, url, message):
    status, answer = fetch(client, url)
    assert status == 500
    assert message in answer["error"]
