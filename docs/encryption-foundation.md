# Encryption foundation for Soccer Analytics

## Identify the link first

| Boundary | Data or risk | Protection |
| --- | --- | --- |
| Browser ↔ Flask | Logins, coach notes, and other private requests and responses travel over HTTP | Serve the app over HTTPS when hosted. |
| Flask ↔ current SQLite database | Python opens a local file through its SQLite library. There is no database server or separate connection across the network. | Treat the file and backups as sensitive. Restrict OS access. If the threat is a copied database file, consider managed disk encryption or encrypt particular fields. |
| Flask ↔ a future hosted PostgreSQL database | SQL queries and results would travel over a network connection. | Use PostgreSQL's TLS support with `sslmode=verify-full` and a trusted CA so the client verifies the server's identity. |

SQLite explains its in-process model in [SQLite Is Serverless](https://www.sqlite.org/serverless.html). PostgreSQL documents certificate and hostname verification in [libpq SSL Support](https://www.postgresql.org/docs/current/libpq-ssl.html).

## Where RSA fits

TLS 1.3 can use RSA signatures to authenticate an endpoint and uses symmetric authenticated encryption for application traffic. An RSA certificate does not mean the SQL query or result is encrypted directly with RSA. The protocol removed static RSA key transport. See [RFC 9846](https://www.rfc-editor.org/rfc/rfc9846.html).

If the goal is instead to protect **stored individual feedback**, an optional experiment is envelope encryption:

1. Generate a random 32-byte AES key for a note. Encrypt the note with AES-GCM using a fresh nonce. Bind record and team identifiers as authenticated metadata so moving the ciphertext to another record fails authentication.
2. Wrap the AES key with the app's RSA public key using RSA-OAEP with SHA-256. Store the ciphertext, nonce, wrapped AES key, and key version in the database. Keep the RSA private key outside the database and repository, ideally in a managed key store.
3. On a read, check the viewer's team and recipient permissions first. The authorized server uses the RSA private key to unwrap the AES key and decrypt the note. The template still renders it with HTML escaping. Analytics can continue using the numeric columns without decrypting notes.

PKCS #1 bounds the RSA-OAEP message length by `k - 2hLen - 2`. A 2048-bit RSA modulus has `k = 256` bytes and SHA-256 produces 32 bytes, so OAEP can hold at most **190 bytes** in this example. A 32-byte AES key fits. A long coach note may exceed that limit. See [RFC 8017 §7.1.1](https://www.rfc-editor.org/rfc/rfc8017.html#section-7.1.1) and [Google Cloud's envelope encryption documentation](https://docs.cloud.google.com/kms/docs/envelope-encryption).

## How to demonstrate it later

In a disposable database, save a fictional note and verify that the stored field contains ciphertext. Verify that the authorized player receives the original note, a teammate cannot receive it, and changing the ciphertext causes decryption to fail. Keep keys and original notes out of logs. A copied database alone should be insufficient to decrypt protected fields. The running Flask server can still see plaintext after authorization, so server access and key management remain part of the threat model.

The [RSA feedback demo](rsa-feedback-demo.md) implements the envelope design for individual feedback. Previously saved notes remain plaintext until you run the demo migration on a database copy.
