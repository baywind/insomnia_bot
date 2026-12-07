-- D1 schema for insomnia-bot
-- Tables match the original SQLAlchemy models exactly

CREATE TABLE registered_bot (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    owner_id INTEGER NOT NULL,
    target_chat_id INTEGER,
    timezone INTEGER NOT NULL DEFAULT 3,
    start_text TEXT,
    created_date TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE message_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    direction INTEGER NOT NULL DEFAULT 0,
    ext_user_id INTEGER,
    int_user_id INTEGER,
    ext_user_name TEXT,
    int_user_name TEXT,
    timestamp INTEGER NOT NULL,
    bot_id INTEGER NOT NULL REFERENCES registered_bot(id)
);

CREATE INDEX idx_message_log_timestamp ON message_log(timestamp);
CREATE INDEX idx_message_log_bot_id ON message_log(bot_id);

CREATE TABLE blacklist (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    user_id INTEGER NOT NULL,
    added_by TEXT NOT NULL,
    created_date TEXT DEFAULT CURRENT_TIMESTAMP,
    bot_id INTEGER NOT NULL REFERENCES registered_bot(id)
);

CREATE INDEX idx_blacklist_bot_id ON blacklist(bot_id);