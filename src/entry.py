from urllib.parse import urlparse
from workers import Response, WorkerEntrypoint

from bot_instance import BotInstance
from model import get_bot, create_bot
import texts


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        try:
            path = urlparse(request.url).path
            if path == "/":
                return Response("Forwarder bot service is running!")

            bot_name = path.strip("/").split("/")[0]
            js = (await request.json()).to_py()

            if "message" not in js:
                return Response.json({"ok": True})

            msg = js["message"]
            chat_id = msg["chat"]["id"]

            db = self.env.DB
            row = await get_bot(db, bot_name)

            if not row:
                result = {"method": "sendMessage", "chat_id": chat_id, "ok": True}
                if chat_id > 0 and "text" in msg and msg["text"] == "/register":
                    try:
                        bot_id = await create_bot(db, bot_name, chat_id)
                        result["text"] = texts.REGISTERED % bot_name
                    except Exception as e:
                        result["text"] = texts.ERROR_CREATING + str(e)
                else:
                    result["text"] = texts.UNKNOWN_BOT
                return Response.json(result)

            bot = BotInstance(self.env, row)

            if "text" in msg and msg["text"].startswith("/"):
                quote = None
                if "reply_to_message" in msg:
                    quote = msg["reply_to_message"]
                entities = []
                text = await bot.command(msg["chat"]["id"], msg["text"], msg["from"], quote, entities)
                result = {
                    "method": "sendMessage",
                    "chat_id": js["message"]["chat"]["id"],
                    "text": text,
                    "ok": True,
                    "entities": entities,
                }
            else:
                result = await bot.forward_message(js)

            return Response.json(result)
        except Exception as e:
            try:
                from js import console
                console.error(str(e))
            except Exception:
                pass
            return Response.json({"ok": True})