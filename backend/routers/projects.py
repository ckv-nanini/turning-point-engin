"""
Projects router
CRUD operations for projects
"""
from fastapi import APIRouter, HTTPException, Depends
from typing import List
from datetime import datetime, timezone
import uuid

from models.schemas import ProjectCreate, ProjectUpdate, ProjectResponse
from services.auth import get_current_user, AuthUser
from services.supabase_client import get_admin_client

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.post("", response_model=ProjectResponse)
async def create_project(
    data: ProjectCreate,
    current_user: AuthUser = Depends(get_current_user)
):
    """Create a new project"""
    client = get_admin_client()
    
    now = datetime.now(timezone.utc).isoformat()
    project_data = {
        "id": str(uuid.uuid4()),
        "user_id": current_user.id,
        "name": data.name,
        "description": data.description,
        "created_at": now,
        "updated_at": now
    }
    
    result = client.table("projects").insert(project_data).execute()
    
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to create project")
    
    return ProjectResponse(**result.data[0])


@router.get("", response_model=List[ProjectResponse])
async def list_projects(
    current_user: AuthUser = Depends(get_current_user)
):
    """List all projects for current user"""
    client = get_admin_client()
    
    result = client.table("projects")\
        .select("*")\
        .eq("user_id", current_user.id)\
        .order("created_at", desc=True)\
        .execute()
    
    return [ProjectResponse(**p) for p in result.data]


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """Get a specific project"""
    client = get_admin_client()
    
    result = client.table("projects")\
        .select("*")\
        .eq("id", project_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not result.data:
        raise HTTPException(status_code=404, detail="Project not found")
    
    return ProjectResponse(**result.data)


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: str,
    data: ProjectUpdate,
    current_user: AuthUser = Depends(get_current_user)
):
    """Update a project"""
    client = get_admin_client()
    
    # Check ownership
    existing = client.table("projects")\
        .select("id")\
        .eq("id", project_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not existing.data:
        raise HTTPException(status_code=404, detail="Project not found")
    
    update_data = data.model_dump(exclude_unset=True)
    update_data["updated_at"] = datetime.now(timezone.utc).isoformat()
    
    result = client.table("projects")\
        .update(update_data)\
        .eq("id", project_id)\
        .execute()
    
    if not result.data:
        raise HTTPException(status_code=500, detail="Failed to update project")
    
    return ProjectResponse(**result.data[0])


@router.delete("/{project_id}")
async def delete_project(
    project_id: str,
    current_user: AuthUser = Depends(get_current_user)
):
    """Delete a project and all associated data"""
    client = get_admin_client()
    
    # Check ownership
    existing = client.table("projects")\
        .select("id")\
        .eq("id", project_id)\
        .eq("user_id", current_user.id)\
        .single()\
        .execute()
    
    if not existing.data:
        raise HTTPException(status_code=404, detail="Project not found")
    
    # Delete project (cascade will handle related data if configured)
    client.table("projects").delete().eq("id", project_id).execute()
    
    return {"message": "Project deleted successfully"}
