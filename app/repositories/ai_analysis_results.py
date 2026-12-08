from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ai_analysis_results import AIAnalysisResult


async def get_by_record_and_model(db: AsyncSession, record_id: int, ai_model: str) -> AIAnalysisResult | None:
    """record_id와 ai_model이 둘 다 같은 결과 1개 (없으면 None)."""
    result = await db.execute(
        select(AIAnalysisResult)
        .where(
            AIAnalysisResult.record_id == record_id,
            AIAnalysisResult.ai_model == ai_model,
        )
        .order_by(AIAnalysisResult.id)
        .limit(1)
    )
    return result.scalars().first()


async def create_analysis(db: AsyncSession, record_id: int, is_pneumonia: bool,
                          confidence: float, heatmap_url: str, ai_model: str) -> AIAnalysisResult:
    """결과를 add + flush하고 반환한다. commit은 service에서 한다."""
    analysis = AIAnalysisResult(
        record_id=record_id,
        is_pneumonia=is_pneumonia,
        confidence=confidence,
        heatmap_url=heatmap_url,
        ai_model=ai_model,
    )
    db.add(analysis)
    await db.flush()    # INSERT를 보내 id를 받는다 (아직 확정 아님)
    return analysis


async def list_by_record(db: AsyncSession, record_id: int) -> list[AIAnalysisResult]:
    """진료기록의 결과를 최신순(created_at 내림차순, 같으면 id 내림차순)으로."""
    result = await db.execute(
        select(AIAnalysisResult)
        .where(AIAnalysisResult.record_id == record_id)
        .order_by(AIAnalysisResult.created_at.desc(), AIAnalysisResult.id.desc())
    )
    return list(result.scalars().all())