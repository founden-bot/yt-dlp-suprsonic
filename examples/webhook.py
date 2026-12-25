"""Get the file sent to your own server instead of waiting for it. Python with Flask and the Standard Webhooks library:

    pip install flask standardwebhooks
    export SUPRSONIC_WEBHOOK_SECRET=$(curl -s https://suprsonic.ai/v1/webhooks/secret \\
      -H "Authorization: Bearer $SUPRSONIC_API_KEY" | jq -r .data.secret)
    flask --app webhook run --port 8000

Then name this server's public https address with each download:

    {"url": "https://www.youtube.com/watch?v=jNQXAC9IVRw", "webhook_url": "https://api.yourapp.com/hooks/video"}
"""

import os
import urllib.request
from pathlib import Path

from flask import Flask, abort, request
from standardwebhooks import Webhook, WebhookVerificationError

app = Flask(__name__)
secret = Webhook(os.environ["SUPRSONIC_WEBHOOK_SECRET"])
handled: set[str] = set()  # your database, in a program that runs more than once


@app.post("/hooks/video")
def video():
    try:
        event = secret.verify(request.get_data(), dict(request.headers))
    except WebhookVerificationError:
        abort(401)
    if request.headers["webhook-id"] in handled:  # the same news again, because an answer of yours was late
        return "", 204
    if event["success"]:
        data = event["data"]
        # Over a file of some size, hand this to a queue: the answer is awaited for 15 seconds.
        urllib.request.urlretrieve(data["download_url"], Path(data["filename"]).name)
    else:
        print("No file:", event["error"]["code"], event["error"]["message"])
    handled.add(request.headers["webhook-id"])
    return "", 204
