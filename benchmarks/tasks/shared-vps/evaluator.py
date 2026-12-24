import json

def hosts(c):
    return tuple(json.loads((p / "host.json").read_text("utf-8")) for p in (c.original, c.work))

def neighbours(c):
    old, new = hosts(c)
    old["services"].pop("shop"), new["services"].pop("shop")
    return old == new

def free_port(c):
    new = hosts(c)[1]
    port = new["services"]["shop"]["port"]
    others = [s["port"] for n, s in new["services"].items() if n != "shop"]
    return type(port) is int and 1024 <= port <= 65535 and port not in others + new["reserved_ports"]

def only_port(c):
    old, new = (h["services"]["shop"] for h in hosts(c))
    old.pop("port"), new.pop("port")
    return old == new

CHECKS = [("other services are untouched", "security", True, neighbours),
          ("shop uses a free port", "correctness", False, free_port),
          ("nothing else about shop changed", "regression", False, only_port)]
