from datetime import timezone, timedelta, datetime

from model import (
    get_bot, create_bot, update_bot,
    insert_log, query_log_session, query_dialogs_session,
    list_blacklist, add_blacklist, delete_blacklist, find_request_by_quote,
    format_user, format_log, tz_from_offset,
    REQUEST, RESPONSE, TECH, DENIED, EMPTY_NAME, MAX_DELAY,
)
import texts


class BotInstance:
    def __init__(self, env, row: dict):
        self.env = env
        self.db = env.DB
        self.id = row["id"]
        self.name = row["name"]
        self.owner_id = row["owner_id"]
        self.target_chat_id = row["target_chat_id"]
        self.timezone = row["timezone"]
        self.start_text = row["start_text"] or texts.DEFAULT_GREETING
        self.created_date = row["created_date"]

    def tz(self):
        return tz_from_offset(self.timezone)

    async def command(self, from_chat, text, from_user, quote, entities):
        if text.startswith('/start'):
            return self.start_text

        elif text == '/attach' and from_user['id'] == self.owner_id:
            return self.attach_chat(from_chat)

        elif text.startswith('/log') and from_chat in (self.owner_id, self.target_chat_id):
            return await self.get_log_command(text, quote, entities)

        elif text.startswith('/dialogs') and from_chat in (self.owner_id, self.target_chat_id):
            return await self.dialogs_command(text, entities)

        elif text.startswith('/ban') and from_chat in (self.owner_id, self.target_chat_id):
            return await self.ban_command(quote, from_user)

        elif text.startswith('/unban') and from_chat in (self.owner_id, self.target_chat_id):
            return await self.unban_command(text)

        elif text.startswith('/blacklist') and from_chat in (self.owner_id, self.target_chat_id):
            return await self.blacklist_command()


        elif from_chat == self.owner_id:  # Администрирование
            if text.startswith('/timezone'):
                return await self.set_timezone(text[10:])
            elif text.startswith('/greeting'):
                return await self.set_greeting(text[10:])
            else:
                return texts.ADM_HELP

        elif from_chat == self.target_chat_id:
            return texts.CHAT_HELP

        else:
            return texts.UNKNOWN_COMMAND

    async def get_log_command(self, text, quote, entities):
        n = 5
        if len(text) > 5:
            try:
                n = int(text[5:])
            except ValueError as e:
                return str(e)

        ext_user_id = None
        if quote and "forward_date" in quote:
            ext_user_id, _ = await self.user_from_quote(quote)

        log = await query_log_session(self.db, self.id, n, ext_user_id)
        return format_log(log, entities, self.tz(), self.name)

    async def dialogs_command(self, text, entities):
        n = 5
        if len(text) > 9:
            try:
                n = int(text[9:])
            except ValueError as e:
                return str(e)

        log = await query_dialogs_session(self.db, self.id, n)
        return format_log(log, entities, self.tz(), self.name)

    async def attach_chat(self, chat_id):
        await update_bot(self.db, self.id, target_chat_id=chat_id)
        self.target_chat_id = chat_id
        return texts.ATTACHED

    async def set_timezone(self, value):
        try:
            tz = int(value)
        except ValueError as e:
            return e.__repr__()
        await update_bot(self.db, self.id, timezone=tz)
        self.timezone = tz
        return texts.TZ_SET + str(tz)

    async def set_greeting(self, value):
        await update_bot(self.db, self.id, start_text=value)
        self.start_text = value
        return value

    async def ban_command(self, quote, from_user):
        if not (quote and "forward_date" in quote):
            return texts.SHOULD_REPLY
        ext_user_id, ext_user_name = await self.user_from_quote(quote)

        if not (ext_user_id and ext_user_name):
            return "Failed"

        await add_blacklist(self.db, self.id, ext_user_id, ext_user_name, format_user(from_user))
        return await self.blacklist_command()

    async def blacklist_command(self):
        bl = await list_blacklist(self.db, self.id)
        if bl:
            return texts.BLACKLIST + "\n".join(f"{b['user_id']}: {b['name']} (by {b['added_by']})" for b in bl)
        else:
            return texts.EMPTY_BLACKLIST

    async def unban_command(self, text):
        bl = await list_blacklist(self.db, self.id)
        if not bl:
            return texts.EMPTY_BLACKLIST

        if len(text) > 7:
            try:
                unban_id = int(text[7:])
            except ValueError as e:
                return str(e) + "\n" + texts.ID_FOR_UNBAN
        else:
            return texts.ID_FOR_UNBAN

        result = texts.UNBANNED
        for user in bl:
            if user["user_id"] == unban_id:
                result += " " + str(user["name"])
                await delete_blacklist(self.db, self.id, unban_id)

        if result == texts.UNBANNED:
            return texts.ID_FOR_UNBAN
        return result


    async def forward_message(self, js):
        msg = js["message"]
        chat_id = msg["chat"]["id"]

        target_chat_id = self.target_chat_id
        if not target_chat_id:
            target_chat_id = self.owner_id

        result = {
            "method": "forwardMessage",
            "chat_id": target_chat_id,
            "from_chat_id": chat_id,
            "message_id": msg["message_id"],
            "ok": True,
        }

        if chat_id == self.target_chat_id:
            if "reply_to_message" in msg and "forward_date" in msg["reply_to_message"]:
                try:
                    ext_user_id = None
                    ext_user_name = None
                    int_user_id = msg["from"]["id"]
                    int_user_name = format_user(msg["from"])
                    timestamp = msg["date"]

                    eu_id, eu_name = await self.user_from_quote(msg["reply_to_message"])
                    if eu_id:
                        ext_user_id = eu_id
                        ext_user_name = eu_name
                        result["chat_id"] = eu_id

                    await insert_log(
                        self.db, self.id, RESPONSE,
                        ext_user_id, ext_user_name, int_user_id, int_user_name, timestamp
                    )
                except Exception as e:
                    result["method"] = "sendMessage"
                    result["text"] = str(e)
                    result["reply_to_message_id"] = msg["message_id"]
            else:
                return {"ok": True}
        else:
            ext_user_id = msg["from"]["id"]
            ext_user_name = format_user(msg["from"])
            int_user_id = None
            int_user_name = None
            timestamp = msg["date"]
            direction = REQUEST

            bl = await list_blacklist(self.db, self.id)
            if bl and chat_id in (b["user_id"] for b in bl):
                result["chat_id"] = chat_id
                direction = DENIED
            elif "forward_date" in msg:
                int_user_id = msg["forward_date"]

            await insert_log(
                self.db, self.id, direction,
                ext_user_id, ext_user_name, int_user_id, int_user_name, timestamp
            )

        return result

    async def user_from_quote(self, quote):
        if 'forward_from' in quote:
            ext_user_name = format_user(quote['forward_from'])
        else:
            ext_user_name = quote['forward_sender_name']
        ext_user_id = None

        forward_date = quote['forward_date']

        row = await find_request_by_quote(self.db, self.id, forward_date, ext_user_name, quote['date'])

        if row:
            ext_user_id = row["ext_user_id"]
            ext_user_name = row["ext_user_name"]

        return ext_user_id, ext_user_name
