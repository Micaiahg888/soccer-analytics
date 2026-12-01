import os
from pathlib import Path

import click
from cryptography.exceptions import InvalidTag, UnsupportedAlgorithm
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from flask import Blueprint, current_app, g

from .database import get_db

bp = Blueprint("feedback_crypto", __name__, cli_group="feedback")
VERSION = b"SA1"
NONCE_BYTES = 12
OAEP = padding.OAEP(
    mgf=padding.MGF1(algorithm=hashes.SHA256()),
    algorithm=hashes.SHA256(),
    label=None,
)


class FeedbackEncryptionError(RuntimeError):
    pass


def load_key(kind):
    name = f"feedback_{kind}_key"
    if name in g:
        return g.get(name)
    path = current_app.config[f"FEEDBACK_{kind.upper()}_KEY"]
    if not path:
        raise FeedbackEncryptionError(f"Configure SOCCER_FEEDBACK_{kind.upper()}_KEY with the PEM file path.")
    try:
        data = Path(path).read_bytes()
        if kind == "private":
            key = serialization.load_pem_private_key(data, password=None)
            expected = rsa.RSAPrivateKey
        else:
            key = serialization.load_pem_public_key(data)
            expected = rsa.RSAPublicKey
    except (OSError, ValueError, TypeError, UnsupportedAlgorithm) as problem:
        raise FeedbackEncryptionError(f"The feedback {kind} key could not be loaded.") from problem
    if not isinstance(key, expected) or key.key_size < 2048:
        raise FeedbackEncryptionError(f"Use an RSA {kind} key of at least 2048 bits.")
    setattr(g, name, key)
    return key


def context_bytes(team_id, recap_id, player_id):
    return b"soccer-feedback:" + VERSION + f":{team_id}:{recap_id}:{player_id}".encode("ascii")


def encrypt_feedback(note, team_id, recap_id, player_id):
    public = load_key("public")
    if current_app.config["FEEDBACK_PRIVATE_KEY"]:
        private = load_key("private")
        if private.public_key().public_numbers() != public.public_numbers():
            raise FeedbackEncryptionError("The feedback public and private keys do not match.")
    key = AESGCM.generate_key(bit_length=256)
    nonce = os.urandom(NONCE_BYTES)
    ciphertext = AESGCM(key).encrypt(nonce, note.encode("utf-8"), context_bytes(team_id, recap_id, player_id))
    return VERSION + nonce + public.encrypt(key, OAEP) + ciphertext


def decrypt_feedback(blob, team_id, recap_id, player_id):
    private = load_key("private")
    nonce_start = len(VERSION)
    key_start = nonce_start + NONCE_BYTES
    data_start = key_start + (private.key_size + 7) // 8
    if not blob.startswith(VERSION) or len(blob) < data_start + 16:
        raise FeedbackEncryptionError("The stored feedback has an invalid format.")
    try:
        key = private.decrypt(blob[key_start:data_start], OAEP)
        return AESGCM(key).decrypt(
            blob[nonce_start:key_start], blob[data_start:], context_bytes(team_id, recap_id, player_id)
        ).decode("utf-8")
    except (ValueError, InvalidTag) as problem:
        raise FeedbackEncryptionError("The stored feedback could not be authenticated.") from problem


@bp.cli.command("generate-key")
@click.argument("directory", type=click.Path(path_type=Path))
def generate_key(directory):
    """Create an RSA key pair in a new directory."""
    private = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=False)
        private_path = directory / "private.pem"
        fd = os.open(private_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as file:
            file.write(private.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            ))
        (directory / "public.pem").write_bytes(private.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        ))
    except OSError as problem:
        raise click.ClickException(f"Could not write keys to a new directory: {problem}") from problem
    click.echo(f"Created public.pem and private.pem in {directory}.")


@bp.cli.command("encrypt-existing")
def encrypt_existing():
    """Encrypt legacy feedback in the database selected for this process."""
    db = get_db()
    try:
        load_key("private")
        db.execute("PRAGMA secure_delete = ON")
        with db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute("""
                SELECT e.recap_id, e.player_id, e.feedback, r.team_id
                FROM recap_entries e JOIN recaps r ON r.id = e.recap_id
                WHERE e.feedback <> '' AND e.feedback_encrypted IS NULL
            """).fetchall()
            for row in rows:
                blob = encrypt_feedback(row["feedback"], row["team_id"], row["recap_id"], row["player_id"])
                db.execute(
                    """UPDATE recap_entries SET feedback = '', feedback_encrypted = ?
                       WHERE recap_id = ? AND player_id = ?""",
                    (blob, row["recap_id"], row["player_id"]),
                )
    except FeedbackEncryptionError as problem:
        raise click.ClickException(str(problem)) from problem
    if rows:
        db.execute("VACUUM")
    click.echo(f"Encrypted {len(rows)} individual feedback notes.")
