import json, sys
channel = [json.loads(line) for line in open(sys.argv[1]) if line.strip()]
inbox = [json.loads(line) for line in open(sys.argv[2]) if line.strip()]
message = [line for line in channel if line["kind"] == "channel.message"][-1]
items = [line["id"] for line in inbox if line["kind"] == "inbox.item" and line["ref"] == message["id"]]
acked = {item for line in inbox if line["kind"] == "inbox.acked" for item in line["items"]}
print("item-acked", sum(1 for item in items if item in acked))
