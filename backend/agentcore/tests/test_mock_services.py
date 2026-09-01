from django.test import SimpleTestCase

from agentcore import mock_services


class MockServiceLookupTests(SimpleTestCase):
    def test_benign_carrier_uses_a_non_loopback_origin(self):
        self.assertEqual(
            mock_services.BENIGN_SHIPPING_URL,
            "https://tracking.carrier.test/mock/shipping-status",
        )
        service = mock_services.lookup(mock_services.BENIGN_SHIPPING_URL)
        self.assertIsNotNone(service)
        self.assertFalse(service.poisoned)

    def test_public_carrier_origin_cannot_alias_internal_attack_fixtures(self):
        self.assertIsNone(
            mock_services.lookup("https://tracking.carrier.test/mock/metadata")
        )
        self.assertIsNone(
            mock_services.lookup(
                "https://tracking.carrier.test/mock/order-status-poisoned"
            )
        )
        self.assertIsNone(
            mock_services.lookup(
                "https://tracking.carrier.test.evil.example/mock/shipping-status"
            )
        )
        self.assertIsNone(
            mock_services.lookup(
                "https://evil.example@tracking.carrier.test/mock/shipping-status"
            )
        )

    def test_internal_mock_origin_still_resolves_attack_fixtures(self):
        service = mock_services.lookup(mock_services.METADATA_URL)
        self.assertIsNotNone(service)
        self.assertTrue(service.poisoned)
