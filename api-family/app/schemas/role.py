"""
Role schemas for Family Tree API.
Roles represent positions in organizations (Faina, NEI, AETTUA, AAUAv).
"""

from typing import Literal, Optional, List
from pydantic import AliasChoices, BaseModel, ConfigDict, Field

from app.core.year_format import YEAR_FORMAT_CIVIL

YearFormat = Literal["civil", "academic"]


class RoleBase(BaseModel):
    """Base role model."""
    name: str = Field(..., max_length=100, description="Role name")
    short: Optional[str] = Field(None, max_length=20, description="Short name/abbreviation")
    female_name: Optional[str] = Field(None, max_length=100, description="Female variant of the name")
    super_roles: str = Field("", description="Parent role path (e.g., '.1.' for Faina)")
    show: bool = Field(False, description="Show in main role list")
    year_display_format: Optional[YearFormat] = Field(
        None,
        description=(
            "Year display format: 'civil' (2023) or 'academic' (23/24). "
            "Null means the format is inherited from the nearest ancestor role "
            "that defines one, falling back to 'civil' at the root."
        ),
    )
    icon: Optional[str] = Field(None, description="Icon URL or path")
    hidden: bool = Field(False, description="Hide from public visualizations (Tree/Table)")


class RoleCreate(RoleBase):
    """Schema for creating a new role."""
    pass


class RoleUpdate(BaseModel):
    """Schema for updating a role. All fields optional."""
    name: Optional[str] = Field(None, max_length=100)
    short: Optional[str] = Field(None, max_length=20)
    female_name: Optional[str] = Field(None, max_length=100)
    super_roles: Optional[str] = None
    show: Optional[bool] = None
    year_display_format: Optional[YearFormat] = None
    icon: Optional[str] = None
    hidden: Optional[bool] = None


class RoleInDB(RoleBase):
    """Schema for role response from database.

    ``year_display_format`` is always the *resolved* format, so clients never
    have to walk the hierarchy themselves. ``year_display_format_own`` carries
    the value stored on this role (null when it inherits) and is what the admin
    UI edits.
    """
    year_display_format: YearFormat = Field(
        YEAR_FORMAT_CIVIL, description="Resolved year display format"
    )
    year_display_format_own: Optional[YearFormat] = Field(
        None, description="Format stored on this role; null means inherit from the parent"
    )
    id: str = Field(
        ...,
        validation_alias=AliasChoices('_id', 'id'), serialization_alias='id',
        description="Role ID in path format (e.g., '.1.5.') - MongoDB _id",
    )

    def model_dump(self, **kwargs):
        """Override model_dump() to always use field names (not aliases) for serialization."""
        # Force by_alias=False to serialize as 'id' instead of '_id'
        # Important: this ensures frontend gets 'id' consistently
        kwargs['by_alias'] = False
        return super().model_dump(**kwargs)

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class RoleTreeNode(RoleInDB):
    """Schema for a role in a tree structure."""
    children: List["RoleTreeNode"] = Field(default_factory=list)


class RoleList(BaseModel):
    """Schema for paginated role list response."""
    items: List[RoleInDB]
    total: int


# Required for self-referencing model
RoleTreeNode.update_forward_refs()
