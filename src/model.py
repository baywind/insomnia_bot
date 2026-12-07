from datetime import timezone, timedelta, datetime

REQUEST = 1
RESPONSE = 2
TECH = 0
DENIED = 9
EMPTY_NAME = "<noname>"
MAX_DELAY = 10


async def get_bot(db, name: str):
    return await db.prepare("SELECT * FROM registered_bot WHERE name = ?").bind(name).first()


async def create_bot(db, name: str, owner_id: int) -> int:
    result = await db.prepare(
        "INSERT INTO registered_bot (name, owner_id) VALUES (?, ?)"
    ).bind(name, owner_id).run()
    return result.meta.last_row_id


async def update_bot(db, bot_id: int, **fields):
    if not fields:
        return
    set_clause = ", ".join(f"{k} = ?" for k in fields.keys())
    values = list(fields.values()) + [bot_id]
    await db.prepare(f"UPDATE registered_bot SET {set_clause} WHERE id = ?").bind(*values).run()


async def insert_log(
    db,
    bot_id: int,
    direction: int,
    ext_user_id,
    ext_user_name,
    int_user_id,
    int_user_name,
    timestamp: int,
) -> int:
    result = await db.prepare(
        """INSERT INTO message_log
        (bot_id, direction, ext_user_id, ext_user_name, int_user_id, int_user_name, timestamp)
        VALUES (?, ?, ?, ?, ?, ?, ?)"""
    ).bind(bot_id, direction, ext_user_id, ext_user_name, int_user_id, int_user_name, timestamp).run()
    return result.meta.last_row_id


async def query_log(db, bot_id: int, n: int, ext_user_id=None):
    if ext_user_id is not None:
        rows = await db.prepare(
            """SELECT * FROM message_log WHERE bot_id = ? AND ext_user_id = ?
            ORDER BY timestamp DESC LIMIT ?"""
        ).bind(bot_id, ext_user_id, n).all()
    else:
        rows = await db.prepare(
            """SELECT * FROM message_log WHERE bot_id = ? ORDER BY timestamp DESC LIMIT ?"""
        ).bind(bot_id, n).all()
    return rows.results.to_py()


async def query_log_session(db, bot_id: int, n: int, ext_user_id=None):
    session = db.withSession("first-primary")
    return await query_log(session, bot_id, n, ext_user_id)


async def query_dialogs(db, bot_id: int, n: int):
    rows = await db.prepare(
        """SELECT * FROM message_log
        WHERE id IN (
            SELECT MAX(id) FROM message_log WHERE bot_id = ? GROUP BY ext_user_name ORDER BY id DESC LIMIT ?
        ) ORDER BY timestamp DESC"""
    ).bind(bot_id, n).all()
    return rows.results.to_py()


async def query_dialogs_session(db, bot_id: int, n: int):
    session = db.withSession("first-primary")
    return await query_dialogs(session, bot_id, n)


async def list_blacklist(db, bot_id: int):
    rows = await db.prepare(
        "SELECT * FROM blacklist WHERE bot_id = ?"
    ).bind(bot_id).all()
    return rows.results.to_py()


async def add_blacklist(db, bot_id: int, user_id: int, name: str, added_by: str):
    await db.prepare(
        "INSERT INTO blacklist (bot_id, user_id, name, added_by) VALUES (?, ?, ?, ?)"
    ).bind(bot_id, user_id, name, added_by).run()


async def delete_blacklist(db, bot_id: int, user_id: int):
    await db.prepare(
        "DELETE FROM blacklist WHERE bot_id = ? AND user_id = ?"
    ).bind(bot_id, user_id).run()


async def find_request_by_quote(db, bot_id: int, forward_date: int, ext_user_name: str, date: int):
    row = await db.prepare(
        """SELECT * FROM message_log
        WHERE bot_id = ? AND timestamp = ? AND ext_user_name = ?"""
    ).bind(bot_id, forward_date, ext_user_name).first()

    if not row:
        row = await db.prepare(
            """SELECT * FROM message_log
            WHERE bot_id = ? AND int_user_id = ? AND timestamp <= ? AND timestamp > ?"""
        ).bind(bot_id, forward_date, date, date - MAX_DELAY).first()

    return row


def format_user(user: dict) -> str:
    if "username" in user:
        return "@" + user["username"]
    result = []
    if "first_name" in user:
        result.append(user["first_name"])
    if "last_name" in user:
        result.append(user["last_name"])
    return " ".join(result)


def format_log_row(row: dict, tz) -> str:
    date = datetime.fromtimestamp(row["timestamp"], tz).strftime("%d.%m %H:%M:%S")
    int_user_name = row["int_user_name"] or EMPTY_NAME
    ext_user_name = row["ext_user_name"] or EMPTY_NAME
    direction = row["direction"]
    if direction == TECH:
        return f"{date} {int_user_name} # {ext_user_name}"
    elif direction == REQUEST:
        return f"{date} {ext_user_name} -> {row.get('bot_name', '')}"
    elif direction == RESPONSE:
        return f"{date} {ext_user_name} <- {int_user_name}"
    elif direction == DENIED:
        return f"{date} {ext_user_name} -> X"
    return f"{date} {ext_user_name} ? {int_user_name}"


def format_log(log_rows: list, entities: list, tz, bot_name: str) -> str:
    result = []
    offset = 0
    for row in log_rows:
        row_copy = dict(row)
        row_copy["bot_name"] = bot_name
        row_str = format_log_row(row_copy, tz)
        name = row["ext_user_name"] or EMPTY_NAME
        if not name.startswith("@"):
            try:
                idx = row_str.index(name)
                entities.append(
                    {
                        "offset": offset + idx,
                        "length": len(name),
                        "type": "text_mention",
                        "user": {"id": row["ext_user_id"], "is_bot": False},
                    }
                )
            except ValueError:
                pass
        result.append(row_str)
        offset += len(row_str) + 1
    return "\n".join(result)


def tz_from_offset(timezone_offset: int):
    return timezone(timedelta(hours=timezone_offset))