"""
Artifacts router
Handles artifact upload, retrieval, and management
"""
from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form
from typing import List, Optional
from datetime import datetime, timezone
import uuid
import logging

from models.schemas import ArtifactCreate, ArtifactResponse, ArtifactType
from services.auth import get_current_user, AuthUser
from services.supabase_client import get_admin_client
from services.chunker import chunk_artifact_to_dicts
from config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/artifacts", tags=["Artifacts"])


async def extract_text_from_pdf(content: bytes) -> str:
    """Extract text from PDF content"""
    try:
        import PyPDF2
        from io import BytesIO
        
        pdf_reader = PyPDF2.PdfReader(BytesIO(content))
        text_parts = []
        
        for page_num, page in enumerate(pdf_reader.pages, start=1):
            page_text = page.extract_text() or ""
            if page_text.strip():
                text_parts.append(f"[Page {page_num}]\n{page_text}")
        
        return "\n\n".join(text_parts)
    except Exception as e:
        logger.error(f"PDF extraction failed: {str(e)}")
        raise HTTPException(status_code=400, detail=f"Failed to extract text from PDF: {str(e)}")


@router.post("/upload", response_model=ArtifactResponse)
async def upload_artifact(
    project_id: str = Form(...),
    name: str = Form(...),
    artifact_type: str = Form("text"),
    description: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    text_content: Optional[str] = Form(None),
    current_user: AuthUser = Depends(get_current_user)
):
    """
    Upload an artifact (PDF or text).
    Either file or text_content must be provided.
    """
    client = get_admin_client()
    
    # Verify project ownership
    project = client.table("projects")\
        .select("id")\
        .eq("id", project_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not project.data:
        raise HTTPException(status_code=404, detail="Project not found")
    
    artifact_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    storage_path = None
    extracted_text = None
    
    # Process file if provided
    if file:
        file_content = await file.read()
        
        # Upload to Supabase Storage
        storage_path = f"{current_user.id}/{project_id}/{artifact_id}/{file.filename}"
        
        try:
            client.storage.from_(settings.STORAGE_BUCKET).upload(
                storage_path,
                file_content,
                file_options={"content-type": file.content_type or "application/octet-stream"}
            )
        except Exception as e:
            logger.error(f"Storage upload failed: {str(e)}")
            # Continue without storage - we'll still process the text
        
        # Extract text based on type
        if artifact_type == "pdf" or (file.content_type and "pdf" in file.content_type):
            extracted_text = await extract_text_from_pdf(file_content)
            artifact_type = "pdf"
        else:
            extracted_text = file_content.decode("utf-8", errors="ignore")
            artifact_type = "text"
    elif text_content:
        extracted_text = text_content
    else:
        raise HTTPException(status_code=400, detail="Either file or text_content must be provided")
    
    # Create artifact record
    artifact_data = {
        "id": artifact_id,
        "project_id": project_id,
        "user_id": current_user.id,
        "name": name,
        "artifact_type": artifact_type,
        "description": description,
        "storage_path": storage_path,
        "text_content": extracted_text,
        "chunk_count": 0,
        "is_active": False,
        "created_at": now,
        "updated_at": now
    }
    
    result = client.table("artifacts").insert(artifact_data).execute()
    
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to create artifact")
    
    # Process chunks
    if extracted_text:
        chunks = chunk_artifact_to_dicts(
            artifact_id=artifact_id,
            text=extracted_text,
            chunk_size_tokens=settings.CHUNK_SIZE_TOKENS,
            overlap_tokens=settings.CHUNK_OVERLAP_TOKENS
        )
        
        if chunks:
            # Add IDs and timestamps to chunks
            for chunk in chunks:
                chunk["id"] = str(uuid.uuid4())
                chunk["created_at"] = now
            
            # Insert chunks
            client.table("artifact_chunks").insert(chunks).execute()
            
            # Update artifact chunk count
            client.table("artifacts")\
                .update({"chunk_count": len(chunks), "updated_at": now})\
                .eq("id", artifact_id)\
                .execute()
            
            artifact_data["chunk_count"] = len(chunks)
    
    logger.info(f"Created artifact {artifact_id} with {artifact_data['chunk_count']} chunks")
    return ArtifactResponse(**artifact_data)


@router.get("", response_model=List[ArtifactResponse])
async def list_artifacts(
    project_id: Optional[str] = None,
    current_user: AuthUser = Depends(get_current_user)
):
    """List artifacts, optionally filtered by project"""
    client = get_admin_client()
    
    query = client.table("artifacts")\
        .select("*")\
        .eq("user_id", current_user.id)
    
    if project_id:
        query = query.eq("project_id", project_id)
    
    result = query.order("created_at", desc=True).execute()
    
    return [ArtifactResponse(**a) for a in result.data]


@router.get("/{artifact_id}", response_model=ArtifactResponse)
async def get_artifact(
    artifact_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """Get a specific artifact"""
    client = get_admin_client()
    
    result = client.table("artifacts")\
        .select("*")\
        .eq("id", artifact_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not result.data:
        raise HTTPException(status_code=404, detail="Artifact not found")
    
    return ArtifactResponse(**result.data)


@router.post("/{artifact_id}/activate")
async def activate_artifact(
    artifact_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """Set artifact as active (only one per project at a time)"""
    client = get_admin_client()
    
    # Get artifact and project
    artifact = client.table("artifacts")\
        .select("id, project_id")\
        .eq("id", artifact_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not artifact.data:
        raise HTTPException(status_code=404, detail="Artifact not found")
    
    project_id = artifact.data["project_id"]
    now = datetime.now(timezone.utc).isoformat()
    
    # Deactivate all artifacts in project
    client.table("artifacts")\
        .update({"is_active": False, "updated_at": now})\
        .eq("project_id", project_id)\
        .execute()
    
    # Activate this artifact
    client.table("artifacts")\
        .update({"is_active": True, "updated_at": now})\
        .eq("id", artifact_id)\
        .execute()
    
    return {"message": "Artifact activated", "artifact_id": artifact_id}


@router.delete("/{artifact_id}")
async def delete_artifact(
    artifact_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """Delete an artifact and its chunks"""
    client = get_admin_client()
    
    # Verify ownership
    artifact = client.table("artifacts")\
        .select("id, storage_path")\
        .eq("id", artifact_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not artifact.data:
        raise HTTPException(status_code=404, detail="Artifact not found")
    
    # Delete from storage if exists
    if artifact.data.get("storage_path"):
        try:
            client.storage.from_(settings.STORAGE_BUCKET).remove([artifact.data["storage_path"]])
        except Exception as e:
            logger.warning(f"Failed to delete from storage: {str(e)}")
    
    # Delete chunks
    client.table("artifact_chunks").delete().eq("artifact_id", artifact_id).execute()
    
    # Delete artifact
    client.table("artifacts").delete().eq("id", artifact_id).execute()
    
    return {"message": "Artifact deleted successfully"}
