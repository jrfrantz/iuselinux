# Webhooks for iUseLinux

This document describes the webhook functionality for receiving notifications about new iMessages.

## Overview

Webhooks allow you to receive HTTP POST notifications whenever new messages arrive. This is useful for integrating iUseLinux with other services, automation tools, or custom notification systems.

## Configuration

Webhooks can be configured via the API or by editing the configuration file directly.

### Via API

Use the `/config` endpoint to configure webhooks:

```bash
# Enable webhooks and add a webhook URL
curl -X PUT http://localhost:1960/config \
  -H "Content-Type: application/json" \
  -d '{
    "webhook_enabled": true,
    "webhook_urls": ["https://your-server.com/webhook"],
    "webhook_only_others": false
  }'
```

### Configuration Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `webhook_enabled` | boolean | `false` | Enable/disable webhook notifications |
| `webhook_urls` | array of strings | `[]` | List of webhook URLs to notify |
| `webhook_timeout` | float | `10.0` | Request timeout in seconds |
| `webhook_retry_count` | integer | `3` | Number of retries on failure |
| `webhook_only_others` | boolean | `false` | Only send webhooks for messages from others (not `is_from_me`) |

### Via Configuration File

Edit `~/Library/Application Support/iuselinux/config.json`:

```json
{
  "webhook_enabled": true,
  "webhook_urls": [
    "https://your-server.com/webhook",
    "https://another-server.com/webhook"
  ],
  "webhook_timeout": 10.0,
  "webhook_retry_count": 3,
  "webhook_only_others": false
}
```

## Webhook Payload

When new messages are detected, a POST request is sent to each configured webhook URL with the following JSON payload:

```json
{
  "event": "new_messages",
  "count": 2,
  "messages": [
    {
      "rowid": 12345,
      "guid": "p:0/xxx-xxx-xxx",
      "text": "Hello, world!",
      "timestamp": "2026-01-01T12:00:00.000000",
      "is_from_me": false,
      "handle_id": "+1234567890",
      "chat_id": 1,
      "tapback_type": null,
      "associated_guid": null,
      "attachments": [],
      "contact": {
        "name": "John Doe",
        "phone": "+1234567890",
        "email": null
      }
    },
    {
      "rowid": 12346,
      "guid": "p:1/yyy-yyy-yyy",
      "text": "How are you?",
      "timestamp": "2026-01-01T12:00:05.000000",
      "is_from_me": false,
      "handle_id": "+1234567890",
      "chat_id": 1,
      "tapback_type": null,
      "associated_guid": null,
      "attachments": [],
      "contact": {
        "name": "John Doe",
        "phone": "+1234567890",
        "email": null
      }
    }
  ]
}
```

## Webhook Server Example

Here's a simple Python Flask server to receive webhook notifications:

```python
from flask import Flask, request, jsonify

app = Flask(__name__)

@app.route('/webhook', methods=['POST'])
def webhook():
    data = request.json
    event = data.get('event')

    if event == 'new_messages':
        count = data.get('count')
        messages = data.get('messages', [])

        print(f"Received {count} new messages:")
        for msg in messages:
            sender = msg.get('contact', {}).get('name', msg.get('handle_id'))
            text = msg.get('text')
            print(f"  - From {sender}: {text}")

    return jsonify({"status": "ok"}), 200

if __name__ == '__main__':
    app.run(port=5000)
```

## How It Works

1. **WebSocket Polling**: iUseLinux continuously polls the Messages database for new messages
2. **Detection**: When new messages are detected, they are formatted as MessageResponse objects
3. **Webhook Notification**: If webhooks are enabled, HTTP POST requests are sent to all configured URLs
4. **Retry Logic**: Failed webhook requests are retried up to `webhook_retry_count` times with exponential backoff

## Filtering Messages

### Only Receive Messages from Others

If you only want to receive webhooks for messages sent by others (not messages you send), set `webhook_only_others` to `true`:

```bash
curl -X PUT http://localhost:1960/config \
  -H "Content-Type: application/json" \
  -d '{
    "webhook_only_others": true
  }'
```

This filters out any messages where `is_from_me` is `true` before sending the webhook.

## Multiple Webhook URLs

You can configure multiple webhook URLs to receive notifications in parallel:

```json
{
  "webhook_urls": [
    "https://server1.com/webhook",
    "https://server2.com/webhook",
    "https://server3.com/webhook"
  ]
}
```

All URLs will receive the same payload simultaneously.

## Error Handling

- **Timeout**: Requests that exceed `webhook_timeout` seconds will be retried
- **HTTP Errors**: Non-2xx responses will trigger a retry
- **Network Errors**: Connection failures will trigger a retry
- **Retry Behavior**: Retries use exponential backoff (2s, 4s, 8s, etc.)

Webhook failures are logged but do not affect the normal operation of iUseLinux.

## Security Considerations

1. **HTTPS**: Always use HTTPS webhook URLs to protect message content in transit
2. **Authentication**: Consider adding authentication to your webhook endpoint
3. **Validation**: Validate webhook payloads on your server
4. **Rate Limiting**: Implement rate limiting on your webhook endpoint to prevent abuse

## Debugging

To view webhook logs, set the log level to INFO or DEBUG:

```bash
curl -X PUT http://localhost:1960/config \
  -H "Content-Type: application/json" \
  -d '{"log_level": "INFO"}'
```

Then check the application logs for webhook-related messages.

## Example Use Cases

- **Slack Integration**: Forward iMessages to a Slack channel
- **Custom Notifications**: Send desktop/mobile notifications via push services
- **Automation**: Trigger automated responses or workflows based on message content
- **Logging**: Archive messages to a database or file storage
- **Analytics**: Track message patterns and statistics
