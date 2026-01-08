"""
Chunks router
Retrieve artifact chunks
"""
from fastapi import APIRouter, HTTPException, Depends, Query
from typing import List, Optional
from models.schemas import ChunkResponse
from services.auth import get_current_user, AuthUser
from services.supabase_client import get_admin_client

router = APIRouter(prefix="/chunks", tags=["Chunks"])


@router.get("", response_model=List[ChunkResponse])
async def list_chunks(
    artifact_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    current_user: AuthUser = Depends(get_current_user)
):
    """List chunks for an artifact"""
    client = get_admin_client()
    
    # Verify artifact ownership
    artifact = client.table("artifacts")\
        .select("id")\
        .eq("id", artifact_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not artifact.data:
        raise HTTPException(status_code=404, detail="Artifact not found")
    
    result = client.table("artifact_chunks")\
        .select("*")\
        .eq("artifact_id", artifact_id)\
        .order("chunk_index")\
        .range(offset, offset + limit - 1)\
        .execute()
    
    return [ChunkResponse(**c) for c in result.data]


@router.get("/{chunk_id}", response_model=ChunkResponse)
async def get_chunk(
    chunk_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """Get a specific chunk by ID"""
    client = get_admin_client()
    
    # Get chunk with artifact info
    result = client.table("artifact_chunks")\
        .select("*, artifacts!inner(user_id)")\
        .eq("id", chunk_id)\
        .single()\
        .execute()
    
    if not result.data:
        raise HTTPException(status_code=404, detail="Chunk not found")
    
    # Verify ownership through artifact
    if result.data.get("artifacts", {}).get("user_id") != current_user.id:
        raise HTTPException(status_code=404, detail="Chunk not found")
    
    # Remove nested artifact data before returning
    chunk_data = {k: v for k, v in result.data.items() if k != "artifacts"}
    
    return ChunkResponse(**chunk_data)
