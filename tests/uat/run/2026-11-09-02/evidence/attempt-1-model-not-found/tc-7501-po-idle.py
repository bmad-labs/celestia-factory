import json, sys
sessions = json.load(open(sys.argv[1]))["sessions"]
status = next((session["status"] for session in sessions if session["agent_id"] == "po"), "absent")
print("po-idle", status == "idle")
