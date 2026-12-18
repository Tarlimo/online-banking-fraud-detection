"""Serve only loopback and the selected private LAN, no proxy forwarding."""

import asyncio, ipaddress, os, socket, sys, subprocess
import uvicorn


def lan():
    if "--local" in sys.argv:
        return ""
    candidates = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("192.0.2.1", 9))
            candidates.append(sock.getsockname()[0])
    except OSError:
        pass
    if not candidates and sys.platform == "darwin":
        for line in subprocess.check_output(["/sbin/ifconfig"], text=True).splitlines():
            if line.strip().startswith("inet "):
                candidates.append(line.split()[1])
    for addr in candidates:
        if any(
            ipaddress.ip_address(addr) in ipaddress.ip_network(net)
            for net in ("192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12")
        ):
            return addr
    return ""


async def serve_on_network(server, sockets, addr):
    async def monitor():
        while not server.should_exit:
            await asyncio.sleep(4)
            if await asyncio.to_thread(lan) != addr:
                await asyncio.sleep(1)
                if await asyncio.to_thread(lan) != addr and not server.should_exit:
                    server.should_exit = True
                    return True
        return False

    watcher = asyncio.create_task(monitor())
    try:
        await server.serve(sockets=sockets)
        return watcher.done() and watcher.result()
    finally:
        watcher.cancel()


if __name__ == "__main__":
    addr = lan()
    port = int(os.environ.get("YULDUZ_PORT", "8012"))
    sockets = []
    for host in ["127.0.0.1"] + ([addr] if addr else []):
        s = socket.socket()
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((host, port))
        sockets.append(s)
        print(
            f"http://{host}:{port}/" + ("admin" if host == "127.0.0.1" else "join"),
            flush=True,
        )
    os.environ["YULDUZ_LAN"] = addr
    server = uvicorn.Server(
        uvicorn.Config(
            "app.main:app",
            proxy_headers=False,
            ws="websockets-sansio",
            access_log=False,
        )
    )
    try:
        if asyncio.run(serve_on_network(server, sockets, addr)):
            for sock in sockets:
                sock.close()
            os.execv(sys.executable, [sys.executable, *sys.argv])
    except KeyboardInterrupt:
        pass
