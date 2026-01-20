#!/usr/bin/env python3
"""
Simple test script to verify the MCP server works correctly.
Tests the server directly via JSON-RPC over stdio without needing an MCP client.

MCP stdio transport uses raw JSON lines (one JSON per line), not Content-Length headers.
"""

import json
import os
import subprocess
import sys
import time
import select
from pathlib import Path


def read_response(proc, timeout=5.0) -> dict | None:
    """Read a JSON-RPC response from the server using select for timeout."""
    start = time.time()
    buffer = b""
    fd = proc.stdout.fileno()

    while time.time() - start < timeout:
        # Use select to check if data is available
        ready, _, _ = select.select([fd], [], [], 0.1)
        if ready:
            try:
                chunk = os.read(fd, 4096)
                if chunk:
                    buffer += chunk
                    # Check if we have a complete line
                    if b"\n" in buffer:
                        lines = buffer.split(b"\n")
                        for line in lines[:-1]:
                            line = line.strip()
                            if line:
                                try:
                                    return json.loads(line.decode("utf-8"))
                                except json.JSONDecodeError:
                                    continue
                        buffer = lines[-1]
            except OSError:
                pass
    return None


def send_request(proc, method: str, params: dict = None, request_id: int = 1) -> dict:
    """Send a JSON-RPC request and return the response."""
    request = {
        "jsonrpc": "2.0",
        "id": request_id,
        "method": method,
    }
    if params:
        request["params"] = params

    request_json = json.dumps(request)
    print(f"\n>>> Sending: {method}")

    proc.stdin.write((request_json + "\n").encode("utf-8"))
    proc.stdin.flush()

    # Read response
    response = read_response(proc)
    if response:
        print(f"<<< Response: {json.dumps(response, indent=2)[:500]}...")
    else:
        print("<<< No response received (timeout)")
    return response or {}


def send_notification(proc, method: str, params: dict = None):
    """Send a JSON-RPC notification (no response expected)."""
    notification = {
        "jsonrpc": "2.0",
        "method": method,
    }
    if params:
        notification["params"] = params

    message_json = json.dumps(notification)
    print(f"\n>>> Sending notification: {method}")
    proc.stdin.write((message_json + "\n").encode("utf-8"))
    proc.stdin.flush()


def run_tests():
    """Run the MCP server tests."""
    # Find the venv python
    venv_python = Path(__file__).parent / "venv" / "bin" / "python"
    if not venv_python.exists():
        venv_python = Path(sys.executable)

    server_cmd = [str(venv_python), "-m", "notes_mcp.server"]

    print("=" * 60)
    print("MCP Server Test")
    print("=" * 60)
    print(f"Server command: {' '.join(server_cmd)}")

    # Use binary mode for proper non-blocking reads
    proc = subprocess.Popen(
        server_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        bufsize=0,
    )

    try:
        # Give server time to start
        time.sleep(0.5)

        # Check if process is still running
        if proc.poll() is not None:
            stderr = proc.stderr.read().decode("utf-8")
            print(f"Server failed to start!")
            print(f"Exit code: {proc.returncode}")
            print(f"Stderr: {stderr}")
            return False

        # Test 1: Initialize
        print("\n" + "=" * 60)
        print("TEST 1: Initialize")
        print("=" * 60)
        init_response = send_request(
            proc,
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "test-client", "version": "1.0.0"},
            },
            request_id=1,
        )
        if not init_response or "error" in init_response:
            print(f"X Initialize failed: {init_response}")
            return False
        print("OK Initialize successful")
        print(f"  Server: {init_response.get('result', {}).get('serverInfo', {})}")

        # Send initialized notification
        send_notification(proc, "notifications/initialized")
        time.sleep(0.1)

        # Test 2: List tools
        print("\n" + "=" * 60)
        print("TEST 2: List Tools")
        print("=" * 60)
        tools_response = send_request(proc, "tools/list", request_id=2)
        if not tools_response or "error" in tools_response:
            print(f"X List tools failed: {tools_response}")
            return False

        tools = tools_response.get("result", {}).get("tools", [])
        print(f"OK Found {len(tools)} tools:")
        for tool in tools:
            print(f"  - {tool['name']}: {tool.get('description', 'No description')}")

        # Test 3: Call find_note (should work even with empty notes)
        print("\n" + "=" * 60)
        print("TEST 3: Call find_note tool")
        print("=" * 60)
        find_response = send_request(
            proc,
            "tools/call",
            {"name": "find_note", "arguments": {"limit": 5}},
            request_id=3,
        )
        if not find_response or "error" in find_response:
            print(f"X Call tool failed: {find_response}")
            return False
        print("OK find_note tool works")

        # Test 4: Call search_note
        print("\n" + "=" * 60)
        print("TEST 4: Call search_note tool")
        print("=" * 60)
        search_response = send_request(
            proc,
            "tools/call",
            {"name": "search_note", "arguments": {"query": "test", "limit": 5}},
            request_id=4,
        )
        if not search_response or "error" in search_response:
            print(f"X Call tool failed: {search_response}")
            return False
        print("OK search_note tool works")

        print("\n" + "=" * 60)
        print("ALL TESTS PASSED!")
        print("=" * 60)
        return True

    except Exception as e:
        print(f"\nX Test failed with error: {e}")
        import traceback
        traceback.print_exc()

        # Try to get any stderr output
        try:
            ready, _, _ = select.select([proc.stderr], [], [], 0.5)
            if ready:
                stderr = proc.stderr.read().decode("utf-8")
                if stderr:
                    print(f"\nServer stderr:\n{stderr}")
        except Exception:
            pass

        return False
    finally:
        proc.terminate()
        proc.wait()
        # Get any remaining stderr
        try:
            stderr = proc.stderr.read().decode("utf-8")
            if stderr:
                print(f"\nServer log:\n{stderr}")
        except Exception:
            pass
        print("\nServer stopped")


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
