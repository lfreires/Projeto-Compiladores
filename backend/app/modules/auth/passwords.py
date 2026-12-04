"""Hash de senha com Argon2id (D-019). A senha em si nunca é guardada nem registrada."""

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128

_hasher = PasswordHasher()  # parâmetros recomendados pela biblioteca (RFC 9106)

# Usado quando o usuário não existe: a conferência leva o mesmo tempo e não revela
# se a conta existe.
_DUMMY_HASH = _hasher.hash("usuario-inexistente")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    try:
        return _hasher.verify(password_hash or _DUMMY_HASH, password) and password_hash is not None
    except (VerificationError, ValueError):  # ValueError: hash corrompido ou ilegível
        return False


def needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def check_new_password(password: str) -> None:
    """Regra mínima para senha nova (ValueError com o motivo)."""
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"a senha precisa de pelo menos {MIN_PASSWORD_LENGTH} caracteres")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise ValueError(f"a senha pode ter no máximo {MAX_PASSWORD_LENGTH} caracteres")
