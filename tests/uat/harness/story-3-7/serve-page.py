"""Serve one folder at `https://127.0.0.1:<port>/`: `serve-page.py <folder> <port> <cert.pem> <key.pem>`.

`WebFetch` turns `http` into `https`, so a page on plain `http` never reaches it. Start the Agent with
`UAT_EXTRA_CA=<cert.pem>`. The log on stderr shows each request.
"""

import functools
import http.server
import ssl
import sys

folder, port, certificate, key = sys.argv[1:]
handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=folder)
server = http.server.ThreadingHTTPServer(("127.0.0.1", int(port)), handler)
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.load_cert_chain(certificate, key)
server.socket = context.wrap_socket(server.socket, server_side=True)
server.serve_forever()
