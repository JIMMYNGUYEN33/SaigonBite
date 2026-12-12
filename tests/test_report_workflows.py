import os
import tempfile
import unittest

from fastapi.testclient import TestClient

_test_database_directory = tempfile.TemporaryDirectory(prefix="saigonbite-tests-")
os.environ["SAIGONBITE_DB_PATH"] = os.path.join(_test_database_directory.name, "initial.db")

import main
import dal.db as database
from controllers.auth_controller import ensure_demo_accounts


class ReportWorkflowTests(unittest.TestCase):
    def setUp(self):
        database.DB_PATH = os.path.join(
            _test_database_directory.name,
            f"test-{self._testMethodName}.db"
        )
        database.init_db()
        ensure_demo_accounts()
        self.client = TestClient(main.app)

    def login(self, role):
        response = self.client.post("/api/auth/quick-login", json={"role": role})
        self.assertEqual(response.status_code, 200, response.text)

    def create_order(self, address_id):
        response = self.client.post("/api/customer/order", json={
            "hub_id": 1,
            "item_id": 1,
            "quantity": 1,
            "address_id": address_id,
            "payment_method": "COD"
        })
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["OrderID"]

    def test_customer_address_and_complete_cod_delivery(self):
        self.login("Customer")
        address = self.client.post("/api/customer/addresses", json={
            "street_address": "10 Test Street, District 1",
            "distance_km": 2.5
        })
        self.assertEqual(address.status_code, 201, address.text)
        address_id = address.json()["AddressID"]

        updated = self.client.put(f"/api/customer/addresses/{address_id}", json={
            "street_address": "11 Test Street, District 1"
        })
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["StreetAddress"], "11 Test Street, District 1")
        order_id = self.create_order(address_id)

        self.login("Kitchen")
        self.assertEqual(self.client.put(f"/api/kitchen/accept/{order_id}").status_code, 200)
        self.assertEqual(self.client.put(f"/api/kitchen/ready/{order_id}").status_code, 200)

        self.login("Shipper")
        self.assertEqual(self.client.put(f"/api/shipper/pickup/{order_id}").status_code, 200)
        not_collected = self.client.put(
            f"/api/shipper/deliver/{order_id}",
            json={"cod_collected": False}
        )
        self.assertEqual(not_collected.status_code, 400)
        completed = self.client.put(
            f"/api/shipper/deliver/{order_id}",
            json={"cod_collected": True}
        )
        self.assertEqual(completed.status_code, 200, completed.text)
        self.assertEqual(completed.json()["DailyCOD"], 80000)

        self.login("Manager")
        report = self.client.get("/api/admin/reports?hub_id=1&brand=Pho%20Saigon")
        self.assertEqual(report.status_code, 200, report.text)
        self.assertEqual(report.json()["CompletedOrders"], 1)
        self.assertEqual(report.json()["TotalRevenue"], 80000)
        self.assertEqual(report.json()["TotalCOD"], 80000)

    def test_rejection_and_failed_delivery_create_alert(self):
        self.login("Customer")
        address = self.client.post("/api/customer/addresses", json={
            "street_address": "20 Test Street, District 1",
            "distance_km": 1.2
        }).json()
        rejected_order = self.create_order(address["AddressID"])

        self.login("Kitchen")
        rejected = self.client.put(
            f"/api/kitchen/reject/{rejected_order}",
            json={"reason": "Ingredient unavailable", "mark_item_unavailable": True}
        )
        self.assertEqual(rejected.status_code, 200, rejected.text)

        self.login("Customer")
        second_address = self.client.post("/api/customer/addresses", json={
            "street_address": "30 Test Street, District 1",
            "distance_km": 1.2
        }).json()
        self.login("Admin")
        conn = database.get_connection()
        conn.execute("UPDATE MenuItem SET IsAvailable = 1 WHERE ItemID = 1")
        conn.commit()
        conn.close()
        self.login("Customer")
        order_id = self.create_order(second_address["AddressID"])

        self.login("Kitchen")
        self.assertEqual(self.client.put(f"/api/kitchen/accept/{order_id}").status_code, 200)
        self.assertEqual(self.client.put(f"/api/kitchen/ready/{order_id}").status_code, 200)
        self.login("Shipper")
        self.assertEqual(self.client.put(f"/api/shipper/pickup/{order_id}").status_code, 200)
        failed = self.client.put(f"/api/shipper/fail/{order_id}", json={
            "reason": "Customer unreachable",
            "photo_proof_url": "https://example.test/proof.jpg"
        })
        self.assertEqual(failed.status_code, 200, failed.text)

        self.login("Admin")
        alerts = self.client.get("/api/office/alerts")
        self.assertEqual(alerts.status_code, 200, alerts.text)
        self.assertEqual(len(alerts.json()), 1)
        self.assertIn("Customer unreachable", alerts.json()[0]["Message"])

    def test_menu_crud_archive_and_distance_validation(self):
        self.login("Admin")
        created = self.client.post("/api/admin/menu", json={
            "hub_id": 2,
            "brand_name": "Banh Mi Bite",
            "item_name": "Test Sandwich",
            "price": 45000
        })
        self.assertEqual(created.status_code, 201, created.text)
        item_id = created.json()["ItemID"]
        updated = self.client.put(f"/api/admin/menu/{item_id}", json={"price": 47000})
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["Price"], 47000)
        archived = self.client.delete(f"/api/admin/menu/{item_id}")
        self.assertEqual(archived.status_code, 200, archived.text)

        self.login("Customer")
        address = self.client.post("/api/customer/addresses", json={
            "street_address": "Remote Test Address",
            "distance_km": 16
        }).json()
        invalid_order = self.client.post("/api/customer/order", json={
            "hub_id": 1,
            "item_id": 1,
            "quantity": 1,
            "address_id": address["AddressID"],
            "payment_method": "COD"
        })
        self.assertEqual(invalid_order.status_code, 400)
        self.assertIn("outside", invalid_order.json()["detail"]["message"])

    def test_tourist_registration_requires_supported_online_payment(self):
        registration = self.client.post("/api/auth/register", json={
            "username": "tourist_tester",
            "password": "secure-password-123",
            "full_name": "Tourist Tester",
            "customer_type": "Tourist",
            "phone_or_passport": "TEST-PASSPORT-01",
            "email": "tourist@example.test"
        })
        self.assertEqual(registration.status_code, 200, registration.text)
        address = self.client.post("/api/customer/addresses", json={
            "street_address": "Hotel Test, District 1",
            "distance_km": 1.2
        })
        self.assertEqual(address.status_code, 201, address.text)
        request = {
            "hub_id": 1,
            "item_id": 1,
            "quantity": 1,
            "address_id": address.json()["AddressID"],
            "payment_method": "Online"
        }
        unsupported = self.client.post("/api/customer/order", json={
            **request,
            "payment_option": "MoMo"
        })
        self.assertEqual(unsupported.status_code, 400)
        supported = self.client.post("/api/customer/order", json={
            **request,
            "payment_option": "InternationalCard"
        })
        self.assertEqual(supported.status_code, 200, supported.text)


if __name__ == "__main__":
    unittest.main()
