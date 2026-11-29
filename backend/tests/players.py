from app.services.customers import register_customer
from tests.staff_client import TEST_PASSWORD

_seq = 0


def make_player(db, username=None, mobile=None, display_name=None):
    global _seq
    _seq += 1
    handle = username or f"player.{_seq}"
    phone = mobile or str(9100000000 + _seq)
    return register_customer(
        db,
        username=handle,
        password=TEST_PASSWORD,
        display_name=display_name or handle.replace(".", " ").title(),
        mobile=phone,
    )
