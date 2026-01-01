"""Tests for webhook functionality."""

import asyncio
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

from iuselinux.webhook import send_webhook, notify_new_messages


class TestSendWebhook:
    """Tests for send_webhook function."""

    @pytest.mark.asyncio
    async def test_successful_webhook_send(self):
        """Test successful webhook delivery."""
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()

        with patch("iuselinux.webhook.httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(
                return_value=mock_response
            )

            result = await send_webhook(
                "https://example.com/webhook",
                {"test": "data"},
                timeout=5.0,
                retry_count=1,
            )

            assert result is True
            mock_client.return_value.__aenter__.return_value.post.assert_called_once()

    @pytest.mark.asyncio
    async def test_webhook_retry_on_failure(self):
        """Test webhook retry logic on failure."""
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock(
            side_effect=Exception("Network error")
        )

        with patch("iuselinux.webhook.httpx.AsyncClient") as mock_client:
            mock_client.return_value.__aenter__.return_value.post = AsyncMock(
                side_effect=Exception("Network error")
            )

            result = await send_webhook(
                "https://example.com/webhook",
                {"test": "data"},
                timeout=5.0,
                retry_count=3,
            )

            assert result is False
            # Should have tried 3 times
            assert mock_client.return_value.__aenter__.return_value.post.call_count == 3

    @pytest.mark.asyncio
    async def test_webhook_eventual_success_after_retry(self):
        """Test webhook succeeds after retries."""
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()

        with patch("iuselinux.webhook.httpx.AsyncClient") as mock_client:
            # Fail twice, then succeed
            mock_post = AsyncMock(
                side_effect=[
                    Exception("Network error"),
                    Exception("Network error"),
                    mock_response,
                ]
            )
            mock_client.return_value.__aenter__.return_value.post = mock_post

            result = await send_webhook(
                "https://example.com/webhook",
                {"test": "data"},
                timeout=5.0,
                retry_count=3,
            )

            assert result is True
            assert mock_post.call_count == 3


class TestNotifyNewMessages:
    """Tests for notify_new_messages function."""

    @pytest.mark.asyncio
    async def test_webhook_disabled(self):
        """Test that no webhook is sent when disabled."""
        with patch("iuselinux.webhook.get_config_value") as mock_get_config:
            mock_get_config.return_value = False

            with patch("iuselinux.webhook.send_webhook") as mock_send:
                await notify_new_messages([{"text": "test"}])
                mock_send.assert_not_called()

    @pytest.mark.asyncio
    async def test_webhook_enabled_sends_to_all_urls(self):
        """Test webhook sends to all configured URLs."""

        def mock_config(key):
            config = {
                "webhook_enabled": True,
                "webhook_urls": [
                    "https://example.com/webhook1",
                    "https://example.com/webhook2",
                ],
                "webhook_timeout": 10.0,
                "webhook_retry_count": 3,
                "webhook_only_others": False,
            }
            return config.get(key)

        with patch("iuselinux.webhook.get_config_value", side_effect=mock_config):
            with patch("iuselinux.webhook.send_webhook", new_callable=AsyncMock) as mock_send:
                mock_send.return_value = True
                messages = [{"text": "test message", "is_from_me": False}]

                await notify_new_messages(messages)

                # Should have sent to both URLs
                assert mock_send.call_count == 2

    @pytest.mark.asyncio
    async def test_webhook_only_others_filters_my_messages(self):
        """Test that webhook_only_others filters out is_from_me messages."""

        def mock_config(key):
            config = {
                "webhook_enabled": True,
                "webhook_urls": ["https://example.com/webhook"],
                "webhook_timeout": 10.0,
                "webhook_retry_count": 3,
                "webhook_only_others": True,
            }
            return config.get(key)

        with patch("iuselinux.webhook.get_config_value", side_effect=mock_config):
            with patch("iuselinux.webhook.send_webhook", new_callable=AsyncMock) as mock_send:
                mock_send.return_value = True
                messages = [
                    {"text": "from me", "is_from_me": True},
                    {"text": "from others", "is_from_me": False},
                ]

                await notify_new_messages(messages)

                # Should send webhook with only 1 message (from others)
                if mock_send.called:
                    call_args = mock_send.call_args
                    payload = call_args[0][1]
                    assert payload["count"] == 1
                    assert len(payload["messages"]) == 1
                    assert payload["messages"][0]["text"] == "from others"

    @pytest.mark.asyncio
    async def test_webhook_no_urls_configured(self):
        """Test that no webhook is sent when no URLs configured."""

        def mock_config(key):
            config = {
                "webhook_enabled": True,
                "webhook_urls": [],
                "webhook_timeout": 10.0,
                "webhook_retry_count": 3,
                "webhook_only_others": False,
            }
            return config.get(key)

        with patch("iuselinux.webhook.get_config_value", side_effect=mock_config):
            with patch("iuselinux.webhook.send_webhook", new_callable=AsyncMock) as mock_send:
                await notify_new_messages([{"text": "test"}])
                mock_send.assert_not_called()

    @pytest.mark.asyncio
    async def test_webhook_payload_structure(self):
        """Test webhook payload has correct structure."""

        def mock_config(key):
            config = {
                "webhook_enabled": True,
                "webhook_urls": ["https://example.com/webhook"],
                "webhook_timeout": 10.0,
                "webhook_retry_count": 3,
                "webhook_only_others": False,
            }
            return config.get(key)

        with patch("iuselinux.webhook.get_config_value", side_effect=mock_config):
            with patch("iuselinux.webhook.send_webhook", new_callable=AsyncMock) as mock_send:
                mock_send.return_value = True
                messages = [
                    {"text": "message 1", "is_from_me": False},
                    {"text": "message 2", "is_from_me": True},
                ]

                await notify_new_messages(messages)

                # Check payload structure
                call_args = mock_send.call_args
                payload = call_args[0][1]
                assert "event" in payload
                assert payload["event"] == "new_messages"
                assert "messages" in payload
                assert "count" in payload
                assert payload["count"] == 2
                assert len(payload["messages"]) == 2
