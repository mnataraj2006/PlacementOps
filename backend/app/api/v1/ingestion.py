"""Recruitment document ingestion and AI extraction API endpoints."""

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.ingestion import (
    GmailIngestRequest,
    IngestedDocumentListResponse,
    IngestedDocumentOut,
    PasteEmailRequest,
)
from app.services.ingestion.gmail_client import GmailProvider, get_gmail_provider
from app.services.ingestion.pdf_parser import extract_text_from_pdf_bytes
from app.services.ingestion.service import IngestionService
from app.services.llm import LLMProvider, get_llm_provider

router = APIRouter(prefix="/ingestion", tags=["ingestion"])


def get_llm_dep() -> LLMProvider:
    """FastAPI dependency for replaceable LLMProvider."""
    return get_llm_provider()


@router.post("/paste", response_model=IngestedDocumentOut)
async def ingest_pasted_email(
    payload: PasteEmailRequest,
    db: Session = Depends(get_db),
    llm_provider: LLMProvider = Depends(get_llm_dep),
) -> IngestedDocumentOut:
    """Ingest and extract structured recruitment requirements from a pasted email."""
    if not llm_provider.is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LLM provider is not configured. Set GEMINI_API_KEY in .env.",
        )

    combined_text = payload.body
    if payload.subject:
        combined_text = f"Subject: {payload.subject}\n\n{combined_text}"

    service = IngestionService(db=db, llm_provider=llm_provider)
    try:
        return await service.ingest_document(
            source_type="paste_email",
            raw_text=combined_text,
            page_count=1,
            source_subject=payload.subject,
            source_sender=payload.sender,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/upload-pdf", response_model=IngestedDocumentOut)
async def ingest_uploaded_pdf(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    llm_provider: LLMProvider = Depends(get_llm_dep),
) -> IngestedDocumentOut:
    """Validate and extract text via PyMuPDF from an uploaded recruitment PDF, then extract via LLM."""
    if not llm_provider.is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LLM provider is not configured. Set GEMINI_API_KEY in .env.",
        )

    pdf_bytes = await file.read()
    try:
        pdf_result = extract_text_from_pdf_bytes(file.filename, pdf_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    service = IngestionService(db=db, llm_provider=llm_provider)
    try:
        return await service.ingest_document(
            source_type="pdf_upload",
            raw_text=pdf_result.text,
            page_count=pdf_result.page_count,
            source_filename=file.filename,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/gmail", response_model=IngestedDocumentOut)
async def ingest_from_gmail(
    payload: GmailIngestRequest,
    db: Session = Depends(get_db),
    llm_provider: LLMProvider = Depends(get_llm_dep),
    gmail_provider: GmailProvider = Depends(get_gmail_provider),
) -> IngestedDocumentOut:
    """Fetch a recruitment email from an authorized Gmail integration and extract requirements."""
    if not gmail_provider.is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authorized Gmail integration is not configured.",
        )
    if not llm_provider.is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LLM provider is not configured. Set GEMINI_API_KEY in .env.",
        )

    try:
        message = await gmail_provider.fetch_recruitment_email(
            message_id=payload.message_id,
            query=payload.query,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

    combined_text = f"Subject: {message.subject}\nFrom: {message.sender}\n\n{message.body}"
    service = IngestionService(db=db, llm_provider=llm_provider)
    return await service.ingest_document(
        source_type="gmail",
        raw_text=combined_text,
        page_count=1,
        source_subject=message.subject,
        source_sender=message.sender,
    )


@router.get("/documents", response_model=IngestedDocumentListResponse)
def list_ingested_documents(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    llm_provider: LLMProvider = Depends(get_llm_dep),
) -> IngestedDocumentListResponse:
    """List previously ingested recruitment documents."""
    service = IngestionService(db=db, llm_provider=llm_provider)
    items, total = service.list_documents(limit=limit, offset=offset)
    return IngestedDocumentListResponse(total=total, items=items)


@router.get("/documents/{document_id}", response_model=IngestedDocumentOut)
def get_ingested_document(
    document_id: int,
    db: Session = Depends(get_db),
    llm_provider: LLMProvider = Depends(get_llm_dep),
) -> IngestedDocumentOut:
    """Retrieve a single ingested recruitment document by ID."""
    service = IngestionService(db=db, llm_provider=llm_provider)
    doc = service.get_document(document_id)
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ingested document {document_id} not found.",
        )
    return doc
