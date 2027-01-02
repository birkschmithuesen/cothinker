"""The one place the STT server tests talk to the HTTP framework.

Every route test goes through `open_client(app)`. The assertions in the tests
only use the small surface below (`status_code`, `content_type`, `headers`,
`data`, `text`, `get_json()`), so swapping the web framework means rewriting
this module and nothing else.
"""
import json
from contextlib import contextmanager


class Response:
    def __init__(self, status_code, headers, data):
        self.status_code = status_code
        self.headers = headers
        self.data = data

    @property
    def content_type(self):
        return self.headers.get("Content-Type", "")

    @property
    def text(self):
        return self.data.decode("utf-8")

    def get_json(self):
        return json.loads(self.data)


class Client:
    def __init__(self, flask_client):
        self._c = flask_client

    @staticmethod
    def _wrap(resp):
        return Response(resp.status_code, resp.headers, resp.get_data())

    def request(self, method, path, json=None, data=None, content_type=None):
        kwargs = {}
        if json is not None:
            kwargs["json"] = json
        if data is not None:
            kwargs["data"] = data
        if content_type is not None:
            kwargs["content_type"] = content_type
        return self._wrap(self._c.open(path, method=method, **kwargs))

    def get(self, path, **kw):
        return self.request("GET", path, **kw)

    def post(self, path, **kw):
        return self.request("POST", path, **kw)

    def head(self, path, **kw):
        return self.request("HEAD", path, **kw)

    def put(self, path, **kw):
        return self.request("PUT", path, **kw)

    def delete(self, path, **kw):
        return self.request("DELETE", path, **kw)

    @contextmanager
    def stream(self, path):
        """Open a streaming GET. Yields (status_code, headers, chunks) where
        `chunks` iterates the body as it arrives; leaving the block closes the
        connection the way a browser tab closing does."""
        with self._c.get(path) as resp:
            yield resp.status_code, resp.headers, iter(resp.response)


def make_client(app):
    """A client for one-off requests."""
    return Client(app.test_client())


@contextmanager
def open_client(app):
    """A client whose requests share one server instance for the whole block,
    for tests that issue overlapping requests."""
    yield make_client(app)
