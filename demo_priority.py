import urllib.request
import json
import time

BASE_URL = "http://localhost/api/tasks"
TINY_IMAGE = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="

def post_json(url, data):
    req = urllib.request.Request(url, data=json.dumps(data).encode('utf-8'), headers={'Content-Type': 'application/json'})
    urllib.request.urlopen(req)

print("Starting Priority Queue Demo...")

print("Submitting 10 LOW priority tasks (generate-pdf)...")
for i in range(10):
    post_json(f"{BASE_URL}/generate-pdf/", {"title": f"PDF {i}", "content": "Low priority"})

print("Enqueued 10 PDFs (Queue: low)")

print("Submitting 1 HIGH priority task (resize-image)...")
post_json(f"{BASE_URL}/resize-image/", {"image_b64": TINY_IMAGE, "width": 100, "height": 100})
print("Enqueued 1 Image (Queue: high)")

print("All tasks submitted!")
