"""Encryption: check whether a value is ciphertext.

Reference: https://gdplabs.gitbook.io/sdk/gen-ai-sdk/tutorials/data-store/encryption#check-whether-a-value-is-ciphertext
"""

import os

from gllm_datastore.encryptor.aes_gcm_encryptor import AESGCMEncryptor


def main() -> None:
    """Check an encrypted value and a plaintext value."""
    encryptor = AESGCMEncryptor(key=os.urandom(32))
    ciphertext = encryptor.encrypt("customer@example.com")

    print(encryptor.is_ciphertext(ciphertext))
    print(encryptor.is_ciphertext("customer@example.com"))


if __name__ == "__main__":
    main()
