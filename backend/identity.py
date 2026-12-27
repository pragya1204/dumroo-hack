"""Creates keys, signs messages and checks signatures.

The private key stays with its owner or agent and is used to sign.
The public key is given to the network and can only be used to check.
"""

import json
import time
import uuid

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)


def create_keys():
    """Return a new (private_key, public_key) pair as text."""
    private_key = Ed25519PrivateKey.generate()
    return private_key.private_bytes_raw().hex(), private_key.public_key().public_bytes_raw().hex()


def to_bytes(message):
    """Turn a message into bytes, always in the same key order.

    Both sides must produce identical bytes or the signature won't match.
    """
    return json.dumps(message, sort_keys=True).encode()


def create_signed_message(sender, action, content, private_key):
    """Build a message and sign all of it, so no part can be changed later."""
    message = {
        "message_id": str(uuid.uuid4()),  # unique, so a copy can be spotted
        "timestamp": int(time.time()),
        "sender": sender,
        "action": action,
        "content": content,
    }
    key = Ed25519PrivateKey.from_private_bytes(bytes.fromhex(private_key))
    return {**message, "signature": key.sign(to_bytes(message)).hex()}


def signature_is_valid(message, signature, public_key):
    """Was this exact message signed by the private key that matches public_key?"""
    try:
        key = Ed25519PublicKey.from_public_bytes(bytes.fromhex(public_key))
        key.verify(bytes.fromhex(signature), to_bytes(message))
        return True
    except (InvalidSignature, ValueError):  # ValueError: not a real key or signature
        return False
