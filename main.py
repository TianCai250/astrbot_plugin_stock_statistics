import re
from astrbot.api.event import filter
from astrbot.api.star import Context, Star
from astrbot.api import AstrBotConfig, logger
from astrbot.core.platform.sources.aiocqhttp.aiocqhttp_message_event import (
    AiocqhttpMessageEvent,
)


class Main(Star):

    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        self.config = config

    # ========================
    # /统计持仓
    # ========================

    @filter.command("统计持仓")
    async def handle_portfolio_stats(self, event: AiocqhttpMessageEvent):
        """根据群聊记录分析群员持仓股票并格式化输出"""
        umo = event.unified_msg_origin
        page_size = self.config.get("page_size_portfolio", 2000)
        group_id = str(event.get_group_id())

        chat_text = await self._fetch_group_chat_text(event, group_id, page_size)
        if not chat_text.strip():
            yield event.plain_result("未获取到群聊记录，无法分析持仓。")
            return

        prompt = (
            "你是一个股票持仓分析助手。请根据以下群聊记录，分析每位群员当前持有的股票。\n"
            "只提取明确提到「持有」「买了」「持仓」「仓位」「买入」「进了」「加了」等表示已经买入/持有的股票，"
            "不要提取「想买」「关注」「看好」等尚未买入的股票。\n"
            "请严格按以下格式输出，没有持仓的群员不要输出：\n"
            "群员名：股票A、股票B、股票C\n"
            "群员名：股票D\n\n"
            "如果某只股票有明确的持仓数量或比例信息，可以附在股票后面用括号标注，例如：贵州茅台(20%)。\n"
            "不要输出任何多余的解释、说明或分析过程，只输出上述格式的结果即可。\n\n"
            "群聊记录：\n"
            + chat_text
        )

        result_text = await self._llm_generate(umo, prompt)

        if not result_text or result_text in ("无", "没有人持有股票", "没有发现持仓信息"):
            yield event.plain_result("当前群聊记录中未发现任何人提及持仓股票。")
            return

        lines = [l.strip() for l in result_text.split("\n") if re.match(r".+[：:].+", l.strip())]
        if not lines:
            yield event.plain_result("当前群聊记录中未发现任何人提及持仓股票。")
            return

        yield event.plain_result(f"📊 群员持仓统计\n━━━━━━━━━━━━━\n" + "\n".join(lines) + "\n━━━━━━━━━━━━━\n数据仅供参考。")

    # ========================
    # /股票热度
    # ========================

    @filter.command("股票热度")
    async def handle_stock_hotness(self, event: AiocqhttpMessageEvent):
        """根据群聊记录分析热度最高的前5支股票"""
        umo = event.unified_msg_origin
        top_n = self.config.get("top_n", 5)
        page_size = self.config.get("page_size_hotness", 2000)
        group_id = str(event.get_group_id())

        chat_text = await self._fetch_group_chat_text(event, group_id, page_size)
        if not chat_text.strip():
            yield event.plain_result("未获取到群聊记录，无法分析股票热度。")
            return

        prompt = (
            "你是一个股票热度分析助手。请根据以下群聊记录，分析被讨论最多的股票，按讨论热度从高到低排列。\n"
            "热度判断标准：被不同群员提到的次数越多、讨论越深入（如提到买入、卖出、涨跌、分析等），热度越高。\n"
            f"请严格按以下格式输出前{top_n}支热度最高的股票，只输出这{top_n}支，不要多输出：\n"
            "第1名：股票名 热度85\n"
            "第2名：股票名 热度62\n"
            "...\n\n"
            "热度值的计算规则：综合考虑被多少不同群员提到和被提及的总次数，热度值最高为100。被越多不同人讨论、被提及次数越多，热度值越高。如果没有股票被讨论，所有热度值都应很低。\n\n"
            "不要输出任何多余的解释、说明或分析过程，只输出上述格式的结果即可。\n\n"
            "群聊记录：\n"
            + chat_text
        )

        result_text = await self._llm_generate(umo, prompt)

        if not result_text or result_text in ("无", "没有发现股票讨论"):
            yield event.plain_result("当前群聊记录中未发现股票讨论。")
            return

        lines = [l.strip() for l in result_text.split("\n") if re.match(r"第\d+名[：:].+热度\d+", l.strip())]
        if not lines:
            yield event.plain_result("当前群聊记录中未发现股票讨论。")
            return

        yield event.plain_result(f"🔥 股票热度排行\n━━━━━━━━━━━━━\n" + "\n".join(lines) + "\n━━━━━━━━━━━━━\n数据仅供参考。")

    # ========================
    # /操作统计
    # ========================

    @filter.command("操作统计")
    async def handle_trade_stats(self, event: AiocqhttpMessageEvent):
        """根据群聊记录分析群友的股票操作记录"""
        umo = event.unified_msg_origin
        page_size = self.config.get("page_size_trade", 2000)
        group_id = str(event.get_group_id())

        chat_text = await self._fetch_group_chat_text(event, group_id, page_size)
        if not chat_text.strip():
            yield event.plain_result("未获取到群聊记录，无法分析操作统计。")
            return

        prompt = (
            "你是一个股票操作分析助手。请根据以下群聊记录，提取每位群员的股票操作记录。\n"
            "只提取明确提到已经执行的操作，不要提取「想买」「关注」「看好」「准备」等尚未执行或意向性的表述。\n"
            "将各种口语化表达归类为以下操作类型：\n"
            "- 买入：买了、进、入场、上车、建仓、抄底、入手、拿下等\n"
            "- 卖出：卖了、出、离场、下车、清仓、止盈、割肉、跑路、甩了等\n"
            "- 加仓：加了、补仓、再加、继续买、又买了等\n"
            "- 减仓：减、减半、出了部分、卖一半、减了等\n"
            "- 做T：T、做T、日内、来回做、先卖后买、先买后卖等\n\n"
            "请严格按以下格式输出，没有操作的群员不要输出：\n"
            "群员名：股票A 买入、股票B 加仓、股票C 做T\n"
            "群员名：股票D 卖出、股票A 减仓\n\n"
            "如果某次操作有明确的价格或数量信息，附在操作后面用括号标注，例如：贵州茅台 买入(1800元)。没有明确信息的不要自行补充。\n"
            "不要输出任何多余的解释、说明或分析过程，只输出上述格式的结果即可。\n\n"
            "群聊记录：\n"
            + chat_text
        )

        result_text = await self._llm_generate(umo, prompt)

        if not result_text or result_text in ("无", "没有发现操作记录"):
            yield event.plain_result("当前群聊记录中未发现任何股票操作记录。")
            return

        lines = [l.strip() for l in result_text.split("\n") if re.match(r".+[：:].+(买入|卖出|加仓|减仓|做T)", l.strip())]
        if not lines:
            yield event.plain_result("当前群聊记录中未发现任何股票操作记录。")
            return

        yield event.plain_result(f"📊 群员操作统计\n━━━━━━━━━━━━━\n" + "\n".join(lines) + "\n━━━━━━━━━━━━━\n数据仅供参考。")

    # ========================
    # 公共方法
    # ========================

    async def _llm_generate(self, umo: str, prompt: str) -> str:
        """调用 LLM 生成文本"""
        provider_id = await self.context.get_current_chat_provider_id(umo=umo)
        llm_response = await self.context.llm_generate(
            chat_provider_id=provider_id,
            prompt=prompt,
        )
        return llm_response.completion_text.strip()

    async def _fetch_group_chat_text(self, event: AiocqhttpMessageEvent, group_id: str, limit: int) -> str:
        """通过 OneBot get_group_msg_history API 分页获取群聊历史消息"""
        chat_text = ""
        collected = 0
        message_seq = 0
        per_query = min(limit, 500)

        while collected < limit:
            try:
                result = await event.bot.api.call_action(
                    "get_group_msg_history",
                    group_id=group_id,
                    message_seq=message_seq,
                    count=per_query,
                    reverseOrder=True,
                )
            except Exception as e:
                logger.warning(f"股票统计: get_group_msg_history 失败: {e}")
                break

            messages = result.get("messages", [])
            if not messages:
                break

            for msg in messages:
                sender_info = msg.get("sender", {})
                sender_name = (
                    sender_info.get("card")
                    or sender_info.get("nickname")
                    or str(sender_info.get("user_id", "未知"))
                )
                content_parts = []
                for seg in msg.get("message", []):
                    if isinstance(seg, dict) and seg.get("type") == "text":
                        content_parts.append(seg.get("data", {}).get("text", ""))
                content = " ".join(content_parts)
                if content:
                    chat_text += f"【{sender_name}】{content}\n"
                    collected += 1

            message_seq = messages[0]["message_id"]

            if len(messages) < per_query:
                break

        logger.info(f"股票统计: 获取到 {collected} 条群消息")
        return chat_text

    async def terminate(self):
        """插件被卸载/停用时调用"""
        pass