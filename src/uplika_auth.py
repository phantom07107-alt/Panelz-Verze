"""Local OAuth 2.1 browser approval for the hosted Uplika MCP service."""
import asyncio
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from queue import Queue, Empty
from threading import Thread
from urllib.parse import urlparse, parse_qs
import webbrowser


class MemoryTokenStorage:
    """OAuth tokens live in memory only; the next run may request approval again."""
    def __init__(self):
        self.tokens = None
        self.client_info = None

    async def get_tokens(self):
        return self.tokens

    async def set_tokens(self, tokens):
        self.tokens = tokens

    async def get_client_info(self):
        return self.client_info

    async def set_client_info(self, client_info):
        self.client_info = client_info


@contextmanager
def oauth_provider(endpoint):
    from mcp.client.auth import OAuthClientProvider
    from mcp.shared.auth import OAuthClientMetadata

    callbacks = Queue()

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass  # OAuth authorization codes must never be printed to logs.

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path != '/callback':
                self.send_error(404)
                return
            params = parse_qs(parsed.query)
            code = params.get('code', [None])[0]
            state = params.get('state', [None])[0]
            callbacks.put((code, state))
            self.send_response(200 if code else 400)
            self.send_header('Content-Type', 'text/plain; charset=utf-8')
            self.end_headers()
            self.wfile.write(b'Authorization received. Return to Panelz Verze.' if code else b'Authorization was not granted.')

    server = HTTPServer(('127.0.0.1', 0), Callback)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        redirect_uri = f'http://127.0.0.1:{server.server_port}/callback'

        async def redirect_handler(url):
            print('Approve Uplika access in your browser.')
            await asyncio.to_thread(webbrowser.open, url)

        async def callback_handler():
            try:
                code, state = await asyncio.to_thread(callbacks.get, True, 300)
            except Empty:
                raise RuntimeError('Uplika OAuth approval timed out.') from None
            if not code:
                raise RuntimeError('Uplika OAuth access was not approved.')
            return code, state  # MCP SDK validates state and handles PKCE.

        yield OAuthClientProvider(
            server_url=endpoint,
            client_metadata=OAuthClientMetadata(client_name='Panelz Verze',
                redirect_uris=[redirect_uri], token_endpoint_auth_method='none'),
            storage=MemoryTokenStorage(), redirect_handler=redirect_handler,
            callback_handler=callback_handler,
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
