import json
from dataclasses import dataclass

from core.utils import logger
from core.model import ReasoningModel
from core.schemas.memory import Action, MemoryUpdateResult
from core.configs.prompts.memory_curator import (
    MEMORY_CURATOR_SYSTEM_PROMPT,
    build_memory_curator_user_prompt,
)


@dataclass
class CandidateMemoryAction:
    turn_index: int
    action: Action


class MemoryCurator:
    def __init__(
        self,
        reasoning_model: ReasoningModel,
        reflection_interval_turns: int = 3,
        pending_flush_threshold: int = 24,
    ) -> None:
        if reflection_interval_turns <= 0:
            raise ValueError("reflection_interval_turns must be greater than 0")
        if pending_flush_threshold <= 0:
            raise ValueError("pending_flush_threshold must be greater than 0")

        self._reasoning_model = reasoning_model
        self._reflection_interval_turns = reflection_interval_turns
        self._pending_flush_threshold = pending_flush_threshold

        self._turn_index = 0
        self._pending_candidates: list[CandidateMemoryAction] = []

        logger.info(
            f"curator.init interval={self._reflection_interval_turns} threshold={self._pending_flush_threshold}"
        )

    def add_turn_candidates(self, actions: list[Action]) -> list[Action] | None:
        """
        追加一轮候选动作，并在函数尾部判断是否触发反思提交。

        Returns:
            list[Action] | None: 未触发提交或无可提交动作时返回 None；
            触发提交时返回整理后的 actions（由调用方执行）。
        """
        # 推进轮次；即使本轮没有 actions 也要计入触发节奏。
        self._turn_index += 1
        current_turn = self._turn_index

        # 将本轮候选动作打上 turn_index 后入队。
        for action in actions:
            self._pending_candidates.append(CandidateMemoryAction(turn_index=current_turn, action=action))

        logger.debug(
            f"curator.enqueue turn={current_turn} added={len(actions)} pending={len(self._pending_candidates)}"
        )

        # 命中数量阈值或轮次阈值时触发一次反思整理。
        should_flush = bool(self._pending_candidates) and (
            len(self._pending_candidates) >= self._pending_flush_threshold
            or current_turn % self._reflection_interval_turns == 0
        )
        if should_flush:
            return self.flush(reason=f"auto_turn_{current_turn}")
        return None

    def flush(self, reason: str) -> list[Action] | None:
        """
        触发反思整理。

        Args:
            reason (str): 反思触发原因。

        Returns:
            list[Action] | None: 反思整理后的动作列表。
        """
        if not self._pending_candidates:
            logger.debug(f"curator.flush.skip reason={reason} pending=0")
            return None

        # 先做快照，避免整理过程中被后续写入影响。
        pending_snapshot = list(self._pending_candidates)
        try:
            # 构造结构化输入，让模型按 turn + action 做归并。
            payload = [
                {
                    "turn_index": item.turn_index,
                    "action": item.action.model_dump(mode="json"),
                }
                for item in pending_snapshot
            ]
            user_prompt = build_memory_curator_user_prompt(
                candidate_actions_text=json.dumps(payload, ensure_ascii=False, indent=2)
            )
            # 输出仍约束为 MemoryUpdateResult，保持动作结构稳定。
            response = self._reasoning_model.generate_typed(
                messages=[
                    {"role": "system", "content": MEMORY_CURATOR_SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                schema=MemoryUpdateResult,
                enable_thinking=False,
            )
            curated_actions = response.actions
        except Exception as e:
            logger.error(
                f"curator.reflect.fail reason={reason} pending={len(pending_snapshot)} type={type(e).__name__} error={e}"
            )
            self._pending_candidates.clear()  # 本轮反思失败直接清空，避免队列长期堆积。
            return None

        # 反思后无动作可提交，清空待处理队列。
        if not curated_actions:
            self._pending_candidates.clear()
            logger.debug(f"curator.flush.empty reason={reason} pending={len(pending_snapshot)}")
            return None

        # 产出有效动作后清空队列，交由上游执行提交。
        self._pending_candidates.clear()
        logger.info(
            f"curator.flush.ready reason={reason} pending={len(pending_snapshot)} actions={len(curated_actions)}"
        )
        return curated_actions
