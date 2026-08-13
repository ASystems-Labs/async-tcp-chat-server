import asyncio,json,os
HOST=os.getenv("CHAT_HOST","127.0.0.1"); PORT=int(os.getenv("CHAT_PORT","9000"))

def frame(obj):
    raw=json.dumps(obj,separators=(",",":")).encode()
    return len(raw).to_bytes(4,"big")+raw

async def read_frame(r):
    n=int.from_bytes(await r.readexactly(4),"big")
    if n>8192: raise ValueError("frame too large")
    return json.loads((await r.readexactly(n)).decode())

async def main():
    user=input("User: "); password=input("Password: ")
    room=input("Room: ")
    r,w=await asyncio.open_connection(HOST,PORT)
    print(await read_frame(r))
    w.write(frame({"type":"login","user":user,"password":password})); await w.drain()
    print(await read_frame(r))
    w.write(frame({"type":"join","room":room})); await w.drain()
    print(await read_frame(r))
    while True:
        text=await asyncio.to_thread(input,"> ")
        if text=="/quit": break
        w.write(frame({"type":"msg","text":text})); await w.drain()
        print(await read_frame(r))
    w.close(); await w.wait_closed()

if __name__=="__main__": asyncio.run(main())
