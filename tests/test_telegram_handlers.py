from types import SimpleNamespace

from app.telegram_handlers import _is_allowed


def _context_with_allowed_user(user_id: int) -> SimpleNamespace:
    return SimpleNamespace(
        application=SimpleNamespace(bot_data={"allowed_user_id": user_id})
    )


def test_allowed_user_can_access_bot() -> None:
    update = SimpleNamespace(effective_user=SimpleNamespace(id=123))

    assert _is_allowed(update, _context_with_allowed_user(123)) is True


def test_different_user_cannot_access_bot() -> None:
    update = SimpleNamespace(effective_user=SimpleNamespace(id=456))

    assert _is_allowed(update, _context_with_allowed_user(123)) is False


def test_update_without_user_cannot_access_bot() -> None:
    update = SimpleNamespace(effective_user=None)

    assert _is_allowed(update, _context_with_allowed_user(123)) is False
