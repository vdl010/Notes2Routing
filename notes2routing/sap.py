"""Builds and sends work plans for SAP's API_PRODUCTION_ROUTING (OData V2)."""
import base64
import json
import sqlite3
import ssl
import urllib.parse
import urllib.request

from .check import good_products

PLANT = "1010"
SERVICE = "/sap/opu/odata/sap/API_PRODUCTION_ROUTING/"


def decimal(value: float) -> str:
    return f"{value:.3f}".rstrip("0").rstrip(".")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    # urllib would carry the password header over to the new host.
    def redirect_request(self, *args):
        return None


def opener(ca_file=None):
    return urllib.request.build_opener(
        NoRedirect,
        urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=ca_file)),
        urllib.request.HTTPCookieProcessor(),
    )


def send(payloads, url, user, password, client=None, http=None):
    if not url.startswith("https://"):
        raise ValueError("SAP_URL must start with https://")
    http = http or opener()
    service = url.rstrip("/") + SERVICE
    query = "?sap-client=" + urllib.parse.quote(client) if client else ""
    headers = {
        "Authorization": "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode(),
        "Accept": "application/json",
    }
    hello = urllib.request.Request(service + query, headers={**headers, "X-CSRF-Token": "Fetch"})
    with http.open(hello, timeout=60) as response:
        token = response.headers["x-csrf-token"]
    if not token:
        raise ValueError("SAP sent no CSRF token. Check SAP_URL.")

    created = []
    for payload in payloads:
        request = urllib.request.Request(
            service + "ProductionRoutingHeader" + query,
            data=json.dumps(payload).encode(),
            headers={**headers, "Content-Type": "application/json", "X-CSRF-Token": token},
        )
        with http.open(request, timeout=60) as response:
            routing = json.load(response)["d"]
        product = payload["to_MatlAssgmt"][0]["Product"]
        created.append((product, routing["ProductionRoutingGroup"], routing["ProductionRouting"]))
    return created


def routing_payloads(db: sqlite3.Connection):
    payloads = []
    for product_id, name in good_products(db):
        operations = db.execute(
            """SELECT o.seq, w.name, w.sap_id, o.setup_min, o.run_min
               FROM operation o JOIN work_center w ON w.id = o.work_center_id
               WHERE o.product_id = ? ORDER BY o.seq""",
            (product_id,),
        )
        payloads.append(
            {
                "Plant": PLANT,
                "BillOfOperationsDesc": name,
                "BillOfOperationsUsage": "1",
                "BillOfOperationsStatus": "4",
                "BillOfOperationsUnit": "PC",
                "to_MatlAssgmt": [{"Product": product_id, "Plant": PLANT}],
                "to_Sequence": [
                    {
                        "ProductionRoutingSequence": "0",
                        "to_Operation": [
                            {
                                "Operation": f"{seq * 10:04d}",
                                "OperationText": work_center,
                                "Plant": PLANT,
                                "WorkCenterTypeCode": "A",
                                "WorkCenterInternalID": sap_id,
                                "OperationControlProfile": "PP01",
                                "OperationReferenceQuantity": "1",
                                "OperationUnit": "PC",
                                "StandardWorkQuantity1": decimal(setup),
                                "StandardWorkQuantityUnit1": "MIN",
                                "StandardWorkQuantity2": decimal(run),
                                "StandardWorkQuantityUnit2": "MIN",
                            }
                            for seq, work_center, sap_id, setup, run in operations
                        ],
                    }
                ],
            }
        )
    return payloads
