import hashlib


class Hasher:
    @staticmethod
    def md5(text: str) -> str:
        return hashlib.md5(text.encode()).hexdigest()


hasher = Hasher()
