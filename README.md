# Event-Driven TCP Chat Server

A compact asyncio TCP server demonstrating event-driven concurrency, bounded message framing, authorization, per-room authenticated secret derivation, and server-side encrypted-at-rest logs.

## Architecture

```mermaid
flowchart LR
  C1[Client 1] --> S[asyncio Event Loop]
  C2[Client 2] --> S
  C3[Client N] --> S
  S --> A[Authorization]
  A --> R[Room State]
  R --> E[Room encryption]
  E --> L[(Encrypted message log)]
```

## Run

Terminal 1:
```bash
export CHAT_ROOM_SECRET='replace-with-a-long-random-secret'
python3 server.py
```

Terminal 2:
```bash
python3 client.py
```

Demo credentials are `alice / alice-password` and `bob / bob-password`.

## Protocol

Every message is:
`[4-byte unsigned big-endian length][UTF-8 JSON payload]`.

A maximum frame size of 8192 bytes prevents an unbounded allocation attack. JSON keeps the protocol inspectable while the fixed length prefix handles TCP's stream semantics.

## Why event-driven?

Chat servers spend most of their time waiting for network I/O. `asyncio` lets one event loop interleave thousands of waiting connections without creating one OS thread per client. This reduces thread-stack memory and synchronization complexity. CPU-heavy work should be moved to worker processes or optimized separately.

## Security note

The demo's room cipher is an educational stream construction, **not production cryptography**. For real deployment, replace it with an authenticated modern construction such as AES-GCM or ChaCha20-Poly1305, use TLS for transport, store password hashes with Argon2id/bcrypt, and manage secrets outside source code.

The server logs ciphertext rather than plaintext, reducing the impact of a database read. The demo authorization database is in-memory and intentionally simple; production authentication should use a proper identity store and per-user credentials.
