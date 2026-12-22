import json
import re
from typing import Any
from uuid import UUID

from openai import AsyncOpenAI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domains.materials.models import LearningMaterial, MaterialSection


class MaterialIndexer:
    """Indexes document sections (`sec_01..sec_N`) with short summaries and optional vectors.

    Instead of truncating long textbooks to fit a single prompt, we feed a compact
    table-of-contents map (`get_document_map`) during lesson planning and then load
    the exact verbatim sections (`fetch_grounded_context`) for each chapter.
    """

    def __init__(self) -> None:
        self._embed_client: AsyncOpenAI | None = None
        if settings.EMBEDDING_ENABLED and settings.EMBEDDING_BASE_URL:
            self._embed_client = AsyncOpenAI(
                base_url=settings.EMBEDDING_BASE_URL,
                api_key=settings.EMBEDDING_API_KEY or settings.RUNPOD_API_KEY or "not-needed",
                timeout=60.0,
            )
        self._llm_client: AsyncOpenAI | None = None
        if settings.ENABLE_SEMANTIC_SECTION_SUMMARY and not settings.LLM_MOCK_MODE:
            self._llm_client = AsyncOpenAI(
                base_url=settings.LLM_BASE_URL,
                api_key=settings.effective_llm_api_key,
                timeout=90.0,
            )

    async def index_sections(
        self,
        db: AsyncSession,
        *,
        material: LearningMaterial,
        raw_sections: list[dict[str, Any]],
    ) -> list[MaterialSection]:
        created: list[MaterialSection] = []
        # TODO(PR-FLOW-10): Khi đọc thêm trang, mã sec_XX nối tiếp mã đã có, không đổi mã cũ.
        # Lưu page_start, page_end cho từng mục.
        for idx, sec in enumerate(raw_sections, start=1):
            code = f"sec_{idx:02d}"
            heading = str(sec.get("heading") or f"Section {idx}")[:255]
            content = str(sec.get("content") or "").strip()
            page_label = self._detect_page_label(heading, content)
            summary, key_concepts = await self._summarize_section(heading=heading, content=content)
            embedding = await self._embed_text(f"{heading}\n{summary}\n{content[:1500]}")

            node = MaterialSection(
                material_id=material.id,
                section_code=code,
                section_index=idx,
                heading=heading,
                page_label=page_label,
                summary=summary,
                key_concepts=key_concepts,
                content=content,
                char_count=len(content),
                embedding=embedding,
            )
            db.add(node)
            created.append(node)

        await db.flush()
        return created

    async def get_document_map(self, db: AsyncSession, material_id: UUID) -> str:
        # TODO(PR-FLOW-10): Sắp mục lục theo số trang, vì mục đọc thêm sau có thể nằm trước.
        result = await db.execute(
            select(MaterialSection)
            .where(MaterialSection.material_id == material_id)
            .order_by(MaterialSection.section_index)
        )
        sections = list(result.scalars().all())
        if not sections:
            return "(Chưa có mục lục chỉ mục)"

        lines = ["# MỤC LỤC TÓM TẮT HỌC LIỆU"]
        for sec in sections:
            loc = f" [{sec.page_label}]" if sec.page_label else ""
            concepts = f" | Từ khóa: {', '.join(sec.key_concepts)}" if sec.key_concepts else ""
            lines.append(f"- **{sec.section_code}**{loc} — {sec.heading}: {sec.summary}{concepts}")
        return "\n".join(lines)

    async def fetch_grounded_context(
        self,
        db: AsyncSession,
        *,
        material_id: UUID,
        section_codes: list[str],
        semantic_query: str | None = None,
        extra_semantic_k: int = 2,
    ) -> tuple[str, list[str]]:
        result = await db.execute(
            select(MaterialSection)
            .where(MaterialSection.material_id == material_id)
            .order_by(MaterialSection.section_index)
        )
        all_sections = list(result.scalars().all())
        if not all_sections:
            return "", []

        by_code = {s.section_code: s for s in all_sections}
        selected: list[MaterialSection] = []
        seen: set[str] = set()

        for code in section_codes:
            clean = code.strip()
            if clean in by_code and clean not in seen:
                selected.append(by_code[clean])
                seen.add(clean)

        if not selected:
            for sec in all_sections[:4]:
                selected.append(sec)
                seen.add(sec.section_code)

        if semantic_query and self._embed_client and extra_semantic_k > 0:
            q_vec = await self._embed_text(semantic_query)
            if q_vec is not None:
                vec_res = await db.execute(
                    select(MaterialSection)
                    .where(
                        MaterialSection.material_id == material_id,
                        MaterialSection.embedding.is_not(None),
                    )
                    .order_by(MaterialSection.embedding.cosine_distance(q_vec))
                    .limit(extra_semantic_k + len(seen))
                )
                added = 0
                for cand in vec_res.scalars().all():
                    if cand.section_code not in seen and added < extra_semantic_k:
                        selected.append(cand)
                        seen.add(cand.section_code)
                        added += 1

        blocks: list[str] = []
        citations: list[str] = []
        for sec in selected:
            loc = f" ({sec.page_label})" if sec.page_label else ""
            citations.append(f"{sec.section_code}{loc}: {sec.heading}")
            blocks.append(f"=== SOURCE [{sec.section_code}{loc}] {sec.heading} ===\n{sec.content}")

        return "\n\n".join(blocks), citations

    async def _summarize_section(self, *, heading: str, content: str) -> tuple[str, list[str]]:
        if not self._llm_client or len(content) < 120:
            return self._first_lines_summary(content), []

        try:
            resp = await self._llm_client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Tóm tắt đoạn học liệu sau trong 2 câu ngắn gọn và rút ra 3-5 từ khóa chính. "
                            'Chỉ trả về JSON: {"summary": "...", "key_concepts": ["...", "..."]}'
                        ),
                    },
                    {"role": "user", "content": f"Tiêu đề: {heading}\n\n{content[:3500]}"},
                ],
                temperature=0.1,
                response_format={"type": "json_object"},
            )
            raw = resp.choices[0].message.content or "{}"
            data = json.loads(re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip())
            summary = str(data.get("summary") or "").strip() or self._first_lines_summary(content)
            concepts = [str(k).strip() for k in (data.get("key_concepts") or []) if str(k).strip()][:5]
            return summary, concepts
        except Exception:
            return self._first_lines_summary(content), []

    async def _embed_text(self, text: str) -> list[float] | None:
        if not self._embed_client:
            return None
        try:
            resp = await self._embed_client.embeddings.create(
                model=settings.EMBEDDING_MODEL,
                input=text[:4000],
            )
            vec = resp.data[0].embedding
            return vec if len(vec) == settings.EMBEDDING_DIM else None
        except Exception:
            return None

    @staticmethod
    def _detect_page_label(heading: str, content: str) -> str:
        match = re.search(r"\b(Page|Slide|Trang)\s+(\d+)\b", f"{heading} {content[:120]}", re.IGNORECASE)
        return f"{match.group(1).title()} {match.group(2)}" if match else ""

    @staticmethod
    def _first_lines_summary(content: str, max_len: int = 220) -> str:
        lines = [ln.strip() for ln in content.splitlines() if ln.strip() and not ln.strip().startswith("#")]
        joined = " ".join(lines)
        if len(joined) <= max_len:
            return joined
        return joined[: max_len - 3].rsplit(" ", 1)[0] + "..."
