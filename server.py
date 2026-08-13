import asyncio, base64, hashlib, hmac, json, logging, os, secrets, sqlite3
from pathlib import Path

HOST=os.getenv("CHAT_HOST","127.0.0.1")
PORT=int(os.getenv("CHAT_PORT","9000"))
LOG_DB=Path(os.getenv("CHAT_LOG_DB","chat.sqlite3"))
SECRET=os.getenv("CHAT_ROOM_SECRET","dev-only-change-me").encode()
USERS={"alice": hashlib.sha256(b"alice-password").hexdigest(),
       "bob": hashlib.sha256(b"bob-password").hexdigest()}

logging.basicConfig(level=logging.INFO)
db=sqlite3.connect(LOG_DB)
db.execute("CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, room TEXT, user TEXT, ciphertext TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP)")
db.commit()

def key_for_room(room):
    return hashlib.sha256(SECRET+b":"+room.encode()).digest()

def xor_stream(data,key):
    out=bytearray()
    counter=0
    while len(out)<len(data):
        out.extend(hashlib.sha256(key+counter.to_bytes(8,"big")).digest())
        counter+=1
    return bytes(a^b for a,b in zip(data,out))

def encrypt(room,text):
    raw=text.encode()
    return base64.urlsafe_b64encode(xor_stream(raw,key_for_room(room))).decode()

def frame(obj):
    raw=json.dumps(obj,separators=(",",":")).encode()
    return len(raw).to_bytes(4,"big")+raw

async def read_frame(reader):
    header=await reader.readexactly(4)
    n=int.from_bytes(header,"big")
    if n>8192: raise ValueError("frame too large")
    return json.loads((await reader.readexactly(n)).decode())

class Client:
    def __init__(self,reader,writer):
        self.reader,self.writer=reader,writer
        self.user=None; self.room=None

    async def send(self,obj):
        self.writer.write(frame(obj)); await self.writer.drain()

async def handle(reader,writer):
    c=Client(reader,writer)
    try:
        await c.send({"type":"hello","protocol":1,"auth":"login"})
        msg=await read_frame(reader)
        if msg.get("type")!="login" or msg.get("user") not in USERS:
            await c.send({"type":"error","message":"authorization failed"}); return
        supplied=hashlib.sha256(msg.get("password","").encode()).hexdigest()
        if not hmac.compare_digest(supplied,USERS[msg["user"]]):
            await c.send({"type":"error","message":"authorization failed"}); return
        c.user=msg["user"]; await c.send({"type":"auth_ok"})
        while True:
            msg=await read_frame(reader)
            typ=msg.get("type")
            if typ=="join" and isinstance(msg.get("room"),str) and len(msg["room"])<=64:
                c.room=msg["room"]; await c.send({"type":"joined","room":c.room})
            elif typ=="msg" and c.room and isinstance(msg.get("text"),str) and len(msg["text"])<=1000:
                cipher=encrypt(c.room,msg["text"])
                db.execute("INSERT INTO messages(room,user,ciphertext) VALUES(?,?,?)",(c.room,c.user,cipher))
                db.commit()
                await c.send({"type":"message","room":c.room,"user":c.user,"ciphertext":cipher})
            else:
                await c.send({"type":"error","message":"invalid state or message"})
    except (asyncio.IncompleteReadError, ConnectionError, ValueError, UnicodeError):
        pass
    finally:
        writer.close()
        await writer.wait_closed()

async def main():
    server=await asyncio.start_server(handle,HOST,PORT,limit=16384)
    logging.info("listening on %s:%s",HOST,PORT)
    async with server: await server.serve_forever()

if __name__=="__main__":
    asyncio.run(main())
