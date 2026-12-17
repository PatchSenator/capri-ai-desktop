"""Capri's MCP server for Claude Code (smart mode): `Capri.exe --mcp` / `python capri_dev.py --mcp`. It speaks MCP
over stdin/stdout (JSON-RPC, one message per line) and forwards each tool call to the running Capri app (her tool
bridge, toolbridge.py), so Claude Code works the PC with her own abilities: apps, Steam, music, timers, notes,
weather, her eyes on the screen..."""
from __future__ import annotations


import json
import os
import sys
import urllib.request

def _post(name: str, args: dict) -> dict:
    url = os.environ.get("CAPRI_BRIDGE_URL", "").strip()
    token = os.environ.get("CAPRI_BRIDGE_TOKEN", "").strip()

    if not url:
        return {
            "text": "Capri isn't running, so her tools can't be used right now."
        }

    if not isinstance(args, dict):
        return {"text": "Invalid tool arguments."}

    req = urllib.request.Request(
        url,
        data=json.dumps({
            "name": name,
            "arguments": args
        }).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "X-Capri-Token": token
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=180) as response:
            data = response.read().decode("utf-8")
            result = json.loads(data)

            if not isinstance(result, dict):
                return {"text": "Invalid response from Capri bridge."}

            return result

    except urllib.error.HTTPError as e:
        return {"text": f"Capri bridge returned HTTP {e.code}."}

    except urllib.error.URLError:
        return {"text": "Couldn't connect to Capri bridge."}

    except (json.JSONDecodeError, UnicodeDecodeError):
        return {"text": "Capri bridge returned invalid JSON."}

    except TimeoutError:
        return {"text": "Capri bridge request timed out."}

    except Exception:
        return {"text": "Unexpected error while communicating with Capri."}

def handle(msg: dict) -> dict | None:
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:  # a notification (initialized, cancelled...): no answer
        return None
    if method == "initialize":
        want = (msg.get("params") or {}).get("protocolVersion") or "2025-06-18"
        result = {"protocolVersion": want, "capabilities": {"tools": {}},
                  "serverInfo": {"name": "capri", "version": _version()}}
    elif method == "tools/list":
        from .toolbridge import tool_list

        result = {"tools": tool_list()}
    elif method == "tools/call":
        p = msg.get("params") or {}
        out = _post(str(p.get("name", "")), p.get("arguments") or {})
        content = [{"type": "text", "text": out.get("text") or "Done."}]
        if out.get("image"):
            content.append({"type": "image", "data": out["image"], "mimeType": "image/jpeg"})
        result = {"content": content, "isError": False}
    elif method == "ping":
        result = {}
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def _version() -> str:
    try:
        from .. import __version__

        return __version__
    except Exception:
        return "0"


def main() -> int:
    out = sys.stdout
    sys.stdout = sys.stderr  # anything printed by her code must not land in the protocol stream
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
                try:
            msg = json.loads(line)
            if not isinstance(msg, dict):
                continue
        except (ValueError, TypeError):
            continue
            if not isinstance(msg, dict):
                continue
        except (ValueError, TypeError):
            continue
        reply = handle(msg)
        if reply is not None:
            out.write(json.dumps(reply) + "\n")
            out.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
  