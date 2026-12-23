"""Cổng chuyển tiếp TCP: cho phép nginx vào ứng dụng nằm trong mạng Docker nội bộ (không có đường ra Internet)."""
import asyncio
import os


async def noi(r, w):
    try:
        while b := await r.read(65536):
            w.write(b)
            await w.drain()
    except (ConnectionError, asyncio.CancelledError):
        pass
    finally:
        w.close()


async def vao(r, w):
    h, p = os.environ.get('DICH', 'gstt:8000').split(':')
    try:
        r2, w2 = await asyncio.open_connection(h, int(p))
    except OSError:
        return w.close()
    await asyncio.gather(noi(r, w2), noi(r2, w))


async def main():
    async with await asyncio.start_server(vao, '0.0.0.0', 8000) as s:
        await s.serve_forever()

if __name__ == '__main__':
    asyncio.run(main())
