#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MOSS 无线视频中继 (port 8080)。

设备侧以 WebSocket 客户端连 `/stream`,每帧发一个 binary 帧 = 一帧 QVGA JPEG。
本服务把最新帧缓存并广播给浏览器;浏览器开 `/video` 拿 MJPEG 实况流,`/` 是播放页。

依赖: 仅 aiohttp (conda env: video-relay)
启动: python main.py  (绑定 0.0.0.0:8080,并入 start-all.bat)
"""
import asyncio

import aiohttp
from aiohttp import web

BOUNDARY = b"frame"
latest_jpeg = None                 # 最近一帧 JPEG(bytes),供晚连的浏览器立即显示
browsers = set()                   # 每个浏览器一个 asyncio.Queue(存待发帧)


def _broadcast(data: bytes) -> None:
    """把新帧投给所有浏览器队列;慢客户端丢最旧帧保最新。"""
    for q in list(browsers):
        try:
            q.put_nowait(data)
        except asyncio.QueueFull:
            try:
                q.get_nowait()     # 丢最旧
            except asyncio.QueueEmpty:
                pass
            try:
                q.put_nowait(data)
            except asyncio.QueueFull:
                pass


async def handle_stream(request: web.Request) -> web.Response:
    """设备推流端:WS `/stream`,收 binary 帧。"""
    ws = web.WebSocketResponse(max_msg_size=65535 + 1024)
    await ws.prepare(request)
    print("[stream] device connected")
    try:
        async for msg in ws:
            if msg.type == aiohttp.WSMsgType.BINARY:
                global latest_jpeg
                latest_jpeg = msg.data
                _broadcast(msg.data)
                continue
            if msg.type == aiohttp.WSMsgType.ERROR:
                print(f"[stream] error: {ws.exception()}")
                break
            if msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSING):
                break
    finally:
        print("[stream] device disconnected")
    return ws


async def handle_video(request: web.Request) -> web.StreamResponse:
    """浏览器取流:MJPEG `multipart/x-mixed-replace /video`。"""
    resp = web.StreamResponse(status=200, headers={
        "Content-Type": "multipart/x-mixed-replace; boundary=" + BOUNDARY.decode(),
        "Cache-Control": "no-cache, no-store, must-revalidate",
        "Pragma": "no-cache",
    })
    await resp.prepare(request)
    q: asyncio.Queue[bytes] = asyncio.Queue(maxsize=2)
    browsers.add(q)
    try:
        # 浏览器新连先补一帧当前缓冲,避免首次落白
        if latest_jpeg is not None:
            try:
                q.put_nowait(latest_jpeg)
            except asyncio.QueueFull:
                pass
        while True:
            data = await q.get()
            header = b"--" + BOUNDARY + b"\r\n" + \
                b"Content-Type: image/jpeg\r\n" + \
                b"Content-Length: " + str(len(data)).encode() + b"\r\n\r\n"
            await resp.write(header + data + b"\r\n")
    except (ConnectionResetError, asyncio.CancelledError):
        pass
    finally:
        browsers.discard(q)
    return resp


async def handle_index(request: web.Request) -> web.Response:
    return web.Response(content_type="text/html", text="""<!doctype html>
<html><head><meta charset="utf-8"><title>MOSS 无线画面</title>
<style>body{font-family:sans-serif;margin:2rem}img{max-width:100%;image-rendering:pixelated;border:1px solid #ccc}</style>
</head><body>
<h1>MOSS 无线画面</h1>
<img src="/video" alt="实时画面"/>
<p>画面空白时:先在设备串口发 <code>stream 1 8</code>,再刷新本页。</p>
</body></html>""")


async def handle_health(request: web.Request) -> web.Response:
    return web.json_response({
        "status": "ok",
        "device_connected": latest_jpeg is not None,
        "frames_in_flight": len(browsers),
    })


app = web.Application()
app.router.add_get("/stream", handle_stream)
app.router.add_get("/video", handle_video)
app.router.add_get("/", handle_index)
app.router.add_get("/health", handle_health)

if __name__ == "__main__":
    print("MOSS video-relay listening on 0.0.0.0:8080 "
          "(device -> ws://<host>:8080/stream, browser -> http://<host>:8080/)")
    web.run_app(app, host="0.0.0.0", port=8080)