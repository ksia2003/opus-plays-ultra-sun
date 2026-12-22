"""Carries one request line from stdin to the host and prints its answer. Runs on the PC."""
import socket, sys
s = socket.create_connection(("127.0.0.1", 45990), 10); s.settimeout(float(sys.argv[1]) if len(sys.argv) > 1 else 300)
s.sendall(sys.stdin.buffer.readline()); f = s.makefile("rb"); sys.stdout.buffer.write(f.readline())
