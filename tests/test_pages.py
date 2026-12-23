import io
import pickle
import subprocess

import pytest

import app as application

JSON_ROUTES = [
    "/api/login",
    "/api/calculate",
    "/api/parse-yaml",
    "/api/register",
    "/api/validate-email",
]


def test_index_lists_the_endpoints(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.content_type == "text/html; charset=utf-8"
    assert "<li>POST /api/login" in response.get_data(as_text=True)
    assert "<li>GET /redirect?url=" in response.get_data(as_text=True)


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json["status"] == "running"


# Shows a flaw: the error handler turns every HTTP error into a 500 with a stack trace.
@pytest.mark.parametrize("method, path, error_type", [
    ("GET", "/no-such-page", "NotFound"),
    ("GET", "/api/users/not-a-number", "NotFound"),
    ("POST", "/health", "MethodNotAllowed"),
    ("GET", "/api/admin/users/1", "MethodNotAllowed"),
])
def test_unknown_route_or_method_is_refused(client, method, path, error_type):
    response = client.open(path, method=method)
    assert response.status_code == 500
    assert response.json["type"] == error_type
    assert "traceback" in response.json


@pytest.mark.parametrize("path", JSON_ROUTES)
def test_malformed_json_is_refused(client, path):
    response = client.post(path, data="{bad", content_type="application/json")
    assert response.status_code == 500
    assert response.json["type"] == "BadRequest"


@pytest.mark.parametrize("path", JSON_ROUTES)
@pytest.mark.parametrize("request_body", [{}, {"data": "a=1"}])
def test_request_without_json_is_refused(client, path, request_body):
    response = client.post(path, **request_body)
    assert response.status_code == 500
    assert response.json["type"] == "UnsupportedMediaType"


@pytest.mark.parametrize("path, error_type", [
    ("/api/login", "AttributeError"),
    ("/api/calculate", "AttributeError"),
    ("/api/parse-yaml", "AttributeError"),
    ("/api/register", "TypeError"),
    ("/api/validate-email", "AttributeError"),
])
def test_json_list_in_place_of_an_object_is_refused(client, path, error_type):
    response = client.post(path, json=[1])
    assert response.status_code == 500
    assert response.json["type"] == error_type


@pytest.mark.parametrize("expression, status, answer", [
    ("2+3", 200, {"result": 5}),
    ("[1, 2]", 200, {"result": [1, 2]}),
    ("", 400, None),
])
def test_calculate(client, expression, status, answer):
    response = client.post("/api/calculate", json={"expression": expression})
    assert response.status_code == status
    if answer is None:
        assert "invalid syntax" in response.json["error"]
    else:
        assert response.json == answer


@pytest.mark.parametrize("body, valid", [
    ({"email": "a@example.com"}, True),
    ({"email": "no-address"}, False),
    ({"email": ""}, False),
    ({}, False),
])
def test_validate_email(client, body, valid):
    response = client.post("/api/validate-email", json=body)
    assert (response.status_code, response.json) == (200, {"valid": valid})


def test_email_of_the_wrong_type_is_refused(client):
    response = client.post("/api/validate-email", json={"email": 5})
    assert (response.status_code, response.json["type"]) == (500, "TypeError")


# The route calls yaml.load without a Loader, which PyYAML 6 refuses for every input.
@pytest.mark.parametrize("body", [{"yamlContent": "a: 1"}, {}])
def test_parse_yaml_answers_with_an_error(client, body):
    response = client.post("/api/parse-yaml", json=body)
    assert response.status_code == 400
    assert response.json == {"error": "load() missing 1 required positional argument: 'Loader'"}


def test_parse_xml(client):
    response = client.post("/api/parse-xml", data=b"<a>1</a>")
    assert (response.status_code, response.json) == (200, {"result": "<a>1</a>"})


@pytest.mark.parametrize("document, message", [
    (b"", "no element found"),
    (b"<a>1</b>", "mismatched tag"),
])
def test_parse_xml_without_a_valid_document_is_refused(client, document, message):
    response = client.post("/api/parse-xml", data=document)
    assert response.status_code == 400
    assert response.json["error"].startswith(message)


def test_deserialize_plain_data(client):
    response = client.post("/api/deserialize", data=pickle.dumps([1, 2]))
    assert (response.status_code, response.json) == (200, {"result": "[1, 2]"})


def test_deserialize_without_data_is_refused(client):
    response = client.post("/api/deserialize", data=b"")
    assert (response.status_code, response.json) == (400, {"error": "Ran out of input"})


def test_upload_and_read_back(client):
    response = client.post("/api/upload", data={"file": (io.BytesIO(b"hello"), "note one.txt")})
    assert response.status_code == 200
    assert response.json["filename"] == "note_one.txt"
    response = client.get("/api/files?filename=note_one.txt")
    assert (response.status_code, response.json) == (200, {"content": "hello"})


@pytest.mark.parametrize("form, message", [
    ({}, "No file uploaded"),
    ({"other": "field"}, "No file uploaded"),
    ({"file": (b"", "")}, "Empty filename"),
])
def test_upload_without_a_file_is_refused(client, form, message):
    form = {name: (io.BytesIO(value[0]), value[1]) if isinstance(value, tuple) else value
            for name, value in form.items()}
    response = client.post("/api/upload", data=form, content_type="multipart/form-data")
    assert (response.status_code, response.json) == (400, {"error": message})


# In a multipart form Werkzeug reads at most 1000 parts, and at most 500,000 bytes for one field.
@pytest.mark.parametrize("allowed, refused", [
    ({f"field{n}": "x" for n in range(999)}, {f"field{n}": "x" for n in range(1000)}),
    ({"field": "x" * 500_000}, {"field": "x" * 500_001}),
])
def test_multipart_form_over_a_limit_is_refused(client, allowed, refused):
    def upload(fields):
        return client.post("/api/upload", data={**fields, "file": (io.BytesIO(b"hello"), "a.txt")})

    assert upload(allowed).json["success"] is True
    response = upload(refused)
    assert response.status_code == 500
    assert response.json["type"] == "RequestEntityTooLarge"
    assert upload(allowed).json["success"] is True


def test_file_without_a_name_is_refused(client):
    response = client.get("/api/files")
    assert (response.status_code, response.json["type"]) == (500, "IsADirectoryError")


def test_missing_file(client):
    response = client.get("/api/files?filename=none.txt")
    assert (response.status_code, response.json) == (404, {"error": "File not found"})


@pytest.mark.parametrize("path, page", [
    ("/api/search?query=shoes", "<h1>Search Results for: shoes</h1>"),
    ("/api/search", "<h1>Search Results for: </h1>"),
    ("/api/template?name=Bo", "<h1>Hello Bo!</h1>"),
    ("/api/template", "<h1>Hello Guest!</h1>"),
    ("/api/template?name=%3Cb%3E%26", "<h1>Hello &lt;b&gt;&amp;!</h1>"),
])
def test_page_text(client, path, page):
    response = client.get(path)
    assert response.status_code == 200
    assert response.content_type == "text/html; charset=utf-8"
    assert response.get_data(as_text=True) == page


# Shows a flaw: the route sends the visitor to every address that it is given.
@pytest.mark.parametrize("url, location", [
    ("/health", "/health"),
    ("https://example.com/a?b=1", "https://example.com/a?b=1"),
    ("", ""),
])
def test_redirect(client, url, location):
    response = client.get("/redirect", query_string={"url": url})
    assert response.status_code == 302
    assert response.headers["Location"] == location


def test_ping_returns_the_output(client, monkeypatch):
    commands = []
    monkeypatch.setattr(application.subprocess, "check_output",
                        lambda command, **options: commands.append(command) or b"3 packets")
    response = client.get("/api/ping?host=example.com")
    assert (response.status_code, response.json) == (200, {"success": True, "output": "3 packets"})
    assert len(commands) == 1 and "example.com" in commands[0]


def test_ping_that_fails_returns_the_output(client, monkeypatch):
    def fail(*args, **kwargs):
        raise subprocess.CalledProcessError(1, "ping", output=b"unknown host")
    monkeypatch.setattr(application.subprocess, "check_output", fail)
    response = client.get("/api/ping?host=nowhere")
    assert (response.status_code, response.json) == (200, {"error": "unknown host"})


def test_token(client):
    token = client.get("/api/token").json["token"]
    assert len(token) == 16 and token.isalnum()


# Shows a flaw: the answer holds the details of an internal error.
def test_error_test_reports_the_error(client):
    response = client.get("/api/error-test")
    assert response.status_code == 500
    assert response.json["error"].startswith("Database connection failed")


# Shows a flaw: everybody can read this page, and it holds the settings of the server.
def test_debug_page_lists_the_users(client):
    response = client.get("/api/debug")
    assert response.status_code == 200
    assert [user["username"] for user in response.json["users"]] == ["admin", "user"]
