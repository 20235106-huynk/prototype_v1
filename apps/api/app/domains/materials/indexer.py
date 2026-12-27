import asyncio
import json
import re
from typing import Any
from uuid import UUID

from openai import AsyncOpenAI
from sqlalchemy import ColumnElement, and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.llm_json import extract_json
from app.domains.materials.models import LearningMaterial, MaterialSection
from app.domains.materials.parser import MAX_SECTIONS, too_long

# Số mục được tóm tắt cùng lúc.
DESCRIBE_CONCURRENCY = 4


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

    async def describe_sections(self, raw_sections: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Thêm tóm tắt và vector. Gọi LLM nên chạy trước, không giữ khóa dòng nào.

        Mỗi mục tốn một lần gọi LLM, nên quá MAX_SECTIONS mục thì từ chối (422) trước khi gọi.
        """
        if len(raw_sections) > MAX_SECTIONS:
            raise too_long()
        limit = asyncio.Semaphore(DESCRIBE_CONCURRENCY)

        async def describe(sec: dict[str, Any]) -> dict[str, Any]:
            heading = str(sec["heading"])[:255]
            content = str(sec["content"]).strip()
            async with limit:
                summary, key_concepts = await self._summarize_section(
                    heading=heading, content=content
                )
                embedding = await self._embed_text(f"{heading}\n{summary}\n{content[:1500]}")
            return {
                **sec,
                "heading": heading,
                "content": content,
                "summary": summary,
                "key_concepts": key_concepts,
                "embedding": embedding,
            }

        return list(await asyncio.gather(*(describe(sec) for sec in raw_sections)))

    async def add_sections(
        self,
        db: AsyncSession,
        *,
        material: LearningMaterial,
        sections: list[dict[str, Any]],
        first_index: int = 1,
    ) -> list[MaterialSection]:
        """Cấp mã sec_XX từ first_index và ghi DB."""
        created: list[MaterialSection] = []
        for idx, sec in enumerate(sections, start=first_index):
            node = MaterialSection(
                material_id=material.id,
                section_code=f"sec_{idx:02d}",
                section_index=idx,
                heading=sec["heading"],
                page_label=sec.get("page_label")
                or self._detect_page_label(sec["heading"], sec["content"]),
                page_start=sec["page_start"],
                page_end=sec["page_end"],
                summary=sec["summary"],
                key_concepts=sec["key_concepts"],
                content=sec["content"],
                char_count=len(sec["content"]),
                embedding=sec["embedding"],
            )
            db.add(node)
            created.append(node)

        await db.flush()
        return created

    async def list_sections(
        self,
        db: AsyncSession,
        material_id: UUID,
        *,
        page_start: int | None = None,
        page_end: int | None = None,
    ) -> list[MaterialSection]:
        """Các mục theo thứ tự trang, vì mục đọc thêm sau có thể nằm trước."""
        result = await db.execute(
            select(MaterialSection)
            .where(
                MaterialSection.material_id == material_id,
                self._in_pages(page_start, page_end),
            )
            .order_by(MaterialSection.page_start.nulls_first(), MaterialSection.section_index)
        )
        return list(result.scalars().all())

    @staticmethod
    def _in_pages(page_start: int | None, page_end: int | None) -> ColumnElement[bool]:
        """Mục giao với khoảng trang. Mục không có số trang luôn được lấy."""
        bounds = []
        if page_start is not None:
            bounds.append(MaterialSection.page_end >= page_start)
        if page_end is not None:
            bounds.append(MaterialSection.page_start <= page_end)
        if not bounds:
            return and_(True)
        return or_(MaterialSection.page_start.is_(None), and_(*bounds))

    async def get_document_map(
        self,
        db: AsyncSession,
        material_id: UUID,
        *,
        page_start: int | None = None,
        page_end: int | None = None,
    ) -> str:
        sections = await self.list_sections(
            db, material_id, page_start=page_start, page_end=page_end
        )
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
        page_start: int | None = None,
        page_end: int | None = None,
    ) -> tuple[str, list[str]]:
        all_sections = await self.list_sections(
            db, material_id, page_start=page_start, page_end=page_end
        )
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
                # MATERIALIZED để lọc theo tài liệu trước rồi so vector chính xác. Đi theo chỉ mục
                # HNSW thì ngược lại: tìm gần đúng trên cả kho rồi mới lọc, nên có thể bị thiếu.
                in_material = (
                    select(MaterialSection.id, MaterialSection.embedding)
                    .where(
                        MaterialSection.material_id == material_id,
                        MaterialSection.embedding.is_not(None),
                        self._in_pages(page_start, page_end),
                    )
                    .cte("in_material")
                    .prefix_with("MATERIALIZED")
                )
                vec_res = await db.execute(
                    select(MaterialSection)
                    .join(in_material, in_material.c.id == MaterialSection.id)
                    .order_by(in_material.c.embedding.cosine_distance(q_vec))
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
            data = json.loads(extract_json(resp.choices[0].message.content or "{}"))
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
