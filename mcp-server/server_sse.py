"""
TRACE MCP-Server – SSE Transport Wrapper
=========================================
Startet den TRACE MCP-Server als HTTP/SSE-Dienst,
damit remote Clients (Kiro auf anderem Mac) darauf zugreifen können.

Usage: python3 server_sse.py [--port 8090]
"""
import argparse
from starlette.applications import Starlette
from starlette.routing import Route
from starlette.responses import JSONResponse
from mcp.server.sse import SseServerTransport

# Import the existing server instance
from server import server

# SSE transport
sse = SseServerTransport("/messages/")


async def handle_sse(request):
    async with sse.connect_sse(request.scope, request.receive, request._send) as streams:
        await server.run(streams[0], streams[1], server.create_initialization_options())


async def handle_messages(request):
    await sse.handle_post_message(request.scope, request.receive, request._send)


async def health(request):
    return JSONResponse({"status": "ok", "server": "trace-mcp-sse"})


app = Starlette(
    routes=[
        Route("/health", health),
        Route("/sse", handle_sse),
        Route("/messages/", handle_messages, methods=["POST"]),
    ],
)


if __name__ == "__main__":
    import uvicorn
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8090)
    parser.add_argument("--host", type=str, default="0.0.0.0")
    args = parser.parse_args()
    print(f"TRACE MCP-Server (SSE) starting on {args.host}:{args.port}")
    uvicorn.run(app, host=args.host, port=args.port)
