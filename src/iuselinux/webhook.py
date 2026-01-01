"""Webhook notification system for new messages."""

import asyncio
import logging
from typing import Any

import httpx

from .config import get_config_value

logger = logging.getLogger(__name__)


async def send_webhook(
    webhook_url: str,
    payload: dict[str, Any],
    timeout: float = 10.0,
    retry_count: int = 3,
) -> bool:
    """Send a webhook POST request with retry logic.

    Args:
        webhook_url: The URL to send the webhook to
        payload: The JSON payload to send
        timeout: Request timeout in seconds
        retry_count: Number of retries on failure

    Returns:
        True if successful, False otherwise
    """
    for attempt in range(retry_count):
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    webhook_url,
                    json=payload,
                    timeout=timeout,
                    headers={"Content-Type": "application/json"},
                )
                response.raise_for_status()
                logger.info(
                    "Webhook sent successfully to %s (attempt %d/%d)",
                    webhook_url,
                    attempt + 1,
                    retry_count,
                )
                return True
        except httpx.HTTPStatusError as e:
            logger.warning(
                "Webhook HTTP error for %s (attempt %d/%d): %s",
                webhook_url,
                attempt + 1,
                retry_count,
                e,
            )
        except httpx.RequestError as e:
            logger.warning(
                "Webhook request error for %s (attempt %d/%d): %s",
                webhook_url,
                attempt + 1,
                retry_count,
                e,
            )
        except Exception as e:
            logger.error(
                "Unexpected webhook error for %s (attempt %d/%d): %s",
                webhook_url,
                attempt + 1,
                retry_count,
                e,
            )

        # Wait before retrying (exponential backoff)
        if attempt < retry_count - 1:
            await asyncio.sleep(2**attempt)

    logger.error("Webhook failed after %d attempts: %s", retry_count, webhook_url)
    return False


async def notify_new_messages(messages: list[dict[str, Any]]) -> None:
    """Send webhook notifications for new messages.

    Args:
        messages: List of message dictionaries (already formatted as MessageResponse)
    """
    # Check if webhooks are enabled
    webhook_enabled = get_config_value("webhook_enabled")
    if not webhook_enabled:
        return

    # Get webhook URLs
    webhook_urls = get_config_value("webhook_urls")
    if not webhook_urls or not isinstance(webhook_urls, list):
        return

    # Get webhook settings
    webhook_timeout = get_config_value("webhook_timeout")
    webhook_retry_count = get_config_value("webhook_retry_count")
    webhook_only_others = get_config_value("webhook_only_others")

    # Filter messages if webhook_only_others is enabled
    if webhook_only_others:
        messages = [msg for msg in messages if not msg.get("is_from_me", False)]

    if not messages:
        return

    # Prepare payload
    payload = {
        "event": "new_messages",
        "messages": messages,
        "count": len(messages),
    }

    logger.info("Sending webhook notifications for %d messages", len(messages))

    # Send to all configured webhook URLs in parallel
    tasks = [
        send_webhook(url, payload, webhook_timeout, webhook_retry_count)
        for url in webhook_urls
    ]
    await asyncio.gather(*tasks, return_exceptions=True)
