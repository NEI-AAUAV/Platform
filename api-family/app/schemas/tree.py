"""
Tree schemas for Family Tree API.
Hierarchical tree structures for users and roles.
"""

from typing import Optional, List
from pydantic import AliasChoices, BaseModel, ConfigDict, Field


class UserRole(BaseModel):
    """A user's role/organization membership."""
    role_id: Optional[str] = None
    org_name: Optional[str] = None
    role_name: Optional[str] = None  # Full name of the role (e.g., "Mestre de Curso")
    parent_org_name: Optional[str] = None  # Name of parent org for context (e.g., "Direção")
    year: Optional[int] = None
    year_display_format: Optional[str] = "civil"  # "civil" or "academic"
    hidden: Optional[bool] = False
    icon: Optional[str] = None


class UserTreeNode(BaseModel):
    """A node in the user family tree."""
    id: int = Field(
        ...,
        validation_alias=AliasChoices('_id', 'id'), serialization_alias='id',
        description="User ID (MongoDB _id)",
    )
    
    def model_dump(self, **kwargs):
        """Override model_dump() to always use field names (not aliases) for serialization."""
        # Force by_alias=False to serialize as 'id' instead of '_id'
        kwargs['by_alias'] = False
        return super().model_dump(**kwargs)
    name: Optional[str] = None
    faina_name: Optional[str] = None
    image: Optional[str] = None
    sex: Optional[str] = None
    start_year: Optional[int] = None
    end_year: Optional[int] = None
    # The tree is public: never add the student number (nmec) here
    highlighted: bool = False
    course_id: Optional[int] = None
    patrao_id: Optional[int] = None
    user_roles: List[UserRole] = Field(default_factory=list)
    children: List["UserTreeNode"] = Field(default_factory=list)
    has_more_children: Optional[bool] = Field(
        default=None, 
        description="Indicates additional children exist but were not included due to depth limit"
    )
    
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class FamilyTree(BaseModel):
    """Complete family tree response."""
    roots: List[UserTreeNode] = Field(..., description="Users without patrão (root nodes)")
    total_users: int = Field(..., description="Total number of users in returned tree")
    min_year: int = Field(..., description="Minimum start_year in the dataset")
    max_year: int = Field(..., description="Maximum start_year in the dataset")
    
    model_config = ConfigDict(from_attributes=True)


# Required for self-referencing model
UserTreeNode.update_forward_refs()
