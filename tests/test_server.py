import json
import os
import pathlib
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent

# As app.py starts it, but only on this computer and without a second process
START = """
import sys
sys.path.insert(0, sys.argv[1])
from app import app
app.run(host='127.0.0.1', port=int(sys.argv[2]), debug=True, use_reloader=False)
"""


@pytest.fixture
def server(tmp_path):
    (tmp_path / ".env").write_text("INVENTED_SETTING=from-the-env-file\n")
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    env = {name: value for name, value in os.environ.items() if not name.startswith("FLASK_")}
    process = subprocess.Popen([sys.executable, "-c", START, str(ROOT), str(port)], cwd=tmp_path, env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    address = f"http://127.0.0.1:{port}"
    try:
        deadline = time.monotonic() + 20
        while True:
            try:
                urllib.request.urlopen(address + "/health", timeout=5).close()
                break
            except OSError:
                if process.poll() is not None or time.monotonic() > deadline:
                    process.kill()
                    pytest.fail("The server did not start:\n" + process.communicate()[0])
                time.sleep(0.05)
        yield address
    finally:
        process.kill()
        process.communicate()


def test_server_answers_and_reads_the_env_file(server):
    with urllib.request.urlopen(server + "/", timeout=5) as page:
        assert page.status == 200
        assert "Available Endpoints" in page.read().decode()
    with urllib.request.urlopen(server + "/api/debug", timeout=5) as page:
        assert json.load(page)["environment"]["INVENTED_SETTING"] == "from-the-env-file"


def test_debugger_answers_only_to_this_computers_name(server):
    with urllib.request.urlopen(server + "/console", timeout=5) as page:
        assert "Interactive Console" in page.read().decode()
    request = urllib.request.Request(server + "/console", headers={"Host": "other.example"})
    with pytest.raises(urllib.error.HTTPError) as refused:
        urllib.request.urlopen(request, timeout=5)
    assert refused.value.code == 400
    refused.value.close()
