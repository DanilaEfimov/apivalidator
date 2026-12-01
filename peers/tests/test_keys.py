import re

from apivalidator.peers.keys import (
    DUMMY_HASH,
    HASH_HEX_LENGTH,
    SEPARATOR,
    generate_api_key,
    hash_secret,
)


class TestGenerateApiKey:
    def test_full_key_is_prefix_separator_secret(self):
        full_key, prefix, secret = generate_api_key()
        assert full_key == f"{prefix}{SEPARATOR}{secret}"

    def test_prefix_fits_the_model_field(self):
        _, prefix, _ = generate_api_key()
        assert len(prefix) == 16
        assert re.fullmatch(r"[0-9a-f]+", prefix)

    def test_separator_never_occurs_in_parts(self):
        # otherwise partition() would split the key in the wrong place
        for _ in range(200):
            _, prefix, secret = generate_api_key()
            assert SEPARATOR not in prefix
            assert SEPARATOR not in secret

    def test_secret_is_returned_raw_not_hashed(self):
        _, _, secret = generate_api_key()
        assert len(secret) != HASH_HEX_LENGTH or not re.fullmatch(r"[0-9a-f]+", secret)

    def test_keys_are_unique(self):
        assert len({generate_api_key()[0] for _ in range(100)}) == 100


class TestHashSecret:
    def test_fixed_length_hex(self):
        digest = hash_secret("anything")
        assert len(digest) == HASH_HEX_LENGTH
        assert re.fullmatch(r"[0-9a-f]+", digest)

    def test_deterministic(self):
        assert hash_secret("s") == hash_secret("s")

    def test_different_secrets_give_different_hashes(self):
        assert hash_secret("a") != hash_secret("b")

    def test_depends_on_pepper(self, settings):
        first = hash_secret("s")
        settings.API_KEY_PEPPER = "another-pepper"
        assert hash_secret("s") != first

    def test_accepts_unicode_and_empty(self):
        # compare_digest would raise TypeError on non-ascii str, the hash must not
        assert len(hash_secret("привет")) == HASH_HEX_LENGTH
        assert len(hash_secret("")) == HASH_HEX_LENGTH


def test_dummy_hash_has_the_same_format_as_real_hashes():
    assert len(DUMMY_HASH) == HASH_HEX_LENGTH
    assert re.fullmatch(r"[0-9a-f]+", DUMMY_HASH)
