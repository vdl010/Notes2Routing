import io
import json
import unittest

from notes2routing.sap import NoRedirect, send

PAYLOAD = {"to_MatlAssgmt": [{"Product": "TUBE-15-SOFT", "Plant": "1010"}]}


def reply(body=b"", headers=None):
    response = io.BytesIO(body)
    response.headers = headers or {}
    return response


class FakeSap:
    def __init__(self):
        self.requests = []

    def open(self, request, timeout):
        self.requests.append(request)
        if request.data is None:
            return reply(headers={"x-csrf-token": "t1"})
        routing = {"ProductionRoutingGroup": "5", "ProductionRouting": "1"}
        return reply(json.dumps({"d": routing}).encode())


class SendTest(unittest.TestCase):
    def test_fetches_a_token_then_posts_with_it(self):
        sap = FakeSap()
        created = send([PAYLOAD], "https://sap.example/", "me", "pw", client="100", http=sap)
        self.assertEqual(created, [("TUBE-15-SOFT", "5", "1")])
        hello, post = sap.requests
        self.assertEqual(hello.get_header("X-csrf-token"), "Fetch")
        self.assertEqual(post.get_header("X-csrf-token"), "t1")
        self.assertEqual(post.get_method(), "POST")
        self.assertEqual(
            post.full_url,
            "https://sap.example/sap/opu/odata/sap/API_PRODUCTION_ROUTING/ProductionRoutingHeader?sap-client=100",
        )
        self.assertEqual(json.loads(post.data), PAYLOAD)

    def test_refuses_plain_http(self):
        sap = FakeSap()
        with self.assertRaises(ValueError):
            send([PAYLOAD], "http://sap.example", "me", "pw", http=sap)
        self.assertEqual(sap.requests, [])

    def test_does_not_follow_redirects(self):
        self.assertIsNone(NoRedirect().redirect_request(None, None, 302, "", {}, "https://other.example"))


if __name__ == "__main__":
    unittest.main()
