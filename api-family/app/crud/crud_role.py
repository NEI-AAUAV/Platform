"""
CRUD operations for Role collection.
"""

import re
from typing import Dict, Optional, List

from app.core.year_format import resolve_year_format
from app.db.db import (
    Role as RoleCollection,
    User as UserCollection,
    UserRole as UserRoleCollection,
)
from app.schemas.role import RoleCreate, RoleUpdate


class CRUDRole:
    """CRUD operations for Role collection."""
    
    def __init__(self):
        self.collection = RoleCollection
    
    def stored_year_formats(self) -> Dict[str, Optional[str]]:
        """Map every role path to the ``year_display_format`` stored on it.

        A ``None`` value means the role inherits from its parent.
        """
        return {
            r["_id"]: r.get("year_display_format")
            for r in self.collection.find({}, {"year_display_format": 1})
        }

    @staticmethod
    def _with_resolved_format(
        role: Optional[dict], stored_formats: Dict[str, Optional[str]]
    ) -> Optional[dict]:
        """Return a copy of ``role`` carrying both the stored and resolved format.

        ``year_display_format`` becomes the resolved value (what clients render)
        and ``year_display_format_own`` keeps the stored one (what the admin UI
        edits), so "inherit" stays distinguishable from "explicitly civil".
        """
        if not role:
            return role

        return {
            **role,
            "year_display_format_own": role.get("year_display_format"),
            "year_display_format": resolve_year_format(role["_id"], stored_formats),
        }

    def _resolve_all(self, roles: List[dict]) -> List[dict]:
        """Resolve the format of every role in ``roles``."""
        stored_formats = self.stored_year_formats()
        return [self._with_resolved_format(r, stored_formats) for r in roles]

    def get(self, id: str) -> Optional[dict]:
        """Get role by ID (path format like '.1.5.')."""
        return self._with_resolved_format(
            self.collection.find_one({"_id": id}), self.stored_year_formats()
        )
    
    def get_multi(
        self, 
        *, 
        skip: int = 0, 
        limit: int = 100,
        show_only: bool = False,
        parent: Optional[str] = None
    ) -> List[dict]:
        """Get multiple roles with optional filters."""
        query = {}
        
        if show_only:
            query["show"] = True
        
        if parent is not None:
            query["super_roles"] = parent
        
        cursor = self.collection.find(query).skip(skip).limit(limit)
        return self._resolve_all(list(cursor))
    
    def get_children(self, parent_id: str) -> List[dict]:
        """Get all child roles of a parent role."""
        return self._resolve_all(list(self.collection.find({"super_roles": parent_id})))
    
    def get_tree(self) -> List[dict]:
        """Get all roles organized as a tree structure using MongoDB aggregation."""
        # Use aggregation to get sorted roles with projection
        pipeline = [
            {"$sort": {"_id": 1}},  # Sort by path order
            {"$project": {
                "_id": 1,
                "name": 1,
                "short": 1,
                "show": 1,
                "super_roles": 1,
                "icon": 1,
                "hidden": 1,
                "female_name": 1,
                "year_display_format": 1
            }}
        ]
        
        all_roles = list(self.collection.aggregate(pipeline))
        
        if not all_roles:
            return []
        
        # Create lookup dict
        stored_formats = self.stored_year_formats()
        roles_by_id = {}
        for r in all_roles:
            resolved = self._with_resolved_format(r, stored_formats)
            role_dict = {**resolved, "id": r["_id"], "children": []}
            roles_by_id[r["_id"]] = role_dict
        
        # Build tree
        roots = []
        for orig_id, role in roles_by_id.items():
            super_role = role.get("super_roles", "")
            if super_role == "":
                roots.append(role)
            elif super_role in roles_by_id:
                roles_by_id[super_role]["children"].append(role)
            else:
                # Orphaned role: super_roles points to non-existent parent
                # Include as root for consistency with user tree handling
                roots.append(role)
        
        return roots
    
    def count(self, query: dict = None) -> int:
        """Count roles matching query."""
        return self.collection.count_documents(query or {})
    
    def _next_id(self, parent: str) -> str:
        """Next path under ``parent`` (empty for the top level).

        Counts the paths in user_roles too: entries left by roles deleted in the
        past would otherwise show up as the new role.
        """
        prefix = parent or "."
        siblings = self.collection.find({"super_roles": parent}, {"_id": 1})
        held = UserRoleCollection.distinct(
            "role_id", {"role_id": {"$regex": f"^{re.escape(prefix)}\\d"}}
        )
        numbers = [
            # A role moved to another parent keeps its old path, so read the end of it
            *(int(role["_id"].rstrip(".").split(".")[-1]) for role in siblings),
            *(int(path[len(prefix):].split(".")[0]) for path in held),
        ]
        return f"{prefix}{max(numbers, default=0) + 1}."

    def count_members(self, id: str) -> int:
        """Number of existing users that hold a role, in any year."""
        user_ids = UserRoleCollection.distinct("user_id", {"role_id": id})
        return UserCollection.count_documents({"_id": {"$in": user_ids}})

    def create(self, *, obj_in: RoleCreate) -> dict:
        """Create new role."""
        new_id = self._next_id(obj_in.super_roles)

        doc = obj_in.model_dump()
        doc["_id"] = new_id
        
        self.collection.insert_one(doc)
        return self.get(new_id)
    
    def update(self, *, id: str, obj_in: RoleUpdate) -> Optional[dict]:
        """Update role by ID."""
        update_data = obj_in.model_dump(exclude_unset=True)
        
        if not update_data:
            return self.get(id)
        
        from pymongo.collection import ReturnDocument
        result = self.collection.find_one_and_update(
            {"_id": id},
            {"$set": update_data},
            return_document=ReturnDocument.AFTER
        )
        return self._with_resolved_format(result, self.stored_year_formats())
    
    def delete(self, *, id: str) -> bool:
        """Delete role by ID, with any entries left by users who no longer exist."""
        result = self.collection.delete_one({"_id": id})
        UserRoleCollection.delete_many({"role_id": id})
        return result.deleted_count > 0
    
    def exists(self, id: str) -> bool:
        """Check if role exists."""
        return self.collection.count_documents({"_id": id}, limit=1) > 0


# Singleton instance
role = CRUDRole()
