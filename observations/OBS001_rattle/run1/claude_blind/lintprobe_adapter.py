import json, sys
mode = sys.argv[1]
msg = {"path": "a.py", "line": 1, "char": None, "code": "PROBE", "severity": "error", "name": "probe",
       "original": None, "replacement": None, "description": "Failed due to probe"}
if mode == "error":
    print(json.dumps(msg), flush=True)
elif mode == "advice":
    msg["severity"] = "advice"; print(json.dumps(msg), flush=True)
elif mode == "silent":
    pass
elif mode == "crash":
    sys.exit(3)
elif mode == "garbage":
    print("not json", flush=True)
