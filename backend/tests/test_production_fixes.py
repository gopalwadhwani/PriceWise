from unittest.mock import patch

from backend.app.search import trigger_price_drop_alerts
from backend.app.services.email_notifier import email_notifier
from backend.app.services.image_search import image_search_service
from backend.app.services.storage import storage_service


def test_price_drop_alert_triggers_once_per_lower_price():
    with (
        patch.object(storage_service, "_save_local_file"),
        patch.object(storage_service, "is_firestore_active", False),
    ):
        original_alerts = list(storage_service._memory_alerts)
        try:
            storage_service._memory_alerts = []
            storage_service.save_alert({
                "email": "test@example.com",
                "product_id": "prod_alert_test",
                "product_title": "Test Phone",
                "initial_price": 50000.0,
            })

            with patch.object(email_notifier, "send_price_drop_alert") as mock_send:
                # Same price -> no trigger
                assert trigger_price_drop_alerts("prod_alert_test", "Test Phone", 50000.0, "Amazon", "#") == 0
                assert mock_send.call_count == 0

                # Price drops -> triggers once
                assert trigger_price_drop_alerts("prod_alert_test", "Test Phone", 47000.0, "Amazon", "#") == 1
                assert mock_send.call_count == 1

                # Re-checking at same dropped price -> does not spam
                assert trigger_price_drop_alerts("prod_alert_test", "Test Phone", 47000.0, "Amazon", "#") == 0
                assert mock_send.call_count == 1

                # Drops even further -> triggers again cleanly
                assert trigger_price_drop_alerts("prod_alert_test", "Test Phone", 45000.0, "Flipkart", "#") == 1
                assert mock_send.call_count == 2
        finally:
            storage_service._memory_alerts = original_alerts


def test_image_filename_keyword_cleanup():
    assert image_search_service._infer_keywords_from_filename("IMG_20261209_apple_iphone_16_1080x1920.jpg") == "apple iphone 16"
    assert image_search_service._infer_keywords_from_filename("Screenshot_20261209.png") == "smartphone"
